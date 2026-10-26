"""Variant B replacement for manuscript Table tab:ablation, verified from the raw per-question records (CPU only).

Executions are the table's original ones: cohort 1 = the FULL_V2 ranking ablation (arms Q_NOLINK, LINK_ONLY, LER_k2);
cohorts 2-3 = the three-block confirmation runs (block means). The fresh four-policy runs are not used.

Independent path (no harness, no shadow tree): answers are read from the raw repair records and scored with the
project scorer (score_v2.GoldV2.score: primary normaliser, max over references, NOT_FOUND = 0). For variant B every
2Wiki reference list is extended in place with the official aliases and demonyms from
alias_sensitivity_v1/mapping/alias_refs.json; variant A uses the unextended lists. Intervals re-run the campaign's own
bootstraps on these per-question values (cohort 1: common.stratified_bootstrap_delta as in score_full_v2; cohorts 2-3:
analyze_confirmation.boot_samples on block-averaged trigger F1; 20,000 replicates, seed 20261002).

Checks: (1) A reproduces every printed manuscript value; (2) B equals the alias-harness outputs
(alias_sensitivity_v1/outputs/aliases); (3) generations and completion counts are scoring-independent and equal under
A and B; (4) annotated-support completion is re-derived from the recorded selections.

    python verify_tab_ablation_B.py  -> tab_ablation_B_values.csv, tab_ablation_B.tex, verification.json
"""
from __future__ import annotations
import csv, hashlib, json, statistics, sys
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
for p in (str(ROOT), str(TV), str(TV.parent), str(V / "review_closure_v1/scripts")):
    if p not in sys.path: sys.path.insert(0, p)
from score_v2 import GoldV2, macro                    # noqa: E402  (archived scorer, unchanged)
from common import stratified_bootstrap_delta         # noqa: E402  (campaign bootstrap)
from analyze_confirmation import boot_samples         # noqa: E402  (confirmation bootstrap; main() not called)

HERE = Path(__file__).resolve().parent
ARC = V / "alias_sensitivity_v1"
DATASETS = ("hotpotqa", "2wiki", "musique")
COH = ("101", "102", "103")
ARM = {"Append two": "Q_NOLINK", "Title only": "LINK_ONLY", "LER": "LER_k2"}
POLS = tuple(ARM)
CONTROLS = ("Append two", "Title only")
USED: list[Path] = []


def jl(p: Path) -> list[dict]:
    USED.append(p); return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def jload(p: Path):
    USED.append(p); return json.loads(p.read_text())


def nnf(x) -> bool: return str(x or "").strip().upper() != "NOT_FOUND"


EXTRA = {str(k): [str(x) for x in v] for k, v in jload(ARC / "mapping/alias_refs.json").items()}


def gold(c: str, variant: str) -> GoldV2:
    files = [(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DATASETS]
    for _, f in files: USED.append(f)
    g = GoldV2(files)
    if variant == "B":
        for (ds, qid), refs in g.refs.items():
            if ds == "2wiki":
                for a in EXTRA.get(qid, []):
                    if a not in refs: refs.append(a)
    return g


def runs(c: str) -> list[dict[tuple, dict]]:
    if c == "101": return [{(r["dataset"], r["example_id"]): r for r in jl(V / "FULL_V2/ablations_c101/repair.jsonl")}]
    return [{(r["dataset"], r["example_id"]): r for r in jl(V / f"review_closure_v1/confirm/cohort{c}/block{b}/repair.jsonl")} for b in (1, 2, 3)]


def mean(x): return statistics.fmean(x)


def compute(variant: str) -> dict:
    out = {"trig": {}, "gens": {}, "ci": {}, "complete": {}, "n": {}}
    for c in COH:
        g, blocks = gold(c, variant), runs(c)
        out["n"][c] = len(blocks[0])
        f1 = {p: [] for p in POLS}; em = {p: [] for p in POLS}; gen = {p: [] for p in POLS}
        for R in blocks:
            for p, arm in ARM.items():
                s = {k: g.score(k, r["arms"][arm]["answer"]) for k, r in R.items()}
                f1[p].append({k: v[1] for k, v in s.items()}); em[p].append({k: v[0] for k, v in s.items()})
                gen[p].append(sum(r["arms"][arm]["cost"]["generation_calls"] for r in R.values()) / len(R))
        for p in POLS:
            out["trig"][(c, p, "f1")] = mean([macro(d)[1] for d in f1[p]])
            out["trig"][(c, p, "em")] = mean([macro(d)[1] for d in em[p]])
            out["gens"][(c, p)] = mean(gen[p])
        for ctl in CONTROLS:
            if c == "101":
                b = stratified_bootstrap_delta(f1[ctl][0], f1["LER"][0], replicates=20000, seed=20261002)
                out["ci"][(c, ctl)] = (b["delta_right_minus_left"], b["ci95"][0], b["ci95"][1])
            else:
                avg = {p: {k: mean([d[k] for d in f1[p]]) for k in f1[p][0]} for p in (ctl, "LER")}
                b = boot_samples(avg[ctl], avg["LER"])
                out["ci"][(c, ctl)] = (b["delta"], b["ci95"][0], b["ci95"][1])
        # annotated-support completion on class-B triggers: E0 plus the recorded additions cover every gold group
        R = blocks[0]
        cls = {(t["dataset"], t["example_id"]): t["class"] for t in csv.DictReader(open(V / f"AV2_AV3/cohort{c}/scores/evidence_transitions.csv"))}
        USED.append(V / f"AV2_AV3/cohort{c}/scores/evidence_transitions.csv")
        for p, arm in ARM.items():
            done = 0
            for k, r in R.items():
                if cls.get(k) != "B": continue
                got, tot = g.covered(k, list(r["e0"]) + list(r["arms"][arm]["added"]))
                done += int(got == tot)
            out["complete"][(c, p)] = done
            if c != "101":   # selections must be identical across blocks
                for Rb in blocks[1:]:
                    assert all(Rb[k]["arms"][arm]["added"] == R[k]["arms"][arm]["added"] for k in R), (c, p)
        out["classB"] = out.get("classB", 0) + sum(1 for k in R if cls.get(k) == "B")
    for p in POLS:
        for m in ("f1", "em"):
            xs = [out["trig"][(c, p, m)] for c in COH]; out["trig"][("mean", p, m)] = mean(xs); out["trig"][("sd", p, m)] = statistics.stdev(xs)
        xs = [out["gens"][(c, p)] for c in COH]; out["gens"][("mean", p)] = mean(xs); out["gens"][("sd", p)] = statistics.stdev(xs)
        out["complete"][("all", p)] = sum(out["complete"][(c, p)] for c in COH)
    return out


# ---------------------------------------------------------------- printed manuscript values (LER_manuscript_oct-21_V3.tex, L1396-1500)
PRINTED = {
    ("101", "f1"): ("0.2751", "0.3779", "0.4147"), ("101", "em"): ("0.2233", "0.3150", "0.3359"), ("101", "gen"): ("1.74", "1.66", "1.62"),
    ("102", "f1"): ("0.2528", "0.3555", "0.3996"), ("102", "em"): ("0.2062", "0.3022", "0.3416"), ("102", "gen"): ("1.71", "1.63", "1.57"),
    ("103", "f1"): ("0.2749", "0.3657", "0.4311"), ("103", "em"): ("0.2325", "0.3195", "0.3765"), ("103", "gen"): ("1.72", "1.62", "1.55"),
    ("mean", "f1"): ("0.2676", "0.3664", "0.4151"), ("sd", "f1"): ("0.0128", "0.0112", "0.0158"),
    ("mean", "em"): ("0.2207", "0.3122", "0.3513"), ("sd", "em"): ("0.0133", "0.0090", "0.0220"),
    ("mean", "gen"): ("1.72", "1.63", "1.58"), ("sd", "gen"): ("0.01", "0.02", "0.04"),
}
PRINTED_CI = {("101", "Append two"): ("0.1396", "0.0974", "0.1828"), ("102", "Append two"): ("0.1468", "0.1088", "0.1856"), ("103", "Append two"): ("0.1563", "0.1160", "0.1968"),
              ("101", "Title only"): ("0.0368", "-0.0016", "0.0758"), ("102", "Title only"): ("0.0441", "0.0115", "0.0782"), ("103", "Title only"): ("0.0655", "0.0293", "0.1035")}
PRINTED_COMPLETE = {"Append two": ("343", "32.5"), "Title only": ("532", "50.4"), "LER": ("646", "61.2")}


def harness_B() -> dict:
    """Values written by the alias harness (archived scripts rerun with the alias patch)."""
    a = jload(ARC / "outputs/aliases/E5/ablations_c101/scores_arms.json")["arms"]
    cc = jload(ARC / "outputs/aliases/E7/review_closure_v1/confirm/confirmation_comparison.json")["cohorts"]
    h = {}
    for p, arm in ARM.items():
        h[("101", p, "f1")] = a[arm]["trigger_macro_f1"]; h[("101", p, "em")] = a[arm]["trigger_macro_em"]
        for c in ("102", "103"):
            h[(c, p, "f1")] = mean([cc[f"cohort{c}"]["per_block"][b]["trigger_level"][p]["trigger_macro_f1"] for b in ("1", "2", "3")])
    for ctl in CONTROLS:
        r = a[ARM[ctl]]["reference_minus_arm_trigger_f1"]; h[("ci", "101", ctl)] = (r["delta"], *r["ci95"])
        key = {"Append two": "C1 LER minus Append two (primary)", "Title only": "C2 LER minus Title only"}[ctl]
        for c in ("102", "103"):
            r = cc[f"cohort{c}"]["block_averaged"][key]["block_averaged_trigger_f1"]; h[("ci", c, ctl)] = (r["delta"], *r["ci95"])
    return h


def r(x, d): return float(f"{x:.{d}f}")


def main() -> int:
    A, B, H = compute("A"), compute("B"), harness_B()
    rows, fails = [], []

    def row(cell, printed, a, b, h=None, d=4, dep=True):
        okA = None if printed is None else r(a, d) == float(printed)
        okH = None if h is None else abs(b - h) < 1e-12
        okI = None if dep else abs(a - b) < 1e-12
        for ok, what in ((okA, "A != printed"), (okH, "B != harness"), (okI, "independent value differs")):
            if ok is False: fails.append((cell, what, printed, a, b, h))
        rows.append({"cell": cell, "manuscript_A": printed or "", "A_recomputed": repr(a), "A_matches_manuscript": okA,
                     "B_unrounded": repr(b), "B_display": f"{b:.{d}f}", "B_harness": "" if h is None else repr(h), "B_matches_harness": okH,
                     "depends_on_answer_references": dep})

    lab = {"101": "Cohort 1", "102": "Cohort 2", "103": "Cohort 3", "mean": "Mean", "sd": "Sample SD"}
    for c in COH + ("mean", "sd"):
        for i, p in enumerate(POLS):
            for m in ("f1", "em"):
                row(f"{lab[c]} | trigger {m.upper()} | {p}", PRINTED[(c, m)][i], A["trig"][(c, p, m)], B["trig"][(c, p, m)], H.get((c, p, m)))
            row(f"{lab[c]} | generations per abstention | {p}", PRINTED[(c, "gen")][i], A["gens"][(c, p)], B["gens"][(c, p)], d=2, dep=False)
    for (c, ctl), (pd_, plo, phi) in PRINTED_CI.items():
        for j, (nm, pv) in enumerate((("gain", pd_), ("95% CI low", plo), ("95% CI high", phi))):
            row(f"LER minus {ctl} | {lab[c]} | {nm}", pv, A["ci"][(c, ctl)][j], B["ci"][(c, ctl)][j], H[("ci", c, ctl)][j])
    nB = A["classB"]
    for p, (pc, pp) in PRINTED_COMPLETE.items():
        row(f"Annotated-support completion | {p} | count", pc, A["complete"][("all", p)], B["complete"][("all", p)], d=0, dep=False)
        row(f"Annotated-support completion | {p} | %", pp, 100 * A["complete"][("all", p)] / nB, 100 * B["complete"][("all", p)] / nB, d=1, dep=False)

    with open(HERE / "tab_ablation_B_values.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (HERE / "tab_ablation_B.tex").write_text(latex(B, nB))
    rec = {"cells": len(rows), "A_matches_manuscript": sum(x["A_matches_manuscript"] is True for x in rows),
           "B_matches_harness": sum(x["B_matches_harness"] is True for x in rows), "B_harness_comparisons": sum(x["B_matches_harness"] is not None for x in rows),
           "class_B_triggers": nB, "per_cohort_triggers": B["n"], "per_cohort_completion": {f"{c}|{p}": B["complete"][(c, p)] for c in COH for p in POLS},
           "failures": [list(map(str, x)) for x in fails], "all_pass": not fails,
           "inputs_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(USED))}}
    (HERE / "verification.json").write_text(json.dumps(rec, indent=1))
    print(json.dumps({k: rec[k] for k in ("cells", "A_matches_manuscript", "B_matches_harness", "B_harness_comparisons", "class_B_triggers", "all_pass")}))
    for x in fails: print("FAIL", x)
    return 0 if not fails else 1


# ---------------------------------------------------------------- LaTeX (original layout; marks recomputed from displayed B values)
def marks(vals: list[str], higher: bool) -> list[str]:
    """Bold best, underline second-best distinct displayed value; ties share marks."""
    distinct = sorted({float(v) for v in vals}, reverse=higher)
    out = []
    for v in vals:
        rank = distinct.index(float(v))
        out.append(r"\textbf{%s}" % v if rank == 0 else r"\underline{%s}" % v if rank == 1 else v)
    return out


def mark_pm(means: list[str], sds: list[str], higher: bool) -> list[str]:
    m = marks(means, higher)
    return [("$" + (x.replace(r"\textbf{", r"\mathbf{") if x.startswith(r"\textbf") else x) + r"{\pm}" + s + "$") for x, s in zip(m, sds)]


def latex(B: dict, nB: int) -> str:
    f4 = lambda x: f"{x:.4f}"; f2 = lambda x: f"{x:.2f}"
    n = {"101": 473, "102": 496, "103": 493}
    body = []
    for i, c in enumerate(COH, 1):
        assert B["n"][c] == n[c]
        F = marks([f4(B["trig"][(c, p, "f1")]) for p in POLS], True)
        E = marks([f4(B["trig"][(c, p, "em")]) for p in POLS], True)
        G = marks([f2(B["gens"][(c, p)]) for p in POLS], False)
        cells = F + E + G
        body.append(f"{i} ({n[c]})\n" + "\n".join(f"& {x}" for x in cells) + r" \\")
    F = mark_pm([f4(B["trig"][("mean", p, "f1")]) for p in POLS], [f4(B["trig"][("sd", p, "f1")]) for p in POLS], True)
    E = mark_pm([f4(B["trig"][("mean", p, "em")]) for p in POLS], [f4(B["trig"][("sd", p, "em")]) for p in POLS], True)
    G = mark_pm([f2(B["gens"][("mean", p)]) for p in POLS], [f2(B["gens"][("sd", p)]) for p in POLS], False)
    mean_row = "Mean $\\pm$ SD\n" + "\n".join(f"& {x}" for x in F + E + G) + r" \\"

    def ci(c, ctl):
        d, lo, hi = B["ci"][(c, ctl)]
        s = lambda x: f"{x:.4f}" if x >= 0 else f"-{abs(x):.4f}"
        return "  $%+.4f\\ [%s,\\,%s]$}" % (d, s(lo), s(hi))
    ci_rows = []
    for ctl in CONTROLS:
        ci_rows.append(ctl + "\n" + "\n".join("& \\multicolumn{3}{c}{\n" + ci(c, ctl) for c in COH) + r" \\")
    comp = [B["complete"][("all", p)] for p in POLS]
    cm = marks([str(x) for x in comp], True)
    comp_cells = []
    for x, m_ in zip(comp, cm):
        t = f"{x} ({100 * x / nB:.1f}\\%)"
        comp_cells.append(r"\textbf{%s}" % t if m_.startswith(r"\textbf") else r"\underline{%s}" % t if m_.startswith(r"\underline") else t)
    return "\n".join([
        r"% Variant B replacement for Table tab:ablation (generated by verify_tab_ablation_B.py; values verified in tab_ablation_B_values.csv).",
        r"% Same executions as the original table; only the 2WikiMultihopQA reference sets change. Remove the last caption sentence if not wanted.",
        r"\begin{table*}[!t]", r"\centering",
        r"\caption{Ranking runs separate from Table~\ref{tab:conditional-expansion}:",
        r"one run for cohort 1; three-block means for cohorts 2--3.",
        r"Scores are dataset-macro trigger averages; SD is across cohorts.",
        r"Generations include retries. $F_1$ CIs are unadjusted 95\%",
        r"bootstrap intervals. Bold/underline mark best/second-best values.",
        r"2WikiMultihopQA references include the official aliases and demonyms.}",
        r"\label{tab:ablation}", r"\footnotesize", r"\renewcommand{\arraystretch}{1.10}", r"\setlength{\tabcolsep}{1.1pt}",
        r"\begin{tabular*}{\textwidth}", r"{@{\extracolsep{\fill}}lrrr@{\hspace{3pt}}rrr@{\hspace{3pt}}rrr@{}}", r"\toprule",
        r"& \multicolumn{3}{c}{Trigger $F_1\uparrow$}", r"& \multicolumn{3}{c}{Trigger EM$\uparrow$}", r"& \multicolumn{3}{c}{",
        r"  \shortstack{Reader generations\\per abstention$\downarrow$}} \\",
        r"\cmidrule(lr){2-4}", r"\cmidrule(lr){5-7}", r"\cmidrule(lr){8-10}",
        r"Cohort ($n$)", r"& Append two & Title only & \LER{}", r"& Append two & Title only & \LER{}", r"& Append two & Title only & \LER{} \\",
        r"\midrule", *body, r"\midrule", mean_row, r"\midrule",
        r"\multicolumn{10}{@{}l@{}}{", r"\textit{\LER{} minus control:", r"trigger $F_1$ gain [95\% CI]}} \\",
        r"Control", r"& \multicolumn{3}{c}{Cohort 1}", r"& \multicolumn{3}{c}{Cohort 2}", r"& \multicolumn{3}{c}{Cohort 3} \\", r"\midrule",
        *ci_rows, r"\midrule",
        r"\multicolumn{10}{@{}l@{}}{", r"\textit{Annotated-support completion:", r"1{,}056 Class B cases among 1{,}462 initial abstentions}} \\",
        r"Outcome", r"& \multicolumn{3}{c}{Append two}", r"& \multicolumn{3}{c}{Title only}", r"& \multicolumn{3}{c}{\LER{}} \\",
        "Complete\n" + "\n".join("& \\multicolumn{3}{c}{%s}" % x for x in comp_cells) + r" \\",
        r"\bottomrule", r"\end{tabular*}", r"\end{table*}", ""])


if __name__ == "__main__":
    raise SystemExit(main())
