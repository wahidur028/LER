"""Exploratory retrieval-only diagnostic for open-retrieval abstentions (AV4, cohort 1, P = 20 / 50). No reader, no LLM.

Question: can a second retrieval with LER's own evidence-conditioned query (question + "Already known:" E0 snippets) reach the
supporting passages that the question-only pool misses (Class C)?
For every recorded abstention, three candidate sets feed the unchanged LER selection (ler_select, k = 2):
  pool      the recorded top-P pool (current LER; the recorded 'added' is reproduced as a check)
  cond+R    the pool plus the top-R corpus passages for the conditioned query not already in the pool (the proposed fix)
  qonly+R   a question-only pool of size P + R (control: the same number of candidates without conditioning)
Outcome: annotated support complete in E0 + the 2 added passages. Gold is read only to measure this, never by a policy.
Cohort 1 has been examined before; anything chosen from this diagnostic needs a fresh evaluation.
Writes ../outputs/conditioned_retrieval.json. Run with the care env on a free GPU (encoders only, a few minutes)."""
from __future__ import annotations
import hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; D = HERE.parent; ROOT = D.parents[2]; V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"; AV4 = V / "AV4"
sys.path[:0] = [str(ROOT), str(TV), str(TV.parent)]
DS, BUDGETS, RS, K = ("hotpotqa", "2wiki", "musique"), (20, 50), (10, 20), 2


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def cohort(ds: str) -> Path: return ROOT / f"reports/recover_untouched_test_v1/cohorts/seed101/{ds}_test500_seed101.jsonl"


def complete(groups: list, ids: set) -> bool: return all(g & ids for g in groups)


def main() -> int:
    from opendomain_v2_runner import build_corpus, fuse
    from v2_common import Passage, ler_select, ler_query
    from score_v2 import GoldV2
    from cessa_phase1.config import RuntimeConfig
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from cessa_phase1.retrieval.hf_dense_retriever import HFDenseRetriever
    from cessa_phase1.schemas import EvidenceItem
    for ds in DS: assert sha(AV4 / f"P20/corpus_{ds}.jsonl") == sha(AV4 / f"P50/corpus_{ds}.jsonl"), f"corpus differs between budgets: {ds}"
    gold = GoldV2([(ds, cohort(ds)) for ds in DS])
    rc = RuntimeConfig(); k1, b_ = getattr(rc, "bm25_k1", 1.5), getattr(rc, "bm25_b", 0.75)
    m20 = json.load(open(AV4 / "P20/run_manifest.json"))["config"]
    reranker = ManualCrossEncoderReranker(model_name=str(ROOT / m20["reranker_model"]), device="cuda", batch_size=16)
    out, checks = defaultdict(Counter), Counter()
    for ds in DS:
        ex = load_benchmark(ds, str(cohort(ds)), limit=None, seed=42, shuffle=False)
        corpus, pid_map, _ = build_corpus(ds, ex)
        assert [p.pid for p in corpus] == [r["cpid"] for r in jl(AV4 / f"P20/corpus_{ds}.jsonl")], f"rebuilt corpus differs: {ds}"
        byc = {p.pid: p for p in corpus}
        idx = [EvidenceItem(evidence_id=p.pid, text=p.text, source_doc_id=p.pid, metadata={"title": p.title}) for p in corpus]
        bm = BM25Retriever(idx, name="bm25", k1=k1, b=b_, verbose=False)
        dn = HFDenseRetriever(idx, model_name=str(ROOT / m20["dense_model"]), name="semantic", device="cuda", batch_size=64,
                              normalize_embeddings=True, max_length=512, verbose=False)
        def retrieve(q, n):
            sp = [(h.source_doc_id, float(h.score_sparse)) for h in bm.search(q, top_k=n)]
            de = [(h.source_doc_id, float(h.score_semantic)) for h in dn.search(q, top_k=n)]
            return [c for c, *_ in fuse(sp, de, n, m20["alpha"])]
        for P in BUDGETS:
            run = AV4 / f"P{P}"
            rep = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
            for b in jl(run / "backbone.jsonl"):
                if b["dataset"] != ds or not b["trigger"]: continue
                key = (ds, b["example_id"]); q = b["question"]
                groups = [{pid_map[key[1]][int(pid.rsplit(":", 1)[1])] for pid in g} for g in gold.groups[key]]
                pool_ids = [p["pid"] for p in b["pool"]]; e0 = [byc[c] for c in b["e0"]]; e0_ids = set(b["e0"])
                cls = "A" if complete(groups, e0_ids) else ("B" if complete(groups, set(pool_ids)) else "C")
                pool = [Passage(c, byc[c].title, byc[c].text, byc[c].sha, i, byc[c].item) for i, c in enumerate(pool_ids)]
                sel = ler_select(reranker, q, e0, pool, K, 220, 16)
                checks["recorded_added_reproduced"] += [p.pid for p in sel["added"]] == rep[key]["arms"]["LER_MATCHED"]["added"]
                checks["triggers"] += 1
                res = {"pool": complete(groups, e0_ids | {p.pid for p in sel["added"]})}
                cq = ler_query(q, e0, 220)
                for R in RS:
                    new = [c for c in retrieve(cq, R + len(pool_ids)) if c not in set(pool_ids)][:R]
                    cand = pool + [Passage(c, byc[c].title, byc[c].text, byc[c].sha, len(pool) + j, byc[c].item) for j, c in enumerate(new)]
                    s2 = ler_select(reranker, q, e0, cand, K, 220, 16)
                    res[f"cond+{R}_reach"] = complete(groups, set(pool_ids) | set(new))
                    res[f"cond+{R}"] = complete(groups, e0_ids | {p.pid for p in s2["added"]})
                    qo = retrieve(q, P + R)
                    qpool = [Passage(c, byc[c].title, byc[c].text, byc[c].sha, i, byc[c].item) for i, c in enumerate(qo)]
                    s3 = ler_select(reranker, q, e0, qpool, K, 220, 16)
                    res[f"qonly+{R}_reach"] = complete(groups, set(qo))
                    res[f"qonly+{R}"] = complete(groups, e0_ids | {p.pid for p in s3["added"]})
                for cell in (f"P{P}|{cls}|{ds}", f"P{P}|{cls}|all", f"P{P}|all|all"):
                    out[cell]["n"] += 1
                    for k, v in res.items(): out[cell][k] += int(v)
            print(ds, P, dict(out[f"P{P}|C|{ds}"]), flush=True)
    rep_ = {"checks": dict(checks), "cells": {k: dict(v) for k, v in sorted(out.items())},
            "outcome": "support complete in E0 + 2 added passages (k = 2); *_reach: all support present among the candidates",
            "scope": "exploratory, retrieval only, cohort 1 (previously examined); no reader output, no accuracy"}
    (D / "outputs").mkdir(exist_ok=True); (D / "outputs/conditioned_retrieval.json").write_text(json.dumps(rep_, indent=1))
    print(json.dumps(rep_["checks"]), json.dumps({k: v for k, v in rep_["cells"].items() if k.endswith("|all")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
