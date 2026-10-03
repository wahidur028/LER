"""Did the non-functional dense retriever change what the historical closed-pool backbone selected?

For every question of a cohort, rebuild the historical backbone's candidate stage exactly
(direct_and_rerank_baselines 'hybrid_rerank': BM25 top-20 + dense top-20 over the question's own pool,
_dedup applied twice, cross-encoder over the candidates, stable sort by score, top m=4) under two conditions:

  BROKEN  dense model directory as historically used (no tokenizer files: every word -> <unk>)
  FIXED   same weights with the official BGE-M3 tokenizer (models/hf/bge-m3-safetensors-tokfix)

and compare the candidate sets and the four selected passages (by title AND text). The BROKEN selection is
also checked against the selection recorded in the historical backbone rows (titles, in order), which
validates the rebuild itself. Cross-encoder scores are computed once per (question, passage) and shared by
both conditions. CPU only (run with CUDA_VISIBLE_DEVICES='').

    python tkde_validation/av6_dense_effect_check.py --root . --cohort-seed 101 --dataset musique --threads 8
"""
from __future__ import annotations
import argparse, hashlib, json, os, sys, time
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--cohort-seed", type=int, required=True); ap.add_argument("--dataset", required=True)
    ap.add_argument("--threads", type=int, default=8); ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dataset-file", type=Path, default=None, help="override the cohort file (e.g. the E4 300-question set)")
    ap.add_argument("--recorded-backbone", type=Path, default=None, help="backbone rows holding the recorded selection")
    ap.add_argument("--tag", default=None, help="output tag (default: cohort seed)")
    a = ap.parse_args()
    assert os.environ.get("CUDA_VISIBLE_DEVICES", None) == "", "run with CUDA_VISIBLE_DEVICES='' (CPU only)"
    import torch; torch.set_num_threads(a.threads)
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import _dedup, ManualCrossEncoderReranker
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from cessa_phase1.retrieval.hf_dense_retriever import HFDenseRetriever
    s, ds = a.cohort_seed, a.dataset
    U = root / "reports/recover_untouched_test_v1"
    out_dir = root / "reports/ler_tkde_validation_v1/AV6/dense_effect"; out_dir.mkdir(parents=True, exist_ok=True)
    tag = a.tag or str(s)
    rows_path = out_dir / f"rows_{tag}_{ds}.jsonl"
    ex = list(load_benchmark(ds, a.dataset_file or U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl"))
    if a.limit: ex = ex[: a.limit]
    hb = {r["example_id"]: r for r in map(json.loads, (a.recorded_backbone or U / f"seed{s}/backbone/backbone_rows.jsonl").open()) if r["dataset"] == ds}
    ce = ManualCrossEncoderReranker(model_name=str(root / "models/hf/bge-reranker-v2-m3-complete"), device="cpu", batch_size=8)
    paths = {"BROKEN": str(root / "models/hf/bge-m3-safetensors-complete"), "FIXED": str(root / "models/hf/bge-m3-safetensors-tokfix")}
    sha = lambda t: hashlib.sha256(str(t).encode()).hexdigest()[:16]
    t0 = time.perf_counter(); n = 0
    with rows_path.open("w") as out:
        for e in ex:
            docs = list(e.context_docs); q = str(e.question)
            key = lambda it: (str(it.source_doc_id), sha(it.text))
            pool_keys = [key(d) for d in docs]
            bm = BM25Retriever(docs, name="bm25", k1=1.5, b=0.75, verbose=False)
            sp = bm.search(q, top_k=20)
            res = {"cohort": tag, "dataset": ds, "example_id": str(e.example_id), "pool_size": len(docs),
                   "bm25_positive_hits": len(sp), "conditions": {}}
            cands = {}
            for cond, path in paths.items():
                dn = HFDenseRetriever(docs, model_name=path, name="semantic", device="cpu", batch_size=32,
                                      normalize_embeddings=True, max_length=512, verbose=False)
                de = dn.search(q, top_k=20)
                c = _dedup(_dedup(list(sp) + list(de)))
                cands[cond] = c
                res["conditions"][cond] = {"dense_hits": len(de), "dense_scores_distinct": len({round(float(h.score_semantic), 4) for h in de}),
                                           "union_covers_pool": set(pool_keys) <= {key(x) for x in list(sp) + list(de)},
                                           "candidates": [list(key(x)) for x in c]}
            # cross-encoder once per distinct passage
            uniq = {}
            for c in cands.values():
                for x in c: uniq.setdefault(key(x), x)
            items = list(uniq.values()); scores = ce.score(q, items) if items else []
            sc = {key(x): float(v) for x, v in zip(items, scores)}
            for cond, c in cands.items():
                ranked = [x for _, x in sorted(zip([sc[key(x)] for x in c], c), key=lambda z: -z[0])]
                res["conditions"][cond]["e0"] = [list(key(x)) for x in ranked[:4]]
            b, f = res["conditions"]["BROKEN"], res["conditions"]["FIXED"]
            res["same_candidates"] = sorted(map(tuple, b["candidates"])) == sorted(map(tuple, f["candidates"]))
            res["same_e0"] = b["e0"] == f["e0"]
            rec = hb.get(str(e.example_id), {}).get("selected_doc_ids")
            res["broken_reproduces_recorded"] = rec is not None and [t for t, _ in b["e0"]] == list(rec)
            out.write(json.dumps(res) + "\n"); out.flush(); n += 1
            if n % 50 == 0: print(f"{tag} {ds}: {n} done ({time.perf_counter() - t0:.0f}s)", flush=True)
    print(f"{tag} {ds}: finished {n} in {time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
