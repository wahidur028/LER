"""Shared components of LER-v2, the passage-faithful method version used by the TKDE validation runs.

What changed from the historical code (and only this):
  * Identity. Every passage carries pid = "<dataset>:<question_id>:<index>" (closed pool) or a corpus id
    (open domain) and the SHA-256 of its text. Titles are features -- the link prior and the prompt
    header -- and are never used to reconstruct, exclude or deduplicate passages.
  * Selection. The backbone cross-encoder scores every pool passage (no title deduplication), with a
    deterministic tie-break on pool index.
  * Recording. Every model exchange is logged in full: rendered request, options, raw response,
    done_reason, token counts and durations. Model digest is pinned and checked.
Everything else -- the cross-encoder, the readers' prompts, parsing, post-processing and the
permissive admission policy -- is the historical code, imported unchanged.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

METHOD_VERSION = "LER-v2.0 (passage-faithful identity; historical readers and admission policy)"


def tnorm(t: Any) -> str:          # identical to hop_completion.tnorm (used only for the link FEATURE)
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def rnorm(t: Any) -> str:          # identical to reader._norm
    t = str(t or "").lower().strip(); t = re.sub(r"\b(a|an|the)\b", " ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def sha_text(s: str) -> str:
    return hashlib.sha256(str(s).encode("utf-8")).hexdigest()


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def is_nf(v: Any) -> bool:
    return str(v or "").strip().upper() == "NOT_FOUND"


@dataclass(frozen=True)
class Passage:
    pid: str            # stable identity
    title: str          # feature only
    text: str
    sha: str            # sha256 of text
    pool_index: int     # position in the original pool (deterministic tie-break)
    item: Any = field(compare=False, repr=False)   # the ORIGINAL EvidenceItem (reader / cross-encoder view)

    def ref(self) -> dict:
        return {"pid": self.pid, "title": self.title, "sha": self.sha, "pool_index": self.pool_index}


def closed_pool_passages(dataset: str, example: Any) -> list[Passage]:
    """Passages exactly as the historical loader built them, with an identity the title cannot collide."""
    out = []
    for i, d in enumerate(example.context_docs):
        md = dict(d.metadata or {}); md["pid"] = f"{dataset}:{example.example_id}:{i}"
        d.metadata = md                                   # adding a key leaves every rendered text unchanged
        out.append(Passage(md["pid"], str(d.source_doc_id), str(d.text), sha_text(d.text), i, d))
    pids = [p.pid for p in out]
    assert len(set(pids)) == len(pids), "pid collision"
    return out


# --------------------------------------------------------------------------- recording model client
class Recorder:
    """Class-level patch of OllamaClient.generate: same request as the historical client plus an explicit
    num_ctx, a long timeout (so no request falls back silently), and a full record of every exchange."""

    def __init__(self, num_ctx: int, expected_digest: str, base_url: str, model: str, timeout: int = 900):
        self.num_ctx, self.expected_digest, self.base_url, self.model = int(num_ctx), expected_digest, base_url, model
        self.timeout = int(timeout)
        self.log: list[dict] = []
        self._seq = 0
        self._lock = threading.Lock()
        import os as _os
        self.invocation = time.strftime("%Y%m%dT%H%M%S") + f"-{_os.getpid()}"   # request ids unique across resumes
        self._orig = None

    def check_digest(self) -> str:
        import requests
        tags = requests.get(f"{self.base_url}/api/tags", timeout=30).json()["models"]
        got = next((m["digest"] for m in tags if m["name"] == self.model), None)
        if got != self.expected_digest:
            raise RuntimeError(f"model digest {got} != pinned {self.expected_digest}; refusing to run")
        return got

    def __enter__(self):
        import requests
        from cessa_phase1.llm.ollama_client import OllamaClient
        rec = self
        self._orig = OllamaClient.generate

        def generate(client_self, prompt: str, system: str = "", seed: int = 42) -> str:
            msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
            opts = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": int(seed), "num_ctx": rec.num_ctx}
            with rec._lock:
                rec._seq += 1; rid = f"{rec.invocation}-{rec._seq}"
            t0 = time.perf_counter(); entry = {"request_id": rid, "model": client_self.model, "prompt": prompt,
                                                "prompt_sha256": sha_text(prompt), "system": system, "options": opts}
            try:
                r = requests.post(f"{client_self.base_url}/api/chat", timeout=max(rec.timeout, int(client_self.timeout or 0)),
                                  json={"model": client_self.model, "messages": msgs, "stream": False, "options": opts})
                r.raise_for_status(); d = r.json()
            except Exception as exc:
                entry.update({"error": f"{type(exc).__name__}: {exc}", "wall_s": time.perf_counter() - t0})
                rec.log.append(entry); raise
            entry.update({"raw": d["message"]["content"], "done_reason": d.get("done_reason"),
                          "prompt_eval_count": d.get("prompt_eval_count"), "eval_count": d.get("eval_count"),
                          "total_duration_ns": d.get("total_duration"), "load_duration_ns": d.get("load_duration"),
                          "prompt_eval_duration_ns": d.get("prompt_eval_duration"),
                          "eval_duration_ns": d.get("eval_duration"), "wall_s": time.perf_counter() - t0})
            entry["context_overflow_risk"] = bool((d.get("prompt_eval_count") or 0) + (d.get("eval_count") or 0) >= rec.num_ctx - 8)
            rec.log.append(entry)
            return d["message"]["content"]

        OllamaClient.generate = generate
        return self

    def __exit__(self, *exc):
        from cessa_phase1.llm.ollama_client import OllamaClient
        OllamaClient.generate = self._orig
        return False

    def mark(self) -> int:
        return len(self.log)

    def since(self, mark: int) -> list[dict]:
        return self.log[mark:]


def summarize_requests(reqs: list[dict]) -> dict:
    return {"request_ids": [r["request_id"] for r in reqs], "generation_calls": len(reqs),
            "prompt_tokens": sum(r.get("prompt_eval_count") or 0 for r in reqs),
            "completion_tokens": sum(r.get("eval_count") or 0 for r in reqs),
            "summed_request_latency_s": sum(r.get("wall_s") or 0.0 for r in reqs),
            "done_reasons": [r.get("done_reason") for r in reqs],
            "any_error": any("error" in r for r in reqs),
            "any_context_overflow_risk": any(r.get("context_overflow_risk") for r in reqs)}


# --------------------------------------------------------------------------- selection and repair
def ce_rank(reranker, question: str, passages: list[Passage], batch_size: int) -> list[tuple[Passage, float]]:
    """Cross-encoder over every passage; deterministic order (-score, pool_index)."""
    if not passages: return []
    reranker.batch_size = int(batch_size)
    scores = reranker.score(question, [p.item for p in passages])
    return sorted(zip(passages, [float(s) for s in scores]), key=lambda x: (-x[1], x[0].pool_index))


def ler_query(question: str, e0: list[Passage], snippet_chars: int = 220) -> str:   # = LocalHopCompleter.build_query
    snippet = " ".join(f"{p.title}: {p.text[:snippet_chars]}" for p in e0)
    return f"{question}\nAlready known: {snippet}"


def linked(e0: list[Passage], cand: Passage) -> bool:                               # = linked_candidates, per item
    inc = tnorm(" ".join(p.text for p in e0)); t = tnorm(cand.title)
    return bool(t) and t in inc


def ler_select(reranker, question: str, e0: list[Passage], pool: list[Passage], k: int,
               snippet_chars: int = 220, batch_size: int = 16) -> dict:
    """LER-v2 repair selection. Candidates are pool passages NOT IN E0 BY PID (a same-title passage is a
    legitimate candidate). Key: (linked first, conditioned score, pool index)."""
    t0 = time.perf_counter()
    e0_ids = {p.pid for p in e0}
    cand = [p for p in pool if p.pid not in e0_ids]
    q = ler_query(question, e0, snippet_chars)
    scored = []
    if cand:
        reranker.batch_size = int(batch_size)
        sc = reranker.score(q, [p.item for p in cand])
        scored = [(p, float(s), linked(e0, p)) for p, s in zip(cand, sc)]
    order = sorted(scored, key=lambda x: (0 if x[2] else 1, -x[1], x[0].pool_index))
    added = [p for p, _, _ in order[:k]]
    return {"query": q, "added": added, "ce_pairs": len(cand),
            "ranking": [{"pid": p.pid, "title": p.title, "score": s, "linked": l} for p, s, l in order],
            "latency_s": time.perf_counter() - t0}


def pool_matched_evidence(e0: list[Passage], backbone_ranking: list[tuple[Passage, float]]) -> list[Passage]:
    """POOL_MATCHED: E0 first (backbone order), then every remaining pool passage in backbone CE order."""
    e0_ids = {p.pid for p in e0}
    return list(e0) + [p for p, _ in backbone_ranking if p.pid not in e0_ids]


# --------------------------------------------------------------------------- reader views
def visible_text(evidence: list[Passage], clip: int, max_docs: int | None) -> str:
    """The text the GroundedReader actually renders (title header + clipped body)."""
    docs = evidence if max_docs is None else evidence[:max_docs]
    return " ".join(f"{p.title} {p.text[:clip]}" for p in docs)


def strict_verdict(answer: str, quote: str, evidence: list[Passage], clip: int, max_docs: int | None,
                   options: list[str]) -> dict:
    """Retrospective strict-visible filter (logged, never used for admission): quote found in the rendered
    text, and the answer string present in the rendered text or equal to a named option or yes/no."""
    vis = rnorm(visible_text(evidence, clip, max_docs)); q = rnorm(quote); a = rnorm(answer)
    qf = bool(q) and (q in vis or (len(q) > 60 and q[:60] in vis))
    gr = a in {"yes", "no"} or bool(a) and (a in vis or any(a == rnorm(o) for o in options))
    return {"quote_found_visible": qf, "grounded_visible": gr, "strict_admit": bool(qf and gr)}


def append_jsonl(path: Path, row: dict) -> None:
    line = json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
    with open(path, "a", encoding="utf-8") as h:
        h.write(line); h.flush()
