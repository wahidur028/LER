"""Reproducible numeric inventory with provenance tags (closure item 5).
Extraction: inventory.py (method 1 = every printed number outside comments, with line/label/section/table context;
method 2 = independent decimal scan as a coverage check; counts in *.stderr). Tagging rules, applied in order:
  1 'historical'            -> number sits in a table/section the inventory marks historical (label suffix -hist or S12 development evidence)
  2 'recomputed_2026-10-27' -> number sits in a table or passage recomputed from raw records in this task (RECOMPUTED set)
  3 'verified_2026-10-26'   -> number sits in a table/passage verified by the Oct-26 audit (labels/lines of VERIFIED ledger rows)
                               AND the containing line's text is unchanged between the Oct-26 and Oct-27 sources (difflib line map)
  4 'author_fix_confirmed'  -> line changed since Oct-26 and the new value was re-derived in this task (A-1, A-2, A-4 cells)
  5 'new_2026-10-27'        -> line added/changed since Oct-26 and checked in this task (Class-A/B section, disclosure sentences)
  6 'export_consistent'     -> the printed value equals the variant-B value exported from the archived scorer outputs for that cell
                               (supplement: classify/supp_values.csv status UPDATED_B / UNCHANGED / UNCHANGED_INDEPENDENT with a source,
                               or STALE_A reviewed today as a coincidental match; main: main_oct27_stale_check.csv status B_consistent);
                               provenance checked against exports, not independently recomputed
  7 'constant'              -> design constant or protocol setting (classification CONSTANT)
  8 'unverified'            -> everything else (small integers, ambiguous or unmatched prose counts)
    python tag_inventory.py -> outputs/inventory_{main,supp}_oct27_tagged.csv, outputs/INVENTORY_SUMMARY.json"""
import csv, difflib, json, re
from pathlib import Path
from collections import Counter
C = Path(__file__).resolve().parent.parent; A = C.parent / "audit_v2_oct26"
RECOMPUTED = {"supp": {"tab:ksweep", "tab:aggregate", "tab:e1", "tab:v2-costs", "tab:v2-cost-totals", "tab:v2-marginal", "tab:ranking-three-cohort", "tab:ranking-three-cohort-contrasts",
                       "tab:v2-class-outcomes", "tab:classab-outcomes", "tab:classab-contrasts", "tab:classab-contributions"},
              "main": set()}
RECOMPUTED_LINES = {"supp": set(range(1467, 1470)) | set(range(1782, 1792)) | set(range(1224, 1234)) | set(range(3637, 3650)) | set(range(3680, 3692)) | set(range(3712, 3716)) | set(range(3840, 3850)) | set(range(3726, 3733)) | set(range(2985, 3122)) | set(range(5421, 5423)) | set(range(5323, 5334)),
                    "main": set(range(1196, 1225))}
old = {"main": (A / "inputs/LER_manuscript_oct-26_V2.0.tex"), "supp": (A / "inputs/LER_supplementary_oct-26_V2.0.tex")}
new = {"main": C / "inputs/LER_manuscript_oct-27.tex", "supp": C / "inputs/LER_supplementary_oct-27_updated.tex"}
led = list(csv.DictReader(open(A / "CLAIM_LEDGER.csv")))
ver_labels = {"main": set(), "supp": set()}; ver_lines = {"main": set(), "supp": set()}
for r in led:
    if not r["status"].startswith("VERIFIED"): continue
    loc = r["location"] if "location" in r else list(r.values())[1]
    doc = "main" if "main" in loc.split("/")[0] else "supp"
    for lab in re.findall(r"tab:[a-z0-9-]+", loc): ver_labels[doc].add(lab)
    for m in re.finditer(r"L(\d+)(?:-(\d+))?", loc):
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1)); ver_lines[doc].update(range(lo, hi + 1))
    if "main" in loc and "supp" in loc:
        for lab in re.findall(r"tab:[a-z0-9-]+", loc): ver_labels["main"].add(lab); ver_labels["supp"].add(lab)
summary = {}
for doc in ("main", "supp"):
    o = old[doc].read_text(encoding="utf-8").splitlines(); n = new[doc].read_text(encoding="utf-8").splitlines()
    sm = difflib.SequenceMatcher(None, o, n, autojunk=False); unchanged = set(); new2old = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1): unchanged.add(j1 + k + 1); new2old[j1 + k + 1] = i1 + k + 1
    rows = list(csv.DictReader(open(C / f"work/inventory_{doc}_oct27.csv"))); tagged = []
    cls = {}
    if doc == "supp":
        for r in csv.DictReader(open(C / "work/classify/supp_values.csv")): cls.setdefault((r["line"], r["printed"]), r["status"] + ("" if r.get("source") else "/nosource"))
    else:
        for r in csv.DictReader(open(C / "work/main_oct27_stale_check.csv")): cls.setdefault((r["line"], r["printed"]), r["status"])
    for r in rows:
        ln = int(r["line"]); lab = r["label"]; hist = r["historical"] == "True"
        old_ln = new2old.get(ln)
        if hist: t = "historical"
        elif lab in RECOMPUTED[doc] or ln in RECOMPUTED_LINES[doc]: t = "recomputed_2026-10-27"
        elif ln in unchanged and (lab in ver_labels[doc] or (old_ln in ver_lines[doc])): t = "verified_2026-10-26"
        elif ln not in unchanged and lab in {"tab:visibility-outcomes", "tab:e3ds"}: t = "author_fix_confirmed"
        elif ln not in unchanged: t = "new_2026-10-27"
        elif cls.get((r["line"], r["printed"]), "") in ("UPDATED_B", "UNCHANGED", "UNCHANGED_INDEPENDENT", "STALE_A", "B_consistent"): t = "export_consistent"
        elif cls.get((r["line"], r["printed"]), "").startswith("CONSTANT"): t = "constant"
        else: t = "unverified"
        tagged.append({**r, "oct26_line": old_ln or "", "line_unchanged_since_oct26": ln in unchanged, "classification": cls.get((r["line"], r["printed"]), ""), "provenance_tag": t})
    with open(C / f"outputs/inventory_{doc}_oct27_tagged.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tagged[0])); w.writeheader(); w.writerows(tagged)
    summary[doc] = {"numbers": len(tagged), "tags": dict(Counter(t["provenance_tag"] for t in tagged)), "lines_changed_since_oct26_with_numbers": sum(1 for t in tagged if not t["line_unchanged_since_oct26"])}
summary["rules"] = __doc__
json.dump(summary, open(C / "outputs/INVENTORY_SUMMARY.json", "w"), indent=1); print(json.dumps({d: summary[d] for d in ("main", "supp")}, indent=1))
