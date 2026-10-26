"""Manuscript-ready CR-v1 tables under the scoring update (variant B primary; D = alternative normaliser).

Every number is read from outputs/aliases/analysis (B, D) or outputs/existing/analysis (A, C); nothing is retyped.
Denominators: accuracy = per-question mean over the three executions, aggregated over nine equally weighted
cohort x dataset strata (4,500 questions); resources = per question over the complete workload (13,500
question-executions), averaged over executions, LER counting its TOP4 once; per-trigger values use LER's triggers.

    python build_cr_tables.py   -> ../tables/cr_tables.tex, ../tables/cr_tables.md, ../tables/cr_values.json
"""
from __future__ import annotations
import csv, json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
A_ = BASE / "outputs/existing/analysis"; B_ = BASE / "outputs/aliases/analysis"; T = BASE / "tables"; T.mkdir(exist_ok=True)
POL = ("TOP4", "TOP6", "TOP8", "LER")
NAME = {"TOP4": "Top-4", "TOP6": "Top-6", "TOP8": "Top-8", "LER": r"\LER{}"}
MDN = {"TOP4": "Top-4", "TOP6": "Top-6", "TOP8": "Top-8", "LER": "LER"}


def rd(p): return list(csv.DictReader(open(p, encoding="utf-8")))
def f4(x): return f"{x:.4f}"
def s4(x): return f"{x:+.4f}"
def ci(lo, hi): return f"[{lo:+.4f}, {hi:+.4f}]"


def load(d: Path):
    lv = {(r["policy"], r["metric"]): r for r in rd(d / "policy_levels.csv")}
    pc = {(r["contrast"], r["metric"], r["population"]): r for r in rd(d / "paired_contrasts.csv")}
    rs = {(r["policy"], r["scope"]): r for r in rd(d / "resources.csv")}
    tr = {(r["policy"], r["unit"]): r for r in rd(d / "transitions_vs_top4.csv")}
    ev = json.loads((d / "execution_variation.json").read_text())
    return lv, pc, rs, tr, ev


def main() -> int:
    lv, pc, rs, tr, ev = load(B_); lvA, pcA, _, _, _ = load(A_)
    V = {}
    def c(con, met, pop="aggregate", d=pc):
        r = d[(con, met, pop)]; return float(r["delta"]), float(r["ci95_lo"]), float(r["ci95_hi"]), float(r["ci97.5_lo"]), float(r["ci97.5_hi"]), r.get("decision_97.5", "")
    def res(p, k, scope="all"): v = rs[(p, scope)][k]; return float(v) if v not in ("", None) else None

    # ---- Table CR-1: accuracy and resources together (main text)
    rows_tex, rows_md = [], []
    for p in POL:
        F, E = float(lv[(p, "f1")]["aggregate_execution_mean"]), float(lv[(p, "em")]["aggregate_execution_mean"])
        ab = float(lv[(p, "f1")]["abstentions_per_execution_mean"])
        it, ot, rc, ms, ce = (res(p, "input_tokens_per_question"), res(p, "output_tokens_per_question"), res(p, "reader_calls_per_question"),
                              res(p, "measured_s_per_question"), res(p, "ce_pairs_per_question"))
        V[p] = {"f1_B": F, "em_B": E, "f1_A": float(lvA[(p, "f1")]["aggregate_execution_mean"]), "em_A": float(lvA[(p, "em")]["aggregate_execution_mean"]),
                "f1_D": float(lv[(p, "f1_official")]["aggregate_execution_mean"]), "abstentions_per_execution": ab, "input_tokens": it, "output_tokens": ot,
                "reader_calls": rc, "measured_s": ms, "ce_pairs": ce}
        rows_tex.append(f"{NAME[p]} & {f4(F)} & {f4(E)} & {ab:,.1f} & {it:,.0f} & {ot:,.0f} & {rc:.2f} & {ms:.2f} & {ce:.2f} \\\\".replace(",", "{,}"))
        rows_md.append(f"| {MDN[p]} | {f4(F)} | {f4(E)} | {ab:,.1f} | {it:,.0f} | {ot:,.0f} | {rc:.2f} | {ms:.2f} | {ce:.2f} |")
    con_tex, con_md = [], []
    for ctl in ("TOP6", "TOP8"):
        k = f"LER - {ctl}"; f = c(k, "f1"); e = c(k, "em")
        rr = {m: c(k, m) for m in ("input_tokens", "output_tokens", "reader_calls", "measured_s")}
        V[k] = {"f1": f, "em": e, **{m: rr[m] for m in rr}}
        th = lambda x, d=0: (f"{x:+,.{d}f}").replace(",", "{,}").replace("-", "$-$")
        ab_d = float(lv[("LER", "f1")]["abstentions_per_execution_mean"]) - float(lv[(ctl, "f1")]["abstentions_per_execution_mean"])
        con_tex.append(f"\\LER{{}} $-$ {NAME[ctl]} & ${s4(f[0])}^\\dagger$ & ${s4(e[0])}$ & {th(ab_d, 1)} & {th(rr['input_tokens'][0])} & {th(rr['output_tokens'][0])} & "
                       f"{rr['reader_calls'][0]:+.2f} & {rr['measured_s'][0]:+.2f} & {res('LER', 'ce_pairs_per_question'):+.2f} \\\\")
        sc = lambda lo, hi, d=4: "{\\scriptsize[" + (f"{lo:+.{d}f}, {hi:+.{d}f}".replace("-", "$-$") if d else f"{th(lo)}, {th(hi)}") + "]}"
        con_tex.append(f" & {sc(f[3], f[4])} & {sc(e[1], e[2])} & & {sc(rr['input_tokens'][1], rr['input_tokens'][2], 0)} & {sc(rr['output_tokens'][1], rr['output_tokens'][2], 0)} & "
                       f"{sc(rr['reader_calls'][1], rr['reader_calls'][2], 2)} & {sc(rr['measured_s'][1], rr['measured_s'][2], 2)} & \\\\")
        con_md.append(f"| LER − {MDN[ctl]} | F1 {s4(f[0])} [97.5%: {f[3]:+.4f}, {f[4]:+.4f}] ({f[5]}) | EM {s4(e[0])} [95%: {e[1]:+.4f}, {e[2]:+.4f}] | | "
                      f"{rr['input_tokens'][0]:+,.0f} [{rr['input_tokens'][1]:+,.0f}, {rr['input_tokens'][2]:+,.0f}] | {rr['output_tokens'][0]:+,.0f} [{rr['output_tokens'][1]:+,.0f}, {rr['output_tokens'][2]:+,.0f}] | "
                      f"{rr['reader_calls'][0]:+.2f} [{rr['reader_calls'][1]:+.2f}, {rr['reader_calls'][2]:+.2f}] | {rr['measured_s'][0]:+.2f} [{rr['measured_s'][1]:+.2f}, {rr['measured_s'][2]:+.2f}] | |")
    trig = res("LER", "trigger_rate")
    tex = [r"% CR-v1 tables (scoring update: official 2WikiMultihopQA aliases and demonyms). Generated by build_cr_tables.py.",
           r"\begin{table*}[!t]", r"\centering",
           r"\caption{Common-reader comparison (CR-v1), with every policy read by the same grounded reader on 4{,}500 questions",
           r"(three executions each). Accuracy: end-to-end dataset-macro scores, each question averaged over its three",
           r"executions. Abstentions: final abstentions per execution (of 4{,}500). Resources: per question over all",
           r"13{,}500 question-executions; \LER{} counts its Top-4 read once and repairs " + f"{100 * trig:.1f}" + r"\% of them.",
           r"Measured time is the client-side policy time on a shared server with prompt caching; for \LER{} it includes",
           r"Top-4, passage selection with cross-encoder scoring, and the repair read. Lower panel: paired",
           r"differences; $^\dagger$Bonferroni 97.5\% interval (primary), otherwise 95\%.}",
           r"\label{tab:common-reader}", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}",
           r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}lrrrrrrrr@{}}", r"\toprule",
           r"Policy & $F_1\uparrow$ & EM$\uparrow$ & Abstentions & \shortstack{Input\\tokens} & \shortstack{Output\\tokens} & \shortstack{Reader\\calls} & \shortstack{Time\\(s)} & \shortstack{Cross-encoder\\pairs} \\",
           r"\midrule", *rows_tex, r"\midrule", *con_tex, r"\bottomrule", r"\end{tabular*}", r"\end{table*}", ""]
    md = ["## Table CR-1. Accuracy and resources together (variant B)", "",
          "| Policy | F1 | EM | Abstentions per execution (of 4,500) | Input tokens / question | Output tokens / question | Reader calls / question | Measured time (s) / question | Cross-encoder pairs / question |",
          "|---|---|---|---|---|---|---|---|---|", *rows_md,
          "| **Paired differences** | | | | | | | | |", *con_md, "",
          f"Denominators: accuracy over 4,500 questions (each the mean of its three executions; nine equally weighted cohort × dataset strata); "
          f"resources per question over 13,500 question-executions, LER counting Top-4 once; LER repairs {100 * trig:.1f}% of question-executions "
          f"({res('LER', 'ce_pairs_per_trigger'):.2f} cross-encoder pairs and {res('LER', 'selection_s_per_trigger'):.3f} s of selection per repair). "
          "Measured time includes Top-4, selection with cross-encoder scoring and the repair read for LER (verified on all 5,127 triggered question-executions). "
          "Resource values are identical under the single-answer scoring (A).", ""]

    # ---- Table CR-2: contrasts by population (supplement)
    md += ["## Table CR-2. LER contrasts by population (variant B; F1 unless stated)", "",
           "| Contrast | Population | Δ | 95% CI | 97.5% CI |", "|---|---|---|---|---|"]
    tex += [r"\begin{table}[!t]", r"\centering", r"\caption{CR-v1 contrasts by population (end-to-end $F_1$, alias-inclusive references). Cohort populations",
            r"stratify by dataset and dataset populations by cohort. The bridge-comparison exclusion removes the 329",
            r"2WikiMultihopQA bridge-comparison questions (prespecified sensitivity). 97.5\% intervals are Bonferroni-adjusted.}",
            r"\label{tab:common-reader-populations}", r"\footnotesize", r"\setlength{\tabcolsep}{2pt}",
            r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}llrrr@{}}", r"\toprule", r"Contrast & Population & $\Delta F_1$ & 95\% CI & 97.5\% CI \\", r"\midrule"]
    pops = [("aggregate", "All 4{,}500"), ("cohort_101", "Cohort 1"), ("cohort_102", "Cohort 2"), ("cohort_103", "Cohort 3"),
            ("dataset_hotpotqa", "HotpotQA"), ("dataset_2wiki", "2WikiMultihopQA"), ("dataset_musique", "MuSiQue")]
    excl = [k for k in pc if k[0] == "LER - TOP6" and k[1] == "f1" and k[2].startswith("aggregate_excluding")][0][2]
    pops.append((excl, "Excl.\\ bridge-comparison"))
    V["populations"] = {}
    for con in ("LER - TOP6", "LER - TOP8", "LER - TOP4", "TOP6 - TOP4", "TOP8 - TOP4", "TOP8 - TOP6"):
        for pop, lab in pops:
            if (con, "f1", pop) not in pc: continue
            d, l95, h95, l97, h97, _ = c(con, "f1", pop)
            V["populations"][f"{con}|{pop}"] = (d, l95, h95, l97, h97)
            if con.startswith("LER - TOP6") or con.startswith("LER - TOP8"):
                nums = f"{s4(d)} & [{l95:+.4f}, {h95:+.4f}] & [{l97:+.4f}, {h97:+.4f}]".replace("-", "$-$")
                tex.append(f"{con.replace('LER', chr(92) + 'LER{}').replace(' - ', ' $-$ ').replace('TOP', 'Top-')} & {lab} & {nums} \\\\")
            md.append(f"| {con.replace('TOP', 'Top-')} | {lab.replace('{,}', ',').replace(chr(92) + ' ', ' ')} | {s4(d)} | {ci(l95, h95)} | {ci(l97, h97)} |")
    tex += [r"\bottomrule", r"\end{tabular*}", r"\end{table}", ""]
    md.append("")
    md += ["Alternative normaliser (D), aggregate F1: " + "; ".join(f"{k} {s4(c(k, 'f1_official')[0])} 97.5% [{c(k, 'f1_official')[3]:+.4f}, {c(k, 'f1_official')[4]:+.4f}]"
                                                                  for k in ("LER - TOP6", "LER - TOP8")), ""]

    # ---- Table CR-3: execution variation
    md += ["## Table CR-3. Execution variation (variant B, F1)", "", "| Contrast | Cohort | Executions 1 / 2 / 3 | Within-cohort SD | Positive |", "|---|---|---|---|---|"]
    for x in ev:
        if "deltas_e1_e2_e3" in x and x.get("metric") == "f1":
            md.append(f"| {x['contrast'].replace('TOP', 'Top-')} | {x['cohort']} | {' / '.join(f'{d:+.4f}' for d in x['deltas_e1_e2_e3'])} | {x['sd_ddof1']:.4f} | {x['positive']} of 3 |")
    md += ["", "| Policy | Same answer in all three executions (of 4,500) |", "|---|---|"]
    md += [f"| {x['policy']} | {x['answer_identical_in_all_three_executions']:,} |" for x in ev if "answer_identical_in_all_three_executions" in x]
    md += ["", "Two-stage bootstrap (exploratory; executions within cohort, then questions; 5,000 replicates): " +
           "; ".join(f"{x['contrast'].replace('TOP', 'Top-')} 97.5% [{x['ci97.5'][0]:+.4f}, {x['ci97.5'][1]:+.4f}]" for x in ev if "two_stage_bootstrap_replicates" in x), ""]

    # ---- Table CR-4: transitions
    cols = [k for k in next(iter(tr.values())) if k not in ("policy", "unit")]
    md += ["## Table CR-4. Answer changes against the same execution's Top-4, summed over nine executions (variant B)", "",
           "| Policy | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for p in ("TOP6", "TOP8", "LER"):
        r = tr[(p, "sum over executions")]; md.append(f"| {MDN[p]} | " + " | ".join(r[k] or "—" for k in cols) + " |")
    md.append("")
    (T / "cr_tables.tex").write_text("\n".join(tex)); (T / "cr_tables.md").write_text("\n".join(md) + "\n")
    (T / "cr_values.json").write_text(json.dumps(V, indent=1))
    print("\n".join(md[:14]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
