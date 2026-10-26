"""Variant B values for every result in the main manuscript (CPU only; reads archived outputs; writes only here).

Variant B = primary (project) normalisation + official 2WikiMultihopQA aliases and demonyms. Variant A = the reported
results (single 2Wiki answer). Every value is recomputed under A from the archived A outputs with the same code that
produces B, and the A value is checked against the number printed in the manuscript (LER_manuscript_oct-21_V3.tex);
a passing check validates the mapping from manuscript cell to source. Scoring-independent values (token counts,
generations, admissions, taxonomy) are recomputed from the same records where a record exists; values without a
located record are carried over and flagged. Nothing is reconstructed from rounded numbers.

    python build_variant_B_main.py   -> variant_B_main_values.csv, variant_B_text_claims.csv, mark_changes.csv,
                                        variant_B_tables.md, build_record.json
"""
from __future__ import annotations
import csv, hashlib, json, statistics
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
V = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1")
ARC = V / "alias_sensitivity_v1"
OUT = {"A": ARC / "outputs/existing", "B": ARC / "outputs/aliases"}
TAB = {"A": ARC / "outputs/tables_A", "B": ARC / "outputs/tables_B"}
MS = "LER_manuscript_oct-21_V3.tex"
DS = ("hotpotqa", "2wiki", "musique")
DSN = {"hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue"}
COH = ("101", "102", "103")
USED: set[Path] = set()
_cache: dict = {}


def jload(p: Path):
    if p not in _cache: USED.add(p); _cache[p] = json.loads(p.read_text())
    return _cache[p]


def cload(p: Path) -> pd.DataFrame:
    if p not in _cache: USED.add(p); _cache[p] = pd.read_csv(p)
    return _cache[p]


def sd(x): return statistics.stdev(x)
def mean(x): return statistics.fmean(x)


# ---------------------------------------------------------------- sources
def e1(v, c): return jload(OUT[v] / f"E1/cohort{c}/scores.json")
def e1_score(v, c, arm, m, ds=None):
    x = e1(v, c)["end_to_end"][f"{arm}/project"]
    return x[f"macro_{m}"] if ds is None else x[f"per_dataset_{m}"][ds]
def e1_con(v, c, name, m): return e1(v, c)["contrasts"][f"{name}/project/{m}"]
def e1_tok(v, c, arm): return e1(v, c)["costs"]["per_arm_on_triggers"][arm]["prompt_tokens"]
def e1_trans(v, c): return cload(OUT[v] / f"E1/cohort{c}/evidence_transitions.csv")
def fp_sum(v): return cload(OUT[v] / "E2/four_policy/analysis/across_cohort_summary.csv").set_index("policy")
def fp_con(v): return cload(OUT[v] / "E2/four_policy/analysis/paired_contrasts.csv")
def abl(v): return jload(OUT[v] / "E5/ablations_c101/scores_arms.json")["arms"]
def conf(v): return jload(OUT[v] / "E7/review_closure_v1/confirm/confirmation_comparison.json")["cohorts"]
def conf_scores(v): return cload(OUT[v] / "E7/review_closure_v1/confirm/confirmation_scores.csv")
def fact(v): return jload(OUT[v] / "E7/review_closure_v1/mechanism/factorial_raw.json")["contrasts_trigger_f1"]
def e4(v): return jload(OUT[v] / "E5/e4/ircot/scores_e4.json")
def qwen(v): return jload(OUT[v] / "E5/qwen_c103/ler/scores_compose_LER_k2.json")
def av4(v, P): return jload(OUT[v] / f"E6/P{P}/scores.json")
def per_ds_pool(v): return jload(OUT[v] / "E3a/root/reports/ler_tkde_validation_v1/AV6/post_queue/ler_minus_pool_per_dataset.json")
def excl(v): return cload(TAB[v] / "exclusion_results/paired_contrasts.csv")
def conc(v): return cload(TAB[v] / "exclusion_results/gain_concentration.csv")
def s17(v): return cload(TAB[v] / "s17_results/penalized_contrasts.csv")


def conf_trigger(v, c, arm, m):
    """Three-block mean of the dataset-macro trigger score (rows exist only for triggers)."""
    s = conf_scores(v); x = s[(s.cohort == int(c)) & (s.arm == arm)]
    per_block = x.groupby(["block", "dataset"])[m].mean().groupby("block").mean()
    return float(per_block.mean())


def conf_gens(v, c, arm):
    cc = conf(v)[f"cohort{c}"]
    return mean([cc["per_block"][b]["trigger_level"][arm]["repair_cost"]["generation_calls"] / cc["triggers"] for b in ("1", "2", "3")])


ABL_ARM = {"Append two": "Q_NOLINK", "Title only": "LINK_ONLY", "LER": "LER_k2"}


def trig(v, c, pol, m):
    return abl(v)[ABL_ARM[pol]][f"trigger_macro_{m}"] if c == "101" else conf_trigger(v, c, pol, m)


def gens(v, c, pol):
    return abl(v)[ABL_ARM[pol]]["cost_per_trigger"]["generation_calls"] if c == "101" else conf_gens(v, c, pol)


def ler_minus_arm(v, arm):
    """LER_k2 minus arm, trigger F1, as stored (its own paired bootstrap; not the negated arm-minus-reference CI)."""
    r = abl(v)[arm]["reference_minus_arm_trigger_f1"]
    return r["delta"], r["ci95"][0], r["ci95"][1]


def ds_tokens(v, arm, ds):
    t = pd.concat([e1_trans(v, c) for c in COH]); x = t[t.dataset == ds]
    return float(x[f"{arm}_prompt_tokens"].sum() / len(x))


def pooled_tokens(v, arm): return sum(e1_tok(v, c, arm) for c in COH) / sum(e1(v, c)["triggers"] for c in COH)
def tc(v, c, arm): return e1(v, c)["trigger_conditional"][arm]


def fp_row(v, contrast, m="e2e_macro_f1"):
    d = fp_con(v); r = d[(d.family.str.startswith("A:")) & (d.contrast == contrast) & (d.metric == m)]
    assert len(r) == 1, (contrast, m, len(r)); return r.iloc[0]


def ex_row(v, scope, pop, contrast, m="f1"):
    d = excl(v); r = d[(d.scope == scope) & (d.population == pop) & (d.contrast == contrast) & (d.metric == m)]
    assert len(r) == 1, (scope, pop, contrast, m, len(r)); return r.iloc[0]


def s17_row(v, pop):
    d = s17(v); r = d[(d.population == pop) & (d.contrast == "LER - Baseline") & (d.penalty == 2.0)]
    assert len(r) == 1; return r.iloc[0]


def retention(bb, ler, pool): return 100 * (mean(ler) - mean(bb)) / (mean(pool) - mean(bb))


# ---------------------------------------------------------------- item registry
ITEMS: list[dict] = []


def add(loc, row, col, printed, fn, dec, dep=True, src="", note="", kind="value"):
    """printed: manuscript text (None if not printed); fn(v) -> unrounded value; dec: decimals as printed
    (or 'int', 'pct1', 'pct2', 'pct3'); dep: depends on answer references."""
    ITEMS.append(dict(loc=loc, row=row, col=col, printed=printed, fn=fn, dec=dec, dep=dep, src=src, note=note, kind=kind))


def fmt(x, dec):
    if x is None: return ""
    if dec == "int": return f"{x:,.0f}"
    if isinstance(dec, str) and dec.startswith("pct"): return f"{x:.{int(dec[3:])}f}"
    return f"{x:+.{-dec}f}" if dec < 0 else f"{x:.{dec}f}"


def num(s: str) -> float: return float(s.replace(",", "").replace("+", ""))


def same_display(a: float, printed: str, dec) -> bool:
    """The unrounded value, rounded to the printed precision, equals the printed number (-0.0000 == 0.0000)."""
    d = 0 if dec == "int" else int(dec[3:]) if isinstance(dec, str) else abs(dec)
    return float(f"{a:.{d}f}") == num(printed)


# ---------------------------------------------------------------- tab:setup-data (no answer scoring)
for ds, vals in {"HotpotQA": ("1,500", "20.26 ± 7.01", "1,388.9 ± 371.1", "10", "2.00 ± 0.00"),
                 "2WikiMultihopQA": ("1,500", "16.78 ± 4.33", "968.8 ± 420.2", "10", "2.44 ± 0.83"),
                 "MuSiQue-Ans": ("1,500", "21.80 ± 7.42", "2,452.0 ± 556.3", "20", "2.70 ± 0.75")}.items():
    for col, p in zip(("Questions", "Query tokens", "Full-pool tokens", "Pool", "Support passages"), vals):
        add("tab:setup-data", ds, col, p, None, "text", dep=False, src="dataset statistics (no answer scoring)",
            note="UNCHANGED BY CONSTRUCTION: does not use answer references; not recomputed here", kind="carried")

# ---------------------------------------------------------------- tab:main
P_MAIN = {"101": ("0.5098", "0.6219", "+0.1121", "+0.0971", "+0.1277", "0.4173", "0.5187", "+0.1013", "+0.0867", "+0.1167"),
          "102": ("0.4936", "0.6189", "+0.1253", "+0.1099", "+0.1413", "0.4060", "0.5173", "+0.1113", "+0.0967", "+0.1267"),
          "103": ("0.5065", "0.6394", "+0.1330", "+0.1169", "+0.1494", "0.4213", "0.5393", "+0.1180", "+0.1027", "+0.1340")}
S_E1 = "outputs/{v}/E1/cohort{c}/scores.json"
for i, c in enumerate(COH, 1):
    p = P_MAIN[c]
    for j, m in enumerate(("f1", "em")):
        q = p[5 * j:5 * j + 5]; M = "F1" if m == "f1" else "EM"
        add("tab:main", f"Cohort {i}", f"{M} RAG baseline", q[0], lambda v, c=c, m=m: e1_score(v, c, "BACKBONE", m), 4, src=S_E1.format(v="{v}", c=c) + " end_to_end/BACKBONE/project")
        add("tab:main", f"Cohort {i}", f"{M} LER", q[1], lambda v, c=c, m=m: e1_score(v, c, "LER", m), 4, src=S_E1.format(v="{v}", c=c) + " end_to_end/LER/project")
        add("tab:main", f"Cohort {i}", f"{M} gain", q[2], lambda v, c=c, m=m: e1_con(v, c, "LER_minus_BACKBONE", m)["delta"], -4, src=S_E1.format(v="{v}", c=c) + f" contrasts/LER_minus_BACKBONE/project/{m}")
        add("tab:main", f"Cohort {i}", f"{M} gain 95% CI low", q[3], lambda v, c=c, m=m: e1_con(v, c, "LER_minus_BACKBONE", m)["ci95"][0], -4, src="same, ci95")
        add("tab:main", f"Cohort {i}", f"{M} gain 95% CI high", q[4], lambda v, c=c, m=m: e1_con(v, c, "LER_minus_BACKBONE", m)["ci95"][1], -4, src="same, ci95")
for m, (pb, pbs, pl, pls, pg, pgs) in {"f1": ("0.5033", "0.0086", "0.6268", "0.0111", "+0.1235", "0.0106"),
                                       "em": ("0.4149", "0.0080", "0.5251", "0.0123", "+0.1102", "0.0084")}.items():
    M = "F1" if m == "f1" else "EM"
    add("tab:main", "Mean ± SD", f"{M} RAG baseline mean", pb, lambda v, m=m: mean([e1_score(v, c, "BACKBONE", m) for c in COH]), 4, src="mean over cohorts")
    add("tab:main", "Mean ± SD", f"{M} RAG baseline sample SD", pbs, lambda v, m=m: sd([e1_score(v, c, "BACKBONE", m) for c in COH]), 4, src="sample SD (n-1) over cohorts")
    add("tab:main", "Mean ± SD", f"{M} LER mean", pl, lambda v, m=m: mean([e1_score(v, c, "LER", m) for c in COH]), 4, src="mean over cohorts")
    add("tab:main", "Mean ± SD", f"{M} LER sample SD", pls, lambda v, m=m: sd([e1_score(v, c, "LER", m) for c in COH]), 4, src="sample SD (n-1) over cohorts")
    add("tab:main", "Mean ± SD", f"{M} gain mean", pg, lambda v, m=m: mean([e1_con(v, c, "LER_minus_BACKBONE", m)["delta"] for c in COH]), -4, src="mean of cohort gains")
    add("tab:main", "Mean ± SD", f"{M} gain sample SD", pgs, lambda v, m=m: sd([e1_con(v, c, "LER_minus_BACKBONE", m)["delta"] for c in COH]), 4, src="sample SD (n-1) of cohort gains")

# ---------------------------------------------------------------- tab:perdataset
P_DS = {"hotpotqa": ("0.6858", "0.0173", "0.7444", "0.0125", "+0.0585", "0.0050", "0.5580", "0.0211", "0.6013", "0.0180", "+0.0433", "0.0042"),
        "2wiki": ("0.4850", "0.0114", "0.7074", "0.0373", "+0.2224", "0.0370", "0.4167", "0.0099", "0.6267", "0.0391", "+0.2100", "0.0308"),
        "musique": ("0.3391", "0.0142", "0.4285", "0.0166", "+0.0895", "0.0069", "0.2700", "0.0120", "0.3473", "0.0197", "+0.0773", "0.0101")}
for ds, p in P_DS.items():
    for j, m in enumerate(("f1", "em")):
        q = p[6 * j:6 * j + 6]; M = "F1" if m == "f1" else "EM"
        bb = lambda v, ds=ds, m=m: [e1_score(v, c, "BACKBONE", m, ds) for c in COH]
        lr = lambda v, ds=ds, m=m: [e1_score(v, c, "LER", m, ds) for c in COH]
        gn = lambda v, bb=bb, lr=lr: [b - a for a, b in zip(bb(v), lr(v))]
        src = "outputs/{v}/E1/cohort*/scores.json end_to_end/*/project/per_dataset_" + m
        add("tab:perdataset", DSN[ds], f"{M} RAG baseline mean", q[0], lambda v, f=bb: mean(f(v)), 4, src=src)
        add("tab:perdataset", DSN[ds], f"{M} RAG baseline sample SD", q[1], lambda v, f=bb: sd(f(v)), 4, src=src)
        add("tab:perdataset", DSN[ds], f"{M} LER mean", q[2], lambda v, f=lr: mean(f(v)), 4, src=src)
        add("tab:perdataset", DSN[ds], f"{M} LER sample SD", q[3], lambda v, f=lr: sd(f(v)), 4, src=src)
        add("tab:perdataset", DSN[ds], f"{M} gain mean", q[4], lambda v, f=gn: mean(f(v)), -4, src=src)
        add("tab:perdataset", DSN[ds], f"{M} gain sample SD", q[5], lambda v, f=gn: sd(f(v)), 4, src=src)

# ---------------------------------------------------------------- tab:conditional-expansion
P_FP = {"Append two": ("0.5829", "0.4813", "0.5700", "0.4707", "0.5837", "0.4893", "0.5789", "0.0077", "0.4804", "0.0094"),
        "Append four": ("0.6147", "0.5133", "0.6136", "0.5133", "0.6180", "0.5200", "0.6154", "0.0023", "0.5156", "0.0038"),
        "Title only": ("0.6092", "0.5047", "0.6013", "0.5013", "0.6149", "0.5167", "0.6084", "0.0068", "0.5076", "0.0081"),
        "LER": ("0.6223", "0.5193", "0.6161", "0.5133", "0.6344", "0.5353", "0.6243", "0.0093", "0.5227", "0.0114")}
S_FP = "outputs/{v}/E2/four_policy/analysis/across_cohort_summary.csv"
for pol, p in P_FP.items():
    for i in (1, 2, 3):
        add("tab:conditional-expansion", pol, f"Cohort {i} F1", p[2 * i - 2], lambda v, pol=pol, i=i: fp_sum(v).loc[pol, f"cohort{i}_f1"], 4, src=S_FP)
        add("tab:conditional-expansion", pol, f"Cohort {i} EM", p[2 * i - 1], lambda v, pol=pol, i=i: fp_sum(v).loc[pol, f"cohort{i}_em"], 4, src=S_FP)
    add("tab:conditional-expansion", pol, "Mean F1", p[6], lambda v, pol=pol: fp_sum(v).loc[pol, "mean_f1"], 4, src=S_FP)
    add("tab:conditional-expansion", pol, "F1 sample SD", p[7], lambda v, pol=pol: fp_sum(v).loc[pol, "sd_f1_ddof1_across_cohorts"], 4, src=S_FP)
    add("tab:conditional-expansion", pol, "Mean EM", p[8], lambda v, pol=pol: fp_sum(v).loc[pol, "mean_em"], 4, src=S_FP)
    add("tab:conditional-expansion", pol, "EM sample SD", p[9], lambda v, pol=pol: fp_sum(v).loc[pol, "sd_em_ddof1_across_cohorts"], 4, src=S_FP)

# ---------------------------------------------------------------- tab:ablation
P_AB = {"101": ("0.2751", "0.3779", "0.4147", "0.2233", "0.3150", "0.3359", "1.74", "1.66", "1.62"),
        "102": ("0.2528", "0.3555", "0.3996", "0.2062", "0.3022", "0.3416", "1.71", "1.63", "1.57"),
        "103": ("0.2749", "0.3657", "0.4311", "0.2325", "0.3195", "0.3765", "1.72", "1.62", "1.55")}
POLS = ("Append two", "Title only", "LER")
for i, c in enumerate(COH, 1):
    n = {"101": 473, "102": 496, "103": 493}[c]
    src = ("outputs/{v}/E5/ablations_c101/scores_arms.json arms/{Q_NOLINK,LINK_ONLY,LER_k2}" if c == "101" else
           "outputs/{v}/E7/review_closure_v1/confirm/confirmation_scores.csv (three-block mean of dataset-macro trigger means)")
    for k, pol in enumerate(POLS):
        add("tab:ablation", f"Cohort {i} ({n})", f"Trigger F1 {pol}", P_AB[c][k], lambda v, c=c, pol=pol: trig(v, c, pol, "f1"), 4, src=src)
        add("tab:ablation", f"Cohort {i} ({n})", f"Trigger EM {pol}", P_AB[c][3 + k], lambda v, c=c, pol=pol: trig(v, c, pol, "em"), 4, src=src)
        add("tab:ablation", f"Cohort {i} ({n})", f"Generations {pol}", P_AB[c][6 + k], lambda v, c=c, pol=pol: gens(v, c, pol), 2, dep=False,
            src=src.replace("confirmation_scores.csv (three-block mean of dataset-macro trigger means)", "confirmation_comparison.json per_block/trigger_level/repair_cost"))
P_ABM = {"Append two": ("0.2676", "0.0128", "0.2207", "0.0133", "1.72", "0.01"), "Title only": ("0.3664", "0.0112", "0.3122", "0.0090", "1.63", "0.02"),
         "LER": ("0.4151", "0.0158", "0.3513", "0.0220", "1.58", "0.04")}
for pol, p in P_ABM.items():
    add("tab:ablation", "Mean ± SD", f"Trigger F1 {pol} mean", p[0], lambda v, pol=pol: mean([trig(v, c, pol, "f1") for c in COH]), 4, src="mean over cohorts")
    add("tab:ablation", "Mean ± SD", f"Trigger F1 {pol} sample SD", p[1], lambda v, pol=pol: sd([trig(v, c, pol, "f1") for c in COH]), 4, src="sample SD (n-1)")
    add("tab:ablation", "Mean ± SD", f"Trigger EM {pol} mean", p[2], lambda v, pol=pol: mean([trig(v, c, pol, "em") for c in COH]), 4, src="mean over cohorts")
    add("tab:ablation", "Mean ± SD", f"Trigger EM {pol} sample SD", p[3], lambda v, pol=pol: sd([trig(v, c, pol, "em") for c in COH]), 4, src="sample SD (n-1)")
    add("tab:ablation", "Mean ± SD", f"Generations {pol} mean", p[4], lambda v, pol=pol: mean([gens(v, c, pol) for c in COH]), 2, dep=False, src="mean over cohorts")
    add("tab:ablation", "Mean ± SD", f"Generations {pol} sample SD", p[5], lambda v, pol=pol: sd([gens(v, c, pol) for c in COH]), 2, dep=False, src="sample SD (n-1)")
P_ABC = {("Append two", "101"): ("+0.1396", "0.0974", "0.1828"), ("Append two", "102"): ("+0.1468", "0.1088", "0.1856"), ("Append two", "103"): ("+0.1563", "0.1160", "0.1968"),
         ("Title only", "101"): ("+0.0368", "-0.0016", "0.0758"), ("Title only", "102"): ("+0.0441", "0.0115", "0.0782"), ("Title only", "103"): ("+0.0655", "0.0293", "0.1035")}
CK = {"Append two": "C1 LER minus Append two (primary)", "Title only": "C2 LER minus Title only"}


def ab_ci(v, pol, c):
    if c == "101": return ler_minus_arm(v, ABL_ARM[pol])
    x = conf(v)[f"cohort{c}"]["block_averaged"][CK[pol]]["block_averaged_trigger_f1"]; return x["delta"], x["ci95"][0], x["ci95"][1]


for (pol, c), p in P_ABC.items():
    i = COH.index(c) + 1
    src = ("outputs/{v}/E5/ablations_c101/scores_arms.json arms/%s/reference_minus_arm_trigger_f1" % ABL_ARM[pol] if c == "101" else
           "outputs/{v}/E7/review_closure_v1/confirm/confirmation_comparison.json block_averaged/%s/block_averaged_trigger_f1" % CK[pol])
    add("tab:ablation", f"LER minus {pol}", f"Cohort {i} trigger F1 gain", p[0], lambda v, pol=pol, c=c: ab_ci(v, pol, c)[0], -4, src=src)
    add("tab:ablation", f"LER minus {pol}", f"Cohort {i} 95% CI low", p[1], lambda v, pol=pol, c=c: ab_ci(v, pol, c)[1], -4, src=src)
    add("tab:ablation", f"LER minus {pol}", f"Cohort {i} 95% CI high", p[2], lambda v, pol=pol, c=c: ab_ci(v, pol, c)[2], -4, src=src)


def mech(v, key): return sum(e1(v, c)["mechanism_selection_level"][key]["all_missing_gold_added"] for c in COH)


add("tab:ablation", "Annotated-support completion", "Append two complete", "343", lambda v: mech(v, "question_only/no_link"), "int", dep=False,
    src="outputs/{v}/E1/cohort*/scores.json mechanism_selection_level/question_only/no_link/all_missing_gold_added (sum)", note="selection-level; no answer references")
add("tab:ablation", "Annotated-support completion", "Append two complete (%)", "32.5", lambda v: 100 * mech(v, "question_only/no_link") / 1056, "pct1", dep=False, src="/ 1,056 Class B")
def verified(cell, v):
    """Value re-derived by tab_ablation_B/verify_tab_ablation_B.py from the recorded selections (run that first)."""
    r_ = {x["cell"]: x for x in csv.DictReader(open(HERE / "tab_ablation_B/tab_ablation_B_values.csv"))}[cell]
    USED.add(HERE / "tab_ablation_B/tab_ablation_B_values.csv"); return float(r_["A_recomputed" if v == "A" else "B_unrounded"])


add("tab:ablation", "Annotated-support completion", "Title only complete", "532", lambda v: verified("Annotated-support completion | Title only | count", v), "int", dep=False,
    src="re-derived from LINK_ONLY e0 + added passages (FULL_V2/ablations_c101, review_closure_v1/confirm block 1) over class-B triggers; tab_ablation_B/",
    note="selection-level; no answer references")
add("tab:ablation", "Annotated-support completion", "Title only complete (%)", "50.4", lambda v: verified("Annotated-support completion | Title only | %", v), "pct1", dep=False, src="/ 1,056 Class B")
add("tab:ablation", "Annotated-support completion", "LER complete", "646", lambda v: mech(v, "conditioned/link (LER)"), "int", dep=False,
    src="outputs/{v}/E1/cohort*/scores.json mechanism_selection_level/conditioned/link (LER)/all_missing_gold_added (sum)", note="selection-level; no answer references")
add("tab:ablation", "Annotated-support completion", "LER complete (%)", "61.2", lambda v: 100 * mech(v, "conditioned/link (LER)") / 1056, "pct1", dep=False, src="/ 1,056 Class B")

# ---------------------------------------------------------------- tab:component-ablation, tab:reader-controls, tab:budget-ablation
S_AB = "outputs/{v}/E5/ablations_c101/scores_arms.json arms/%s"
for loc, rows in {"tab:component-ablation": [("Question-only + title", "Q_LINK", "0.3745", "0.3180", "1.64"), ("Conditioned, no title", "COND_NOLINK", "0.3536", "0.2892", "1.68"),
                                             ("Seeded random k=2", "RANDOM", "0.2062", "0.1607", "1.82"), ("LER (k=2)", "LER_k2", "0.4147", "0.3359", "1.62")],
                  "tab:reader-controls": [("Legacy reader contract", "LEGACY", "0.3084", "0.2604", "1.66"), ("Binary verification", "VERIFY", "0.2197", "0.1737", "2.03"),
                                          ("Re-read only", "STAGE1", "0.1299", "0.0972", "1.88"), ("k=2, no retry", "NORETRY", "0.3877", "0.3292", "1.00"),
                                          ("k=4, no retry", "LER_k4_noretry", "0.3859", "0.3165", "1.00"), ("LER (k=2)", "LER_k2", "0.4147", "0.3359", "1.62")]}.items():
    for name, arm, pf, pe, pg in rows:
        add(loc, name, "Trigger F1", pf, lambda v, arm=arm: abl(v)[arm]["trigger_macro_f1"], 4, src=S_AB % arm)
        add(loc, name, "Trigger EM", pe, lambda v, arm=arm: abl(v)[arm]["trigger_macro_em"], 4, src=S_AB % arm)
        add(loc, name, "Generations per abstention", pg, lambda v, arm=arm: abl(v)[arm]["cost_per_trigger"]["generation_calls"], 2, dep=False, src=S_AB % arm + "/cost_per_trigger")
for loc, rows in {"tab:component-ablation": [("Question-only + title", "Q_LINK", "+0.0402", "0.0086", "0.0741"), ("Conditioned, no title", "COND_NOLINK", "+0.0611", "0.0311", "0.0918")],
                  "tab:reader-controls": [("k=2, no retry", "NORETRY", "+0.0270", "0.0020", "0.0529"), ("k=4, no retry", "LER_k4_noretry", "+0.0288", "0.0006", "0.0586")]}.items():
    for name, arm, pd_, plo, phi in rows:
        s = S_AB % arm + "/reference_minus_arm_trigger_f1 (LER minus variant)"
        add(loc, f"LER minus {name}", "F1 difference", pd_, lambda v, arm=arm: ler_minus_arm(v, arm)[0], -4, src=s)
        add(loc, f"LER minus {name}", "95% CI low", plo, lambda v, arm=arm: ler_minus_arm(v, arm)[1], -4, src=s)
        add(loc, f"LER minus {name}", "95% CI high", phi, lambda v, arm=arm: ler_minus_arm(v, arm)[2], -4, src=s)
for name, arm, pf, pe, pt in [("k=1", "LER_k1", "0.3186", "0.2630", "1,532"), ("k=2 (LER)", "LER_k2", "0.4147", "0.3359", "1,633"), ("k=3", "LER_k3", "0.4274", "0.3606", "1,770"),
                              ("k=4", "LER_k4", "0.4453", "0.3728", "1,915"), ("Adaptive k (1-4)", "K_ADAPTIVE", "0.3339", "0.2795", "1,535"),
                              ("Gold-prioritized k=2", "ORACLE", "0.4711", "0.4042", "1,559")]:
    add("tab:budget-ablation", name, "Trigger F1", pf, lambda v, arm=arm: abl(v)[arm]["trigger_macro_f1"], 4, src=S_AB % arm)
    add("tab:budget-ablation", name, "Trigger EM", pe, lambda v, arm=arm: abl(v)[arm]["trigger_macro_em"], 4, src=S_AB % arm)
    add("tab:budget-ablation", name, "Prompt tokens per trigger", pt, lambda v, arm=arm: abl(v)[arm]["cost_per_trigger"]["prompt_tokens"], "int", dep=False, src=S_AB % arm + "/cost_per_trigger")
for name, arm, pd_, plo, phi in [("k=3", "LER_k3", "-0.0127", "-0.0444", "+0.0199"), ("k=4", "LER_k4", "-0.0306", "-0.0592", "-0.0023")]:
    s = S_AB % arm + "/reference_minus_arm_trigger_f1 (LER k=2 minus budget)"
    add("tab:budget-ablation", f"LER (k=2) minus {name}", "F1 difference", pd_, lambda v, arm=arm: ler_minus_arm(v, arm)[0], -4, src=s)
    add("tab:budget-ablation", f"LER (k=2) minus {name}", "95% CI low", plo, lambda v, arm=arm: ler_minus_arm(v, arm)[1], -4, src=s)
    add("tab:budget-ablation", f"LER (k=2) minus {name}", "95% CI high", phi, lambda v, arm=arm: ler_minus_arm(v, arm)[2], -4, src=s)

# ---------------------------------------------------------------- tab:cost
P_COST = {"101": ("0.6219", "0.6342", "0.5187", "0.5280", "90.1", "1,633", "3,321", "50.8"),
          "102": ("0.6189", "0.6364", "0.5173", "0.5313", "87.8", "1,591", "3,146", "49.4"),
          "103": ("0.6394", "0.6513", "0.5393", "0.5533", "91.8", "1,565", "3,225", "51.5")}
for i, c in enumerate(COH, 1):
    p = P_COST[c]; n = {"101": 473, "102": 496, "103": 493}[c]; r = f"Cohort {i} ({n})"; s = S_E1.format(v="{v}", c=c)
    add("tab:cost", r, "F1 LER", p[0], lambda v, c=c: e1_score(v, c, "LER", "f1"), 4, src=s)
    add("tab:cost", r, "F1 Whole pool", p[1], lambda v, c=c: e1_score(v, c, "POOL", "f1"), 4, src=s)
    add("tab:cost", r, "EM LER", p[2], lambda v, c=c: e1_score(v, c, "LER", "em"), 4, src=s)
    add("tab:cost", r, "EM Whole pool", p[3], lambda v, c=c: e1_score(v, c, "POOL", "em"), 4, src=s)
    add("tab:cost", r, "F1 gain retained (%)", p[4], lambda v, c=c: retention([e1_score(v, c, "BACKBONE", "f1")], [e1_score(v, c, "LER", "f1")], [e1_score(v, c, "POOL", "f1")]), "pct1", src=s + " (LER-RAG)/(POOL-RAG)")
    add("tab:cost", r, "Prompt tokens LER", p[5], lambda v, c=c: e1_tok(v, c, "LER_MATCHED") / e1(v, c)["triggers"], "int", dep=False, src=s + " costs/per_arm_on_triggers")
    add("tab:cost", r, "Prompt tokens Whole pool", p[6], lambda v, c=c: e1_tok(v, c, "POOL_MATCHED") / e1(v, c)["triggers"], "int", dep=False, src=s + " costs/per_arm_on_triggers")
    add("tab:cost", r, "Prompt saving (%)", p[7], lambda v, c=c: 100 * (1 - e1_tok(v, c, "LER_MATCHED") / e1_tok(v, c, "POOL_MATCHED")), "pct1", dep=False, src=s)
for col, arm, m, pm, ps in [("F1 LER", "LER", "f1", "0.6268", "0.01"), ("F1 Whole pool", "POOL", "f1", "0.6406", "0.01"), ("EM LER", "LER", "em", "0.5251", "0.01"), ("EM Whole pool", "POOL", "em", "0.5376", "0.01")]:
    add("tab:cost", "Overall", col + " mean", pm, lambda v, arm=arm, m=m: mean([e1_score(v, c, arm, m) for c in COH]), 4, src="mean over cohorts")
    add("tab:cost", "Overall", col + " sample SD", ps, lambda v, arm=arm, m=m: sd([e1_score(v, c, arm, m) for c in COH]), 2, src="sample SD (n-1); printed to 2 decimals",
        note="unrounded SD in the B column")
add("tab:cost", "Overall", "F1 gain retained (%)", "89.9", lambda v: retention(*[[e1_score(v, c, a, "f1") for c in COH] for a in ("BACKBONE", "LER", "POOL")]), "pct1",
    src="(mean LER - mean RAG)/(mean POOL - mean RAG)", note="ratio of mean gains; the mean of cohort ratios is also reported in build_record.json")
add("tab:cost", "Overall", "Prompt tokens LER", "1,596", lambda v: pooled_tokens(v, "LER_MATCHED"), "int", dep=False, src="pooled over 1,462 triggers")
add("tab:cost", "Overall", "Prompt tokens Whole pool", "3,229", lambda v: pooled_tokens(v, "POOL_MATCHED"), "int", dep=False, src="pooled over 1,462 triggers")
add("tab:cost", "Overall", "Prompt saving (%)", "50.6", lambda v: 100 * (1 - pooled_tokens(v, "LER_MATCHED") / pooled_tokens(v, "POOL_MATCHED")), "pct1", dep=False, src="pooled")
for pol, arm, pr, pe, pep, pp, ppp, pz, pzp in [("LER", "LER_MATCHED", "658", "496", "75.4", "98", "14.9", "64", "9.7"),
                                                ("Whole pool", "POOL_MATCHED", "747", "552", "73.9", "107", "14.3", "88", "11.8")]:
    s = "outputs/{v}/E1/cohort*/scores.json trigger_conditional/%s (summed over cohorts)" % arm
    tot = lambda v, arm=arm, k="admitted": sum(tc(v, c, arm)[k] for c in COH)
    add("tab:cost", f"Outcomes: {pol}", "Returned answers", pr, lambda v, f=tot: f(v), "int", dep=False, src=s)
    for k, col, pc, pcp in [("exact", "Benchmark-exact", pe, pep), ("partial", "Partial overlap", pp, ppp), ("zero_f1", "Zero overlap", pz, pzp)]:
        add("tab:cost", f"Outcomes: {pol}", col, pc, lambda v, f=tot, k=k: f(v, k=k), "int", src=s)
        add("tab:cost", f"Outcomes: {pol}", col + " (%)", pcp, lambda v, f=tot, k=k: 100 * f(v, k=k) / f(v), "pct1", src=s + " / returned answers")

# ---------------------------------------------------------------- tab:cost-datasets
P_CD = {"hotpotqa": ("0.7444", "0.01", "0.7440", "0.02", "0.6013", "0.02", "0.6000", "0.02", "100.6", "1,409", "2,264", "37.7"),
        "2wiki": ("0.7074", "0.04", "0.7176", "0.04", "0.6267", "0.04", "0.6367", "0.04", "95.6", "1,320", "1,701", "22.4"),
        "musique": ("0.4285", "0.02", "0.4603", "0.02", "0.3473", "0.02", "0.3760", "0.01", "73.8", "1,859", "4,669", "60.2")}
for ds, p in P_CD.items():
    s = "outputs/{v}/E1/cohort*/scores.json end_to_end/*/project/per_dataset_*"
    k = 0
    for m in ("f1", "em"):
        for arm, an in (("LER", "LER"), ("POOL", "Whole pool")):
            M = "F1" if m == "f1" else "EM"
            vals = lambda v, ds=ds, arm=arm, m=m: [e1_score(v, c, arm, m, ds) for c in COH]
            add("tab:cost-datasets", DSN[ds], f"{M} {an} mean", p[k], lambda v, f=vals: mean(f(v)), 4, src=s)
            add("tab:cost-datasets", DSN[ds], f"{M} {an} sample SD", p[k + 1], lambda v, f=vals: sd(f(v)), 2, src=s + "; printed to 2 decimals", note="unrounded SD in the B column")
            k += 2
    add("tab:cost-datasets", DSN[ds], "F1 gain retained (%)", p[8], lambda v, ds=ds: retention(*[[e1_score(v, c, a, "f1", ds) for c in COH] for a in ("BACKBONE", "LER", "POOL")]), "pct1",
        src=s + " (mean LER - mean RAG)/(mean POOL - mean RAG)")
    st = "outputs/{v}/E1/cohort*/evidence_transitions.csv *_prompt_tokens, pooled per dataset"
    add("tab:cost-datasets", DSN[ds], "Prompt tokens LER", p[9], lambda v, ds=ds: ds_tokens(v, "LER_MATCHED", ds), "int", dep=False, src=st)
    add("tab:cost-datasets", DSN[ds], "Prompt tokens Whole pool", p[10], lambda v, ds=ds: ds_tokens(v, "POOL_MATCHED", ds), "int", dep=False, src=st)
    add("tab:cost-datasets", DSN[ds], "Prompt saving (%)", p[11], lambda v, ds=ds: 100 * (1 - ds_tokens(v, "LER_MATCHED", ds) / ds_tokens(v, "POOL_MATCHED", ds)), "pct1", dep=False, src=st)
add("tab:cost-datasets", "Overall", "(all columns)", None, lambda v: None, 4, src="identical to tab:cost Overall row", kind="ref")

# ---------------------------------------------------------------- tab:baselines
SYS = [("IRCoT", "ircot", "0.5943", "0.5033", "4,590", "3.80", "17.17", "+0.0116", "-0.0177", "+0.0410"),
       ("Adaptive-RAG-style", "adaptive_rag", "0.5735", "0.4800", "3,970", "3.87", "16.34", "+0.0323", "+0.0031", "+0.0627"),
       ("Search-o1", "search_o1", "0.6098", "0.4767", "7,829", "5.31", "8.42", "-0.0040", "-0.0499", "+0.0418"),
       ("THOR", "thor", "0.5420", "0.4533", "39,957", "31.02", "153.68", "+0.0639", "+0.0157", "+0.1138"),
       ("LER", "ours", "0.6058", "0.5000", "2,474", "1.78", "8.80", None, None, None)]
S4 = "outputs/{v}/E5/e4/ircot/scores_e4.json %s"
for name, k, pf, pe, pt, pc, ps, pd_, plo, phi in SYS:
    add("tab:baselines", name, "F1", pf, lambda v, k=k: e4(v)[k]["end_to_end"]["project"]["macro_f1"], 4, src=S4 % (k + "/end_to_end/project"))
    add("tab:baselines", name, "EM", pe, lambda v, k=k: e4(v)[k]["end_to_end"]["project"]["macro_em"], 4, src=S4 % (k + "/end_to_end/project"))
    add("tab:baselines", name, "Total tokens", pt, lambda v, k=k: e4(v)[k]["per_question"]["total_tokens"], "int", dep=False, src=S4 % (k + "/per_question"))
    add("tab:baselines", name, "LLM calls", pc, lambda v, k=k: e4(v)[k]["per_question"]["generation_calls"], 2, dep=False, src=S4 % (k + "/per_question"))
    add("tab:baselines", name, "Recorded time (s)", ps, lambda v, k=k: e4(v)[k]["per_question"]["summed_request_latency_s"], 2, dep=False, src=S4 % (k + "/per_question"))
    if pd_:
        s = S4 % (k + "/ours_minus_this_f1")
        add("tab:baselines", f"LER minus {name}", "F1 difference", pd_, lambda v, k=k: e4(v)[k]["ours_minus_this_f1"]["delta"], -4, src=s)
        add("tab:baselines", f"LER minus {name}", "95% CI low", plo, lambda v, k=k: e4(v)[k]["ours_minus_this_f1"]["ci95"][0], -4, src=s)
        add("tab:baselines", f"LER minus {name}", "95% CI high", phi, lambda v, k=k: e4(v)[k]["ours_minus_this_f1"]["ci95"][1], -4, src=s)

# ---------------------------------------------------------------- tab:generalization
for r, c in (("Gemma 4 E4B (cohort 3)", "103"), ("Closed pool (cohort 1)", "101")):
    for col, arm, m, pv in [("F1 RAG", "BACKBONE", "f1", P_MAIN[c][0]), ("F1 LER", "LER", "f1", P_MAIN[c][1]), ("EM RAG", "BACKBONE", "em", P_MAIN[c][5]), ("EM LER", "LER", "em", P_MAIN[c][6])]:
        add("tab:generalization", r, col, pv, lambda v, c=c, arm=arm, m=m: e1_score(v, c, arm, m), 4, src=S_E1.format(v="{v}", c=c) + " (same as tab:main)")
for col, k, m, pv in [("F1 RAG", "backbone_end_to_end", "f1", "0.5759"), ("F1 LER", "end_to_end", "f1", "0.6858"), ("EM RAG", "backbone_end_to_end", "em", "0.4847"), ("EM LER", "end_to_end", "em", "0.5847")]:
    add("tab:generalization", "Qwen3-30B-A3B (cohort 3)", col, pv, lambda v, k=k, m=m: qwen(v)[k]["project"][f"macro_{m}"], 4, src="outputs/{v}/E5/qwen_c103/ler/scores_compose_LER_k2.json " + k)
for P, pv in (("20", ("0.3782", "0.4129", "0.3133", "0.3407")), ("50", ("0.3802", "0.4331", "0.3147", "0.3547"))):
    for col, arm, m, x in zip(("F1 RAG", "F1 LER", "EM RAG", "EM LER"), ("BACKBONE", "LER", "BACKBONE", "LER"), ("f1", "f1", "em", "em"), pv):
        add("tab:generalization", f"Open, P={P} (cohort 1)", col, x, lambda v, P=P, arm=arm, m=m: av4(v, P)["end_to_end"][f"{arm}/project"][f"macro_{m}"], 4, src=f"outputs/{{v}}/E6/P{P}/scores.json end_to_end/{arm}/project")

# ---------------------------------------------------------------- tab:retrieval-diagnostics
def closed_tc(v, k): return tc(v, "101", "LER_MATCHED")[k]


add("tab:retrieval-diagnostics", "Initial abstentions", "Closed", "473", lambda v: e1(v, "101")["triggers"], "int", dep=False, src=S_E1.format(v="{v}", c="101"))
add("tab:retrieval-diagnostics", "Class C abstentions (%)", "Closed", "0.0", lambda v: 100 * e1(v, "101")["taxonomy_passage_level"].get("C", 0) / e1(v, "101")["triggers"], "pct1", dep=False, src=S_E1.format(v="{v}", c="101") + " taxonomy_passage_level")
add("tab:retrieval-diagnostics", "New admissions", "Closed", "192", lambda v: closed_tc(v, "admitted"), "int", dep=False, src=S_E1.format(v="{v}", c="101") + " trigger_conditional/LER_MATCHED")
add("tab:retrieval-diagnostics", "Zero-overlap (%)", "Closed", "7.8", lambda v: 100 * closed_tc(v, "zero_f1") / closed_tc(v, "admitted"), "pct1", src=S_E1.format(v="{v}", c="101") + " trigger_conditional/LER_MATCHED zero_f1/admitted")
for P, (pa, pc, pn, pz) in (("20", ("711", "79.9", "79", "26.6")), ("50", ("707", "67.6", "116", "21.6"))):
    s = f"outputs/{{v}}/E6/P{P}/scores.json"
    add("tab:retrieval-diagnostics", "Initial abstentions", f"P={P}", pa, lambda v, P=P: av4(v, P)["triggers"], "int", dep=False, src=s)
    add("tab:retrieval-diagnostics", "Class C abstentions (%)", f"P={P}", pc, lambda v, P=P: 100 * av4(v, P)["taxonomy"]["C"] / av4(v, P)["triggers"], "pct1", dep=False, src=s + " taxonomy")
    add("tab:retrieval-diagnostics", "New admissions", f"P={P}", pn, lambda v, P=P: av4(v, P)["trigger_conditional"]["admitted"], "int", dep=False, src=s + " trigger_conditional")
    add("tab:retrieval-diagnostics", "Zero-overlap (%)", f"P={P}", pz, lambda v, P=P: 100 * av4(v, P)["trigger_conditional"]["zero_f1"] / av4(v, P)["trigger_conditional"]["admitted"], "pct1", src=s + " trigger_conditional zero_f1/admitted")


# ---------------------------------------------------------------- in-text numbers (values; claims are in CLAIMS below)
def T(line, what, printed, fn, dec, dep=True, src="", note=""):
    add(f"text L{line}", what, "", printed, fn, dec, dep=dep, src=src, note=note)


mb = lambda v, m: mean([e1_score(v, c, "BACKBONE", m) for c in COH])
ml = lambda v, m: mean([e1_score(v, c, "LER", m) for c in COH])
mp = lambda v, m: mean([e1_score(v, c, "POOL", m) for c in COH])
for line in (59, 1141):
    T(line, "Mean macro F1, RAG baseline", "0.5033", lambda v: mb(v, "f1"), 4, src="= tab:main")
    T(line, "Mean macro F1, LER", "0.6268", lambda v: ml(v, "f1"), 4, src="= tab:main")
for line in (59, 123, 1142, 2330):
    T(line, "Relative F1 gain over RAG baseline (%)", "24.5", lambda v: 100 * (ml(v, "f1") - mb(v, "f1")) / mb(v, "f1"), "pct1", src="mean gain / mean RAG")
for line in (1140, 2329):
    T(line, "Mean F1 gain over RAG baseline", "0.1235", lambda v: ml(v, "f1") - mb(v, "f1"), 4, src="= tab:main")
T(1142, "Mean EM, RAG baseline", "0.4149", lambda v: mb(v, "em"), 4, src="= tab:main")
T(1142, "Mean EM, LER", "0.5251", lambda v: ml(v, "em"), 4, src="= tab:main")
T(1143, "Mean EM gain", "0.1102", lambda v: ml(v, "em") - mb(v, "em"), 4, src="= tab:main")
T(1143, "Relative EM gain (%)", "26.6", lambda v: 100 * (ml(v, "em") - mb(v, "em")) / mb(v, "em"), "pct1")
T(1147, "New answers admitted", "658", lambda v: sum(tc(v, c, "LER_MATCHED")["admitted"] for c in COH), "int", dep=False, src="trigger_conditional/LER_MATCHED admitted")
T(1148, "Admitted share of initial abstentions (%)", "45.0", lambda v: 100 * sum(tc(v, c, "LER_MATCHED")["admitted"] for c in COH) / 1462, "pct1", dep=False)
T(1148, "Benchmark-exact among admitted", "496", lambda v: sum(tc(v, c, "LER_MATCHED")["exact"] for c in COH), "int", src="trigger_conditional/LER_MATCHED exact")
T(1149, "Existing answers preserved", "3,038", lambda v: sum(1500 - e1(v, c)["triggers"] for c in COH), "int", dep=False, src="4,500 - 1,462")
for cls, pa, pn, pe, line in (("A", "143", "406", "83", 1151), ("B", "515", "1,056", "413", 1152)):
    ob = lambda v, cls=cls, k="answered": sum(e1(v, c)["outcome_by_class"][f"LER_MATCHED|{cls}"][k] for c in COH)
    T(line, f"Class {cls} abstentions", pn, lambda v, f=ob: f(v, k="n"), "int", dep=False, src="outcome_by_class")
    T(line, f"Class {cls} admitted", pa, lambda v, f=ob: f(v), "int", dep=False, src="outcome_by_class")
    T(1152, f"Class {cls} benchmark-exact", pe, lambda v, f=ob: f(v, k="exact"), "int", src="outcome_by_class exact")
T(1159, "2Wiki F1 gain (approx.)", "0.22", lambda v: mean([e1_score(v, c, "LER", "f1", "2wiki") - e1_score(v, c, "BACKBONE", "f1", "2wiki") for c in COH]), 2, src="= tab:perdataset")
T(1160, "2Wiki EM gain (approx.)", "0.21", lambda v: mean([e1_score(v, c, "LER", "em", "2wiki") - e1_score(v, c, "BACKBONE", "em", "2wiki") for c in COH]), 2, src="= tab:perdataset")
S_FPC = "outputs/{v}/E2/four_policy/analysis/paired_contrasts.csv Family A aggregate"
for line, ctl, pd_, plo, phi, prel, pem in ((1261, "Append two", "0.0454", "0.0381", "0.0527", "7.84", "8.79"), (1269, "Title only", "0.0158", "0.0107", "0.0210", "2.60", None),
                                             (1272, "Append four", "0.0088", "0.0028", "0.0148", "1.43", None)):
    c_ = f"LER minus {ctl}"
    T(line, f"{c_}: aggregate F1 difference", pd_, lambda v, c_=c_: fp_row(v, c_)["delta"], 4, src=S_FPC)
    T(line, f"{c_}: 95% CI low", plo, lambda v, c_=c_: fp_row(v, c_)["ci95_lo"], 4, src=S_FPC)
    T(line, f"{c_}: 95% CI high", phi, lambda v, c_=c_: fp_row(v, c_)["ci95_hi"], 4, src=S_FPC)
    T(line, f"{c_}: 98.33% CI low", None, lambda v, c_=c_: fp_row(v, c_)["ci_adj_lo"], 4, src=S_FPC, note="not printed; supports the Bonferroni sentence at L1274-1276")
    T(line, f"{c_}: 98.33% CI high", None, lambda v, c_=c_: fp_row(v, c_)["ci_adj_hi"], 4, src=S_FPC)
    T(line, f"{c_}: relative F1 gain (%)", prel, lambda v, c_=c_: 100 * fp_row(v, c_)["relative_to_control"], "pct2", src=S_FPC + " relative_to_control")
    if pem: T(1264, f"{c_}: relative EM gain (%)", pem, lambda v, c_=c_: 100 * fp_row(v, c_, "e2e_macro_em")["relative_to_control"], "pct2", src=S_FPC)
T(59,"LER minus Append two, F1 (abstract)", "0.0454", lambda v: fp_row(v, "LER minus Append two")["delta"], 4, src=S_FPC)
T(59, "LER minus Append two, relative F1 (%) (abstract)", "7.84", lambda v: 100 * fp_row(v, "LER minus Append two")["relative_to_control"], "pct2", src=S_FPC)
T(127, "LER minus Append two, relative F1 (%) (introduction)", "7.84", lambda v: 100 * fp_row(v, "LER minus Append two")["relative_to_control"], "pct2", src=S_FPC)
T(2333, "LER minus Append two, F1 (conclusion)", "0.0454", lambda v: fp_row(v, "LER minus Append two")["delta"], 4, src=S_FPC)
T(2333, "LER minus Append two, relative F1 (%) (conclusion)", "7.84", lambda v: 100 * fp_row(v, "LER minus Append two")["relative_to_control"], "pct2", src=S_FPC)
S_GC = "outputs/tables_{v}/exclusion_results/gain_concentration.csv"
T(1281, "Bridge-comparison share of summed F1 advantage over Append two (%)", "56.8",
  lambda v: 100 * conc(v).set_index(["contrast", "metric"]).loc[("LER minus Append two", "f1"), "bridge_comparison_share"], "pct1", src=S_GC)
T(1282, "Bridge-comparison share of the sample (%)", "7.31", lambda v: 100 * 329 / 4500, "pct2", dep=False, src="329 / 4,500")
S_EX = "outputs/tables_{v}/exclusion_results/paired_contrasts.csv excluding_bridge_comparison aggregate"
for line, ctl, pd_, plo, phi in ((1285, "Append two", "0.0222", None, None), (1285, "Title only", "0.0118", None, None), (1287, "Append four", "0.0037", "-0.0018", "0.0093")):
    c_ = f"LER minus {ctl}"
    r_ = lambda v, c_=c_: ex_row(v, "excluding_bridge_comparison", "aggregate_equal_nine_strata", c_)
    T(line, f"Excluding bridge-comparison, {c_}: F1", pd_, lambda v, f=r_: f(v)["delta"], 4, src=S_EX)
    T(line, f"Excluding bridge-comparison, {c_}: 95% CI low", plo, lambda v, f=r_: f(v)["ci95_lo"], 4, src=S_EX, note="" if plo else "not printed; 'paired 95% intervals excluding zero'")
    T(line, f"Excluding bridge-comparison, {c_}: 95% CI high", phi, lambda v, f=r_: f(v)["ci95_hi"], 4, src=S_EX)
    T(1288, f"Excluding bridge-comparison, {c_}: 98.33% CI low", None, lambda v, f=r_: f(v)["ci98_3333_lo"], 4, src=S_EX, note="not printed; 'also hold after Bonferroni adjustment'")
    T(1288, f"Excluding bridge-comparison, {c_}: 98.33% CI high", None, lambda v, f=r_: f(v)["ci98_3333_hi"], 4, src=S_EX)
S_S17 = "outputs/tables_{v}/s17_results/penalized_contrasts.csv LER - Baseline, penalty 2"
for line, pop, pd_, plo, phi in ((1300, "full", "0.0362", "0.0140", "0.0576"), (1302, "exclude_bridge_comparison", "-0.0098", "-0.0335", "0.0128")):
    T(line, f"Penalized score, LER minus baseline ({pop})", pd_, lambda v, pop=pop: s17_row(v, pop)["difference"], 4, src=S_S17)
    T(line, f"Penalized score ({pop}): 99.79% CI low", plo, lambda v, pop=pop: s17_row(v, pop)["ci_bonferroni24_low"], 4, src=S_S17)
    T(line, f"Penalized score ({pop}): 99.79% CI high", phi, lambda v, pop=pop: s17_row(v, pop)["ci_bonferroni24_high"], 4, src=S_S17)
T(1382, "LER generations per abstention (mean)", "1.58", lambda v: mean([gens(v, c, "LER") for c in COH]), 2, dep=False, src="= tab:ablation")
T(1383, "LER fewer generations than Append two (%)", "8.12", lambda v: 100 * (1 - mean([gens(v, c, "LER") for c in COH]) / mean([gens(v, c, "Append two") for c in COH])), "pct2", dep=False)
T(1384, "LER fewer generations than Title only (%)", "3.15", lambda v: 100 * (1 - mean([gens(v, c, "LER") for c in COH]) / mean([gens(v, c, "Title only") for c in COH])), "pct2", dep=False)
T(1507, "LER minus Question-only + title, trigger F1", "0.0402", lambda v: ler_minus_arm(v, "Q_LINK")[0], 4, src="= tab:component-ablation")
T(1508, "LER minus Conditioned, no title, trigger F1", "0.0611", lambda v: ler_minus_arm(v, "COND_NOLINK")[0], 4, src="= tab:component-ablation")
FI = "EXPLORATORY interaction (LER_k2 - COND_NOLINK - Q_LINK + Q_NOLINK)"
T(1511, "Interaction (LER - COND_NOLINK - Q_LINK + Q_NOLINK), trigger F1", None, lambda v: fact(v)[FI]["macro"]["delta"], 4, src="outputs/{v}/E7/review_closure_v1/mechanism/factorial_raw.json", note="not printed; 'interaction interval includes zero'")
T(1511, "Interaction 95% CI low", None, lambda v: fact(v)[FI]["macro"]["ci95"][0], 4, src="same")
T(1511, "Interaction 95% CI high", None, lambda v: fact(v)[FI]["macro"]["ci95"][1], 4, src="same")
rel = lambda v, a, b, m: 100 * (abl(v)[a][f"trigger_macro_{m}"] - abl(v)[b][f"trigger_macro_{m}"]) / abl(v)[b][f"trigger_macro_{m}"]
T(1567, "Retry gain at k=2, F1 (%)", "6.96", lambda v: rel(v, "LER_k2", "NORETRY", "f1"), "pct2", src="(LER_k2 - NORETRY)/NORETRY")
T(1567, "Retry gain at k=2, EM (%)", "2.04", lambda v: rel(v, "LER_k2", "NORETRY", "em"), "pct2")
T(1570, "LER vs k=4 no retry, F1 (%)", "7.46", lambda v: rel(v, "LER_k2", "LER_k4_noretry", "f1"), "pct2")
T(1571, "LER vs k=4 no retry, EM (%)", "6.13", lambda v: rel(v, "LER_k2", "LER_k4_noretry", "em"), "pct2")
T(1671, "k=1 to k=2 trigger F1 gain", "0.0961", lambda v: abl(v)["LER_k2"]["trigger_macro_f1"] - abl(v)["LER_k1"]["trigger_macro_f1"], 4)
T(1671, "k=1 to k=2 trigger EM gain", "0.0730", lambda v: abl(v)["LER_k2"]["trigger_macro_em"] - abl(v)["LER_k1"]["trigger_macro_em"], 4)
T(1671, "k=1 to k=2 extra prompt tokens (%)", "6.6", lambda v: 100 * (abl(v)["LER_k2"]["cost_per_trigger"]["prompt_tokens"] / abl(v)["LER_k1"]["cost_per_trigger"]["prompt_tokens"] - 1), "pct1", dep=False)
T(1673, "k=2 to k=4 trigger F1 gain", "0.0306", lambda v: -ler_minus_arm(v, "LER_k4")[0], 4)
T(1674, "k=2 to k=4 extra prompt tokens (%)", "17.3", lambda v: 100 * (abl(v)["LER_k4"]["cost_per_trigger"]["prompt_tokens"] / abl(v)["LER_k2"]["cost_per_trigger"]["prompt_tokens"] - 1), "pct1", dep=False)
T(1684, "F1 gain retained vs whole pool (%)", "89.9", lambda v: retention(*[[e1_score(v, c, a, "f1") for c in COH] for a in ("BACKBONE", "LER", "POOL")]), "pct1", src="= tab:cost")
T(1686, "Prompt-token saving vs whole pool (%)", "50.6", lambda v: 100 * (1 - pooled_tokens(v, "LER_MATCHED") / pooled_tokens(v, "POOL_MATCHED")), "pct1", dep=False)
T(1688, "LER mean F1 lower than whole pool (%)", "2.2", lambda v: 100 * (mp(v, "f1") - ml(v, "f1")) / mp(v, "f1"), "pct1", src="(POOL - LER)/POOL")
T(1688, "LER mean EM lower than whole pool (%)", "2.3", lambda v: 100 * (mp(v, "em") - ml(v, "em")) / mp(v, "em"), "pct1")
for i, c in enumerate(COH, 1):
    for m in ("f1", "em"):
        s = S_E1.format(v="{v}", c=c) + f" contrasts/LER_minus_POOL/project/{m}"
        T(1689, f"Cohort {i} LER minus whole pool {m.upper()}", None, lambda v, c=c, m=m: e1_con(v, c, "LER_minus_POOL", m)["delta"], 4, src=s, note="not printed; supports L1689-1690")
        T(1689, f"Cohort {i} LER minus whole pool {m.upper()} 95% CI low", None, lambda v, c=c, m=m: e1_con(v, c, "LER_minus_POOL", m)["ci95"][0], 4, src=s)
        T(1689, f"Cohort {i} LER minus whole pool {m.upper()} 95% CI high", None, lambda v, c=c, m=m: e1_con(v, c, "LER_minus_POOL", m)["ci95"][1], 4, src=s)
for i, c in enumerate(COH, 1):
    for arm, an in (("LER_MATCHED", "LER"), ("POOL_MATCHED", "Whole pool")):
        T(1694, f"Cohort {i} zero-overlap share, {an} (%)", None, lambda v, c=c, arm=arm: 100 * tc(v, c, arm)["zero_f1"] / tc(v, c, arm)["admitted"], "pct1",
          src=S_E1.format(v="{v}", c=c) + " trigger_conditional", note="not printed; supports 'ordering reverses in cohort 2'")
T(1701, "MuSiQue: whole pool F1 higher than LER (%)", "7.4", lambda v: 100 * (mean([e1_score(v, c, "POOL", "f1", "musique") for c in COH]) / mean([e1_score(v, c, "LER", "f1", "musique") for c in COH]) - 1), "pct1",
  src="(POOL - LER)/LER, MuSiQue")
for c in COH:
    for ds in DS:
        s = "outputs/{v}/E3a/root/reports/ler_tkde_validation_v1/AV6/post_queue/ler_minus_pool_per_dataset.json " + f"{c}|{ds}"
        T(1702, f"Cohort {COH.index(c) + 1} {DSN[ds]} LER minus whole pool F1", None, lambda v, c=c, ds=ds: per_ds_pool(v)[f"{c}|{ds}"]["LER_minus_POOL"], 4, src=s, note="not printed; supports L1702-1704")
        T(1702, f"Cohort {COH.index(c) + 1} {DSN[ds]} 95% CI low", None, lambda v, c=c, ds=ds: per_ds_pool(v)[f"{c}|{ds}"]["ci95"][0], 4, src=s)
        T(1702, f"Cohort {COH.index(c) + 1} {DSN[ds]} 95% CI high", None, lambda v, c=c, ds=ds: per_ds_pool(v)[f"{c}|{ds}"]["ci95"][1], 4, src=s)
T(2070, "LER F1 lower than Search-o1 (%)", "0.65", lambda v: 100 * (e4(v)["search_o1"]["end_to_end"]["project"]["macro_f1"] - e4(v)["ours"]["end_to_end"]["project"]["macro_f1"]) / e4(v)["search_o1"]["end_to_end"]["project"]["macro_f1"], "pct2",
  src="(Search-o1 - LER)/Search-o1")
T(2073, "LER EM lower than IRCoT (%)", "0.66", lambda v: 100 * (e4(v)["ircot"]["end_to_end"]["project"]["macro_em"] - e4(v)["ours"]["end_to_end"]["project"]["macro_em"]) / e4(v)["ircot"]["end_to_end"]["project"]["macro_em"], "pct2",
  src="(IRCoT - LER)/IRCoT")
for line, what, pv, f in ((2069, "fewer calls than Search-o1 (%)", "66.4", ("search_o1", "generation_calls")), (2070, "fewer tokens than Search-o1 (%)", "68.4", ("search_o1", "total_tokens")),
                          (2072, "fewer calls than IRCoT (%)", "53.0", ("ircot", "generation_calls")), (2072, "fewer tokens than IRCoT (%)", "46.1", ("ircot", "total_tokens")),
                          (2074, "time lower than IRCoT (%)", "48.8", ("ircot", "summed_request_latency_s"))):
    T(line, "LER " + what, pv, lambda v, f=f: 100 * (1 - e4(v)["ours"]["per_question"][f[1]] / e4(v)[f[0]]["per_question"][f[1]]), "pct1", dep=False)
T(2075, "LER time higher than Search-o1 (%)", "4.45", lambda v: 100 * (e4(v)["ours"]["per_question"]["summed_request_latency_s"] / e4(v)["search_o1"]["per_question"]["summed_request_latency_s"] - 1), "pct2", dep=False)
for line, what, pv, f in ((2145, "Qwen relative F1 gain (%)", "19.1", lambda v: qwen(v)["end_to_end"]["project"]["macro_f1"] / qwen(v)["backbone_end_to_end"]["project"]["macro_f1"] - 1),
                          (2145, "Qwen relative EM gain (%)", "20.6", lambda v: qwen(v)["end_to_end"]["project"]["macro_em"] / qwen(v)["backbone_end_to_end"]["project"]["macro_em"] - 1)):
    T(line, what, pv, lambda v, f=f: 100 * f(v), "pct1", src="outputs/{v}/E5/qwen_c103/ler/scores_compose_LER_k2.json")
for P, pf, pe in (("20", "9.2", "8.7"), ("50", "13.9", "12.7")):
    for m, pv in (("f1", pf), ("em", pe)):
        T(2146, f"Open P={P} relative {m.upper()} gain (%)", pv, lambda v, P=P, m=m: 100 * (av4(v, P)["end_to_end"]["LER/project"][f"macro_{m}"] / av4(v, P)["end_to_end"]["BACKBONE/project"][f"macro_{m}"] - 1), "pct1",
          src=f"outputs/{{v}}/E6/P{P}/scores.json")
        T(2148, f"Open P={P} LER minus RAG {m.upper()} 95% CI low", None, lambda v, P=P, m=m: av4(v, P)["contrasts"][f"LER_minus_BACKBONE/project/{m}"]["ci95"][0], 4, src=f"outputs/{{v}}/E6/P{P}/scores.json contrasts", note="not printed")
T(2148, "Qwen LER minus RAG F1 95% CI low", None, lambda v: qwen(v)["e2e_f1_vs_backbone"]["ci95"][0], 4, src="qwen compose e2e_f1_vs_backbone", note="not printed")
T(2148, "Gemma (cohort 3) LER minus RAG F1 95% CI low", None, lambda v: e1_con(v, "103", "LER_minus_BACKBONE", "f1")["ci95"][0], 4, src="= tab:main", note="not printed")
for line, P, pv in ((2201, "20", "26.6"), (2201, "50", "21.6")):
    T(line, f"Zero F1 among new answers, P={P} (%)", pv, lambda v, P=P: 100 * av4(v, P)["trigger_conditional"]["zero_f1"] / av4(v, P)["trigger_conditional"]["admitted"], "pct1", src="= tab:retrieval-diagnostics")
T(2202, "Zero F1 among new answers, closed (%)", "7.8", lambda v: 100 * closed_tc(v, "zero_f1") / closed_tc(v, "admitted"), "pct1", src="= tab:retrieval-diagnostics")
r2w = lambda v: ex_row(v, "excluding_bridge_comparison", "dataset_2wiki_equal_three_cohorts", "LER minus Title only")
T(2288, "Retained 2Wiki only, LER minus Title only F1", None, lambda v: r2w(v)["delta"], 4, src=S_EX.replace("aggregate", "dataset_2wiki_equal_three_cohorts"), note="not printed; 'interval still includes zero'")
T(2288, "Retained 2Wiki only, 95% CI low", None, lambda v: r2w(v)["ci95_lo"], 4, src="same")
T(2288, "Retained 2Wiki only, 95% CI high", None, lambda v: r2w(v)["ci95_hi"], 4, src="same")


# ---------------------------------------------------------------- claims in the text (interval, sign and ranking statements)
def ci_s(lo, hi): return f"[{lo:+.4f}, {hi:+.4f}]"
def pos(lo, hi): return lo > 0
def neg(lo, hi): return hi < 0
def inc0(lo, hi): return lo <= 0 <= hi
def e1ci(v, c, name, m): x = e1_con(v, c, name, m); return x["ci95"][0], x["ci95"][1]
def fpa(v, ctl, lvl="ci95"): r_ = fp_row(v, f"LER minus {ctl}"); return (r_["ci95_lo"], r_["ci95_hi"]) if lvl == "ci95" else (r_["ci_adj_lo"], r_["ci_adj_hi"])
def exa(v, ctl, lvl="ci95", pop="aggregate_equal_nine_strata"):
    r_ = ex_row(v, "excluding_bridge_comparison", pop, f"LER minus {ctl}"); return (r_["ci95_lo"], r_["ci95_hi"]) if lvl == "ci95" else (r_["ci98_3333_lo"], r_["ci98_3333_hi"])
def s17ci(v, pop): r_ = s17_row(v, pop); return r_["ci_bonferroni24_low"], r_["ci_bonferroni24_high"]
def pdp(v, c, ds): return tuple(per_ds_pool(v)[f"{c}|{ds}"]["ci95"])
def zshare(v, c, arm): return tc(v, c, arm)["zero_f1"] / tc(v, c, arm)["admitted"]
def zpooled(v, arm): return sum(tc(v, c, arm)["zero_f1"] for c in COH) / sum(tc(v, c, arm)["admitted"] for c in COH)
def e4ci(v, k): return tuple(e4(v)[k]["ours_minus_this_f1"]["ci95"])
def rank_of(v, k, m): s = sorted((e4(v)[x]["end_to_end"]["project"][f"macro_{m}"] for x in ("ircot", "adaptive_rag", "search_o1", "thor", "ours")), reverse=True); return s.index(e4(v)["ours"]["end_to_end"]["project"][f"macro_{m}"]) + 1
def ab_mean(v, pol, m): return mean([trig(v, c, pol, m) for c in COH])


CLAIMS = [
    ("1143-1144", "Paired 95% intervals exclude zero for both gains (F1, EM) in every cohort",
     lambda v: all(pos(*e1ci(v, c, "LER_minus_BACKBONE", m)) for c in COH for m in ("f1", "em")),
     lambda v: "; ".join(f"c{c[-1]} {m}: {ci_s(*e1ci(v, c, 'LER_minus_BACKBONE', m))}" for c in COH for m in ("f1", "em"))),
    ("1157-1160", "Gains in both metrics on all three datasets; largest absolute gains on 2WikiMultihopQA",
     lambda v: all(mean([e1_score(v, c, "LER", m, ds) - e1_score(v, c, "BACKBONE", m, ds) for c in COH]) > 0 for ds in DS for m in ("f1", "em"))
     and all(max(DS, key=lambda ds: mean([e1_score(v, c, "LER", m, ds) - e1_score(v, c, "BACKBONE", m, ds) for c in COH])) == "2wiki" for m in ("f1", "em")),
     lambda v: "; ".join(f"{ds} {m} {mean([e1_score(v, c, 'LER', m, ds) - e1_score(v, c, 'BACKBONE', m, ds) for c in COH]):+.4f}" for ds in DS for m in ("f1", "em"))),
    ("1274-1276; 2244-2245", "All three aggregate F1 advantages (four-policy) supported after Bonferroni (98.33%)",
     lambda v: all(pos(*fpa(v, x, "adj")) for x in ("Append two", "Append four", "Title only")),
     lambda v: "; ".join(f"{x} {ci_s(*fpa(v, x, 'adj'))}" for x in ("Append two", "Append four", "Title only"))),
    ("1284-1286", "Excluding bridge-comparison: LER exceeds Append two and Title only, 95% intervals exclude zero",
     lambda v: pos(*exa(v, "Append two")) and pos(*exa(v, "Title only")), lambda v: f"Append two {ci_s(*exa(v, 'Append two'))}; Title only {ci_s(*exa(v, 'Title only'))}"),
    ("1286-1288; 2251-2252", "Excluding bridge-comparison: contrast with Append four remains uncertain", lambda v: inc0(*exa(v, "Append four")), lambda v: ci_s(*exa(v, "Append four"))),
    ("1288-1289", "These conclusions also hold after Bonferroni adjustment (98.33%)",
     lambda v: pos(*exa(v, "Append two", "adj")) and pos(*exa(v, "Title only", "adj")) and inc0(*exa(v, "Append four", "adj")),
     lambda v: "; ".join(f"{x} {ci_s(*exa(v, x, 'adj'))}" for x in ("Append two", "Title only", "Append four"))),
    ("1299-1300", "Penalty analysis: LER improves the mean penalized score over the baseline (99.79% CI excludes zero)", lambda v: pos(*s17ci(v, "full")), lambda v: ci_s(*s17ci(v, "full"))),
    ("1301-1303", "Penalty analysis after excluding bridge-comparison: remains uncertain", lambda v: inc0(*s17ci(v, "exclude_bridge_comparison")), lambda v: ci_s(*s17ci(v, "exclude_bridge_comparison"))),
    ("1376-1378", "LER has the highest trigger F1 and EM with the fewest generations (every cohort and mean)",
     lambda v: all(trig(v, c, "LER", m) > max(trig(v, c, p, m) for p in ("Append two", "Title only")) for c in COH for m in ("f1", "em"))
     and all(gens(v, c, "LER") < min(gens(v, c, p) for p in ("Append two", "Title only")) for c in COH),
     lambda v: f"mean F1 LER {ab_mean(v, 'LER', 'f1'):.4f} vs Title only {ab_mean(v, 'Title only', 'f1'):.4f}; EM {ab_mean(v, 'LER', 'em'):.4f} vs {ab_mean(v, 'Title only', 'em'):.4f}"),
    ("1379-1382", "F1 intervals favor LER over Append two in every cohort and over Title only in cohorts 2-3; cohort-1 Title-only uncertain",
     lambda v: all(ab_ci(v, "Append two", c)[1] > 0 for c in COH) and all(ab_ci(v, "Title only", c)[1] > 0 for c in ("102", "103")) and ab_ci(v, "Title only", "101")[1] <= 0,
     lambda v: "; ".join(f"{p} c{c[-1]} {ci_s(*ab_ci(v, p, c)[1:])}" for p in ("Append two", "Title only") for c in COH)),
    ("1504-1509", "Both ranking signals improve trigger F1; both paired 95% intervals exclude zero",
     lambda v: all(ler_minus_arm(v, a)[1] > 0 for a in ("Q_LINK", "COND_NOLINK")), lambda v: "; ".join(f"{a} {ci_s(*ler_minus_arm(v, a)[1:])}" for a in ("Q_LINK", "COND_NOLINK"))),
    ("1511-1512", "The interaction interval includes zero", lambda v: inc0(*fact(v)[FI]["macro"]["ci95"]), lambda v: ci_s(*fact(v)[FI]["macro"]["ci95"])),
    ("1564-1565", "LER has higher trigger F1 and EM than both no-retry variants",
     lambda v: all(abl(v)["LER_k2"][f"trigger_macro_{m}"] > abl(v)[a][f"trigger_macro_{m}"] for a in ("NORETRY", "LER_k4_noretry") for m in ("f1", "em")), lambda v: ""),
    ("1571-1572", "Both paired F1 intervals (LER minus k=2 no retry; LER minus k=4 no retry) exclude zero",
     lambda v: all(ler_minus_arm(v, a)[1] > 0 for a in ("NORETRY", "LER_k4_noretry")), lambda v: "; ".join(f"{a} {ci_s(*ler_minus_arm(v, a)[1:])}" for a in ("NORETRY", "LER_k4_noretry"))),
    ("1572-1574", "Legacy reader, binary verification and re-read only score lower than LER on both metrics",
     lambda v: all(abl(v)[a][f"trigger_macro_{m}"] < abl(v)["LER_k2"][f"trigger_macro_{m}"] for a in ("LEGACY", "VERIFY", "STAGE1") for m in ("f1", "em")), lambda v: ""),
    ("1672-1674", "k=2 to k=4: paired interval favors k=4", lambda v: ler_minus_arm(v, "LER_k4")[2] < 0, lambda v: ci_s(*ler_minus_arm(v, "LER_k4")[1:])),
    ("1674-1675", "k=3 gain remains uncertain; adaptive budgeting scores below fixed k=2",
     lambda v: inc0(*ler_minus_arm(v, "LER_k3")[1:]) and all(abl(v)["K_ADAPTIVE"][f"trigger_macro_{m}"] < abl(v)["LER_k2"][f"trigger_macro_{m}"] for m in ("f1", "em")),
     lambda v: "k=3 " + ci_s(*ler_minus_arm(v, "LER_k3")[1:])),
    ("1689-1690", "95% intervals favor whole-pool rereading in F1 in each cohort", lambda v: all(neg(*e1ci(v, c, "LER_minus_POOL", "f1")) for c in COH),
     lambda v: "; ".join(f"c{c[-1]} {ci_s(*e1ci(v, c, 'LER_minus_POOL', 'f1'))}" for c in COH)),
    ("1690", "The cohort-1 EM difference (LER minus whole pool) remains uncertain", lambda v: inc0(*e1ci(v, "101", "LER_minus_POOL", "em")),
     lambda v: f"{e1_con(v, '101', 'LER_minus_POOL', 'em')['delta']:+.4f} {ci_s(*e1ci(v, '101', 'LER_minus_POOL', 'em'))}"),
    ("1693-1694", "LER has a lower pooled zero-overlap share, but the ordering reverses in cohort 2",
     lambda v: zpooled(v, "LER_MATCHED") < zpooled(v, "POOL_MATCHED") and zshare(v, "102", "LER_MATCHED") > zshare(v, "102", "POOL_MATCHED"),
     lambda v: f"pooled {100 * zpooled(v, 'LER_MATCHED'):.1f}% vs {100 * zpooled(v, 'POOL_MATCHED'):.1f}%; cohort 2 {100 * zshare(v, '102', 'LER_MATCHED'):.1f}% vs {100 * zshare(v, '102', 'POOL_MATCHED'):.1f}%"),
    ("1702-1704", "Per-dataset tests: whole-pool advantage supported in MuSiQue cohorts 2-3; HotpotQA and 2WikiMultihopQA differences uncertain",
     lambda v: all(neg(*pdp(v, c, "musique")) for c in ("102", "103")) and all(inc0(*pdp(v, c, ds)) for c in COH for ds in ("hotpotqa", "2wiki")),
     lambda v: "; ".join(f"c{c[-1]} {ds} {ci_s(*pdp(v, c, ds))}" for c in COH for ds in DS)),
    ("1712-1713; 59", "Whole-pool rereading has higher overall accuracy (mean F1 and EM)", lambda v: mp(v, "f1") > ml(v, "f1") and mp(v, "em") > ml(v, "em"),
     lambda v: f"F1 {ml(v, 'f1'):.4f} vs {mp(v, 'f1'):.4f}; EM {ml(v, 'em'):.4f} vs {mp(v, 'em'):.4f}"),
    ("2065-2068", "LER ranks second in F1 and EM among the five systems", lambda v: rank_of(v, "ours", "f1") == 2 and rank_of(v, "ours", "em") == 2,
     lambda v: f"F1 rank {rank_of(v, 'ours', 'f1')}; EM rank {rank_of(v, 'ours', 'em')}"),
    ("2077-2079", "F1 intervals favor LER over Adaptive-RAG-style and THOR, include zero against IRCoT and Search-o1",
     lambda v: pos(*e4ci(v, "adaptive_rag")) and pos(*e4ci(v, "thor")) and inc0(*e4ci(v, "ircot")) and inc0(*e4ci(v, "search_o1")),
     lambda v: "; ".join(f"{k} {ci_s(*e4ci(v, k))}" for k in ("ircot", "adaptive_rag", "search_o1", "thor"))),
    ("2143-2150", "LER improves F1 and EM with both readers and under open retrieval; intervals support F1 gains with both readers and both metrics at both budgets",
     lambda v: pos(*qwen(v)["e2e_f1_vs_backbone"]["ci95"]) and pos(*e1ci(v, "103", "LER_minus_BACKBONE", "f1"))
     and all(pos(*av4(v, P)["contrasts"][f"LER_minus_BACKBONE/project/{m}"]["ci95"]) for P in ("20", "50") for m in ("f1", "em"))
     and qwen(v)["end_to_end"]["project"]["macro_em"] > qwen(v)["backbone_end_to_end"]["project"]["macro_em"],
     lambda v: f"Qwen F1 {ci_s(*qwen(v)['e2e_f1_vs_backbone']['ci95'])}; " + "; ".join(f"P{P} {m} {ci_s(*av4(v, P)['contrasts'][f'LER_minus_BACKBONE/project/{m}']['ci95'])}" for P in ("20", "50") for m in ("f1", "em"))),
    ("2288-2289", "Within the retained 2WikiMultihopQA questions, the LER minus Title-only interval includes zero",
     lambda v: inc0(*exa(v, "Title only", pop="dataset_2wiki_equal_three_cohorts")), lambda v: ci_s(*exa(v, "Title only", pop="dataset_2wiki_equal_three_cohorts"))),
    ("2334-2336", "Advantage over Append two persists after excluding bridge-comparison questions, which account for most of the aggregate gain",
     lambda v: pos(*exa(v, "Append two")) and conc(v).set_index(["contrast", "metric"]).loc[("LER minus Append two", "f1"), "bridge_comparison_share"] > 0.5,
     lambda v: f"excl. {ci_s(*exa(v, 'Append two'))}; share {100 * conc(v).set_index(['contrast', 'metric']).loc[('LER minus Append two', 'f1'), 'bridge_comparison_share']:.1f}%"),
]


def eval_claims() -> list[dict]:
    out = []
    for line, text, test, ev in CLAIMS:
        a, b = bool(test("A")), bool(test("B"))
        out.append({"manuscript_lines": line, "claim": text, "holds_A": a, "holds_B": b,
                    "verdict": "holds under B" if a and b else "FAILS under B (holds under A)" if a else "fails under A" + (" and B" if not b else " only"),
                    "evidence_A": ev("A"), "evidence_B": ev("B")})
    return out


# ---------------------------------------------------------------- evaluation
# Manuscript percentages computed from rounded table entries (verified below); B uses unrounded values.
ROUNDED_ORIGIN = {("text L1567", "Retry gain at k=2, F1 (%)"): ("LER_k2", "NORETRY", "f1"), ("text L1570", "LER vs k=4 no retry, F1 (%)"): ("LER_k2", "LER_k4_noretry", "f1"),
                  ("text L1571", "LER vs k=4 no retry, EM (%)"): ("LER_k2", "LER_k4_noretry", "em")}


def from_rounded(a, b, m):
    x, y = round(abl("A")[a][f"trigger_macro_{m}"], 4), round(abl("A")[b][f"trigger_macro_{m}"], 4); return 100 * (x - y) / y


def evaluate():
    rows, fails = [], []
    for it in ITEMS:
        if it["kind"] in ("carried", "ref") or it["fn"] is None:
            rows.append({**{k: it[k] for k in ("loc", "row", "col")}, "manuscript": it["printed"] or "", "A_recomputed": "", "A_matches_manuscript": "n/a",
                         "B_unrounded": "", "B_display": it["printed"] or "", "changed_at_print_precision": "no" if it["kind"] == "carried" else "",
                         "depends_on_answer_references": "yes" if it["dep"] else "no", "status": "CARRIED_UNCHANGED" if it["kind"] == "carried" else "SEE_REFERENCE",
                         "source": it["src"], "note": it["note"]})
            continue
        a, b = float(it["fn"]("A")), float(it["fn"]("B"))
        dec = it["dec"]
        ok = "n/a (not printed)" if not it["printed"] else ("yes" if same_display(a, it["printed"], dec) else "NO")
        ro = ROUNDED_ORIGIN.get((it["loc"], it["row"]))
        if ok == "NO" and ro and same_display(from_rounded(*ro), it["printed"], dec):
            ok = "NO: printed value is the ratio of the rounded table entries (%.4f); unrounded A shown" % from_rounded(*ro)
            it["note"] = "A-side discrepancy in the manuscript (computed from rounded entries); B computed from unrounded values"
        elif ok == "NO": fails.append((it["loc"], it["row"], it["col"], it["printed"], a))
        bd, ad = fmt(b, dec), fmt(a, dec)
        changed = "yes" if bd != ad else "no"
        if not it["dep"] and abs(a - b) > 1e-9: fails.append(("INDEPENDENT VALUE DIFFERS", it["loc"], it["row"], it["col"], a, b))
        rows.append({"loc": it["loc"], "row": it["row"], "col": it["col"], "manuscript": it["printed"] or "", "A_recomputed": repr(a), "A_matches_manuscript": ok,
                     "B_unrounded": repr(b), "B_display": bd, "changed_at_print_precision": changed, "depends_on_answer_references": "yes" if it["dep"] else "no",
                     "status": "RECOMPUTED" if it["dep"] else "RECOMPUTED_SCORING_INDEPENDENT", "source": it["src"].replace("{v}", "existing|aliases").replace("tables_{v}", "tables_A|tables_B"),
                     "note": it["note"]})
    return rows, fails


def sha(p: Path) -> str:
    h = hashlib.sha256(); h.update(p.read_bytes()); return h.hexdigest()


def main() -> int:
    rows, fails = evaluate()
    with open(HERE / "variant_B_main_values.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    claims = eval_claims()
    with open(HERE / "variant_B_text_claims.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(claims[0])); w.writeheader(); w.writerows(claims)
    rec = {"manuscript": MS, "items": len(rows), "printed_items_checked": sum(r["A_matches_manuscript"] in ("yes", "NO") for r in rows),
           "printed_items_matching": sum(r["A_matches_manuscript"] == "yes" for r in rows),
           "printed_items_from_rounded_entries": sum(r["A_matches_manuscript"].startswith("NO: printed") for r in rows),
           "claims": len(claims), "claims_failing_under_B": [c["manuscript_lines"] + " " + c["claim"] for c in claims if c["holds_A"] and not c["holds_B"]],
           "claims_failing_under_A": [c["manuscript_lines"] + " " + c["claim"] for c in claims if not c["holds_A"]],
           "mapping_failures": [list(map(str, x)) for x in fails],
           "carried_unchanged": sum(r["status"] == "CARRIED_UNCHANGED" for r in rows),
           "changed_at_print_precision": sum(r["changed_at_print_precision"] == "yes" for r in rows),
           "retention_mean_of_cohort_ratios_f1": {v: mean([retention([e1_score(v, c, "BACKBONE", "f1")], [e1_score(v, c, "LER", "f1")], [e1_score(v, c, "POOL", "f1")]) for c in COH]) for v in "AB"},
           "inputs_sha256": {str(p.relative_to(V)): sha(p) for p in sorted(USED)}}
    (HERE / "build_record.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps({k: rec[k] for k in ("items", "printed_items_checked", "printed_items_matching", "printed_items_from_rounded_entries", "carried_unchanged", "changed_at_print_precision", "claims", "claims_failing_under_B", "claims_failing_under_A")}, indent=1))
    for x in fails: print("FAIL", x)
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
