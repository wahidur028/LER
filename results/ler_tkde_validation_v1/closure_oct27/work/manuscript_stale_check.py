"""Main-manuscript V2.0 stale-value check: every printed number that matches the earlier variant-A display of a
scoring-dependent main-text item (from the verified main-text export, keyed by Oct-21 V3 cells) but no variant-B
display is flagged as a candidate leftover of the single-answer scoring. Numbers that equal a B display are
listed as B-consistent. Design constants and scoring-independent values are passed through.

    python manuscript_stale_check.py -> main_v2_stale_check.csv (+ summary on stdout)
"""
from __future__ import annotations
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
INV = list(csv.DictReader(open(HERE / "inventory_main_oct27.csv")))
MAIN = list(csv.DictReader(open(HERE.parent.parent / "alias_sensitivity_v1_variantB_main/variant_B_main_values.csv")))

A_disp, B_disp = {}, {}
for r in MAIN:
    if r["depends_on_answer_references"] != "yes" or not r["A_recomputed"] or not r["manuscript"]: continue
    m = r["manuscript"].replace(",", "").lstrip("+")
    dec = len(m.split(".")[1]) if "." in m else 0
    a, b = float(r["A_recomputed"]), float(r["B_unrounded"])
    ad, bd = f"{abs(a):.{dec}f}", f"{abs(b):.{dec}f}"
    A_disp.setdefault((ad, dec), []).append(f'{r["loc"]}|{r["row"]}|{r["col"]}')
    B_disp.setdefault((bd, dec), []).append(f'{r["loc"]}|{r["row"]}|{r["col"]}')

rows = []
for n in INV:
    p = n["printed"].replace(",", "").lstrip("+-"); dec = int(n["dec"])
    if dec == 0 and float(p) < 20: continue
    inA, inB = (p, dec) in A_disp, (p, dec) in B_disp
    status = "B_consistent" if inB else ("STALE_A_CANDIDATE" if inA else "not_a_scoring_item")
    rows.append({"line": n["line"], "label": n["label"], "printed": n["printed"], "status": status,
                 "A_item": "; ".join(A_disp.get((p, dec), [])[:2]), "B_item": "; ".join(B_disp.get((p, dec), [])[:2]), "text": n["text"][:120]})
with open(HERE / "main_oct27_stale_check.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
c = Counter(r["status"] for r in rows); print(dict(c))
for r in rows:
    if r["status"] == "STALE_A_CANDIDATE": print(f'L{r["line"]} {r["label"]} {r["printed"]} <- A of {r["A_item"]} | {r["text"][:90]}')
