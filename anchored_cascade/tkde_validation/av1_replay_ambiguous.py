"""AV1: resolve the AMBIGUOUS historical reconstructions by deterministic replay of the backbone's
candidate deduplication (CPU only; run with CUDA_VISIBLE_DEVICES='').

For every historical trigger whose pool holds several passages under one title, rebuild the backbone's
first stage exactly: BM25 over the question's own pool (top-20) and BGE-M3 dense (top-20), then the real
`_dedup` (keeps, per lower-cased title, the copy with the highest sparse+semantic score). That fixes WHICH
same-title passage the backbone could have selected. Validation: the cross-encoder over the replayed
candidates must reproduce the recorded selection (titles, in order). Then compare with the passage the
historical repair rebuilt (cascade `bymap`: LAST passage per tnorm title) -> MATCH / MISMATCH, and record
whether a gold passage was swapped.

Also: exact-title mismatches between the backbone's recorded selection and the repair's recorded
incumbents (e.g. 'Shrek!' -> 'Shrek').

Writes reports/ler_tkde_validation_v1/AV1/av1_replay.json and AV1_CASE_LEDGER_RESOLVED.csv.
"""
from __future__ import annotations
import argparse, csv, json, os, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))


def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=16); a = ap.parse_args()
    assert os.environ.get("CUDA_VISIBLE_DEVICES", None) == "", "run with CUDA_VISIBLE_DEVICES='' (CPU only)"
    import torch; torch.set_num_threads(a.threads)
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.direct_and_rerank_baselines import _dedup, ManualCrossEncoderReranker
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from cessa_phase1.retrieval.hf_dense_retriever import HFDenseRetriever
    from score_v2 import GoldV2
    U = root / "reports/recover_untouched_test_v1"; OUT = root / "reports/ler_tkde_validation_v1/AV1"
    ledger = list(csv.DictReader((OUT / "AV1_CASE_LEDGER.csv").open()))
    ce = ManualCrossEncoderReranker(model_name=str(root / "models/hf/bge-reranker-v2-m3-complete"), device="cpu", batch_size=8)
    dense_model = str(root / "models/hf/bge-m3-safetensors-complete")
    res_rows, agg = [], Counter()
    t0 = time.perf_counter()
    for s in (101, 102, 103):
        files = {ds: U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl" for ds in ("hotpotqa", "2wiki", "musique")}
        ex = {}
        for ds, f in files.items():
            for e in load_benchmark(ds, f): ex[(ds, str(e.example_id))] = e
        gold = GoldV2(list(files.items()))
        hb = {(r["dataset"], r["example_id"]): r for r in map(json.loads, (U / f"seed{s}/backbone/backbone_rows.jsonl").open())}
        hc = {(r["dataset"], r["example_id"]): r for r in map(json.loads, (U / f"seed{s}/main_stage2/cascade_rows.jsonl").open())}
        for L in ledger:
            if int(L["cohort"]) != s: continue
            k = (L["dataset"], L["example_id"]); e = ex[k]; docs = list(e.context_docs)
            rec_sel = hb[k]["selected_doc_ids"]; rec_inc = hc[k]["incumbent_doc_ids"]
            exact_title_mismatch = rec_sel != rec_inc
            row = {"cohort": s, "dataset": k[0], "example_id": k[1], "ledger_class": L["ledger_class"],
                   "exact_title_mismatch": exact_title_mismatch}
            if L["ledger_class"] != "AMBIGUOUS" and not exact_title_mismatch:
                row["resolved_class"] = "UNAMBIGUOUS_RECONSTRUCTION"; res_rows.append(row); agg[row["resolved_class"]] += 1; continue
            # ---- replay the backbone's first stage over this question's pool (CPU)
            for i, d in enumerate(docs):
                md = dict(d.metadata or {}); md["_idx"] = i; d.metadata = md
            bm = BM25Retriever(docs, name="bm25", k1=1.5, b=0.75, verbose=False)
            dn = HFDenseRetriever(docs, model_name=dense_model, name="semantic", device="cpu", batch_size=32,
                                  normalize_embeddings=True, max_length=512, verbose=False)
            q = str(e.question)
            sp = bm.search(q, top_k=20); de = dn.search(q, top_k=20)
            # map retriever outputs back to pool indices by (title, text)
            key2idx = defaultdict(list)
            for i, d in enumerate(docs): key2idx[(str(d.source_doc_id), str(d.text))].append(i)
            for it in sp + de:
                it.metadata = dict(it.metadata or {}); it.metadata["_idx"] = key2idx[(str(it.source_doc_id), str(it.text))][0]
            cands = _dedup(_dedup(sp + de))
            scores = ce.score(q, cands)
            ranked = [c for _, c in sorted(zip(scores, cands), key=lambda x: -x[0])]
            replay_sel = [str(c.source_doc_id) for c in ranked[:4]]
            row["replay_reproduces_recorded_selection"] = replay_sel == rec_sel
            bb_idx = {str(c.source_doc_id).strip().lower(): c.metadata["_idx"] for c in cands}
            by_t = defaultdict(list)
            for i, d in enumerate(docs): by_t[tnorm(d.source_doc_id)].append(i)
            gold_idx = {int(p.rsplit(":", 1)[1]) for grp in gold.groups[k] for p in grp} if gold.groups[k] else set()
            swaps = []
            for t in rec_sel:
                bi = bb_idx.get(t.strip().lower())
                ci = by_t[tnorm(t)][-1] if tnorm(t) in by_t else None
                if bi is not None and ci is not None and bi != ci:
                    swaps.append({"title": t, "backbone_idx": bi, "repair_idx": ci,
                                  "backbone_passage_gold": bi in gold_idx, "repair_passage_gold": ci in gold_idx})
            row["swaps"] = swaps
            if not row["replay_reproduces_recorded_selection"]: row["resolved_class"] = "AMBIGUOUS_REPLAY_UNVERIFIED"
            elif swaps or exact_title_mismatch: row["resolved_class"] = "MISMATCH"
            else: row["resolved_class"] = "EXACT"
            row["gold_lost_by_swap"] = any(sw["backbone_passage_gold"] and not sw["repair_passage_gold"] for sw in swaps)
            row["gold_gained_by_swap"] = any(sw["repair_passage_gold"] and not sw["backbone_passage_gold"] for sw in swaps)
            row["admitted"] = not str(hc[k]["final_answer"]).strip().upper() == "NOT_FOUND"
            res_rows.append(row); agg[row["resolved_class"]] += 1
            if len([r for r in res_rows if "replay_reproduces_recorded_selection" in r]) % 25 == 0:
                print(f"  replayed {sum('replay_reproduces_recorded_selection' in r for r in res_rows)} ({time.perf_counter()-t0:.0f}s)", flush=True)
    rep = [r for r in res_rows if "replay_reproduces_recorded_selection" in r]
    out = {"triggers": len(res_rows), "resolved_class": dict(agg),
           "replayed": len(rep), "replay_reproduces_recorded_selection": sum(r["replay_reproduces_recorded_selection"] for r in rep),
           "exact_title_mismatches": [(r["cohort"], r["dataset"], r["example_id"]) for r in res_rows if r["exact_title_mismatch"]],
           "mismatch_triggers": sum(1 for r in res_rows if r.get("resolved_class") == "MISMATCH"),
           "mismatch_with_gold_lost": sum(1 for r in res_rows if r.get("gold_lost_by_swap")),
           "mismatch_with_gold_gained": sum(1 for r in res_rows if r.get("gold_gained_by_swap")),
           "mismatch_admitted": sum(1 for r in res_rows if r.get("resolved_class") == "MISMATCH" and r.get("admitted")),
           "by_cohort": {s: dict(Counter(r["resolved_class"] for r in res_rows if r["cohort"] == s)) for s in (101, 102, 103)},
           "seconds": round(time.perf_counter() - t0)}
    (OUT / "av1_replay.json").write_text(json.dumps({"summary": out, "rows": rep}, indent=1))
    with (OUT / "AV1_CASE_LEDGER_RESOLVED.csv").open("w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=["cohort", "dataset", "example_id", "ledger_class", "resolved_class", "exact_title_mismatch",
                                          "replay_reproduces_recorded_selection", "gold_lost_by_swap", "gold_gained_by_swap", "admitted"], extrasaction="ignore")
        w.writeheader(); [w.writerow(r) for r in res_rows]
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
