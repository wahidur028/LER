#!/usr/bin/env python3
"""Render the CAO-v1 analysis CSVs as Markdown appendix tables (no new computation). Writes analysis/HANDOVER_TABLES.md."""
import csv, json, sys
from pathlib import Path
from collections import defaultdict

A = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/conditional_vs_always_on_v1/analysis")
rd = lambda n: list(csv.DictReader(open(A / n, encoding="utf-8")))
f = lambda x, d=4: f"{float(x):.{d}f}"; s = lambda x, d=4: f"{float(x):+.{d}f}"
ci = lambda r, lv="95", d=4: f"[{s(r[f'ci{lv}_lo'], d)}, {s(r[f'ci{lv}_hi'], d)}]"
L = {(r["policy"], r["scope"]): r for r in rd("DATASET_RESULTS.csv")}
P = ("C", "U1", "U2"); out = ["## Appendix A. Machine-generated tables (from `analysis/*.csv`)", ""]

def table(title, head, rows):
    out.extend([f"### {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""])

scopes = ["aggregate"] + [f"cohort_{c}" for c in ("101", "102", "103")] + [f"dataset_{d}" for d in ("hotpotqa", "2wiki", "musique")]
table("A1. Accuracy levels by scope (3-execution means; macro over strata)", ["Scope", "Policy", "F1", "EM", "Coverage", "Exact", "Non-exact", "Zero-overlap", "Abstain"],
      [[sc, p, f(L[(p, sc)]["f1"]), f(L[(p, sc)]["em"]), f(L[(p, sc)]["coverage"]), f(L[(p, sc)]["exact_per_execution"], 1), f(L[(p, sc)]["non_exact_admitted_per_execution"], 1),
        f(L[(p, sc)]["zero_overlap_admitted_per_execution"], 1), f(L[(p, sc)]["abstentions_per_execution"], 1)] for sc in scopes for p in P])
table("A2. Resources per question by scope", ["Scope", "Policy", "Input tok", "Output tok", "Total tok", "Calls", "CE pairs", "Policy s"],
      [[sc, p, f(L[(p, sc)]["input_tokens"], 0), f(L[(p, sc)]["output_tokens"], 0), f(L[(p, sc)]["total_tokens"], 0), f(L[(p, sc)]["reader_calls"], 3),
        f(L[(p, sc)]["ce_pairs"], 2), f(L[(p, sc)]["policy_s"], 2)] for sc in scopes for p in P])
ex = [f"c{c}_e{e}" for c in ("101", "102", "103") for e in (1, 2, 3)]
table("A3. Per execution (cohort_execution): F1 and total tokens", ["Execution", "C F1", "U2 F1", "U1 F1", "C tok", "U2 tok", "U1 tok"],
      [[u] + [f(L[(p, u)]["f1"]) for p in ("C", "U2", "U1")] + [f(L[(p, u)]["total_tokens"], 0) for p in ("C", "U2", "U1")] for u in ex])
PE = {(r["unit"], r["contrast"], r["metric"]): float(r["delta"]) for r in rd("PER_EXECUTION_DELTAS.csv")}
table("A4. Per-execution observed ΔF1 (execution e of C paired with execution e of U)", ["Execution", "C − U2", "C − U1", "U2 − U1"],
      [[u] + [s(PE[(u, c, "f1")]) for c in ("C - U2", "C - U1", "U2 - U1")] for u in ex])
pc = rd("PAIRED_CONTRASTS.csv")
table("A5. Accuracy contrasts, all populations (95% paired stratified bootstrap)", ["Population", "Contrast", "Metric", "Δ", "95% CI", "Status"],
      [[r["population"], r["contrast"], r["metric"], s(r["delta"]), ci(r), r["status_95"]] for r in pc])
rc = [r for r in rd("RESOURCE_COMPARISON.csv") if r.get("metric")]
table("A6. Resource contrasts (aggregate)", ["Contrast", "Metric", "Scope", "Δ", "95% CI", "97.5% CI"],
      [[r["policy"], r["metric"], r["scope"], s(r["delta"], 3), "[" + ", ".join(s(x, 3) for x in json.loads(r["ci95"].replace("'", '"'))) + "]",
        "[" + ", ".join(s(x, 3) for x in json.loads(r["ci97.5"].replace("'", '"'))) + "]"] for r in rc])
ep = rd("ERROR_PENALTY_RESULTS.csv")
table("A7. Error-penalty contrasts, all populations (98.33% Bonferroni)", ["Population", "Contrast", "Penalty", "Δ", "98.33% CI", "Status"],
      [[r["population"], r["contrast"], r["metric"].replace("utility_", ""), s(r["delta"]), ci(r, "98.33"), r["status_main_level"]] for r in ep])
lv = [[p, *(f(L[(p, "aggregate")][f"utility_c{c}"]) for c in ("0.5", "1", "2"))] for p in P]
table("A8. Error-penalty levels (aggregate)", ["Policy", "c = 0.5", "c = 1", "c = 2"], lv)
T = defaultdict(int)
for r in rd("ANSWER_TRANSITIONS.csv"): T[(r["comparison"], r["C_TOP4_outcome"], r["first_policy_outcome"], r["second_policy_outcome"])] = int(r["question_executions"])
O = ("exact", "non-exact", "abstention")
for comp in ("C vs U2", "C vs U1", "U2 vs U1"):
    a, b = comp.split(" vs ")
    table(f"A9. Transitions {comp} (rows: {a} outcome, columns: {b} outcome; 13,500 question-executions), by C's Top-4 outcome",
          ["C Top-4", f"{a} \\ {b}"] + list(O), [[t, x] + [T[(comp, t, x, y)] for y in O] for t in O for x in O])
(A / "HANDOVER_TABLES.md").write_text("\n".join(out) + "\n", encoding="utf-8"); print(len(out), "lines")
