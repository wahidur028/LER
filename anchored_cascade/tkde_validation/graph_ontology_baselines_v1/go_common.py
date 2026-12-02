"""GO-v1 common parts (PROTOCOL_GO.md sections 3, 3.1, 6): the logged Ollama client with the extraction cache, the BGE-M3
[CLS] embedder, the question sets (dev30, test900) and variant-B scoring. Runs in the `graphrag` conda environment."""
from __future__ import annotations
import csv, hashlib, json, random, sys, threading, time
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"
STUDY = V / "graph_ontology_baselines_v1"
HERE = Path(__file__).resolve().parent
for p in (str(ROOT), str(HERE.parent), str(HERE.parent.parent)):
    if p not in sys.path: sys.path.insert(0, p)

MODEL, BASE_URL, NUM_CTX, SEED = "gemma4:latest", "http://localhost:11434", 32768, 42
DIGEST = "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb"
EXTRA_T = 8192                       # mode T: room for hidden reasoning added to every method limit
TOKFIX = ROOT / "models/hf/bge-m3-safetensors-tokfix"
DATASETS = ("hotpotqa", "2wiki", "musique")
DEV_FILES = {ds: ROOT / f"data/benchmarks/full_validation/{ds}_validation.jsonl" for ds in DATASETS}
DEV_ROWS = ROOT.parent / "LER/results/baselines"
MANIFEST_900 = V / "adapted_baselines_900_v1/manifest/manifest_900.csv"
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"


def sha_text(s: str) -> str: return hashlib.sha256(s.encode("utf-8")).hexdigest()
def sha_file(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class GOClient:
    """Native Ollama /api/chat with the Recorder options of the project (temperature 0, top_p 1, top_k 1, seed 42,
    num_ctx 32,768), plus the method's output limit (num_predict) and the gate mode:
      N: think=false and the method's own limit;  T: default reasoning and the limit + 8,192.
    Every call is logged. Index-phase calls may be served from the extraction cache (same exact request)."""

    def __init__(self, mode: str, log_path: Path, cache_path: Path, timeout: int = 1800):
        assert mode in ("N", "T")
        self.mode, self.log_path, self.cache_path, self.timeout = mode, Path(log_path), Path(cache_path), timeout
        self.phase, self.key = "?", None
        self._lock = threading.Lock(); self._seq = 0
        self.invocation = time.strftime("%Y%m%dT%H%M%S")
        self.cache = {}; self.mem = []
        if self.cache_path.exists():
            for l in self.cache_path.open(encoding="utf-8"):
                r = json.loads(l); self.cache[r["request_sha256"]] = r
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def check_digest(self) -> str:
        import requests
        tags = requests.get(f"{BASE_URL}/api/tags", timeout=30).json()["models"]
        got = next((m["digest"] for m in tags if m["name"] == MODEL), None)
        if got != DIGEST: raise RuntimeError(f"model digest {got} != pinned {DIGEST}")
        return got

    def _write(self, path: Path, rec: dict):
        if path == self.log_path: self.mem.append(rec)
        with path.open("a", encoding="utf-8") as h: h.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def since(self, mark: int) -> list: return self.mem[mark:]
    def mark(self) -> int: return len(self.mem)

    def chat(self, messages: list, max_tokens: int, purpose: str, json_mode: bool = False) -> tuple[str, dict]:
        import requests
        opts = {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": SEED, "num_ctx": NUM_CTX,
                "num_predict": int(max_tokens) + (EXTRA_T if self.mode == "T" else 0)}
        body = {"model": MODEL, "messages": messages, "stream": False, "options": opts}
        if self.mode == "N": body["think"] = False
        if json_mode: body["format"] = "json"
        req_sha = sha_text(json.dumps(body, sort_keys=True, ensure_ascii=False))
        with self._lock: self._seq += 1; rid = f"{self.invocation}-{self._seq}"
        entry = {"request_id": rid, "key": self.key, "phase": self.phase, "purpose": purpose, "mode": self.mode,
                 "request_sha256": req_sha, "num_predict": opts["num_predict"], "json_mode": json_mode,
                 "n_messages": len(messages), "prompt_chars": sum(len(str(m.get("content", ""))) for m in messages)}
        if self.phase == "index" and req_sha in self.cache:
            c = self.cache[req_sha]
            entry.update({"cache_hit": True, "content": c["content"], "done_reason": c["done_reason"], "prompt_tokens": 0,
                          "completion_tokens": 0, "orig_prompt_tokens": c["prompt_tokens"], "orig_completion_tokens": c["completion_tokens"],
                          "orig_wall_s": c["wall_s"], "wall_s": 0.0, "error": None})
            self._write(self.log_path, entry)
            return c["content"], {"prompt_tokens": 0, "completion_tokens": 0, "done_reason": c["done_reason"], "cache_hit": True}
        t0 = time.perf_counter(); err, d = None, {}
        try:
            r = requests.post(f"{BASE_URL}/api/chat", json=body, timeout=self.timeout); r.raise_for_status(); d = r.json()
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
        msg = d.get("message") or {}
        content = str(msg.get("content") or "")
        entry.update({"cache_hit": False, "content": content, "thinking_chars": len(msg.get("thinking") or ""), "done_reason": d.get("done_reason"),
                      "prompt_tokens": d.get("prompt_eval_count") or 0, "completion_tokens": d.get("eval_count") or 0,
                      "prompt_eval_duration_ns": d.get("prompt_eval_duration"), "eval_duration_ns": d.get("eval_duration"),
                      "total_duration_ns": d.get("total_duration"), "wall_s": time.perf_counter() - t0, "error": err,
                      "empty_content": content.strip() == ""})
        self._write(self.log_path, entry)
        if self.phase == "index" and err is None and content.strip():
            c = {"request_sha256": req_sha, "content": content, "done_reason": entry["done_reason"], "prompt_tokens": entry["prompt_tokens"],
                 "completion_tokens": entry["completion_tokens"], "wall_s": entry["wall_s"], "first_request_id": rid}
            self.cache[req_sha] = c; self._write(self.cache_path, c)
        return content, {"prompt_tokens": entry["prompt_tokens"], "completion_tokens": entry["completion_tokens"],
                         "done_reason": entry["done_reason"], "cache_hit": False, "error": err}


class BGEM3CLS:
    """BGE-M3 dense embedding as in the model card: [CLS] hidden state, then L2 normalization; no instruction prefix.
    Weights and tokenizer from models/hf/bge-m3-safetensors-tokfix (weights = bge-m3-safetensors-complete)."""

    def __init__(self, device: str = "cuda", max_length: int = 2048, batch_size: int = 16):
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.torch, self.device, self.max_length, self.batch_size = torch, device, int(max_length), int(batch_size)
        self.tok = AutoTokenizer.from_pretrained(str(TOKFIX))
        assert self.tok.vocab_size > 1000, "dense tokenizer is not the real BGE-M3 vocabulary"
        self.model = AutoModel.from_pretrained(str(TOKFIX), use_safetensors=True).float().to(device).eval()
        self.dim = int(self.model.config.hidden_size)
        self.calls, self.texts, self.seconds = 0, 0, 0.0

    def encode(self, texts: list[str]):
        import numpy as np
        torch = self.torch; out = []; t0 = time.perf_counter()
        with torch.no_grad():
            for i in range(0, len(texts), self.batch_size):
                b = self.tok([str(t) for t in texts[i:i + self.batch_size]], padding=True, truncation=True,
                             max_length=self.max_length, return_tensors="pt").to(self.device)
                h = self.model(**b).last_hidden_state[:, 0]
                out.append(torch.nn.functional.normalize(h, p=2, dim=1).float().cpu().numpy())
        self.calls += 1; self.texts += len(texts); self.seconds += time.perf_counter() - t0
        return np.concatenate(out, axis=0).astype("float32") if out else np.zeros((0, self.dim), dtype="float32")


def load_questions(split: str) -> list[dict]:
    """dev30: 10 questions per dataset drawn with random.Random(20261130) from the 1,738 unique dev questions of seeds 43/44.
    test900: the 900 questions of the 900-question study (manifest order). Each item: cohort, dataset, example_id, question, pool."""
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from v2_common import closed_pool_passages
    items = []
    if split == "dev30":
        keys = set()
        for s in ("seed43", "seed44"):
            for ds in DATASETS:
                for l in (DEV_ROWS / s / "strong_baselines_verified_full300" / f"{ds}_BGE_M3_Hybrid_Rerank_rows.jsonl").open():
                    keys.add((ds, str(json.loads(l)["example_id"])))
        rng = random.Random(20261130); chosen = []
        for ds in DATASETS:
            chosen += rng.sample(sorted(k for k in keys if k[0] == ds), 10)
        want = set(chosen); found = {}
        for ds in DATASETS:
            for e in load_benchmark(ds, DEV_FILES[ds], limit=None, seed=42, shuffle=False):
                k = (ds, str(e.example_id))
                if k in want: found[k] = e
        for k in chosen:
            e = found[k]; items.append({"cohort": "dev", "dataset": k[0], "example_id": k[1], "question": str(e.question), "pool": closed_pool_passages(k[0], e)})
    elif split == "test900":
        man = list(csv.DictReader(MANIFEST_900.open()))
        want = {(r["cohort"], r["dataset"], r["example_id"]) for r in man}; found = {}
        for c in ("101", "102", "103"):
            for ds in DATASETS:
                f = ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl"
                for e in load_benchmark(ds, f, limit=None, seed=42, shuffle=False):
                    k = (c, ds, str(e.example_id))
                    if k in want: found[k] = e
        assert len(found) == 900, len(found)
        for r in man:
            k = (r["cohort"], r["dataset"], r["example_id"]); e = found[k]
            items.append({"cohort": k[0], "dataset": k[1], "example_id": k[2], "question": str(e.question), "pool": closed_pool_passages(k[1], e)})
    else:
        raise ValueError(split)
    return items


def scorer(split: str):
    """Variant-B scoring (project EM/F1, max over references; NOT_FOUND or empty = 0)."""
    from score_v2 import GoldV2, nf
    extra = {str(k): [str(a) for a in v] for k, v in json.loads(ALIAS.read_text()).items()}
    if split == "dev30":
        g = {"dev": GoldV2([(ds, DEV_FILES[ds]) for ds in DATASETS])}
    else:
        g = {c: GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DATASETS]) for c in ("101", "102", "103")}
    for gg in g.values():
        for (ds, q), refs in gg.refs.items():
            if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
    def score(cohort, ds, qid, ans):
        if ans is None or not str(ans).strip() or nf(ans): return 0.0, 0.0
        em, f1 = g[cohort].score((ds, qid), str(ans), "project"); return float(em), float(f1)
    return score
