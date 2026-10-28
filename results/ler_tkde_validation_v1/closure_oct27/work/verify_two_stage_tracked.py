"""Closure item 2 and the offline entry point (4d): reproduce, from the per-question scored rows TRACKED in the LER
repository (no raw records, no model, no Ollama), (i) the common-reader exploratory two-stage bootstrap intervals,
(ii) the common-reader primary 20,000-replicate contrasts (LER - Top-6, LER - Top-8; 97.5% Bonferroni-2), and
(iii) the fresh four-policy aggregate contrasts (LER - Append two / Append four / Title only; 95% and 98.33%).

Inputs (repository-relative; alias-inclusive manuscript scoring B):
  results/ler_tkde_validation_v1/common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_scores.csv   (54,000 rows)
  closure_oct27/outputs/fourpolicy_policy_scores_B.csv (18,000 rows, alias-inclusive B export) or, if absent, the tracked
  results/ler_tkde_validation_v1/review_closure_v1/four_policy/analysis/policy_scores.csv (original variant-A scores)
Schemes (replicating the frozen scripts step for step):
  CR primary: each question's F1 is averaged over its three executions; strata = cohort x dataset in the order
    (101,102,103) x (hotpotqa, 2wiki, musique); question ids sorted within strata; one random.Random(20261002) stream of
    randrange draws shared by both contrasts (stratified_draws in analyze_common_reader.py); equal stratum weights;
    20,000 replicates; index quantiles int(a/2*(n-1)) and int((1-a/2)*(n-1)).
  CR two-stage: random.Random(20261003), 5,000 replicates; per replicate: for each cohort in order draw three execution
    indices with replacement (shared across that cohort's questions and both contrasts); average each question's paired
    differences over the drawn executions; then for each stratum (same order) draw n questions with replacement and
    average; average the nine stratum means. 97.5% and 95% index-quantile intervals.
  Four-policy aggregate: strata = "cohort|dataset" keys in sorted order (101|2wiki, 101|hotpotqa, 101|musique, ...);
    a separate random.Random(20261002) stream per contrast (analyze_four_policy.boot); 20,000 replicates; index quantiles
    at 95% and 98.3333%.
    python verify_two_stage_tracked.py --repo /path/to/LER -> <out>/two_stage_tracked.json
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, random, statistics, time
from pathlib import Path
import numpy as np

COH, EXECS, DS = ("101", "102", "103"), ("1", "2", "3"), ("hotpotqa", "2wiki", "musique")
PRINTED = {"cr_two_stage_97.5": {"LER - TOP6": ("0.0597", "0.0800"), "LER - TOP8": ("0.0166", "0.0354")},
           "cr_primary_97.5": {"LER - TOP6": ("+0.0699", "+0.0605", "+0.0796"), "LER - TOP8": ("+0.0261", "+0.0175", "+0.0345")},
           "fp_aggregate": {"LER - Append two": ("+0.0455", "0.0382", "0.0529", "0.0365", "0.0545"), "LER - Append four": ("+0.0091", "0.0018", "0.0165"), "LER - Title only": ("+0.0157", "0.0095", "0.0221")}}


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def quant(s, alpha):
    n = len(s); return [float(s[max(0, int(alpha / 2 * (n - 1)))]), float(s[min(n - 1, int((1 - alpha / 2) * (n - 1)))])]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--repo", default=os.environ.get("LER_REPO", Path(__file__).resolve().parents[4] if len(Path(__file__).resolve().parents) > 4 else "."))
    ap.add_argument("--out", default=None); ap.add_argument("--fp-scores", default=None, help="four-policy per-question scores CSV (default: the variant-B export in this package, else the tracked variant-A rows)"); ap.add_argument("--two-stage-reps", type=int, default=5000); ap.add_argument("--reps", type=int, default=20000); a = ap.parse_args()
    repo = Path(a.repo).resolve(); out = Path(a.out) if a.out else Path(__file__).resolve().parent.parent / "outputs"; out.mkdir(parents=True, exist_ok=True)
    cr = repo / "results/ler_tkde_validation_v1/common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_scores.csv"
    fpB = Path(__file__).resolve().parent.parent / "outputs/fourpolicy_policy_scores_B.csv"; fpA = repo / "results/ler_tkde_validation_v1/review_closure_v1/four_policy/analysis/policy_scores.csv"
    fp = Path(a.fp_scores) if a.fp_scores else (fpB if fpB.exists() else fpA); fp_variant = "B (alias-inclusive; manuscript scoring)" if fp == fpB else ("A (original single-answer rows tracked in the repository; manuscript values will differ in the 4th decimal)" if fp == fpA else "user-supplied")
    missing = [str(p) for p in (cr, fp) if not p.exists()]
    if missing: print("MISSING INPUT(S):\n  " + "\n  ".join(missing)); raise SystemExit(2)
    res = {"definition": __doc__, "inputs_sha256": {str(cr): sha(cr), str(fp): sha(fp)}, "repo": str(repo), "four_policy_scoring_variant": fp_variant}
    # ---------------- common reader
    S = {}
    for r in csv.DictReader(open(cr, encoding="utf-8")): S[(r["cohort"], r["execution"], r["dataset"], r["example_id"], r["policy"])] = float(r["f1"])
    assert len(S) == 54000, len(S)
    QK = {c: sorted({(k[2], k[3]) for k in S if k[0] == c and k[1] == "1"}) for c in COH}
    strata = [(c, ds) for c in COH for ds in DS]; PRIMARY = (("LER", "TOP6"), ("LER", "TOP8"))
    def qmean(c, k, p): return float(np.mean([S[(c, e, k[0], k[1], p)] for e in EXECS]))
    groups = [np.asarray([[qmean(c, k, x) - qmean(c, k, y) for x, y in PRIMARY] for k in QK[c] if k[0] == ds]) for c, ds in strata]
    obs = np.mean([g.mean(axis=0) for g in groups], axis=0)
    rng = random.Random(20261002); draws = np.empty((a.reps, len(groups), 2))
    for b in range(a.reps):
        for i, g in enumerate(groups):
            n = len(g); draws[b, i] = g[[rng.randrange(n) for _ in range(n)]].mean(axis=0)
    agg = draws.mean(axis=1); prim = {}
    for j, (x, y) in enumerate(PRIMARY):
        s = sorted(agg[:, j].tolist()); prim[f"{x} - {y}"] = {"delta": float(obs[j]), "ci95": quant(s, 0.05), "ci97.5": quant(s, 0.025), "replicates": a.reps, "seed": 20261002}
    res["cr_primary"] = prim
    rng = random.Random(20261003); ts = {f"{x} - {y}": [] for x, y in PRIMARY}
    arr = {(c, ds): np.asarray([[[S[(c, e, k[0], k[1], x)] - S[(c, e, k[0], k[1], y)] for x, y in PRIMARY] for e in EXECS] for k in QK[c] if k[0] == ds], dtype=float) for c, ds in strata}
    for _ in range(a.two_stage_reps):
        pick = {c: [rng.randrange(3) for _ in EXECS] for c in COH}; sm = []
        for c, ds in strata:
            a2 = arr[(c, ds)][:, pick[c], :].mean(axis=1); n = len(a2); sm.append(a2[[rng.randrange(n) for _ in range(n)]].mean(axis=0))
        sm = np.mean(sm, axis=0)
        for j, (x, y) in enumerate(PRIMARY): ts[f"{x} - {y}"].append(float(sm[j]))
    res["cr_two_stage"] = {k: {"ci95": quant(sorted(v), 0.05), "ci97.5": quant(sorted(v), 0.025), "replicates": a.two_stage_reps, "seed": 20261003} for k, v in ts.items()}
    # ---------------- four-policy aggregate
    F = {}
    for r in csv.DictReader(open(fp, encoding="utf-8")): F.setdefault(r["policy"], {})[(f"{r['cohort']}|{r['dataset']}", r["example_id"])] = float(r["f1"])
    assert all(len(v) == 4500 for v in F.values()), {k: len(v) for k, v in F.items()}
    def boot(left, right, levels=(0.05, 1 / 60)):
        common = sorted(set(left) & set(right)); by = {}
        for k in common: by.setdefault(k[0], []).append((left[k], right[k]))
        observed = statistics.fmean(statistics.fmean(r - l for l, r in v) for v in by.values())
        rng = random.Random(20261002); s = []
        for _ in range(a.reps): s.append(statistics.fmean(statistics.fmean(r - l for l, r in [v[rng.randrange(len(v))] for _ in v]) for v in by.values()))
        s.sort(); o = {"delta": observed, "n": len(common), "strata": list(by)}
        for lv in levels: o[f"ci{100 * (1 - lv):.4g}"] = quant(s, lv)
        return o
    res["fp_aggregate"] = {f"LER - {ctl}": boot(F[ctl], F["LER"]) for ctl in ("Append two", "Append four", "Title only")}
    # ---------------- comparison with printed values
    cmpv = {"cr_two_stage_97.5": {k: (PRINTED["cr_two_stage_97.5"][k], [f"{x:.4f}" for x in v["ci97.5"]]) for k, v in res["cr_two_stage"].items()},
            "cr_primary_97.5": {k: (PRINTED["cr_primary_97.5"][k], [f"{v['delta']:+.4f}", f"{v['ci97.5'][0]:+.4f}", f"{v['ci97.5'][1]:+.4f}"]) for k, v in prim.items()},
            "fp_aggregate": {k: (PRINTED["fp_aggregate"][k], [f"{v['delta']:+.4f}"] + [f"{x:.4f}" for x in v["ci95"]] + [f"{x:.4f}" for x in v["ci98.33"]]) for k, v in res["fp_aggregate"].items()}}
    res["comparison_with_printed"] = cmpv; res["meta"] = {"script_sha256": sha(__file__), "numpy": np.__version__, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (out / "two_stage_tracked.json").write_text(json.dumps(res, indent=1)); print("wrote", out / "two_stage_tracked.json"); print(json.dumps(cmpv, indent=1))


if __name__ == "__main__": main()
