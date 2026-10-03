"""Did the non-functional dense list ever enter the E4 baselines' iterative retrieval (IRCoT, Adaptive-RAG route C)?

exp_e4_baselines.retrieve(query, k) returns the first k unique hits of [BM25 hits (positive score only)] +
[dense hits]. The dense list therefore enters a retrieval call only when BM25 has fewer than k positive hits
for that query over the question's pool. This script recomputes, for every reconstructible retrieval call,
BM25's positive-hit count (same retriever class and parameters, CPU, no model).

Queries: the question (k_init = 4), then one generated chain-of-thought sentence per further step
(k_step = 2). The stored chain of thought joins step sentences with spaces and is cut at 600 characters, so a
row's step queries are reconstructed by sentence splitting only when (a) the text is not truncated and
(b) the number of sentences equals the number of chain-of-thought retrievals implied by retrieval_calls;
other rows are reported separately as not reconstructible (their question-level call is still checked).

    python tkde_validation/av6_baseline_retrieval_check.py --root .
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    E = root / "reports/experiments"
    ex = {}
    for ds in ("hotpotqa", "2wiki", "musique"):
        for e in load_benchmark(ds, E / f"e4_cohort/{ds}_e4.jsonl"): ex[(ds, str(e.example_id))] = e
    res = {}
    for method in ("e4_ircot", "e4_adaptive_rag"):
        rows = [json.loads(l) for l in (E / method / "baseline_rows.jsonl").open() if l.strip()]
        stat = Counter(); short = []
        for r in rows:
            k = (r["dataset"], r["example_id"]); e = ex[k]
            if r.get("route") in ("A", "B"):            # A: no retrieval; B: backbone path (checked by av6_dense_effect_check)
                stat[f"route_{r['route']}_not_iterative"] += 1; continue
            bm = BM25Retriever(list(e.context_docs), name="bm25", k1=1.5, b=0.75, verbose=False)
            calls = r["retrieval_calls"] // 2              # each retrieve() queries two backends
            stat["rows_iterative"] += 1
            hq = len(bm.search(str(e.question), top_k=4)); stat["question_calls"] += 1
            if hq < 4: short.append({"key": list(k), "call": "question", "bm25_positive_hits": hq, "k": 4})
            n_cot = max(0, calls - 1); cot = str(r.get("chain_of_thought") or "")
            sents = [x for x in re.split(r"(?<=[.!?])\s+", cot.strip()) if x]
            if n_cot == 0:
                stat["rows_no_cot_retrieval"] += 1; continue
            truncated = len(cot) >= 600
            steps = r.get("ircot_steps", 0)
            if not truncated and len(sents) == steps:
                kind = "exact"                              # one sentence per step: queries known exactly
                usable = sents[:n_cot]
            elif truncated and len(sents) > 1:
                kind = "assumes_one_sentence_per_step"      # complete sentences before the cut, mapping assumed
                usable = sents[:-1][:n_cot]
            else:
                stat["cot_calls_unverifiable"] += n_cot; stat["rows_unverifiable"] += 1; continue
            stat[f"cot_calls_unverifiable"] += n_cot - len(usable)
            for i, sq in enumerate(usable):
                h = len(bm.search(sq, top_k=2)); stat[f"cot_calls_checked_{kind}"] += 1
                if h < 2: short.append({"key": list(k), "call": f"cot_{i + 1}", "kind": kind, "bm25_positive_hits": h, "k": 2})
        res[method] = {"rows": len(rows), **dict(stat), "calls_where_dense_could_enter": len(short), "cases": short}
        print(method, json.dumps({kk: v for kk, v in res[method].items() if kk != "cases"}))
    out = root / "reports/ler_tkde_validation_v1/AV6/dense_effect/baseline_retrieval_check.json"
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(res, indent=1))
    print("written", out)


if __name__ == "__main__":
    main()
