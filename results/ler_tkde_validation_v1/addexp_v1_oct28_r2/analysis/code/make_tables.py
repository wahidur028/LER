"""LaTeX tables for the additional experiments. Every value is read from analysis/B/results.json and analysis/secondary/*.csv."""
from __future__ import annotations
import csv, json
from pathlib import Path
C = Path(__file__).resolve().parents[2]; T = C / "tables"; T.mkdir(exist_ok=True)
R = json.load(open(C / "analysis/B/results.json")); SEC = C / "analysis/secondary"
P, K = R["policies"], R["contrasts"]["f1"]
def rd(n): return list(csv.DictReader(open(SEC / n)))
ADM = {(r["study"], r["policy"]): r for r in rd("admissions.csv") if r["group"] == "all"}
R12 = {r["policy"]: r for r in rd("resources_study12.csv")}; R3 = {r["policy"]: r for r in rd("resources_study3.csv")}
PD = {(r["study"], r["dataset"], r["contrast"]): r for r in rd("per_dataset_contrasts.csv")}
CL = {(r["class"], r["contrast"]): r for r in rd("class_contrasts.csv") if r["metric"] == "f1"}
BR = {(r["study"], r["contrast"]): r for r in rd("bridge_exclusion.csv")}
def f(x): return f"{float(x):.4f}"
def s(x): return f"{float(x):+.4f}".replace("-", "$-$") if False else f"{float(x):+.4f}"
def iv(lo, hi): return f"[{s(lo)},\\,{s(hi)}]"
def ci(n): r = K[n]; return f"${s(r['delta'])}$ & ${iv(*r['ci95'])}$ & ${iv(*r['ci_bonferroni'])}$"
def n0(x): return f"{float(x):,.0f}".replace(",", "{,}")
def pct(x): return f"{100 * float(x):.1f}"
def wrap(cap, label, spec, body, star=False, size="footnotesize"):
    e = "table*" if star else "table"; w = "0.98\\textwidth" if star else "0.98\\columnwidth"
    return f"\\begin{{{e}}}[!tbp]\n\\centering\n\\caption{{{cap}}}\n\\label{{{label}}}\n\\{size}\n\\renewcommand{{\\arraystretch}}{{1.05}}\n\\setlength{{\\tabcolsep}}{{2pt}}\n\\begin{{tabular*}}{{{w}}}\n{{@{{\\extracolsep{{\\fill}}}}{spec}@{{}}}}\n\\toprule\n{body}\n\\bottomrule\n\\end{{tabular*}}\n\\end{{{e}}}\n"

# Study 1
rows = []
for lab, p in (("Append two", "S_APPEND2"), ("ICR-Q", "S_ICR_Q"), ("\\LER{}", "S_LER")):
    a, r = ADM[("12", p)], R12[p]
    rows.append(f"{lab} & {f(P[p]['macro_f1'])} & {f(P[p]['macro_em'])} & {pct(a['support_complete'])} & {pct(a['answered_rate'])} & {float(r['selection_s_per_abstention']):.2f} & {float(r['total_repair_latency_s_per_abstention']):.2f} & {n0(float(r['prompt_tokens_per_abstention']) + float(r['completion_tokens_per_abstention']))} & {float(r['generation_calls_per_abstention']):.2f} \\\\")
b1 = ("Selector & $F_1$ & EM & Compl.\\,\\% & Ans.\\,\\% & Sel.\\,s & Repair\\,s & Tokens & Calls \\\\\n\\midrule\n" + "\n".join(rows) +
      "\n\\midrule\n\\multicolumn{9}{@{}l@{}}{\\textit{Paired $F_1$ difference [95\\% CI]; [Bonferroni CI, $m=5$] where marked}} \\\\\n"
      f"\\multicolumn{{9}}{{@{{}}l@{{}}}}{{\\LER{{}} $-$ ICR-Q (primary): ${s(K['LER_minus_ICRQ']['delta'])}$ ${iv(*K['LER_minus_ICRQ']['ci95'])}$; ${iv(*K['LER_minus_ICRQ']['ci_bonferroni'])}$}} \\\\\n"
      f"\\multicolumn{{9}}{{@{{}}l@{{}}}}{{\\LER{{}} $-$ Append two (replication): ${s(K['d_full_LER_minus_Append2']['delta'])}$ ${iv(*K['d_full_LER_minus_Append2']['ci95'])}$}} \\\\\n"
      f"\\multicolumn{{9}}{{@{{}}l@{{}}}}{{ICR-Q $-$ Append two: ${s(K['ICRQ_minus_Append2']['delta'])}$ ${iv(*K['ICRQ_minus_Append2']['ci95'])}$}} \\\\")
t1 = wrap("Matched selectors on 4{,}500 questions with fresh repair responses on 1{,}462 recorded abstentions, averaged over three executions. "
          "$F_1$ and EM: end-to-end dataset macros. Other columns: per-abstention means of support completion, answered share, selection time, repair time, reader tokens and reader calls. "
          "Append two reuses the recorded question-only order, so its selection time is zero in this study. ICR-Q also runs two attention forward passes (2{,}635 tokens per abstention) on a separate 16\\,GB selector model.",
          "tab:addexp-selection", "lrrrrrrrr", b1, size="scriptsize")

# Study 2
rows = []
for lab, p, q in (("Titles shown", "S_LER", "S_APPEND2"), ("Titles removed", "T_COND", "T_QONLY")):
    rows.append(f"{lab} & {f(P[p]['macro_f1'])} & {pct(ADM[('12', p)]['support_complete'])} & {f(P[q]['macro_f1'])} & {pct(ADM[('12', q)]['support_complete'])} \\\\")
b2 = (" & \\multicolumn{2}{c}{Conditioned} & \\multicolumn{2}{c}{Question only} \\\\\n\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\nSelector input & $F_1$ & Compl.\\,\\% & $F_1$ & Compl.\\,\\% \\\\\n\\midrule\n" + "\n".join(rows) +
      "\n\\midrule\n\\multicolumn{5}{@{}l@{}}{\\textit{Paired $F_1$ difference [95\\% CI]; [Bonferroni CI, $m=5$]}} \\\\\n"
      f"\\multicolumn{{5}}{{@{{}}l@{{}}}}{{$d_{{\\mathrm{{full}}}}$ (reference): ${s(K['d_full_LER_minus_Append2']['delta'])}$ ${iv(*K['d_full_LER_minus_Append2']['ci95'])}$}} \\\\\n"
      f"\\multicolumn{{5}}{{@{{}}l@{{}}}}{{$d_{{\\mathrm{{removed}}}}$: ${s(K['d_removed']['delta'])}$ ${iv(*K['d_removed']['ci95'])}$; ${iv(*K['d_removed']['ci_bonferroni'])}$}} \\\\\n"
      f"\\multicolumn{{5}}{{@{{}}l@{{}}}}{{Change: ${s(K['change']['delta'])}$ ${iv(*K['change']['ci95'])}$; ${iv(*K['change']['ci_bonferroni'])}$}} \\\\")
t2 = wrap("Title-metadata sensitivity on the same 4{,}500 questions. Titles and metadata are removed from selector inputs only; the reader always sees original passages. The conditioned, titles-removed selector has no link prior. Compl.: annotated support complete after repair, per abstention.",
          "tab:addexp-title", "lrrrr", b2)

# Study 3
rows = []
for lab, p in (("\\LER{} pipeline", "LER"), ("Iter-RetGen $T{=}1$", "IRG_T1"), ("Iter-RetGen $T{=}2$", "IRG_T2"), ("Iter-RetGen $T{=}3$", "IRG_T3")):
    a, r = ADM[("3", p)], R3[p]
    rows.append(f"{lab} & {f(P[p]['macro_f1'])} & {f(P[p]['macro_em'])} & {pct(a['answered_rate'])} & {pct(a['zero'])} & {n0(float(r['prompt_tokens_per_question']) + float(r['completion_tokens_per_question']))} & {float(r['generation_calls_per_question']):.2f} & {float(r['latency_s_per_question']):.2f} \\\\")
def L(n, tag, b=True): 
    r = K[n]; x = f"; ${iv(*r['ci_bonferroni'])}$" if b else ""
    return f"\\multicolumn{{8}}{{@{{}}l@{{}}}}{{{tag}: ${s(r['delta'])}$ ${iv(*r['ci95'])}${x}}} \\\\"
b3 = ("System & $F_1$ & EM & Ans.\\,\\% & Zero\\,\\% & Tokens & Calls & Time\\,s \\\\\n\\midrule\n" + "\n".join(rows) +
      "\n\\midrule\n\\multicolumn{8}{@{}l@{}}{\\textit{Paired $F_1$ difference [95\\% CI]; [Bonferroni CI, $m=5$] where marked}} \\\\\n" +
      "\n".join([L("LER_minus_IRG_T2", "\\LER{} $-$ $T{=}2$ (primary)"), L("LER_minus_IRG_T3", "\\LER{} $-$ $T{=}3$ (primary)"), L("LER_minus_IRG_T1", "\\LER{} $-$ $T{=}1$ (secondary)", False)]))
t3 = wrap("Closed-pool Iter-RetGen adaptation and a fresh \\LER{} pipeline on 300 questions, three executions. Answers were identical across executions. "
          "Scores: end-to-end dataset macros. Ans.: questions answered; Zero: answered with $F_1=0$. Resources: per-question means including cross-encoder time, with models loaded. Iter-RetGen endpoints are cumulative.",
          "tab:addexp-iterative", "lrrrrrrr", b3, size="scriptsize")

# Supplement
rows = []
for lab, st, n in (("\\LER{} $-$ ICR-Q", "12", "LER_minus_ICRQ"), ("$d_{\\mathrm{full}}$", "12", "d_full_LER_minus_Append2"), ("$d_{\\mathrm{removed}}$", "12", "d_removed"), ("Change", "12", "change"), ("\\LER{} $-$ $T{=}2$", "3", "LER_minus_IRG_T2"), ("\\LER{} $-$ $T{=}3$", "3", "LER_minus_IRG_T3")):
    c = [f"${s(PD[(st, d, n)]['delta'])}$ ${iv(PD[(st, d, n)]['ci95_lo'], PD[(st, d, n)]['ci95_hi'])}$" for d in ("hotpotqa", "2wiki", "musique")]
    rows.append(f"{lab} & " + " & ".join(c) + " \\\\")
b4 = "Contrast & HotpotQA & 2WikiMultihopQA & MuSiQue \\\\\n\\midrule\n" + "\n".join(rows)
t4 = wrap("Secondary per-dataset $F_1$ differences with nominal 95\\% CIs. Studies 1 and 2: 1{,}500 questions per dataset; Study 3: 100.", "tab:addexp-datasets", "llll", b4, star=True)
rows = []
for cl, n_ in (("A", "Class A"), ("B", "Class B")):
    for lab, n in (("\\LER{} $-$ ICR-Q", "LER_minus_ICRQ"), ("$d_{\\mathrm{removed}}$", "d_removed"), ("Change", "change")):
        r = CL[(cl, n)]
        rows.append(f"{n_} ({r['n']}) & {lab} & ${s(r['macro9'])}$ & ${s(r['pooled'])}$ & ${iv(r['ci95_lo'], r['ci95_hi'])}$ & ${iv(r['bonf6_lo'], r['bonf6_hi'])}$ \\\\")
b5 = "Class ($n$) & Contrast & Macro & Pooled & 95\\% CI & Bonferroni CI ($m=6$) \\\\\n\\midrule\n" + "\n".join(rows)
t5 = wrap("Within-class $F_1$ differences on recorded abstentions, averaged over three executions. Macro: mean over the nine cohort-by-dataset strata; intervals are for the macro estimate. The six-contrast family was enumerated after the primary results were available.", "tab:addexp-classes", "llrrcc", b5, star=True)
rows = []
for lab, st, n in (("\\LER{} $-$ ICR-Q", "12", "LER_minus_ICRQ"), ("$d_{\\mathrm{full}}$", "12", "d_full_LER_minus_Append2"), ("$d_{\\mathrm{removed}}$", "12", "d_removed"), ("Change", "12", "change"), ("\\LER{} $-$ $T{=}2$", "3", "LER_minus_IRG_T2"), ("\\LER{} $-$ $T{=}3$", "3", "LER_minus_IRG_T3")):
    r = BR[(st, n)]
    rows.append(f"{lab} & {n0(r['n_retained'])} & {r['n_excluded']} & ${s(r['delta'])}$ & ${iv(r['ci95_lo'], r['ci95_hi'])}$ & ${iv(r['bonf_lo'], r['bonf_hi'])}$ \\\\")
b6 = "Contrast & Retained & Excluded & Difference & 95\\% CI & Bonferroni CI \\\\\n\\midrule\n" + "\n".join(rows)
t6 = wrap("Sensitivity excluding 2WikiMultihopQA bridge-comparison questions. Strata keep equal weight, so these are conditional-population scores. Bonferroni intervals use $m=5$.", "tab:addexp-bridge", "lrrrcc", b6, star=True)
(T / "addexp_main_tables.tex").write_text("\n".join([t1, t2, t3])); (T / "addexp_supplement_tables.tex").write_text("\n".join([t4, t5, t6]))
print("tables written")
