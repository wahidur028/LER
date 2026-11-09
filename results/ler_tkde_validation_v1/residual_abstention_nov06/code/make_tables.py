#!/usr/bin/env python3
"""Tables, a LaTeX table and deterministic examples from outputs/SUMMARY.json and records/ (no new computation
beyond counting). Run after analyze_residual.py."""
import hashlib
import json
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parents[1]
S = json.loads((OUT / "outputs/SUMMARY.json").read_text())
rows = [json.loads(l) for l in open(OUT / "records/triggers_1462.jsonl", encoding="utf-8")]
U = [r for r in rows if not r["answered"]]
DS = ("hotpotqa", "2wiki", "musique")
DSN = {"hotpotqa": "HotpotQA", "2wiki": "2Wiki", "musique": "MuSiQue"}
STAGES = [("support_absent_budget", "Support absent: more than two passages missing"),
          ("support_absent_selection", "Support absent: selection miss (at most two missing)"),
          ("support_clipped", "Support selected but beyond the 1,800-character display"),
          ("reader_abstained", "Support visible: reader wrote NOT_FOUND on both attempts"),
          ("reader_answer_rejected", "Support visible: answer failed the P1 lexical check"),
          ("reader_malformed_output", "Support visible: output had no answer line")]
CF = S["counterfactual_existing_executions"]
N = len(U)


def pc(n, d=N):
    return f"{100 * n / d:.1f}"


md = ["# Residual abstentions: tables", "",
      "Population: 804 of the 1,462 initial abstentions that LER leaves unanswered (AV2_AV3 cohorts 101-103,",
      "LER_MATCHED arm). Each question has one primary stage, the first point of failure in pipeline order.", "",
      "## Table 1. Primary failure stage", "",
      "| Stage | HotpotQA | 2Wiki | MuSiQue | Total | % of 804 | Class A | Class B | Whole-pool answered | Never answered (any saved execution) |",
      "|---|---|---|---|---|---|---|---|---|---|"]
for s, lab in STAGES:
    byd = [S["stage_by_dataset"][d][s] for d in DS]
    n = S["stage_overall"][s]
    md.append(f"| {lab} | " + " | ".join(map(str, byd)) + f" | {n} | {pc(n)} | {S['stage_by_class']['A'][s]} | {S['stage_by_class']['B'][s]} | "
              f"{CF[s]['whole_pool_answered']} | {CF[s]['never_answered_by_any_existing_execution']} |")
md.append(f"| **Total** | " + " | ".join(str(S["stage_by_dataset"][d]["n"]) for d in DS) + f" | {N} | 100.0 | "
          f"{S['stage_by_class']['A']['n']} | {S['stage_by_class']['B']['n']} | {CF['all']['whole_pool_answered']} | {CF['all']['never_answered_by_any_existing_execution']} |")
md += ["", "'Never answered' = no answer in the whole-pool arm, any of the four four-policy arms, or any of the 12 CR-v1",
       "unit executions (TOP4, TOP6, TOP8, LER x 3 executions). These executions differ in policy and, for CR-v1, in",
       "the initial reader; the column is a descriptive union, not a matched comparison.", "",
       "## Table 2. By cohort", "", "| Stage | Cohort 1 | Cohort 2 | Cohort 3 |", "|---|---|---|---|"]
for s, lab in STAGES:
    md.append(f"| {lab} | " + " | ".join(str(S["stage_by_cohort"][c][s]) for c in ("101", "102", "103")) + " |")
md.append("| Total | " + " | ".join(str(S["stage_by_cohort"][c]["n"]) for c in ("101", "102", "103")) + " |")
md += ["", "## Table 3. Unanswered by question type", "",
       "| Dataset / type | Initial abstentions | Unanswered | Budget | Selection | Clip | Abstained | Rejected | Malformed |",
       "|---|---|---|---|---|---|---|---|---|"]
for k, v in S["by_question_type"].items():
    md.append(f"| {k} | {v['triggers']} | {v['unanswered']} | " + " | ".join(str(v.get(s, 0)) for s, _ in STAGES) + " |")
sel = S["selection_subtypes"]; rk = S["selection_missed_gold_ler_rank"]
ge7 = sum(v for k, v in rk.items() if k != "None" and int(k) >= 7)
dep = S["completion_depth_ler_by_stage"]["support_absent_selection"]
md += ["", "## Table 4. Selection misses (329) and budget cases (58)", "",
       f"* Missing from E0: {S['selection_missing_from_E0']} (selection); {S['budget_missing_from_E0']} (budget).",
       f"* Missed gold passages: {sum(rk.values())} = gold groups still absent AFTER repair in the 329 selection-miss cases "
       f"(one per group; no missed group has more than one member passage); unlinked (title absent from E0 text) "
       f"{S['selection_missed_gold_linked'].get('False', 0)}, linked {S['selection_missed_gold_linked'].get('True', 0)}.",
       f"* LER rank of each missed gold passage ({sum(rk.values())} passages; ranks 1-2 are the selected slots): rank 3 in {rk.get('3', 0)}, "
       f"ranks 4-6 in {sum(rk.get(str(i), 0) for i in (4, 5, 6))}, rank 7 or lower in {ge7}.",
       "* Per case (329), rank of the best-ranked missed passage: " + ", ".join(
           f"{lab} in {n}" for lab, n in zip(("rank 3", "ranks 4-6", "rank 7 or lower"),
                                             (sum(1 for r in U if r['stage'] == 'support_absent_selection' and f(min(m['ler_rank'] for m in r['miss_detail'])))
                                              for f in (lambda x: x == 3, lambda x: 4 <= x <= 6, lambda x: x >= 7)))) + ".",
       f"* Slot occupants: {sel.get('unlinked_gold_displaced_by_linked_passage', 0)} cases where an unlinked gold passage lost a slot to a linked non-gold passage; "
       f"{sel.get('unlinked_gold_outscored_by_unlinked_passage', 0)} where an unlinked non-gold passage scored higher; {sel.get('linked_gold_outranked', 0)} where the gold passage was linked but outranked.",
       f"* LER completion depth (passages from the LER ranking needed to complete support), selection misses: {dep}.",
       f"* Budget cases, completion depth: {S['completion_depth_ler_by_stage']['support_absent_budget']}.",
       f"* Other rules at k = 2 (from logged scores): question-only order would complete {S['alt_rule_would_complete_at_k2']['support_absent_selection']['question_only']} of 329 selection misses; "
       f"conditioned score without the link prior {S['alt_rule_would_complete_at_k2']['support_absent_selection']['conditioned_nolink']}. These rules would also lose cases LER completes.",
       f"* Whole-pool rereading shows full support for {S['whole_pool_visible_for_evidence_stage']['support_absent_selection']['pool_visible']} of 329 selection misses and "
       f"{S['whole_pool_visible_for_evidence_stage']['support_absent_budget']['pool_visible']} of 58 budget cases, and answers {CF['support_absent_selection']['whole_pool_answered']} and {CF['support_absent_budget']['whole_pool_answered']}.",
       "", "## Table 5. Reader-stage detail (400 with all supporting text visible)", ""]
v = S["visible_support_answered_vs_unanswered"]
md += [f"* Gold answer string present in the rendered prompt: {v['all']['unanswered']['gold_in_rendered_prompt']} of {v['all']['unanswered']['n']} unanswered (and {v['all']['answered']['gold_in_rendered_prompt']} of {v['all']['answered']['n']} answered).",
       f"* Class A share: {v['all']['unanswered']['class_A']} of 400 unanswered versus {v['all']['answered']['class_A']} of 631 answered (visible support).",
       f"* Rejected answers: {S['rejected_answers']}.",
       f"* Attempt patterns, all 804: {S['attempt_kinds_unanswered']}; every request finished with done_reason stop; context-overflow flags {S['overflow_risk_unanswered']}.",
       f"* Malformed attempts: {S['malformed_attempts']}.",
       "* Exploratory quote heuristic (gold sentence token recall >= 0.7 in the reader's Support quote), reader_abstained: "
       f"{S['quote_location_heuristic']['reader_abstained']}.",
       "* Exploratory chain explicitness (every gold passage title named in the question or another gold passage), visible support:"]
for d in DS:
    a_, u_ = v[d]["answered"], v[d]["unanswered"]
    md.append(f"  * {DSN[d]}: answered {a_['chain_explicit']}/{a_['multi_group']}, unanswered {u_['chain_explicit']}/{u_['multi_group']}.")
md += ["", "## Table 6. Execution variability", "",
       f"* A separate execution of the same LER policy on the same 1,462 triggers (four-policy LER_k2, 2026-10-19) answered "
       f"{S['four_policy_LER_k2_rerun_answered_of_804']} of the 804 and left {S['four_policy_LER_k2_rerun_unanswered_of_658']} of the 658 answered questions unanswered."]
(OUT / "outputs/TABLES.md").write_text("\n".join(md) + "\n")

# LaTeX table (main-text candidate)
tex = [r"\begin{table}[!t]", r"\centering", r"\caption{Primary failure stage of the 804 abstentions that \LER{} leaves unanswered",
       r"(cohorts 1--3). Each case is assigned to the first failing stage. Visible: every annotated supporting text",
       r"appears in the logged repair prompt. Pool: answered by whole-pool rereading. Never: no answer in any saved",
       r"execution (whole pool, four ranking policies, twelve common-reader runs).}", r"\label{tab:residual-abstentions}",
       r"\footnotesize", r"\setlength{\tabcolsep}{2.5pt}", r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
       r"Stage & HQA & 2Wiki & MSQ & Total (\%) & Pool & Never \\", r"\midrule",
       r"\multicolumn{7}{@{}l}{\textit{Annotated support not visible}} \\"]
short = {"support_absent_budget": r"\quad More than two passages missing", "support_absent_selection": r"\quad Selection miss",
         "support_clipped": r"\quad Beyond display limit", "reader_abstained": r"\quad Abstained twice",
         "reader_answer_rejected": r"\quad Answer rejected (P1)", "reader_malformed_output": r"\quad No answer line"}
for s, _ in STAGES:
    if s == "reader_abstained":
        tex.append(r"\multicolumn{7}{@{}l}{\textit{All supporting text visible}} \\")
    n = S["stage_overall"][s]
    tex.append(f"{short[s]} & " + " & ".join(str(S["stage_by_dataset"][d][s]) for d in DS)
               + f" & {n} ({pc(n)}) & {CF[s]['whole_pool_answered']} & {CF[s]['never_answered_by_any_existing_execution']} \\\\")
tex += [r"\midrule", "Total & " + " & ".join(str(S["stage_by_dataset"][d]["n"]) for d in DS)
        + f" & {N} (100.0) & {CF['all']['whole_pool_answered']} & {CF['all']['never_answered_by_any_existing_execution']} \\\\",
        r"\bottomrule", r"\end{tabular}", r"\end{table}"]
(OUT / "outputs/table_residual_abstentions.tex").write_text("\n".join(tex) + "\n")

# deterministic examples (three per stage, lowest SHA-256 of cohort|dataset|id)
def h(r):
    return hashlib.sha256(f"{r['cohort']}|{r['dataset']}|{r['example_id']}".encode()).hexdigest()
ex = ["# Examples (deterministic: three per stage, lowest SHA-256 of cohort|dataset|id)", "",
      "For qualitative inspection only; not a random or representative sample.", ""]
for s, lab in STAGES:
    ex += [f"## {lab}", ""]
    for r in sorted([r for r in U if r["stage"] == s], key=h)[:3]:
        ex.append(f"* cohort {r['cohort']}, {r['dataset']}/{r['qtype']}, class {r['class']}, `{r['example_id']}`: "
                  f"{r['question']} | gold: {r['gold_answer']} | missing from E0: {r['missing_from_E0']} | "
                  f"rejected answer: {r['rejected_answer'] or '-'} | whole pool answered: {r['pool_answered']}")
    ex.append("")
(OUT / "outputs/EXAMPLES.md").write_text("\n".join(ex))
print("tables written")
