"""Shared inference engine for ler_infer.py (command line) and ui_server.py (browser interface).

Six evidence policies over one cross-encoder ranking (bge-reranker-v2-m3) of a question's closed passage pool:
  FIRST_TOP4 / FIRST_TOP6 / FIRST_TOP8  first-pass reader (historical AnswerAgent) on the top-4 / 6 / 8 passages
  FIRST_POOL  the same reader on every pool passage (its 8-passage prompt cap is lifted for this policy only)
  LER_ADD2 / LER_ADD4  published LER: FIRST_TOP4, and only if it returns NOT_FOUND, the repair reader (GroundedReader)
              on E0 + 2 / 4 passages chosen by the LER rule (linked first, conditioned cross-encoder score, pool index)
Settings are those of the published runs (tkde_validation/ler_v2_runner.py). Inference never reads gold; gold answers
(variant B: 2Wiki aliases) only score the finished answers, and gold supporting passages are only displayed.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
R = ROOT / "reports/ler_tkde_validation_v1"
HERE = Path(__file__).resolve().parent
for _p in (TV, TV.parent, ROOT):                      # same import order as ler_v2_runner.py
    sys.path.insert(0, str(_p))
from v2_common import (Passage, Recorder, ce_rank, closed_pool_passages, is_nf, ler_select,  # noqa: E402
                       sha_file, sha_text, summarize_requests, tnorm)

DATASETS = ("hotpotqa", "2wiki", "musique")
POLICIES = ("FIRST_TOP4", "FIRST_TOP6", "FIRST_TOP8", "FIRST_POOL", "LER_ADD2", "LER_ADD4")
FIRST_M = {"FIRST_TOP4": 4, "FIRST_TOP6": 6, "FIRST_TOP8": 8, "FIRST_POOL": None}
LER_K = {"LER_ADD2": 2, "LER_ADD4": 4}
DIGEST = "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb"


def cohort_file(c: str, ds: str) -> Path:
    return ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl"


_cache: dict = {}


def load_cohort(cohort: str, ds: str) -> dict:
    """{example_id: {question, pool, refs, gold_pids, saved_abstained}} in cohort-file order (cached)."""
    if (cohort, ds) in _cache:
        return _cache[(cohort, ds)]
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from score_v2 import GoldV2
    gold = GoldV2([(ds, cohort_file(cohort, ds))])
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(R / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
    trig = {b["example_id"]: b["trigger"] for b in map(json.loads, (R / f"AV2_AV3/cohort{cohort}/backbone.jsonl").open())
            if b["dataset"] == ds}
    out = {}
    for e in load_benchmark(ds, cohort_file(cohort, ds), limit=None, seed=42, shuffle=False):
        qid = str(e.example_id); k = (ds, qid)
        refs = list(gold.refs[k]) + ([x for x in extra.get(qid, []) if x not in gold.refs[k]] if ds == "2wiki" else [])
        out[qid] = {"question": str(e.question), "pool": closed_pool_passages(ds, e), "refs": refs,
                    "gold_pids": {pid for g in gold.groups[k] for pid in g}, "saved_abstained": trig.get(qid)}
    _cache[(cohort, ds)] = out
    return out


def custom_items(path: Path) -> list:
    """[(dataset, id, question, passages, refs)] from a JSON file: {id?, question, passages: [{title, text}], answers?}."""
    from cessa_phase1.schemas import EvidenceItem
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for n, d in enumerate(data if isinstance(data, list) else [data]):
        qid = str(d.get("id") or f"custom{n + 1}")
        ps = []
        for i, x in enumerate(d["passages"]):
            t, txt = str(x["title"]), str(x["text"])
            pid = f"custom:{qid}:{i}"
            it = EvidenceItem(evidence_id=f"{t}__{i}", text=txt, source_doc_id=t, retriever_source="benchmark_context",
                              metadata={"title": t, "title_clean": t, "pid": pid})
            ps.append(Passage(pid, t, txt, sha_text(txt), i, it))
        out.append(("custom", qid, str(d["question"]), ps, [str(r) for r in d.get("answers") or []]))
    return out


def score(pred, refs):
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
    if not refs:
        return None, None
    if pred is None or is_nf(pred):
        return 0.0, 0.0
    return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)


class Engine:
    """Loads the cross-encoder and readers once; run() answers one question under every requested policy.
    Use as a context manager: inside it, every model request is recorded (prompt, raw output, token counters)."""

    def __init__(self, model="gemma4:latest", digest=DIGEST, base_url="http://localhost:11434", num_ctx=32768,
                 reranker_model="models/hf/bge-reranker-v2-m3-complete"):
        from cessa_phase1.agents.answer_agent import AnswerAgent
        from cessa_phase1.config import PipelineConfig
        from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
        from cessa_phase1.llm.ollama_client import OllamaClient
        from cessa_phase1.retrieval.support_unit_extractor import HeuristicSupportUnitExtractor
        from cessa_phase1.schemas import QueryContext, SearchState
        from reader import GroundedReader
        import requests
        self.QueryContext, self.SearchState = QueryContext, SearchState
        self.model, self.base_url, self.num_ctx = model, base_url, num_ctx
        self.rec = Recorder(num_ctx, digest, base_url, model)
        self.digest = self.rec.check_digest()                     # refuses a different model build
        requests.post(f"{base_url}/api/generate", json={"model": model}, timeout=900).raise_for_status()   # load the model
        try:
            self.ollama_version = json.loads(subprocess.run(["curl", "-s", f"{base_url}/api/version"], capture_output=True,
                                                            text=True, timeout=10).stdout)["version"]
        except Exception:
            self.ollama_version = None
        self.reranker = ManualCrossEncoderReranker(model_name=str(ROOT / reranker_model), device="cuda", batch_size=8)
        pcfg = PipelineConfig(enable_theme=False, enable_episode=False, max_evidence=4) \
            if "enable_theme" in PipelineConfig.__dataclass_fields__ else PipelineConfig()
        self.bb_extractor = HeuristicSupportUnitExtractor(  # as ler_v2_runner.py builds it for the first pass
            verbose=False, unit_weights=getattr(pcfg, "support_unit_weights", None),
            max_constraint_phrases=pcfg.max_constraint_phrases, max_bridge_targets=pcfg.max_bridge_targets,
            question_content_words=pcfg.question_content_words)
        self.rp_extractor = HeuristicSupportUnitExtractor(verbose=False)   # as ler_v2_runner.py builds it for the repair
        self.agent = AnswerAgent(verbose=False, use_ollama=True, model=model, base_url=base_url)
        self.agent_all = AnswerAgent(verbose=False, use_ollama=True, model=model, base_url=base_url,
                                     max_docs_for_prompt=10 ** 6)           # FIRST_POOL only: no 8-passage cap
        rclient = OllamaClient(model=model, base_url=base_url, timeout=900)
        self.reader = GroundedReader(rclient, self.agent, max_chars_per_doc=1800, max_docs=10 ** 6, verify=False, allow_retry=True)
        self.lock = threading.Lock()

    def __enter__(self):
        self.rec.__enter__(); return self

    def __exit__(self, *exc):
        return self.rec.__exit__(*exc)

    def manifest(self) -> dict:
        code = [HERE / "policy_engine.py", HERE / "ler_infer.py", HERE / "ui_server.py", TV / "v2_common.py", TV / "score_v2.py",
                TV.parent / "reader.py", ROOT / "cessa_phase1/agents/answer_agent.py",
                ROOT / "cessa_phase1/evaluation/direct_and_rerank_baselines.py", ROOT / "cessa_phase1/retrieval/support_unit_extractor.py"]
        return {"model": self.model, "model_digest": self.digest, "ollama_version": self.ollama_version,
                "options": {"temperature": 0.0, "top_p": 1.0, "top_k": 1, "seed": 42, "num_ctx": self.num_ctx},
                "code_sha256": {str(p.relative_to(ROOT)): sha_file(p) for p in code if p.exists()}}

    def run(self, ds, qid, q, pool, refs, pols, force_repair=False):
        """Returns (row, requests). row["policies"][name]: answer, evidence, repaired, cost, wall_s, em, f1."""
        with self.lock:
            return self._run(ds, qid, q, pool, refs, pols, force_repair)

    def _run(self, ds, qid, q, pool, refs, pols, force_repair):
        key, reqs_all = (ds, qid), []

        def run_reqs(fn, role):
            mk = self.rec.mark(); t = time.perf_counter(); res = fn(); wall = time.perf_counter() - t; reqs = self.rec.since(mk)
            for x in reqs:
                x["role"] = role; x["key"] = list(key)
            reqs_all.extend(reqs)
            return res, reqs, wall

        def evid(ev):
            return [{"pid": p.pid, "title": p.title, "chars": len(p.text)} for p in ev]

        t0 = time.perf_counter(); ranking = ce_rank(self.reranker, q, pool, 8); ce_s = time.perf_counter() - t0
        ce = {"ce_pairs": len(pool), "ce_s": ce_s}
        row = {"dataset": ds, "example_id": qid, "question": q, "refs": refs, "pool_size": len(pool),
               "ranking": [{"pid": p.pid, "title": p.title, "score": s} for p, s in ranking], "policies": {}}
        first = {}
        need = [x for x in FIRST_M if x in pols] + (["FIRST_TOP4"] if any(x in LER_K for x in pols) and "FIRST_TOP4" not in pols else [])
        for name in need:
            m = FIRST_M[name]; ev = [p for p, _ in (ranking if m is None else ranking[:m])]
            t1 = time.perf_counter()
            units, gist, sig = self.bb_extractor.extract(q)
            ctx = self.QueryContext(query_id=qid, question=q, support_units=units, query_gist=gist, query_signature=sig)
            ag = self.agent_all if name == "FIRST_POOL" else self.agent
            res, reqs, _ = run_reqs(lambda: ag.answer(ctx, self.SearchState(selected=[p.item for p in ev])), name)
            ans = str(getattr(res, "answer", "NOT_FOUND") or "NOT_FOUND").strip()
            first[name] = {"answer": ans, "evidence": ev, "reqs": reqs, "wall_s": time.perf_counter() - t1}
        for name in pols:
            if name in FIRST_M:
                f = first[name]
                row["policies"][name] = {"answer": f["answer"], "evidence": evid(f["evidence"]), "repaired": None,
                                         "cost": {**ce, **summarize_requests(f["reqs"])}, "wall_s": ce_s + f["wall_s"]}
        ler_pols = [x for x in pols if x in LER_K]
        if ler_pols:
            f4 = first["FIRST_TOP4"]; e0 = f4["evidence"]; trig = is_nf(f4["answer"])
            rep = {}
            if trig or force_repair:
                t2 = time.perf_counter()
                units, gist, sig = self.rp_extractor.extract(q)
                atype, fam = sig.get("answer_type", "fact"), sig.get("question_family", "unknown")
                sel = ler_select(self.reranker, q, e0, pool, 4, 220, 16)   # one ranking; k=2 and k=4 take its first k
                prep_s = time.perf_counter() - t2
                # display only (does not affect selection): the exact augmented query, and for every candidate in LER
                # order its link flag (as ler_select computed it) plus which top-4 passage's text contains its title
                e0n = [(p.title, tnorm(p.text)) for p in e0]
                row["ler"] = {"triggered": trig, "query": sel["query"], "e0_titles": [p.title for p in e0],
                              "ranking": [{**x, "mentioned_in": [t for t, tx in e0n if tnorm(x["title"]) and tnorm(x["title"]) in tx]}
                                          for x in sel["ranking"]]}
                for name in ler_pols:
                    k = LER_K[name]; added = sel["added"][:k]; ev = list(e0) + added
                    r, reqs, wall = run_reqs(lambda: self.reader.read(q, [p.item for p in ev], answer_type=atype, family=fam),
                                             f"{name}_repair" + ("" if trig else "_forced"))
                    rep[name] = {"answer": r.answer, "evidence": evid(ev), "quote": r.quote, "reason": r.reason,
                                 "rejected_answer": (r.notes or {}).get("rejected_answer"),
                                 "added": [x for x in sel["ranking"] if x["pid"] in {p.pid for p in added}],
                                 "ce_pairs": sel["ce_pairs"], "ce_s": sel["latency_s"], "cost": summarize_requests(reqs),
                                 "wall_s": prep_s + wall}
            for name in ler_pols:
                c1 = summarize_requests(f4["reqs"]); w1 = ce_s + f4["wall_s"]
                if trig:
                    rp = rep[name]; c2 = rp["cost"]
                    cost = {"ce_pairs": ce["ce_pairs"] + rp["ce_pairs"], "ce_s": ce["ce_s"] + rp["ce_s"],
                            "generation_calls": c1["generation_calls"] + c2["generation_calls"],
                            "prompt_tokens": c1["prompt_tokens"] + c2["prompt_tokens"],
                            "completion_tokens": c1["completion_tokens"] + c2["completion_tokens"],
                            "summed_request_latency_s": c1["summed_request_latency_s"] + c2["summed_request_latency_s"]}
                    row["policies"][name] = {"answer": rp["answer"], "evidence": rp["evidence"], "repaired": True,
                                             "first_answer": f4["answer"], "repair": rp, "cost": cost, "wall_s": w1 + rp["wall_s"]}
                else:
                    row["policies"][name] = {"answer": f4["answer"], "evidence": evid(e0), "repaired": False,
                                             "first_answer": f4["answer"], "cost": {**ce, **c1}, "wall_s": w1,
                                             "forced_repair_for_inspection": rep.get(name)}
        for name in pols:
            d = row["policies"][name]; d["em"], d["f1"] = score(d["answer"], refs)
        return row, reqs_all
