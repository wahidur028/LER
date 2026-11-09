"""Human-validation analysis (HUMAN_ANNOTATION_GUIDE.md; SHORT_HANDOVER.md). CPU only. Refuses to run on missing labels.

Stage 1 (agreement): two submitted annotator sheets -> agreement before adjudication, and the adjudication worklist.
Stage 2 (final): + filled adjudication sheet -> design-weighted estimates, benchmark-category cross-tabs, comparison with
the existing model-judge labels where they exist (cohort 1), and worked-example selection by fixed rules.
Estimates: stratified estimator over the sampling strata in annotation_key/SAMPLING_KEY.csv (census strata have no sampling
error); variance with finite-population correction; 95 % Korn-Graubard intervals (Clopper-Pearson at the effective n).
Agreement intervals: item bootstrap, 5,000 replicates, seed 20261106.
Usage: python analyze_human_labels.py agreement|final [--sheets DIR] [--adjudication CSV] [--key CSV] [--out DIR]"""
from __future__ import annotations
import argparse, csv, hashlib, json, sys
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.stats import beta
W = Path(__file__).resolve().parents[1]
G = ["fully_supported", "partially_supported", "unsupported", "uncertain"]; C = ["correct", "incorrect", "uncertain"]
ORD = {"fully_supported": 2, "partially_supported": 1, "unsupported": 0}
BOOT, SEED, EXAMPLE_SALT = 5000, 20261106, "worked-example-2026"


def rows(p: Path) -> list: return list(csv.DictReader(open(p, newline="", encoding="utf-8")))


def load_sheets(d: Path, key: dict) -> dict:
    out = {}
    for a in (1, 2):
        s = {r["item_id"]: r for r in rows(d / f"ANNOTATOR_{a}.csv")}
        bad = [i for i in key if i not in s or s[i]["grounding"] not in G or s[i]["correctness"] not in C]
        if bad: raise SystemExit(f"refusing: annotator {a} sheet has {len(bad)} missing or invalid labels (e.g. {bad[:3]})")
        miss_note = [i for i in key if ("uncertain" in (s[i]["grounding"], s[i]["correctness"])) and not (s[i]["grounding_note"] or s[i]["correctness_note"]).strip()]
        if miss_note: print(f"warning: annotator {a}: {len(miss_note)} uncertain labels without a note", file=sys.stderr)
        out[a] = s
    return out


def kappa(x: list, y: list, cats: list, weights: str | None = None) -> float:
    k = len(cats); ix = {c: i for i, c in enumerate(cats)}; m = np.zeros((k, k))
    for a, b in zip(x, y): m[ix[a], ix[b]] += 1
    m /= m.sum(); pa, pb = m.sum(1), m.sum(0)
    wgt = np.ones((k, k)) - np.eye(k) if weights is None else np.abs(np.subtract.outer(np.arange(k), np.arange(k))) / (k - 1)
    po, pe = (wgt * m).sum(), (wgt * np.outer(pa, pb)).sum()
    return float(1 - po / pe) if pe > 0 else float("nan")


def ac1(x: list, y: list, cats: list) -> float:
    n = len(x); po = sum(a == b for a, b in zip(x, y)) / n
    pi = np.array([(x.count(c) + y.count(c)) / (2 * n) for c in cats]); pe = (pi * (1 - pi)).sum() / (len(cats) - 1)
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def agreement_block(x: list, y: list, cats: list, w: np.ndarray, ordinal: bool = False) -> dict:
    rng = np.random.default_rng(SEED); n = len(x); xa, ya = np.array(x), np.array(y)
    stats = lambda xs, ys: {"percent": float(np.mean(xs == ys)), "kappa": kappa(list(xs), list(ys), cats), "ac1": ac1(list(xs), list(ys), cats)}
    pt = stats(xa, ya); bs = [stats(xa[i], ya[i]) for i in rng.integers(0, n, size=(BOOT, n))]
    out = {k: {"estimate": v, "ci95": [float(np.nanquantile([b[k] for b in bs], .025)), float(np.nanquantile([b[k] for b in bs], .975))]} for k, v in pt.items()}
    out["percent_design_weighted"] = float((w * (xa == ya)).sum() / w.sum()); out["n"] = n
    out["confusion"] = {f"{a}|{b}": c for (a, b), c in sorted(Counter(zip(x, y)).items())}
    if ordinal:
        keep = [(a, b) for a, b in zip(x, y) if a in ORD and b in ORD]
        out["weighted_kappa_linear_excluding_uncertain"] = {"estimate": kappa([a for a, _ in keep], [b for _, b in keep], list(ORD), "linear"), "n": len(keep)}
    return out


def stratified(key: list, y: np.ndarray) -> dict:
    strata = sorted({r["stratum"] for r in key}); N = sum(int(next(r for r in key if r["stratum"] == h)["stratum_N"]) for h in strata)
    est, var, n_tot = 0.0, 0.0, len(key)
    for h in strata:
        m = np.array([r["stratum"] == h for r in key]); Nh = int(next(r for r in key if r["stratum"] == h)["stratum_N"]); nh = int(m.sum())
        ph = float(y[m].mean()); est += Nh / N * ph
        if nh < Nh and nh > 1: var += (Nh / N) ** 2 * (1 - nh / Nh) * ph * (1 - ph) * nh / (nh - 1) / nh
    n_eff = est * (1 - est) / var if var > 0 else float(n_tot)
    x = est * n_eff
    lo = float(beta.ppf(.025, x, n_eff - x + 1)) if x > 0 else 0.0; hi = float(beta.ppf(.975, x + 1, n_eff - x)) if x < n_eff else 1.0
    return {"estimate": est, "se": var ** .5, "ci95_korn_graubard": [lo, hi], "n_eff": n_eff, "population": N, "n": n_tot}


def final_labels(sh: dict, adj: dict, key: list) -> dict:
    out, need = {}, []
    for r in key:
        i = r["item_id"]; a, b = sh[1][i], sh[2][i]
        for task, col in (("grounding", "final_grounding"), ("correctness", "final_correctness")):
            if a[task] == b[task] and a[task] != "uncertain": out[(i, task)] = a[task]
            elif i in adj and adj[i][col] in (G if task == "grounding" else C): out[(i, task)] = adj[i][col]
            else: need.append((i, task))
    if need: raise SystemExit(f"refusing: {len(need)} item-tasks need an adjudicated label (e.g. {need[:3]})")
    return out


def pick(cands: list) -> str | None:
    return min(cands, key=lambda i: hashlib.sha256((i + EXAMPLE_SALT).encode()).hexdigest()) if cands else None


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=["agreement", "final"])
    ap.add_argument("--sheets", type=Path, default=W / "annotation/sheets"); ap.add_argument("--adjudication", type=Path, default=W / "annotation/adjudication/ADJUDICATION.csv")
    ap.add_argument("--key", type=Path, default=W / "annotation_key/SAMPLING_KEY.csv"); ap.add_argument("--out", type=Path, default=W / "annotation_analysis")
    a = ap.parse_args()
    key = rows(a.key); kid = {r["item_id"]: r for r in key}; w = np.array([float(r["weight"]) for r in key])
    sh = load_sheets(a.sheets, kid); ids = [r["item_id"] for r in key]
    g1, g2 = [sh[1][i]["grounding"] for i in ids], [sh[2][i]["grounding"] for i in ids]
    c1, c2 = [sh[1][i]["correctness"] for i in ids], [sh[2][i]["correctness"] for i in ids]
    a.out.mkdir(parents=True, exist_ok=True)
    agree = {"grounding_4cat": agreement_block(g1, g2, G, w, ordinal=True),
             "grounding_binary_fully_vs_other": agreement_block(["fully" if x == "fully_supported" else "other" for x in g1], ["fully" if x == "fully_supported" else "other" for x in g2], ["fully", "other"], w),
             "correctness_3cat": agreement_block(c1, c2, C, w),
             "note": "computed on the submitted sheets before any adjudication"}
    (a.out / "agreement_before_adjudication.json").write_text(json.dumps(agree, indent=1))
    work = [i for i in ids if g1[ids.index(i)] != g2[ids.index(i)] or c1[ids.index(i)] != c2[ids.index(i)] or "uncertain" in (g1[ids.index(i)], g2[ids.index(i)], c1[ids.index(i)], c2[ids.index(i)])]
    with (a.out / "ADJUDICATION_WORKLIST.csv").open("w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["item_id", "a1_grounding", "a1_grounding_note", "a2_grounding", "a2_grounding_note", "a1_correctness", "a1_correctness_note", "a2_correctness", "a2_correctness_note",
                                         "final_grounding", "grounding_rationale", "final_correctness", "correctness_rationale", "adjudicator"])
        for i in work:
            x, y = sh[1][i], sh[2][i]
            wr.writerow([i, x["grounding"], x["grounding_note"], y["grounding"], y["grounding_note"], x["correctness"], x["correctness_note"], y["correctness"], y["correctness_note"], "", "", "", "", ""])
    print(json.dumps({k: {m: round(v[m]["estimate"], 3) for m in ("percent", "kappa", "ac1")} for k, v in agree.items() if k != "note"}), "worklist", len(work))
    if a.stage == "agreement": return 0

    adj = {r["item_id"]: r for r in rows(a.adjudication)} if a.adjudication.exists() else {}
    fin = final_labels(sh, adj, key)
    gr = np.array([fin[(i, "grounding")] for i in ids]); co = np.array([fin[(i, "correctness")] for i in ids])
    ind = {**{f"correctness={c}": co == c for c in C}, **{f"grounding={g}": gr == g for g in G},
           "correct_and_fully_supported": (co == "correct") & (gr == "fully_supported"),
           "correct_not_fully_supported": (co == "correct") & (gr != "fully_supported"),
           "incorrect_and_fully_supported": (co == "incorrect") & (gr == "fully_supported"),
           "sensitivity:correct_uncertain_as_incorrect": co == "correct",
           "sensitivity:fully_supported_uncertain_as_unsupported": gr == "fully_supported"}
    est = {n: stratified(key, v.astype(float)) for n, v in ind.items()}
    sure = co != "uncertain"
    est["sensitivity:correct_excluding_uncertain"] = stratified([r for r, s in zip(key, sure) if s], (co[sure] == "correct").astype(float)) if sure.any() else None
    by_stratum = {h: {"n": int((np.array([r["stratum"] for r in key]) == h).sum()),
                      **{n: float(v[np.array([r["stratum"] for r in key]) == h].mean()) for n, v in ind.items() if not n.startswith("sensitivity")}}
                  for h in sorted({r["stratum"] for r in key})}
    by_dataset = {d: {"n_sampled": int(m.sum()), "correct_weighted": float((w[m] * (co[m] == "correct")).sum() / w[m].sum()),
                      "fully_supported_weighted": float((w[m] * (gr[m] == "fully_supported")).sum() / w[m].sum())}
                  for d in sorted({r["dataset"] for r in key}) for m in [np.array([r["dataset"] == d for r in key])]}
    benchmark_vs_human = {f"{r_}|{c}": int(((np.array([r["overlap_B"] for r in key]) == r_) & (co == c)).sum()) for r_ in ("exact", "partial", "zero") for c in C}
    judge = None
    if any(r["judge_correct"] for r in key):
        def vs(col, human):                                   # judge values other than yes/no (e.g. "unclear") are excluded and counted
            jm = [j for j, r in enumerate(key) if r[col] in ("yes", "no")]
            h = [human(j) for j in jm]; m = ["yes" if key[j][col] == "yes" else "no" for j in jm]
            return {"items": len(jm), "excluded_judge_values": dict(Counter(r[col] for r in key if r[col] and r[col] not in ("yes", "no"))),
                    "percent": float(np.mean(np.array(h) == np.array(m))) if jm else None, "kappa": kappa(h, m, ["yes", "no"]) if jm else None,
                    "confusion_human|judge": dict(Counter(f"{a_}|{b}" for a_, b in zip(h, m)))}
        judge = {"scope": "cohort-1 items of the sample; existing Qwen3-30B-A3B judge (no gold); descriptive, unweighted",
                 "correctness_human_correct_vs_judge_yes": vs("judge_correct", lambda j: "yes" if co[j] == "correct" else "no"),
                 "support_human_fully_vs_judge_yes": vs("judge_supported", lambda j: "yes" if gr[j] == "fully_supported" else "no")}
    unanimous = lambda i: sh[1][i]["grounding"] == sh[2][i]["grounding"] and sh[1][i]["correctness"] == sh[2][i]["correctness"]
    examples = {"rule": "among items whose two pre-adjudication labels agreed on both tasks, the eligible item with the smallest sha256(item_id + salt)",
                "supported_recovery": pick([i for i in ids if fin[(i, "correctness")] == "correct" and fin[(i, "grounding")] == "fully_supported" and unanimous(i)]),
                "failure_incorrect": pick([i for i in ids if fin[(i, "correctness")] == "incorrect" and unanimous(i)]),
                "failure_unsupported": pick([i for i in ids if fin[(i, "grounding")] == "unsupported" and unanimous(i)]),
                "correct_but_not_fully_supported": pick([i for i in ids if fin[(i, "correctness")] == "correct" and fin[(i, "grounding")] != "fully_supported" and unanimous(i)])}
    res = {"population": "658 LER admissions, answer-recovery study (AV2_AV3 cohorts 101-103)", "sample": len(ids), "estimates_design_weighted": est,
           "by_stratum_unweighted_within_stratum": by_stratum, "by_dataset": by_dataset, "benchmark_category_vs_human_correctness_counts": benchmark_vs_human,
           "judge_vs_human": judge, "worked_examples": examples, "adjudicated_item_tasks": sum(1 for r in key for t in ("grounding", "correctness") if r["item_id"] in adj),
           "scope": "Validates LER's recovered answers only; no comparison of grounding with another policy."}
    (a.out / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({n: [round(v["estimate"], 3), [round(x, 3) for x in v["ci95_korn_graubard"]]] for n, v in est.items() if v}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
