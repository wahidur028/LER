"""AV1 (open-domain part): union-corpus construction and sparse-first fusion, verified from stored data.

1. Rebuilds each union corpus exactly as opendomain_runner.py did (first passage per exact
   source_doc_id, cohort-101 load order) and checks it is byte-identical to the stored corpus file.
2. Counts passages the title-keyed deduplication dropped, and how many of those carried text
   different from the kept passage (i.e. distinct evidence lost).
3. Counts questions whose gold passage was lost at corpus construction.
4. Re-runs the pipeline's BM25 (CPU) over the rebuilt corpus and compares its top-P, in order, with
   the stored pool of every question at P=20 and P=50. Identity proves the dense list contributed
   nothing to the pool.
5. Splits the published class-C triggers into "gold absent from the constructed corpus" versus
   "gold in the corpus but not retrieved".

    python tkde_validation/av01_open_domain.py --root /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
"""
from __future__ import annotations
import argparse, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()
def lnorm(t): return str(t or "").strip().lower()
def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
def jl(p): return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from cessa_phase1.config import RuntimeConfig
    rc = RuntimeConfig()
    k1, b = getattr(rc, "bm25_k1", 1.5), getattr(rc, "bm25_b", 0.75)
    U = root / "reports/recover_untouched_test_v1"; E = root / "reports/experiments"
    OUT = root / "reports/ler_tkde_validation_v1"
    res = {"bm25_params": {"k1": k1, "b": b}, "datasets": {}}
    bbP = {P: {(r["dataset"], r["example_id"]): r for r in jl(E / f"e3_backbone_P{P}/backbone_rows.jsonl")} for P in (20, 50)}
    casP = {P: {(r["dataset"], r["example_id"]): r for r in jl(E / f"e3_ler_P{P}/cascade_rows.jsonl")} for P in (20, 50)}
    for ds in DATASETS:
        f = U / f"cohorts/seed101/{ds}_test500_seed101.jsonl"
        raw = {}
        for line in f.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line); raw[str(r.get("_id") or r.get("id"))] = r
        ex = load_benchmark(ds, f, limit=None, seed=42, shuffle=False)
        union, seen, kept_text = [], set(), {}
        total = dropped = dropped_distinct = 0
        for e in ex:
            for d in e.context_docs:
                total += 1
                did = str(d.source_doc_id)
                if did not in seen:
                    seen.add(did); union.append(d); kept_text[did] = str(d.text)
                else:
                    dropped += 1
                    if str(d.text) != kept_text[did]: dropped_distinct += 1
        stored = jl(E / f"e3_backbone_P20/corpus_{ds}.jsonl")
        identical = [(x["doc_id"], x["text"]) for x in stored] == [(str(d.source_doc_id), str(d.text)) for d in union]
        # gold passages lost at construction
        q_gold_lost = 0; gold_lost_ids = set()
        for e in ex:
            r = raw[str(e.example_id)]
            gold_pass = []
            if ds == "musique":
                gold_pass = [i for i, p in enumerate(r["paragraphs"]) if p.get("is_supporting")]
            else:
                sf = r["supporting_facts"]; sf = json.loads(sf) if isinstance(sf, str) else sf
                ts = {lnorm(t) for t in (sf["title"] if isinstance(sf, dict) else [x[0] for x in sf])}
                gold_pass = [i for i, d in enumerate(e.context_docs) if lnorm(d.source_doc_id) in ts]
            lost = [i for i in gold_pass if kept_text.get(str(e.context_docs[i].source_doc_id)) != str(e.context_docs[i].text)]
            if lost: q_gold_lost += 1; gold_lost_ids.add(str(e.example_id))
        # BM25 reproduction
        t0 = time.perf_counter()
        bm = BM25Retriever(union, name="bm25", k1=k1, b=b, verbose=False)
        match = {20: 0, 50: 0}; short = {20: 0, 50: 0}; nq = 0
        for e in ex:
            hits = bm.search(str(e.question), top_k=50)
            ids = [str(h.source_doc_id) for h in hits]
            nq += 1
            for P in (20, 50):
                pool = bbP[P][(ds, str(e.example_id))]["pool_doc_ids"]
                if ids[:P] == pool: match[P] += 1
                if len(ids) < P: short[P] += 1
        # class-C split for the published (title-level) taxonomy at each P
        csplit = {}
        for P in (20, 50):
            c_abs = c_missed = 0
            for k, r in casP[P].items():
                if k[0] != ds: continue
                e_ = next(x for x in ex if str(x.example_id) == k[1])
                gold_t = {tnorm(t) for t in (e_.supporting_facts or [])}
                pool_t = {tnorm(t) for t in bbP[P][k]["pool_doc_ids"]}
                if gold_t and gold_t <= pool_t: continue          # A or B
                if k[1] in gold_lost_ids: c_abs += 1
                else: c_missed += 1
            csplit[f"P{P}"] = {"C_gold_absent_from_corpus": c_abs, "C_gold_in_corpus_not_retrieved": c_missed}
        res["datasets"][ds] = {"questions": len(ex), "passages_total": total, "corpus_size": len(union),
            "dropped_by_title_dedup": dropped, "dropped_with_distinct_text": dropped_distinct,
            "stored_corpus_identical_to_rebuild": identical,
            "questions_with_gold_passage_absent_from_corpus": q_gold_lost,
            "bm25_topP_equals_stored_pool": {f"P{P}": f"{match[P]}/{nq}" for P in (20, 50)},
            "queries_with_fewer_than_P_positive_bm25_hits": {f"P{P}": short[P] for P in (20, 50)},
            "class_C_split": csplit, "bm25_seconds": round(time.perf_counter() - t0, 1)}
        print(ds, json.dumps(res["datasets"][ds]), flush=True)
    (OUT / "AV1/av1_open_domain.json").write_text(json.dumps(res, indent=1))
    print("written", OUT / "AV1/av1_open_domain.json")

if __name__ == "__main__":
    main()
