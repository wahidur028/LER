"""Supplement audit, part 4: export the alias-inclusive (variant B) replacement set for LER_supplementary_oct-26.tex.

    python supp_export.py  -> supp_replacements.csv, supp_already_B.csv, supp_historical_retained.csv,
                              supp_summary_by_location.csv, supp_text_and_status_changes.csv, supp_export_record.json
"""
from __future__ import annotations
import csv, hashlib, json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEX = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/manuscript/LER_supplementary_oct-26.tex")
R = list(csv.DictReader(open(HERE / "supp_values.csv", encoding="utf-8")))
loc = lambda r: r["label"] or f"{r['section']} › {r['subsection']}".strip(" ›")


def w(name, rows, fields):
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); wr.writeheader(); wr.writerows(rows)


def basis(r):
    if r["support"] == "explicit": return "explicit mapping (supp_overrides.py)"
    if r["b_options"] == "1": return "unique: every candidate with the printed A value has the same B"
    return f"structural selection ({r['support']} support)"


rep = [{**r, "location": loc(r), "basis": basis(r)} for r in R if r["status"] == "STALE_A"]
w("supp_replacements.csv", rep, ["line", "location", "printed", "replacement", "A", "B", "basis", "source", "text"])
upd = [{**r, "location": loc(r), "basis": basis(r)} for r in R if r["status"] == "UPDATED_B"]
w("supp_already_B.csv", upd, ["line", "location", "printed", "A", "B", "basis", "source", "text"])
hist = Counter(loc(r) for r in R if r["status"] == "HISTORICAL")
w("supp_historical_retained.csv", [{"location": k, "numbers": v, "rule": "historical audit record: keeps its original (single-answer) scoring"} for k, v in hist.items()],
  ["location", "numbers", "rule"])
by = defaultdict(Counter)
for r in R: by[loc(r)][r["status"]] += 1
order = ["STALE_A", "UPDATED_B", "UNCHANGED", "UNCHANGED_INDEPENDENT", "CONSTANT", "SMALL_INT_NOT_CHECKED", "HISTORICAL"]
w("supp_summary_by_location.csv", [{"location": k, **{s: c.get(s, 0) for s in order}} for k, c in by.items()], ["location"] + order)

ov = json.loads((HERE / "supp_override_log.json").read_text())
changes = [
    {"line": "737", "location": "tab:v2-contrasts", "kind": "interval now excludes zero (against LER)",
     "change": "Cohort-1 L - W project EM: -0.0093 [-0.0187, +0.0000] becomes -0.0100 [-0.0193, -0.0007]; the whole-pool EM advantage is now supported in every cohort."},
    {"line": "763; 769-772", "location": "tab:dataset-wholepool-contrasts and following text", "kind": "interval now excludes zero (against LER); sentence no longer true",
     "change": "Cohort-1 2WikiMultihopQA L - W F1: -0.0149 [-0.0300, 0.0000] becomes -0.0170 [-0.0330, -0.0020]. Replace 'The HotpotQA and 2WikiMultihopQA intervals "
               "include zero; cohort~1 2WikiMultihopQA has upper endpoint exactly 0.0000.' with 'The interval also excludes zero for cohort~1 2WikiMultihopQA "
               "($-0.0170$ [$-0.0330$, $-0.0020$]); the other HotpotQA and 2WikiMultihopQA intervals include zero.'"},
    {"line": "1310", "location": "tab:abldeltas", "kind": "status word changes (against LER)",
     "change": "k = 4, no retry: +0.0288 [+0.0006, +0.0586] excl. 0 becomes +0.0277 [-0.0008, +0.0579] incl. 0."},
    {"line": "3188-3189", "location": "Paired uniform top-eight comparison", "kind": "count words change",
     "change": "Of the 28 changed commitments under uniform K=8: 'four other answers gain F1' becomes 'three', and 'one other loses F1' becomes 'two' "
               "(source commitment_changes_under_top8: f1_up 4->3, f1_down 1->2); the other counts are unchanged."},
    {"line": "5028", "location": "tab:penalty-excluded", "kind": "sign change within an interval that includes zero",
     "change": "Excluded-sample LER - Title only at c = 2: +0.0004 [-0.0179, 0.0182] becomes the B value in supp_replacements.csv (negative); no decision changes."},
]
w("supp_text_and_status_changes.csv", changes, ["line", "location", "kind", "change"])

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
st = Counter(r["status"] for r in R)
risk = Counter(basis(r).split(" (")[0].split(":")[0] for r in rep)
rec = {"supplement": TEX.name, "supplement_sha256": sha(TEX), "numbers": len(R), "status": dict(st),
       "replacements": len(rep), "replacement_basis": dict(risk), "already_B_in_supplement": len(upd),
       "explicit_overrides_applied": ov["applied"], "override_problems": ov["problems"],
       "unresolved": sum(st.get(s, 0) for s in ("UNMATCHED", "AMBIGUOUS", "OVERRIDE_MISMATCH", "UNMATCHED_SMALL_INT")),
       "historical_locations": len(hist), "text_and_status_changes": len(changes),
       "file_sha256": {p.name: sha(p) for p in sorted(HERE.glob("*")) if p.is_file() and p.name != "supp_export_record.json"}}
(HERE / "supp_export_record.json").write_text(json.dumps(rec, indent=1))
print(json.dumps({k: rec[k] for k in ("numbers", "status", "replacements", "replacement_basis", "already_B_in_supplement", "explicit_overrides_applied", "unresolved", "historical_locations")}, indent=1))
