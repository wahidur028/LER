"""Summary tables recomputed from outputs/VERIFICATION.json (itself computed from saved records).
Writes outputs/summary_tables.csv (long format) and outputs/SUMMARY_TABLES.md. CPU only."""
from __future__ import annotations
import csv, json
from pathlib import Path

RV = Path(__file__).resolve().parent.parent
D = json.loads((RV / "outputs/VERIFICATION.json").read_text())
RC, QF, CP = D["recomputed_cells_original_selection"], D["question_only_P20_fusion"], D["closed_pool"]
DIAG = json.loads((RV / "original/outputs/conditioned_retrieval.json").read_text())["cells"]
CONDS = ["cond+10", "qonly+10", "cond+20", "qonly+20"]
long, md = [], []


def pct(a, b): return f"{100 * a / b:.1f}%" if b else "n/a"
def rng(x): return f"{x[0]}–{x[1]}" if isinstance(x, list) and x[0] != x[1] else str(x[0] if isinstance(x, list) else x)


def table(title, note, head, rows, tid):
    md.extend([f"## {tid}. {title}", "", note, "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
    for r in rows:
        md.append("| " + " | ".join(str(v) for v in r) + " |"); long.append({"table": tid, **dict(zip(head, r))})
    md.append("")


# T1 answer rates of the ORIGINAL LER selection, by evidence class (open retrieval, cohort 1) + closed-pool references
rows = []
for P in (20, 50):
    for cl in ("A", "B", "C"):
        x = RC[f"P{P}|{cl}|all"]; rows.append([f"Open, P = {P}", f"Class {cl}", x["n"], x["answered"], pct(x["answered"], x["n"]), x["exact"]])
    a, b = RC[f"P{P}|A|all"], RC[f"P{P}|B|all"]
    rows.append([f"Open, P = {P}", "A + B (pool complete)", a["n"] + b["n"], a["answered"] + b["answered"], pct(a["answered"] + b["answered"], a["n"] + b["n"]), a["exact"] + b["exact"]])
c1, cp = CP["101"], CP["pooled"]
rows += [["Closed pool, cohort 1", "Class B", c1["class_B"], c1["class_B_answered"], pct(c1["class_B_answered"], c1["class_B"]), c1["class_B_exact"]],
         ["Closed pool, cohort 1", "A + B (all)", c1["triggers"], c1["class_A_answered"] + c1["class_B_answered"], pct(c1["class_A_answered"] + c1["class_B_answered"], c1["triggers"]), c1["class_A_exact"] + c1["class_B_exact"]],
         ["Closed pool, cohorts 1–3 pooled", "Class B", cp["class_B"], cp["class_B_answered"], pct(cp["class_B_answered"], cp["class_B"]), cp["class_B_exact"]]]
table("LER answer rates by original evidence class (original selection, no added retrieval)",
      "Answered = admitted answer (not NOT_FOUND); exact = project EM. Open: AV4 cohort 1. Closed: AV2_AV3 evidence_transitions.csv. Descriptive; no test.",
      ["Setting", "Population", "n", "Answered", "Rate", "Exact"], rows, "T1")

# T2 passage-level support completion and paired transitions (original class kept)
rows = []
for t in D["transitions"]:
    if t["dataset"] != "all": continue
    rows.append([f"P = {t['P']}", t["class"], t["condition"], t["n"], t["original_complete"], t["expanded_complete"], t["net"],
                 rng(t["gained"]), rng(t["lost"]), rng(t["unchanged_complete"]), rng(t["unchanged_incomplete"]), "exact" if t["exact"] else "bounds"])
for P in (20, 50):
    x = DIAG[f"P{P}|all|all"]
    for cd in CONDS: rows.append([f"P = {P}", "all", cd, x["n"], x["pool"], x[cd], x[cd] - x["pool"], "", "", "", "", "net only"])
table("Annotated-support passage completion: original selection versus each expansion (diagnostic aggregates; transitions derived)",
      "Completion = every gold group has a passage in E0 + the 2 added passages. Class A and C transitions follow from the definitions "
      "(A: E0 already complete and kept; C: the original pool cannot complete). Class B per-question transitions were not saved: ranges are logical bounds.",
      ["Budget", "Class", "Condition", "n", "Original complete", "Expanded complete", "Net", "Gained", "Lost", "Unchanged complete", "Unchanged incomplete", "Status"], rows, "T2")

# T3 visibility bounds
rows = []
for v in D["visibility_bounds"]:
    if v["dataset"] != "all" or v["class"] not in ("B", "C", "all"): continue
    rows.append([f"P = {v['P']}", v["class"], v["condition"], v["passage_complete"], v["display_infeasible_in_cell"],
                 v["measured_visible"] if v["measured"] else rng(v["support_text_visible_bounds"]), "measured from prompts" if v["measured"] else "bound (no prompts)"])
table("Supporting text visible after formatting and the 1,800-character clip",
      "Original selection: measured with the score_v2 L3 rule on the logged prompts. Expansions: no reader prompts exist, so only bounds: "
      "passage completion implies displayable support except in questions whose supporting text lies beyond the clip (display-infeasible).",
      ["Budget", "Class", "Condition", "Passage complete", "Display-infeasible questions", "Support text visible", "Basis"], rows, "T3")

# T4 budget decomposition (MuSiQue and all), classes B and C
rows = []
for r in D["budget_decomposition"]:
    if r["dataset"] not in ("musique", "all"): continue
    point = lambda x: not isinstance(x, list) or x[0] == x[1]
    rows.append([f"P = {r['P']}", r["class"], r["dataset"], r["condition"], r["n"], r["infeasible_k2"], r["a_support_absent_from_candidates"],
                 rng(r["b_needs_more_than_2"]), rng(r["c_selector_miss"]),
                 "exact" if r["exact"] or (point(r["b_needs_more_than_2"]) and point(r["c_selector_miss"])) else "bounds"])
table("Why expanded candidates still fail: (a) support absent, (b) more than two additions needed, (c) selector miss",
      "Budget need = minimum number of passages that match every gold group missing from E0 (exact hitting set; no passage matches two groups). "
      "(a) from the diagnostic's reach counts; (b)/(c) exact only for the question-only control at P = 20, where candidate pools are recomputable.",
      ["Budget", "Class", "Dataset", "Condition", "n", "Need > 2 (any pool)", "(a) absent", "(b) need > 2", "(c) selector miss", "Status"], rows, "T4")

# T5 question-only control at P = 20
rows = []
for Rr in (10, 20):
    for cl in ("all", "B", "C"):
        q = QF[f"P20|{cl}|all|R{Rr}"]; dg = DIAG[f"P20|{cl}|all"]
        rows.append([Rr, cl, q["n"], q["n_novel_eq_R"], q["dropped_any"], q["first20_set_equal"], q["first20_order_equal"], q["reach"], dg[f"qonly+{Rr}_reach"]])
table("Question-only control at P = 20: candidate pools recomputed from the saved top-50 lists",
      "The P + R pool is a fresh fusion at depth P + R (min-max over the deeper lists), not the original pool plus R passages. "
      "It nevertheless kept every original pool member and added exactly R new ones for all 711 abstentions; only scores and order changed.",
      ["R", "Class", "n", "Novel = R", "Original member dropped", "First 20 same set", "First 20 same order", "Reach (recomputed)", "Reach (diagnostic)"], rows, "T5")

# T6 "about half" trace
rows = []
for lab, x in (("Closed, cohort 1", CP["101"]), ("Closed, cohorts 1–3 pooled", CP["pooled"])):
    rows.append([lab, "all abstentions, support text visible after LER", x["visible"], x["visible_exact"], pct(x["visible_exact"], x["visible"])])
    rows.append([lab, "Class B, support text visible after LER", x["class_B_visible"], x["class_B_visible_exact"], pct(x["class_B_visible_exact"], x["class_B_visible"])])
    rows.append([lab, "Class B, passage complete after LER (L2)", x["class_B_cov_after_full"], x["class_B_cov_after_full_exact"], pct(x["class_B_cov_after_full_exact"], x["class_B_cov_after_full"])])
for P in (20, 50):
    a, b = RC[f"P{P}|all|all"], RC[f"P{P}|B|all"]
    rows.append([f"Open, P = {P}", "all abstentions, support text visible after LER", a["text_visible"], a["visible_exact"], pct(a["visible_exact"], a["text_visible"])])
    rows.append([f"Open, P = {P}", "Class B, support text visible after LER", b["text_visible"], b["visible_exact"], pct(b["visible_exact"], b["text_visible"])])
table("Exact answers when the original LER evidence displayed complete support",
      "Source of the earlier 'about half' sentence: AV6/post_queue/visibility_by_outcome.json (486 of 1,031, pooled closed-pool cohorts, all classes). "
      "Exact = project EM. Original LER selection only; no expanded condition has reader output.",
      ["Setting", "Population", "n", "Exact", "Share"], rows, "T6")

(RV / "outputs/SUMMARY_TABLES.md").write_text("# Summary tables (recomputed from saved records)\n\n" + "\n".join(md))
keys = sorted({k for r in long for k in r}, key=lambda k: (k != "table", k))
with (RV / "outputs/summary_tables.csv").open("w", newline="", encoding="utf-8") as h:
    w = csv.DictWriter(h, fieldnames=keys); w.writeheader(); w.writerows(long)
print(len(long), "rows")
