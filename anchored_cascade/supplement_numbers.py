"""Recompute, from the released prediction rows, every number the manuscript supplement needs that
no scorer had written to disk: open-domain A/B/C taxonomy counts (pool-level definition), per-dataset
breakdowns for E2/E3/E4, the E6 k-sweep detail with CIs, the E7 adaptive-k row, and the closed-pool
taxonomy on all three cohorts. Gold is opened only here. Every macro it produces is printed beside the
figure already published in TECHNICAL_REPORT.md so a discrepancy is visible immediately.

    python supplement_numbers.py --root . --out reports/supplement_recompute
"""
from __future__ import annotations
import argparse, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DATASETS = ["hotpotqa", "2wiki", "musique"]

def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()
def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
def jl(p): return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]

class Gold:
    def __init__(self, root, cohort_files):
        from cessa_phase1.evaluation.benchmark_loader import load_benchmark
        self.ans, self.docs, self.meta = {}, {}, {}
        for ds, f in cohort_files:
            for e in load_benchmark(ds, f):
                self.docs[(ds, str(e.example_id))] = {tnorm(x) for x in (e.supporting_facts or [])}
            idk = "_id" if ds == "2wiki" else "id"
            for line in Path(f).open(encoding="utf-8"):
                if not line.strip(): continue
                r = json.loads(line); k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                self.ans[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    def score(self, k, pred):
        from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in self.ans[k]), max(token_f1(pred, g) for g in self.ans[k])
    def cov(self, k, ids):
        g = self.docs.get(k, set())
        if not g: return "nogold"
        h = len(g & {tnorm(x) for x in ids}); return "full" if h == len(g) else ("partial" if h else "none")
    def subset(self, k, ids):
        g = self.docs.get(k, set()); return bool(g) and g <= {tnorm(x) for x in ids}

def dl(ci):
    """observed delta from the bootstrap dict, whatever key the helper uses"""
    for k in ("delta_right_minus_left", "delta", "observed", "mean"):
        if k in ci and ci[k] is not None: return float(ci[k])
    return float("nan")

def macro_of(m):
    by = defaultdict(list)
    for k, v in m.items(): by[k[0]].append(v)
    per = {ds: sum(v)/len(v) for ds, v in by.items()}
    return per, (sum(per.values())/len(per) if per else 0.0)

def answer_of(r):
    for key in ("final_answer", "predicted_answer", "answer", "prediction"):
        if key in r: return r[key]
    raise KeyError(f"no answer field in row keys {sorted(r)}")

def taxonomy(gold, casc_rows, pool_of):
    """A: gold in incumbent; B: gold in pool, not incumbent; C: gold not in pool. Also scorer buckets."""
    abc, scorer = Counter(), Counter()
    for r in casc_rows:
        k = (r["dataset"], r["example_id"]); inc = r["incumbent_doc_ids"]; pool = pool_of(k, r)
        if gold.subset(k, inc): abc["A"] += 1
        elif gold.subset(k, pool): abc["B"] += 1
        else: abc["C"] += 1
        scorer[gold.cov(k, inc)] += 1
    n = sum(abc.values())
    return {"n": n, "A": abc["A"], "B": abc["B"], "C": abc["C"],
            "A_pct": 100*abc["A"]/n, "B_pct": 100*abc["B"]/n, "C_pct": 100*abc["C"]/n,
            "psi_pct": 100*(abc["A"]+abc["B"])/n, "scorer_buckets_on_incumbent": dict(scorer)}

def coverage(gold, casc_rows):
    before, after, lost = Counter(), Counter(), 0
    for r in casc_rows:
        k = (r["dataset"], r["example_id"]); c0 = gold.cov(k, r["incumbent_doc_ids"]); before[c0] += 1
        s2 = r.get("stage2"); 
        if s2: 
            c1 = gold.cov(k, s2["doc_ids"]); after[c1] += 1
            if c0 == "full" and c1 != "full": lost += 1
    return {"before": dict(before), "after": dict(after), "coverage_lost": lost}

def trigger_table(gold, casc_rows):
    """Trigger-subset: answered / exact / partial / zero-F1, trigger macro F1 & EM, error rate of admitted."""
    f1s, ems = {}, {}; answered = exact = partial = zero = 0
    for r in casc_rows:
        k = (r["dataset"], r["example_id"]); a = r["final_answer"]
        em, f1 = gold.score(k, a); f1s[k] = f1; ems[k] = em
        if not nf(a):
            answered += 1
            if em == 1: exact += 1
            elif f1 > 0: partial += 1
            else: zero += 1
    _, mf1 = macro_of(f1s); _, mem = macro_of(ems)
    return {"n": len(casc_rows), "answered": answered, "exact": exact, "partial": partial, "zero_f1": zero,
            "trigger_macro_f1": mf1, "trigger_macro_em": mem,
            "error_rate_of_admitted": (zero/answered if answered else 0.0), "_f1s": f1s}

def end_to_end(gold, bb_rows, casc_rows):
    """Backbone answers preserved; triggers replaced by cascade final answers. Per dataset + macro, CI."""
    from common import stratified_bootstrap_delta
    casc = {(r["dataset"], r["example_id"]): r for r in casc_rows}
    bbf, lerf, bbe, lere = {}, {}, {}, {}; abst_bb = abst_ler = changed = 0
    per_ds_abst = defaultdict(lambda: [0, 0, 0])
    for r in bb_rows:
        k = (r["dataset"], r["example_id"]); a0 = answer_of(r)
        e0, f0 = gold.score(k, a0); bbe[k], bbf[k] = e0, f0
        a1 = a0; per_ds_abst[k[0]][2] += 1
        if nf(a0):
            abst_bb += 1; per_ds_abst[k[0]][0] += 1
            if k in casc: a1 = casc[k]["final_answer"]
        elif k in casc and casc[k]["final_answer"] != a0: changed += 1
        if nf(a1): abst_ler += 1; per_ds_abst[k[0]][1] += 1
        e1, f1 = gold.score(k, a1); lere[k], lerf[k] = e1, f1
    pb, mb = macro_of(bbf); pl, ml = macro_of(lerf); _, eb = macro_of(bbe); _, el = macro_of(lere)
    ci = stratified_bootstrap_delta(bbf, lerf, replicates=20000)
    return {"n": len(bb_rows), "backbone_macro_f1": mb, "ler_macro_f1": ml, "delta": ml-mb, "ci95": ci["ci95"],
            "backbone_macro_em": eb, "ler_macro_em": el, "per_dataset_f1": {ds: {"backbone": pb[ds], "ler": pl[ds], "delta": pl[ds]-pb[ds]} for ds in pb},
            "abstain_backbone": abst_bb, "abstain_after": abst_ler, "answers_changed": changed,
            "per_dataset_abstain_before_after_n": {ds: v for ds, v in per_ds_abst.items()}}

def single_system(gold, rows):
    f1s, ems = {}, {}; abst = Counter(); n = Counter()
    for r in rows:
        k = (r["dataset"], r["example_id"]); a = answer_of(r); n[k[0]] += 1
        if nf(a): abst[k[0]] += 1
        ems[k], f1s[k] = gold.score(k, a)
    p, m = macro_of(f1s); pe, me = macro_of(ems)
    return {"n": sum(n.values()), "macro_f1": m, "macro_em": me, "per_dataset_f1": p, "per_dataset_em": pe,
            "abstention_rate": sum(abst.values())/sum(n.values()), "per_dataset_abstention": {ds: abst[ds]/n[ds] for ds in n}}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--out", type=Path, default=Path("reports/supplement_recompute"))
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out; out.mkdir(parents=True, exist_ok=True)
    from common import stratified_bootstrap_delta
    U = root / "reports/recover_untouched_test_v1"; E = root / "reports/experiments"
    cohort = lambda s: [(ds, U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl") for ds in DATASETS]
    R = {}

    # ---- closed-pool taxonomy + coverage on all three held-out cohorts (pool-level A/B/C) ----
    R["closed_pool_taxonomy"] = {}
    for s in (101, 102, 103):
        g = Gold(root, cohort(s))
        bb = {(r["dataset"], r["example_id"]): r for r in jl(U / f"seed{s}/backbone/backbone_rows.jsonl")}
        casc = jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl")
        tax = taxonomy(g, casc, lambda k, r: bb[k]["pool_doc_ids"])
        R["closed_pool_taxonomy"][f"seed{s}"] = {**tax, "coverage": coverage(g, casc)}
        print(f"[closed seed{s}] n={tax['n']} A={tax['A']} ({tax['A_pct']:.1f}%) B={tax['B']} ({tax['B_pct']:.1f}%) C={tax['C']} psi={tax['psi_pct']:.1f}%  (report seed101: 168/315/0)")

    # ---- E3 open domain (cohort seed101) ----
    g101 = Gold(root, cohort(101)); R["e3_open_domain"] = {}
    for P in (20, 50):
        bb_rows = jl(E / f"e3_backbone_P{P}/backbone_rows.jsonl"); bb = {(r["dataset"], r["example_id"]): r for r in bb_rows}
        casc = jl(E / f"e3_ler_P{P}/cascade_rows.jsonl")
        tax = taxonomy(g101, casc, lambda k, r: bb[k]["pool_doc_ids"]); e2e = end_to_end(g101, bb_rows, casc)
        tt = trigger_table(g101, casc); tt.pop("_f1s")
        R["e3_open_domain"][f"P{P}"] = {"taxonomy": tax, "coverage": coverage(g101, casc), "end_to_end": e2e, "trigger_subset": tt,
                                       "corpus_size_by_dataset": {r["dataset"]: r.get("corpus_size") for r in bb_rows}}
        print(f"[E3 P={P}] A/B/C = {tax['A_pct']:.1f}/{tax['B_pct']:.1f}/{tax['C_pct']:.1f} psi={tax['psi_pct']:.1f}% | e2e {e2e['backbone_macro_f1']:.4f}->{e2e['ler_macro_f1']:.4f} d={e2e['delta']:+.4f} {e2e['ci95']} changed={e2e['answers_changed']} (report P20: 9.1/8.2/82.6, 0.3436->0.3756; P50: 10.9/15.5/73.6, 0.3660->0.4149)")

    # ---- E2 second reader (cohort seed103) ----
    g103 = Gold(root, cohort(103))
    bb_rows = jl(E / "e2_backbone_qwen/backbone_rows.jsonl"); casc = jl(E / "e2_ler_qwen/cascade_rows.jsonl")
    e2e = end_to_end(g103, bb_rows, casc); tt = trigger_table(g103, casc); tt.pop("_f1s")
    bbq = {(r["dataset"], r["example_id"]): r for r in bb_rows}
    R["e2_second_reader"] = {"end_to_end": e2e, "trigger_subset": tt, "coverage": coverage(g103, casc),
                             "taxonomy": taxonomy(g103, casc, lambda k, r: bbq[k]["pool_doc_ids"])}
    print(f"[E2 qwen] e2e {e2e['backbone_macro_f1']:.4f}->{e2e['ler_macro_f1']:.4f} d={e2e['delta']:+.4f} {e2e['ci95']} triggers={e2e['abstain_backbone']} after={e2e['abstain_after']} changed={e2e['answers_changed']} (report 0.5701->0.6797 +0.1096 [0.0942,0.1249])")

    # ---- E4 matched baselines (its own 300-question cohort) ----
    g4 = Gold(root, [(ds, E / f"e4_cohort/{ds}_e4.jsonl") for ds in DATASETS]); R["e4_baselines"] = {}
    for name, path in (("ircot", "e4_ircot/baseline_rows.jsonl"), ("adaptive_rag", "e4_adaptive_rag/baseline_rows.jsonl"), ("backbone", "e4_ours_backbone/backbone_rows.jsonl")):
        R["e4_baselines"][name] = single_system(g4, jl(E / path))
    bb_rows = jl(E / "e4_ours_backbone/backbone_rows.jsonl"); casc = jl(E / "e4_ours_ler/cascade_rows.jsonl")
    R["e4_baselines"]["backbone_plus_ler"] = end_to_end(g4, bb_rows, casc)
    # paired CIs of ours vs each baseline on end-to-end F1
    def f1map(rows): return {(r["dataset"], r["example_id"]): g4.score((r["dataset"], r["example_id"]), answer_of(r))[1] for r in rows}
    ours = {}
    cm = {(r["dataset"], r["example_id"]): r for r in casc}
    for r in bb_rows:
        k = (r["dataset"], r["example_id"]); a = answer_of(r)
        if nf(a) and k in cm: a = cm[k]["final_answer"]
        ours[k] = g4.score(k, a)[1]
    for name, path in (("ircot", "e4_ircot/baseline_rows.jsonl"), ("adaptive_rag", "e4_adaptive_rag/baseline_rows.jsonl")):
        R["e4_baselines"][f"ci_ours_minus_{name}"] = stratified_bootstrap_delta(f1map(jl(E / path)), ours, replicates=20000)
    for k2, v in R["e4_baselines"].items():
        if "macro_f1" in v: print(f"[E4 {k2}] macro F1 {v['macro_f1']:.4f} per-ds {{{', '.join(f'{d}:{x:.3f}' for d, x in v['per_dataset_f1'].items())}}}")
    v = R["e4_baselines"]["backbone_plus_ler"]; print(f"[E4 ours+LER] {v['ler_macro_f1']:.4f} (report 0.6230) ircot d={dl(R['e4_baselines']['ci_ours_minus_ircot']):+.4f} {R['e4_baselines']['ci_ours_minus_ircot']['ci95']} arag d={dl(R['e4_baselines']['ci_ours_minus_adaptive_rag']):+.4f} {R['e4_baselines']['ci_ours_minus_adaptive_rag']['ci95']} (report +0.1702 [0.121,0.221], +0.1390 [0.096,0.184])")

    # ---- E6 k sweep on seed102 + E7 adaptive on seed101 ----
    g102 = Gold(root, cohort(102)); R["e6_k_sweep_seed102"] = {}; f1_by_k = {}
    for k in (2, 3, 4):
        tt = trigger_table(g102, jl(E / f"e6_k{k}_seed102/cascade_rows.jsonl")); f1_by_k[k] = tt.pop("_f1s"); R["e6_k_sweep_seed102"][f"k{k}"] = tt
        print(f"[E6 k={k}] F1={tt['trigger_macro_f1']:.4f} answered={tt['answered']} exact={tt['exact']} zero={tt['zero_f1']} err={tt['error_rate_of_admitted']:.3f}")
    for k in (3, 4):
        R["e6_k_sweep_seed102"][f"ci_k{k}_minus_k2"] = stratified_bootstrap_delta(f1_by_k[2], f1_by_k[k], replicates=20000)
        print(f"[E6] k{k}-k2 = {dl(R['e6_k_sweep_seed102'][f'ci_k{k}_minus_k2']):+.4f} {R['e6_k_sweep_seed102'][f'ci_k{k}_minus_k2']['ci95']} (report k4-k2 +0.028 [-0.006,+0.063])")
    rows7 = jl(E / "e7_adaptive_seed101/cascade_rows.jsonl"); tt7 = trigger_table(g101, rows7); f7 = tt7.pop("_f1s")
    main101 = trigger_table(g101, jl(U / "seed101/main_stage2/cascade_rows.jsonl")); fmain = main101.pop("_f1s")
    R["e7_adaptive_k_seed101"] = {**tt7, "k_used_distribution": dict(Counter(r["k_used"] for r in rows7)),
                                 "ci_adaptive_minus_main": stratified_bootstrap_delta(fmain, f7, replicates=20000)}
    print(f"[E7] F1={tt7['trigger_macro_f1']:.4f} (report 0.320) k_used={R['e7_adaptive_k_seed101']['k_used_distribution']}")

    (out / "supplement_numbers.json").write_text(json.dumps(R, indent=1, default=str), encoding="utf-8")
    print("written ->", out / "supplement_numbers.json")

if __name__ == "__main__":
    main()
