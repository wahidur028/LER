"""Readable A -> B grids and bold/underline mark changes from variant_B_main_values.csv (run build_variant_B_main.py first).

Marks follow each caption's rule, applied to the displayed (rounded) values: higher-is-better for scores, lower for
generations, tokens, calls and time; best/second-best tables give ties the same mark.

    python render_tables.py   -> variant_B_tables.md, mark_changes.csv
"""
from __future__ import annotations
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = list(csv.DictReader(open(HERE / "variant_B_main_values.csv")))
VAL = {(r["loc"], r["row"], r["col"]): r for r in R}


def shown(r, v):
    """Displayed value under A (the manuscript print) or B."""
    return float((r["manuscript"] if v == "A" else r["B_display"]).replace(",", "").replace("+", ""))


LOWER = ("Generations", "tokens", "calls", "time")


def pair_groups():
    """(table, label, [cells], lower_is_better, kind) with kind 'pair' (bold higher) or 'rank' (bold best, underline second)."""
    G = []
    for i in (1, 2, 3):
        for m in ("F1", "EM"):
            G.append(("tab:main", f"Cohort {i} {m}", [("tab:main", f"Cohort {i}", f"{m} RAG baseline"), ("tab:main", f"Cohort {i}", f"{m} LER")], False, "pair"))
    for m in ("F1", "EM"):
        G.append(("tab:main", f"Mean {m}", [("tab:main", "Mean ± SD", f"{m} RAG baseline mean"), ("tab:main", "Mean ± SD", f"{m} LER mean")], False, "pair"))
    for ds in ("HotpotQA", "2WikiMultihopQA", "MuSiQue"):
        for m in ("F1", "EM"):
            G.append(("tab:perdataset", f"{ds} {m}", [("tab:perdataset", ds, f"{m} RAG baseline mean"), ("tab:perdataset", ds, f"{m} LER mean")], False, "pair"))
    pols = ("Append two", "Append four", "Title only", "LER")
    for col in [f"Cohort {i} {m}" for i in (1, 2, 3) for m in ("F1", "EM")] + ["Mean F1", "Mean EM"]:
        G.append(("tab:conditional-expansion", col, [("tab:conditional-expansion", p, col) for p in pols], False, "rank"))
    for loc, rows in (("tab:component-ablation", ("Question-only + title", "Conditioned, no title", "Seeded random k=2", "LER (k=2)")),
                      ("tab:reader-controls", ("Legacy reader contract", "Binary verification", "Re-read only", "k=2, no retry", "k=4, no retry", "LER (k=2)")),
                      ("tab:budget-ablation", ("k=1", "k=2 (LER)", "k=3", "k=4", "Adaptive k (1-4)"))):
        cols = ("Trigger F1", "Trigger EM", "Prompt tokens per trigger" if loc == "tab:budget-ablation" else "Generations per abstention")
        for col in cols:
            G.append((loc, col, [(loc, r, col) for r in rows], any(x in col for x in LOWER), "rank"))
    for loc, rows in (("tab:cost", ("Cohort 1 (473)", "Cohort 2 (496)", "Cohort 3 (493)")), ("tab:cost-datasets", ("HotpotQA", "2WikiMultihopQA", "MuSiQue"))):
        for r in rows:
            for a, b in (("F1 LER", "F1 Whole pool"), ("EM LER", "EM Whole pool"), ("Prompt tokens LER", "Prompt tokens Whole pool")):
                if loc == "tab:cost-datasets" and not a.startswith("Prompt"): a, b = a + " mean", b + " mean"
                G.append((loc, f"{r} {a.split(' LER')[0]}", [(loc, r, a), (loc, r, b)], a.startswith("Prompt"), "pair"))
    for a, b in (("F1 LER mean", "F1 Whole pool mean"), ("EM LER mean", "EM Whole pool mean"), ("Prompt tokens LER", "Prompt tokens Whole pool")):
        G.append(("tab:cost", f"Overall {a.split(' LER')[0]}", [("tab:cost", "Overall", a), ("tab:cost", "Overall", b)], a.startswith("Prompt"), "pair"))
    sys_ = ("IRCoT", "Adaptive-RAG-style", "Search-o1", "THOR", "LER")
    for col in ("F1", "EM", "Total tokens", "LLM calls", "Recorded time (s)"):
        G.append(("tab:baselines", col, [("tab:baselines", s, col) for s in sys_], any(x in col for x in LOWER), "rank"))
    for row in ("Gemma 4 E4B (cohort 3)", "Qwen3-30B-A3B (cohort 3)", "Closed pool (cohort 1)", "Open, P=20 (cohort 1)", "Open, P=50 (cohort 1)"):
        for m in ("F1", "EM"):
            G.append(("tab:generalization", f"{row} {m}", [("tab:generalization", row, f"{m} RAG"), ("tab:generalization", row, f"{m} LER")], False, "pair"))
    return G


def mark(vals, lower, kind):
    if kind == "pair":
        best = min(vals) if lower else max(vals)
        return ["bold" if v == best and vals.count(best) == 1 else "" for v in vals]
    distinct = sorted(set(vals), reverse=not lower)
    return ["bold" if distinct.index(v) == 0 else "underline" if distinct.index(v) == 1 else "" for v in vals]


def main() -> int:
    changes = []
    for loc, label, cells, lower, kind in pair_groups():
        rows = [VAL[c] for c in cells]
        a = mark([shown(r, "A") for r in rows], lower, kind); b = mark([shown(r, "B") for r in rows], lower, kind)
        for c, r, x, y in zip(cells, rows, a, b):
            if x != y:
                changes.append({"table": loc, "group": label, "row": c[1], "column": c[2], "A_value": r["manuscript"], "A_mark": x or "none",
                                "B_value": r["B_display"], "B_mark": y or "none"})
    with open(HERE / "mark_changes.csv", "w", newline="") as f:
        fields = ["table", "group", "row", "column", "A_value", "A_mark", "B_value", "B_mark"]
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(changes)

    by = defaultdict(list)
    for r in R: by[r["loc"]].append(r)
    out = ["# Variant B values, by manuscript table and text line", "",
           "Generated by `render_tables.py` from `variant_B_main_values.csv`. Variant A is the manuscript as printed",
           "(`LER_manuscript_oct-21_V3.tex`); variant B adds the official 2WikiMultihopQA aliases and demonyms to the",
           "2Wiki references under the primary normaliser. B is shown at the manuscript's precision; the unrounded values, the",
           "A recomputation and its check against the print, and the source of every value are in the CSV.",
           "`*` = changed at print precision; `=` = unchanged; `(indep.)` = does not use answer references.", ""]
    order = sorted(by, key=lambda k: (not k.startswith("tab:"), int(k.split("L")[1]) if k.startswith("text L") else 0, k))
    for loc in order:
        out += [f"## {loc}", "", "| Row | Column | Manuscript (A) | Variant B | |", "|---|---|---|---|---|"]
        for r in by[loc]:
            if r["status"] == "SEE_REFERENCE": out.append(f"| {r['row']} | {r['col']} | | | {r['source']} |"); continue
            flag = "*" if r["changed_at_print_precision"] == "yes" else "="
            if r["depends_on_answer_references"] == "no": flag += " (indep.)"
            if r["status"] == "CARRIED_UNCHANGED": flag = "= carried over (no answer scoring)"
            if r["A_matches_manuscript"].startswith("NO: printed"): flag += " ⚠ manuscript computed from rounded entries"
            out.append(f"| {r['row']} | {r['col']} | {r['manuscript'] or '—'} | {r['B_display']} | {flag} |")
        out.append("")
    out += ["## Bold/underline marks that change under B", ""]
    if changes:
        out += ["| Table | Group | Row | Column | A value (mark) | B value (mark) |", "|---|---|---|---|---|---|"]
        out += [f"| {c['table']} | {c['group']} | {c['row']} | {c['column']} | {c['A_value']} ({c['A_mark']}) | {c['B_value']} ({c['B_mark']}) |" for c in changes]
    else:
        out.append("None.")
    (HERE / "variant_B_tables.md").write_text("\n".join(out) + "\n")
    print(f"mark changes: {len(changes)}"); [print(c) for c in changes]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
