"""r1 verification: compares this corrected tree with the untouched original campaign directory and zip.
Contrast lists below are typed from PROTOCOL.md section 5 on purpose, so they do not depend on the corrected code.
Writes R1_VERIFICATION.json and R1_CHANGED_FILES.csv."""
from __future__ import annotations
import csv, hashlib, json, re, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent; R1 = HERE.parent; ORIG = R1.parent / "addexp_v1_oct28"
ZIP = R1.parents[3] / "LER/GPT_Feedback/LER_ADDEXP_2026-10-31_package.zip"; ZIP_SHA = "099291dee766f0a6fe377e37c6e116f2ae3fc1b2885358c2bda73c3cbe063408"
PRIMARY_F1 = {"LER_minus_ICRQ", "d_removed", "change", "LER_minus_IRG_T2", "LER_minus_IRG_T3"}
SECONDARY_F1 = {"d_full_LER_minus_Append2", "ICRQ_minus_Append2", "LER_minus_IRG_T1", "IRG_T3_minus_T2", "IRG_T2_minus_T1"}
MODIFIED = {"PRIMARY_CONTRASTS.csv", "analysis/B/PRIMARY_CONTRASTS.csv", "analysis/B/results.json", "analysis/D/PRIMARY_CONTRASTS.csv", "analysis/D/results.json",
            "HANDOVER.md", "analysis/code/write_claims.py", "analysis/reproduce.sh"}
REASON = {"HANDOVER.md": "errata pointer; Class-A interval sentence", "analysis/code/write_claims.py": "propagates corrected family; adds two columns", "analysis/reproduce.sh": "calls code_r1"}
OUT = []
def check(name, ok, detail=""): OUT.append({"check": name, "pass": bool(ok), "detail": detail}); print("PASS" if ok else "FAIL", name, detail)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(p): return list(csv.DictReader(open(p, newline="")))
def manifest(p): return {l.split("  ", 1)[1]: l.split("  ", 1)[0] for l in Path(p).read_text().splitlines() if l.strip()}


def strip(j):
    j = json.loads(json.dumps(j))
    for k in ("scorer_role", "primary_family"): j.pop(k, None)
    j["hashes"].pop("this_script", None)
    for d in j["contrasts"].values():
        for r in d.values(): r.pop("family", None); r.pop("bonferroni_status", None)
    return j


changed = []
for v in "BD":
    o, n = json.load(open(ORIG / f"analysis/{v}/results.json")), json.load(open(R1 / f"analysis/{v}/results.json"))
    prim = {m: {c for c, r in n["contrasts"][m].items() if r["family"] == "primary"} for m in ("f1", "em")}
    sec = {c for c, r in n["contrasts"]["f1"].items() if r["family"] == "secondary"}
    check(f"{v}: exactly the five protocol F1 contrasts are primary", prim["f1"] == PRIMARY_F1, sorted(prim["f1"]))
    check(f"{v}: no EM contrast is primary", not prim["em"], len(n["contrasts"]["em"]))
    check(f"{v}: secondary F1 contrasts stay secondary", sec == SECONDARY_F1, len(sec))
    check(f"{v}: every number and non-label field equals the original", json.dumps(strip(o), sort_keys=True) == json.dumps(strip(n), sort_keys=True), "exact text of every float")
    diff = [(m, c) for m in o["contrasts"] for c in o["contrasts"][m] if o["contrasts"][m][c]["family"] != n["contrasts"][m][c]["family"]]
    changed += [(v, *d) for d in diff]
    check(f"{v}: only the five EM labels changed", set(diff) == {("em", c) for c in PRIMARY_F1}, len(diff))
    check(f"{v}: frozen scoring script hash recorded unchanged in the original", o["hashes"]["this_script"] == sha(ORIG / "code/score_addexp.py"))
    check(f"{v}: scorer inputs unchanged", {k: x for k, x in o["hashes"].items() if k != "this_script"} == {k: x for k, x in n["hashes"].items() if k != "this_script"})
    check(f"{v}: scorer role", n["scorer_role"] == {"B": "primary", "D": "sensitivity"}[v], n["scorer_role"])

for f, nrow in (("PRIMARY_CONTRASTS.csv", 40), ("analysis/B/PRIMARY_CONTRASTS.csv", 20), ("analysis/D/PRIMARY_CONTRASTS.csv", 20)):
    o, n = rows(ORIG / f), rows(R1 / f)
    cells = [c for c in o[0] if c != "family"]
    check(f"{f}: same rows, order and every original cell except family", len(o) == len(n) == nrow and all(all(a[c] == b[c] for c in cells) for a, b in zip(o, n)), f"{len(n)} rows, {len(cells)} columns")
    bad = [r for r in n if (r["family"] == "primary") != (r["metric"] == "f1" and r["contrast"] in PRIMARY_F1)]
    check(f"{f}: family column follows the rule", not bad, len(bad))
    check(f"{f}: Bonferroni status consistent", all((r["bonf_status"] == "primary_family_m5") == (r["family"] == "primary") for r in n))
top = rows(R1 / "PRIMARY_CONTRASTS.csv")
check("top-level: EM rows of the five contrasts keep their intervals, marked descriptive", all(r["bonf_lo"] and r["bonf_status"].startswith("descriptive") for r in top if r["metric"] == "em" and r["contrast"] in PRIMARY_F1))
check("top-level: all other secondary rows stay blank, as in the original", all(not r["bonf_lo"] and r["bonf_status"] == "not_reported_nominal_only" for r in top if r["contrast"] in SECONDARY_F1))
check("top-level: exactly five primary rows carry the primary scorer role", sum(r["family"] == "primary" and r["scorer_role"] == "primary" for r in top) == 5)

om, nm = manifest(R1 / "ORIGINAL_PACKAGE_FILES.sha256"), {}
unexpected, listing = [], []
for p, h in sorted(om.items()):
    x = sha(R1 / p); same = x == h; nm[p] = x
    if not same and p not in MODIFIED: unexpected.append(p)
    if p in MODIFIED and same: unexpected.append("unmodified:" + p)
    listing.append({"path": p, "status": "changed" if not same else "unchanged", "original_sha256": h, "r1_sha256": x, "reason": ("" if same else REASON.get(p, "corrected metadata; numbers unchanged"))})
new = [str(p.relative_to(R1)) for p in sorted(R1.rglob("*")) if p.is_file() and "runs" not in p.relative_to(R1).parts[:1] and "__pycache__" not in p.parts and str(p.relative_to(R1)) not in om]
listing += [{"path": p, "status": "added", "original_sha256": "", "r1_sha256": "", "reason": "r1 record"} for p in new]
check("all other package files are byte-identical to the original", not unexpected, f"{len(om) - len(MODIFIED)} identical; {unexpected[:5]}")
groups = {"predictions": ["analysis/secondary/per_question_study12.csv", "analysis/secondary/per_question_study3.csv"],
          "resources": ["analysis/secondary/resources_study12.csv", "analysis/secondary/resources_study3.csv", "analysis/secondary/resource_differences.csv"],
          "populations and admissions": ["analysis/secondary/admissions.csv", "analysis/secondary/validation.json", "QUESTIONS.json", "reconciliation/QUESTIONS_primary.json", "reconciliation/QUESTIONS_s5_300.json"],
          "tables and claims": ["tables/addexp_main_tables.tex", "tables/addexp_supplement_tables.tex", "RESULT_TO_CLAIM.csv", "MANUSCRIPT_INTEGRATION.md"],
          "frozen protocol and code": ["PROTOCOL.md", "CONFIG.json", "CODE_HASHES.sha256", "INPUT_HASHES.sha256", "FREEZE_STAMP.sha256", "code/score_addexp.py"]}
for g, fs in groups.items(): check(f"{g} byte-identical", all(sha(R1 / f) == sha(ORIG / f) for f in fs), len(fs))

lines = []
for f in ("HANDOVER.md", "MANUSCRIPT_INTEGRATION.md", "RESULT_TO_CLAIM.csv", "tables/addexp_main_tables.tex", "tables/addexp_supplement_tables.tex"):
    lines += [f"{f}:{i}" for i, l in enumerate((R1 / f).read_text().splitlines(), 1) if re.search(r"\bEM\b", l) and re.search(r"primary|Primary", l)]
check("no description places EM in the primary family", not lines, lines)

check("original zip hash unchanged", sha(ZIP) == ZIP_SHA, ZIP_SHA[:16])
check("original directory matches its package manifest", not [p for p, h in om.items() if sha(ORIG / p) != h], len(om))
for name, cwd, lst in (("frozen code hashes", ORIG, "CODE_HASHES.sha256"), ("frozen input hashes", ORIG / "inputs", "../INPUT_HASHES.sha256"), ("initial input hashes", ORIG / "inputs", "../INPUT_HASHES_initial.sha256"), ("saved run files", ORIG, "analysis/RUN_FILE_HASHES.sha256")):
    r = subprocess.run(["sha256sum", "-c", "--quiet", lst], cwd=cwd, capture_output=True, text=True)
    check(f"{name} verify", r.returncode == 0, sum(1 for _ in open(cwd / lst)))
check("protocol stamp verifies", subprocess.run("sed -n 1,2p FREEZE_STAMP.sha256 | sha256sum -c --quiet", shell=True, cwd=ORIG, capture_output=True).returncode == 0)

with (R1 / "R1_CHANGED_FILES.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["path", "status", "original_sha256", "r1_sha256", "reason"]); w.writeheader(); w.writerows(listing)
json.dump({"all_pass": all(c["pass"] for c in OUT), "n": len(OUT), "labels_changed": [list(x) for x in changed], "checks": OUT}, open(R1 / "R1_VERIFICATION.json", "w"), indent=1)
print("ALL_PASS", all(c["pass"] for c in OUT), len(OUT))
