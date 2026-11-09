"""r2 verification: compares this tree with the untouched original campaign directory, the r1 tree and both zips.
Contrast lists and expected labels below are typed from PROTOCOL.md section 5 on purpose, so they do not depend on the corrected
code. Run with the care env. Writes R2_VERIFICATION.json and R2_CHANGED_FILES.csv."""
from __future__ import annotations
import csv, hashlib, importlib.util, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; R2 = HERE.parent; ORIG = R2.parent / "addexp_v1_oct28"; R1 = R2.parent / "addexp_v1_oct28_r1"
GPT = R2.parents[3] / "LER/GPT_Feedback"
ZIPS = {"LER_ADDEXP_2026-10-31_package.zip": "099291dee766f0a6fe377e37c6e116f2ae3fc1b2885358c2bda73c3cbe063408",
        "LER_ADDEXP_2026-10-31_package_r1.zip": "f5d8e12b2bc20c05bf1221b30cc192c235310668c3927313043958c7bc0e1bf0"}
PRIMARY_F1 = {"LER_minus_ICRQ", "d_removed", "change", "LER_minus_IRG_T2", "LER_minus_IRG_T3"}
SECONDARY_F1 = {"d_full_LER_minus_Append2", "ICRQ_minus_Append2", "LER_minus_IRG_T1", "IRG_T3_minus_T2", "IRG_T2_minus_T1"}
LABELS = {"family", "bonferroni_status", "bonf_status"}
ST_P, ST_D = "primary_family_m5", "descriptive_m5_tail_quantiles_no_prespecified_family"
ST_S, ST_SD = "sensitivity_variant_D_primary_adjustment_repeated_not_primary_inference", "sensitivity_variant_D_descriptive_m5_tail_quantiles_no_prespecified_family"
MODIFIED = {"PRIMARY_CONTRASTS.csv": "corrected labels; numbers unchanged", "analysis/B/PRIMARY_CONTRASTS.csv": "corrected labels; numbers unchanged",
            "analysis/B/results.json": "corrected labels; numbers unchanged", "analysis/D/PRIMARY_CONTRASTS.csv": "variant D labelled sensitivity; numbers unchanged",
            "analysis/D/results.json": "variant D labelled sensitivity; numbers unchanged", "HANDOVER.md": "errata pointer; variant D, marker and runner wording",
            "MANUSCRIPT_INTEGRATION.md": "proposed text in entries 5 and 7: runner equivalence unverified", "RESULT_TO_CLAIM.csv": "one claim: status uncertain, runner equivalence unverified",
            "SOURCE_AND_ADAPTATION_LEDGER.csv": "IRG-11 describes the executed parser", "analysis/code/write_claims.py": "same claim change", "analysis/reproduce.sh": "calls code_r2 and the two record scripts"}
ADDED = {"ERRATA.md": "errata for r1 and r2", "ORIGINAL_PACKAGE_FILES.sha256": "original hashes, from r1", "ORIGINAL_PROVENANCE.sha256": "original hashes, from r1",
         "code_r2/score_addexp.py": "corrected scorer copy", "code_r2/verify_r2.py": "r2 verification",
         "code_r2/audit_irg_responses.py": "response audit", "code_r2/compare_runners.py": "runner record", "analysis/secondary/irg_response_audit.json": "audit report",
         "analysis/secondary/irg_response_audit.csv": "audit report", "analysis/secondary/s5_runner_comparison.json": "runner record"}
OUT = []
def check(name, ok, detail=""): OUT.append({"check": name, "pass": bool(ok), "detail": detail}); print("PASS" if ok else "FAIL", name, detail)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(p): return list(csv.DictReader(open(p, newline="")))
def manifest(p): return {l.split("  ", 1)[1]: l.split("  ", 1)[0] for l in Path(p).read_text().splitlines() if l.strip()}


def strip(j):
    j = json.loads(json.dumps(j))
    for k in ("scorer_role", "primary_family", "in_primary_family"): j.pop(k, None)
    j["hashes"].pop("this_script", None)
    for d in j["contrasts"].values():
        for r in d.values():
            for k in LABELS: r.pop(k, None)
    return j


def load_module(path, name):
    sys.path.insert(0, str(path.parent)); spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); sys.path.pop(0); return mod


# 1. labels
sc = load_module(HERE / "score_addexp.py", "score_r2")
grid = [(v, m, c) for v in "BD" for m in ("f1", "em") for c in PRIMARY_F1 | SECONDARY_F1]
want = lambda v, m, c: "sensitivity" if v == "D" else ("primary" if m == "f1" and c in PRIMARY_F1 else "secondary")
check("generator rule matches the protocol on every variant, metric and contrast", all(sc.family(*g) == want(*g) for g in grid), len(grid))
for v in "BD":
    o, n, r1 = (json.load(open(t / f"analysis/{v}/results.json")) for t in (ORIG, R2, R1))
    recs = [(m, c, r) for m, d in n["contrasts"].items() for c, r in d.items()]
    check(f"{v}: every record has the protocol family", all(r["family"] == want(v, m, c) for m, c, r in recs) and len(recs) == 20, len(recs))
    check(f"{v}: Bonferroni status follows the family", all(r["bonferroni_status"] == ({"primary": ST_P, "secondary": ST_D}.get(r["family"]) or (ST_S if m == "f1" and c in PRIMARY_F1 else ST_SD)) for m, c, r in recs))
    check(f"{v}: scorer role and primary-family flag", (n["scorer_role"], n["in_primary_family"]) == ({"B": ("primary", True), "D": ("sensitivity", False)}[v]) and n["primary_family"]["variant"] == "B", n["scorer_role"])
    check(f"{v}: every number equals the original", json.dumps(strip(o), sort_keys=True) == json.dumps(strip(n), sort_keys=True), "exact text of every float")
    check(f"{v}: every number equals r1", json.dumps(strip(r1), sort_keys=True) == json.dumps(strip(n), sort_keys=True), "exact text of every float")
    moved = [(m, c) for m in n["contrasts"] for c in n["contrasts"][m] if r1["contrasts"][m][c]["family"] != n["contrasts"][m][c]["family"]]
    check(f"{v}: labels changed from r1", len(moved) == {"B": 0, "D": 20}[v], len(moved))
    check(f"{v}: frozen scorer hash recorded, scorer inputs unchanged", o["hashes"]["this_script"] == sha(ORIG / "code/score_addexp.py") and {k: x for k, x in o["hashes"].items() if k != "this_script"} == {k: x for k, x in n["hashes"].items() if k != "this_script"})
for f, nrow in (("PRIMARY_CONTRASTS.csv", 40), ("analysis/B/PRIMARY_CONTRASTS.csv", 20), ("analysis/D/PRIMARY_CONTRASTS.csv", 20)):
    o, r1, n = rows(ORIG / f), rows(R1 / f), rows(R2 / f)
    cells = [c for c in o[0] if c != "family"]; r1cells = [c for c in r1[0] if c not in LABELS]
    check(f"{f}: same rows, order and every original cell except family", len(o) == len(n) == nrow and all(all(a[c] == b[c] for c in cells) for a, b in zip(o, n)), f"{len(n)} rows, {len(cells)} columns")
    check(f"{f}: every r1 cell equal except the labels", all(all(a[c] == b[c] for c in r1cells) for a, b in zip(r1, n)), f"{len(r1cells)} columns")
    prim = {(r.get("variant", f.split("/")[1] if "/" in f else ""), r["metric"], r["contrast"]) for r in n if r["family"] == "primary"}
    expect = {("B", "f1", c) for c in PRIMARY_F1} if f != "analysis/D/PRIMARY_CONTRASTS.csv" else set()
    check(f"{f}: primary rows are exactly the variant B F1 five", prim == expect, len(prim))
top = rows(R2 / "PRIMARY_CONTRASTS.csv")
check("top-level: all variant D rows are sensitivity", all(r["family"] == "sensitivity" and r["scorer_role"] == "sensitivity" for r in top if r["variant"] == "D") and sum(r["variant"] == "D" for r in top) == 20)
check("top-level: variant D F1 rows of the five keep their intervals, with sensitivity status", all(r["bonf_lo"] and r["bonf_status"] == ST_S for r in top if r["variant"] == "D" and r["metric"] == "f1" and r["contrast"] in PRIMARY_F1))
check("top-level: rows blank in the original stay blank", all(not r["bonf_lo"] and r["bonf_status"] == "not_reported_nominal_only" for r in top if r["contrast"] in SECONDARY_F1))

# 2. ledger and executed parser
o, n = rows(ORIG / "SOURCE_AND_ADAPTATION_LEDGER.csv"), rows(R2 / "SOURCE_AND_ADAPTATION_LEDGER.csv")
d = [(a["id"], c) for a, b in zip(o, n) for c in a if a[c] != b[c]]
check("ledger: only the IRG-11 implementation cell changed", len(o) == len(n) and d == [("IRG-11", "campaign_implementation")], d)
check("ledger: byte difference is confined to that cell", sha(R2 / "SOURCE_AND_ADAPTATION_LEDGER.csv") != sha(ORIG / "SOURCE_AND_ADAPTATION_LEDGER.csv") and (R2 / "SOURCE_AND_ADAPTATION_LEDGER.csv").read_bytes().count(b"\r\n") == (ORIG / "SOURCE_AND_ADAPTATION_LEDGER.csv").read_bytes().count(b"\r\n"))
new_cell = next(r for r in n if r["id"] == "IRG-11")["campaign_implementation"]
check("ledger: IRG-11 states the rule and drops the wrong one", "exactly one non-empty line of at most 10" in new_cell and "last non-empty line" not in new_cell)
L = load_module(ORIG / "code/iterretgen_lib.py", "irg_frozen")
check("parser: frozen file unchanged in r2", sha(R2 / "code/iterretgen_lib.py") == sha(ORIG / "code/iterretgen_lib.py"))
TEN = " ".join("abcdefghij"); ELEVEN = TEN + " k"
CASES = [(TEN, TEN), (ELEVEN, ""), ("Reasoning first.\nBerlin", ""), ("Paris\nQuestion: next", "Paris"), ("Reasoning.\nFinal: Berlin\nQuestion: next", ""), ("", ""), ("   \n ", ""),
         ("x\nSo the answer is\nParis", ""), ("So the answer is A. So the answer is B", "A. So the answer is B"), ("Why.\nSo the answer is Paris.\nSo the answer is Rome.", "Paris"), ('**So the answer is: "Yes".**', "Yes")]
got = [L.parse_answer(*L.cut_generation(r)) for r, _ in CASES]
check("parser: executed behaviour matches the IRG-11 text", got == [w for _, w in CASES], f"{len(CASES)} cases")

# 3. audit
a = json.load(open(R2 / "analysis/secondary/irg_response_audit.json"))
check("audit: claim verdict TRUE", a["verdict"] == "TRUE", a["verdict"])
check("audit: nine iteration-by-execution cells of 300 with the marker", len(a["by_iteration_and_execution"]) == 9 and all(c["saved_records"] == c["marker_present"] == 300 for c in a["by_iteration_and_execution"]))
check("audit: 900 at each endpoint", [c["marker_present"] for c in a["by_iteration"]] == [900, 900, 900])
check("audit: no missing marker, empty response or fallback", all(a["total"][k] == 0 for k in ("marker_missing", "empty_response", "fallback_used", "empty_answer", "marker_with_empty_answer")))
check("audit: saved answers reproduce exactly", not any(a["effect_on_saved_answers"].values()), a["effect_on_saved_answers"])
plain = sum("so the answer is" in json.loads(l)["raw"].lower() for e in (1, 2, 3) for l in open(ORIG / f"runs/study3/exec{e}/iterretgen/requests.jsonl"))
check("audit: separate plain-text recount from the request ledgers", plain == 2700, plain)

# 4. runner equivalence stays unverified
r = json.load(open(R2 / "analysis/secondary/s5_runner_comparison.json"))
check("runner record: verdict UNVERIFIED", r["verdict"] == "UNVERIFIED")
hits = [f for f in ("HANDOVER.md", "MANUSCRIPT_INTEGRATION.md", "RESULT_TO_CLAIM.csv", "analysis/code/write_claims.py") if "same pipeline" in (R2 / f).read_text() or "same LER pipeline" in " ".join((R2 / f).read_text().split())]
check("no text says the archived and fresh runs are the same pipeline", not hits, hits)
check("each reader-facing file marks equivalence unverified", all("unverified" in (R2 / f).read_text() for f in ("HANDOVER.md", "MANUSCRIPT_INTEGRATION.md", "RESULT_TO_CLAIM.csv")))

# 5. package files
om, nm = manifest(R2 / "ORIGINAL_PACKAGE_FILES.sha256"), {}
rm = manifest(R2 / "history_r1/CORRECTED_PACKAGE_FILES.sha256")
unexpected, listing = [], []
for p, h in sorted(om.items()):
    x = sha(R2 / p); same = x == h; nm[p] = x
    if same == (p in MODIFIED): unexpected.append(p)
    listing.append({"path": p, "status": "changed" if not same else "unchanged", "original_sha256": h, "r1_sha256": rm.get(p, ""), "r2_sha256": x, "reason": MODIFIED.get(p, "")})
new = [str(p.relative_to(R2)) for p in sorted(R2.rglob("*")) if p.is_file() and p.relative_to(R2).parts[0] != "runs" and "__pycache__" not in p.parts and str(p.relative_to(R2)) not in om and p.name not in ("R2_PACKAGE_FILES.sha256", "R2_CHANGED_FILES.csv", "R2_VERIFICATION.json")]
listing += [{"path": p, "status": "added", "original_sha256": "", "r1_sha256": rm.get(p, ""), "r2_sha256": sha(R2 / p), "reason": ADDED.get(p, "r1 history" if p.startswith("history_r1/") else "UNEXPECTED")} for p in new]
check("all other package files are byte-identical to the original", not unexpected, f"{len(om) - len(MODIFIED)} identical; {unexpected[:5]}")
check("no unexpected added file", not [x for x in listing if x["reason"] == "UNEXPECTED"], len(new))
sc_hist = [p for p in new if p.startswith("history_r1/")]
check("r1 records carried unchanged", all(sha(R2 / p) == sha(R1 / p.split("/", 1)[1]) for p in sc_hist), len(sc_hist))
groups = {"predictions and per-question scores": ["analysis/secondary/per_question_study12.csv", "analysis/secondary/per_question_study3.csv"],
          "scores and class results": ["analysis/secondary/class_contrasts.csv", "analysis/secondary/class_contributions.csv", "analysis/secondary/bridge_exclusion.csv", "analysis/secondary/per_dataset_contrasts.csv", "analysis/secondary/execution_level.csv", "analysis/secondary/determinism.csv"],
          "resources": ["analysis/secondary/resources_study12.csv", "analysis/secondary/resources_study3.csv", "analysis/secondary/resource_differences.csv"],
          "populations and admissions": ["analysis/secondary/admissions.csv", "analysis/secondary/support_by_arm.csv", "analysis/secondary/validation.json", "QUESTIONS.json", "reconciliation/QUESTIONS_primary.json", "reconciliation/QUESTIONS_s5_300.json", "STUDY_MATRIX.csv"],
          "tables": ["tables/addexp_main_tables.tex", "tables/addexp_supplement_tables.tex"],
          "frozen protocol and code": ["PROTOCOL.md", "CONFIG.json", "CODE_HASHES.sha256", "INPUT_HASHES.sha256", "INPUT_HASHES_initial.sha256", "FREEZE_STAMP.sha256", "code/score_addexp.py", "code/iterretgen_lib.py"]}
for g, fs in groups.items(): check(f"{g} byte-identical", all(sha(R2 / f) == sha(ORIG / f) == sha(R1 / f) for f in fs), len(fs))
o, n = rows(ORIG / "RESULT_TO_CLAIM.csv"), rows(R2 / "RESULT_TO_CLAIM.csv")
d = [(i, c) for i, (a_, b) in enumerate(zip(o, n)) for c in a_ if a_[c] != b[c]]
check("claims: only the between-session row changed", len(o) == len(n) == 23 and {i for i, _ in d} == {22} and {c for _, c in d} == {"source_field", "status"} and (o[22]["status"], n[22]["status"]) == ("contradicted", "uncertain"), d)

# 6. preserved originals
for z, h in ZIPS.items(): check(f"{z} hash unchanged", sha(GPT / z) == h, h[:16])
check("original directory matches its package manifest", not [p for p, h in om.items() if sha(ORIG / p) != h], len(om))
check("r1 directory matches its package manifest", not [p for p, h in rm.items() if p not in ("CORRECTED_PACKAGE_FILES.sha256",) and sha(R1 / p) != h], len(rm))
for name, cwd, lst in (("frozen code hashes", ORIG, "CODE_HASHES.sha256"), ("frozen input hashes", ORIG / "inputs", "../INPUT_HASHES.sha256"), ("initial input hashes, both manuscripts included", ORIG / "inputs", "../INPUT_HASHES_initial.sha256"), ("saved run files", ORIG, "analysis/RUN_FILE_HASHES.sha256")):
    p = subprocess.run(["sha256sum", "-c", "--quiet", lst], cwd=cwd, capture_output=True, text=True)
    check(f"{name} verify", p.returncode == 0, sum(1 for _ in open(cwd / lst)))
check("protocol stamp verifies", subprocess.run("sed -n 1,2p FREEZE_STAMP.sha256 | sha256sum -c --quiet", shell=True, cwd=ORIG, capture_output=True).returncode == 0)

with (R2 / "R2_CHANGED_FILES.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["path", "status", "original_sha256", "r1_sha256", "r2_sha256", "reason"]); w.writeheader(); w.writerows(listing)
json.dump({"all_pass": all(c["pass"] for c in OUT), "n": len(OUT), "checks": OUT}, open(R2 / "R2_VERIFICATION.json", "w"), indent=1)
print("ALL_PASS", all(c["pass"] for c in OUT), len(OUT))
