#!/usr/bin/env python3
"""Build the GO-v1 handover package (copy-only plus derived metadata files). Runs on the server, CPU only.
Writes the package folder, OMITTED.tsv and evidence/server_checks.json. HANDOVER.md, the recompute script and
MANIFEST.sha256 are added afterwards."""
import csv, hashlib, json, shutil, subprocess, sys
from pathlib import Path

R = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = R / "reports/ler_tkde_validation_v1"
S = V / "graph_ontology_baselines_v1"
C = R / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/graph_ontology_baselines_v1"
EXT = R.parent / "external_baselines"
PKG = Path(sys.argv[1])
DATASETS = ("hotpotqa", "2wiki", "musique")
COH = ("101", "102", "103")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


copied, omitted, checks = [], [], []
def cp(src, dst):
    src, dst = Path(src), PKG / dst
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
    assert sha(src) == sha(dst); copied.append((str(dst.relative_to(PKG)), str(src), sha(dst)))
def omit(src, reason):
    """FULL package: the raw file is included at its study path and listed in RAW_FILES.tsv."""
    src = Path(src); rel = src.relative_to(S); dst = PKG / "study" / rel
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst); assert sha(src) == sha(dst)
    omitted.append((f"study/{rel}", str(src), reason, sha(src), src.stat().st_size))
def check(name, ok, detail=None):
    checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})


if PKG.exists(): shutil.rmtree(PKG)
PKG.mkdir(parents=True)

# ---- code (hashed set as recorded in the run manifests, plus provenance and analysis code)
for f in sorted(C.glob("*.py")) + [C / "ograg_core_provenance.json"]: cp(f, f"code/{f.name}")
for f in sorted((C / "analysis_code").glob("*.py")): cp(f, f"code/analysis_code/{f.name}")

# ---- study: protocol, ontology, drivers, infra log
for f in ("PROTOCOL_GO.md", "PROTOCOL_GO.sha256", "ontology/wikidata_general_ontology_jsonld.json", "run_gate.sh",
          "run_test.sh", "logs/INFRA_EVENTS.md", "plumbing.hipporag.log", "plumbing.ograg.log", "plumbing.ograg_v2.log"):
    cp(S / f, f"study/{f}")
for f in ("logs/gate_driver.pid", "logs/test_driver.pid"): omit(S / f, "process id file (no data)")

# ---- plumbing, gate, test runs: records kept, request logs and caches omitted
RUN_DIRS = [S / "plumbing" / d for d in ("hipporag", "ograg", "ograg_v2")] + \
           [S / "gate" / d for d in ("hipporag_N", "hipporag_T", "ograg_N", "ograg_T",
                                      "_stopped_protocol_v1_hipporag_N", "_stopped_protocol_v1.1_hipporag_N")] + \
           [S / "runs" / d for d in ("ograg_T", "hipporag_N")]
REASON = {"calls.jsonl": "method request log (prompts, raw outputs); metadata exported as calls_meta.csv for test runs",
          "extract_cache.jsonl": "extraction cache (raw indexing outputs keyed by prompt SHA-256)",
          "reader_requests.jsonl": "common-reader request log (prompts, raw outputs); metadata exported as reader_meta.csv for test runs"}
for d in RUN_DIRS:
    rel = d.relative_to(S)
    for f in sorted(d.rglob("*")):
        if not f.is_file(): continue
        r = f.relative_to(S)
        if f.name in ("rows.jsonl", "run_manifest.json", "status.txt"): cp(f, f"study/{r}")
        elif f.name in REASON: omit(f, REASON[f.name])
        elif "work" in r.parts: omit(f, "per-question work file (graph / ontology output) of a plumbing or stopped run")
        else: omit(f, "other run file")
for f in ("gate/GATE_DECISION.json", "gate/GATE_REPORT.md", "gate/driver_gate.log", "gate/go_gate.log", "gate/hipporag_N.log",
          "gate/hipporag_T.log", "gate/ograg_N.log", "gate/ograg_T.log", "gate/_stopped_protocol_v1_driver_gate.log",
          "gate/_stopped_protocol_v1.1_driver_gate.log", "gate/_stopped_protocol_v1_hipporag_N.log",
          "gate/_stopped_protocol_v1.1_hipporag_N.log", "runs/driver_test.log", "runs/ograg_T.log"):
    cp(S / f, f"study/{f}")
omit(S / "runs/hipporag_N.log", "console log of the HippoRAG 2 test run (10.9 MB, library progress lines); not used by the analysis")

# ---- analysis outputs
for f in ("analysis/RESULTS_GO.json", "analysis/per_question_go.csv", "analysis/READER_VARIANT_FULL_COST.json"): cp(S / f, f"study/{f}")
for f in ("analysis/RESULTS_GO_partial.json", "analysis/per_question_go_partial.csv"):
    omit(S / f, "superseded partial analysis (2026-12-01 08:10Z, HippoRAG 2 at 279 of 900)")

# ---- call-level metadata for the test runs (content removed; length and SHA-256 kept)
for run in ("ograg_T", "hipporag_N"):
    src = S / "runs" / run / "calls.jsonl"; out = PKG / "study/runs" / run / "calls_meta.csv"
    n = 0
    rows_ = []
    for line in src.open(encoding="utf-8"):
        c = json.loads(line); content = c.pop("content", None) or ""
        c["key"] = "|".join(c["key"]); c["content_chars"] = len(content)
        c["content_sha256"] = hashlib.sha256(content.encode("utf-8")).hexdigest(); rows_.append(c)
    fields = list(dict.fromkeys(k for c in rows_ for k in c))
    with out.open("w", newline="", encoding="utf-8") as o:
        w = csv.DictWriter(o, fieldnames=fields, restval=""); w.writeheader()
        for c in rows_: w.writerow(c); n += 1
    copied.append((str(out.relative_to(PKG)), f"derived from {src} (field 'content' removed)", sha(out)))
    check(f"{run}: calls_meta.csv has one row per calls.jsonl line", n == sum(1 for _ in src.open()), {"rows": n})
    src = S / "runs" / run / "reader_requests.jsonl"; out = PKG / "study/runs" / run / "reader_meta.csv"
    n = 0
    rows_ = []
    for line in src.open(encoding="utf-8"):
        c = json.loads(line); prompt = c.pop("prompt", None) or ""
        c["prompt_chars"] = len(prompt); rows_.append(c)
    fields = list(dict.fromkeys(k for c in rows_ for k in c))
    with out.open("w", newline="", encoding="utf-8") as o:
        w = csv.DictWriter(o, fieldnames=fields, restval=""); w.writeheader()
        for c in rows_: w.writerow(c); n += 1
    copied.append((str(out.relative_to(PKG)), f"derived from {src} (field 'prompt' removed; 'prompt_sha256' kept)", sha(out)))
    check(f"{run}: reader_meta.csv has one row per reader_requests.jsonl line", n == sum(1 for _ in src.open()), {"rows": n})

# ---- scoring dependencies and the 900-question study inputs
cp(R / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py", "deps/score_v2.py")
cp(V / "addexp_v1_oct28/code/score_addexp.py", "deps/score_addexp.py")
cp(V / "alias_sensitivity_v1/mapping/alias_refs.json", "deps/alias_refs.json")
cp(R / "cessa_phase1/evaluation/metrics_answer.py", "deps/metrics_answer.py")
for f in ("outputs/per_question.csv", "outputs/RESULTS_900.json", "manifest/manifest_900.csv"):
    cp(V / "adapted_baselines_900_v1" / f, f"deps/study_900/{Path(f).name}")

# ---- gold subsets: the exact source lines of the 900 test questions and the 30 dev questions
need = {}
for run in ("ograg_T", "hipporag_N"):
    for l in (S / "runs" / run / "rows.jsonl").open():
        r = json.loads(l); need.setdefault((r["cohort"], r["dataset"]), set()).add(r["example_id"])
dev = {}
for l in (S / "gate/hipporag_N/rows.jsonl").open():
    r = json.loads(l); dev.setdefault(r["dataset"], set()).add(r["example_id"])
gold_src = []
def subset(src, ids, dst):
    out = PKG / dst; out.parent.mkdir(parents=True, exist_ok=True); found = set(); n = 0
    with open(src, "rb") as h, out.open("wb") as o:
        for line in h:
            if not line.strip(): continue
            r = json.loads(line); q = str(r.get("_id") or r.get("id"))
            if q in ids: o.write(line); found.add(q); n += 1
    copied.append((dst, f"exact lines of {src} for {len(ids)} question ids", sha(out)))
    gold_src.append({"subset": dst, "source": str(src), "source_sha256": sha(src), "ids": len(ids), "lines_written": n, "all_found": found == ids})
for (c, ds), ids in sorted(need.items()):
    subset(R / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl", ids, f"deps/gold/test900/seed{c}/{ds}_test500_seed{c}.jsonl")
for ds, ids in sorted(dev.items()):
    subset(R / f"data/benchmarks/full_validation/{ds}_validation.jsonl", ids, f"deps/gold/dev30/{ds}_validation.jsonl")
check("gold subsets: every needed question id found exactly once", all(g["all_found"] and g["lines_written"] == g["ids"] for g in gold_src), gold_src)

# ---- server-side checks
p = subprocess.run(["bash", "-c", f"cd {S} && LC_ALL=C sha256sum -c PROTOCOL_GO.sha256"], capture_output=True, text=True)
check("PROTOCOL_GO.sha256 verifies (protocol v1.2 and ontology)", p.returncode == 0, p.stdout.strip())
for d in [S / "gate" / x for x in ("hipporag_N", "hipporag_T", "ograg_N", "ograg_T")] + [S / "runs" / x for x in ("ograg_T", "hipporag_N")]:
    m = json.loads((d / "run_manifest.json").read_text())
    now = {k: sha(C / k) for k in m["code"]}
    check(f"{d.relative_to(S)}: code files now equal the run_manifest hashes; protocol v1.2; model digest",
          now == m["code"] and m["protocol_sha256"] == sha(S / "PROTOCOL_GO.md") and m["model_digest_checked"] == m["digest"]
          and not m["plumbing_before_freeze"] and m["limit"] == 0,
          {"protocol_sha256": m["protocol_sha256"], "fingerprint": m["fingerprint"], "started": m["started"]})
for name, commit in (("HippoRAG", "d5c8329422e0a0b834a15874545cb6a74b4f9b26"), ("ograg2", "768048b92bd74049d2c64627fab7327f6d5ff2bd")):
    head = subprocess.run(["git", "-C", str(EXT / name), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    diff = subprocess.run(["git", "-C", str(EXT / name), "diff", "--stat", "HEAD"], capture_output=True, text=True).stdout.strip()
    unt = subprocess.run(["git", "-C", str(EXT / name), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    check(f"external repo {name}: HEAD is the protocol commit and no tracked file differs", head == commit and diff == "",
          {"head": head, "tracked_diff": diff, "untracked": unt})
p = subprocess.run([sys.executable, "-B", str(C / "make_ograg_core.py"), "--check"], capture_output=True, text=True, cwd=str(C))
check("make_ograg_core.py --check (ograg_core.py segments equal the ograg2 source text)", p.returncode == 0, (p.stdout + p.stderr).strip()[-600:])
J = json.loads((S / "analysis/RESULTS_GO.json").read_text())
check("RESULTS_GO.json script_sha256 equals analyze_go.py now", J["script_sha256"] == sha(C / "analysis_code/analyze_go.py"))
inp = {"per_question_900": V / "adapted_baselines_900_v1/outputs/per_question.csv", "results_900": V / "adapted_baselines_900_v1/outputs/RESULTS_900.json",
       "hipporag_N": S / "runs/hipporag_N/rows.jsonl", "ograg_T": S / "runs/ograg_T/rows.jsonl"}
check("RESULTS_GO.json input hashes equal the files now", all(J["inputs"][k] == sha(v) for k, v in inp.items()))
check("all RESULTS_GO.json checks pass", all(c["pass"] for c in J["checks"]), [c["check"] for c in J["checks"]])

for f in sorted((Path(__file__).resolve().parent / "authored").rglob("*")):
    if f.is_file():
        d = PKG / f.relative_to(Path(__file__).resolve().parent / "authored"); d.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, d)
(PKG / "evidence").mkdir(exist_ok=True)
(PKG / "evidence/server_checks.json").write_text(json.dumps({"all_pass": all(c["pass"] for c in checks), "checks": checks}, indent=1))
with (PKG / "RAW_FILES.tsv").open("w", encoding="utf-8") as h:
    h.write("package_path\tsource_path\tkind\tsha256\tbytes\n")
    for o in omitted: h.write("\t".join(map(str, o)) + "\n")
with (PKG / "evidence/COPIED.tsv").open("w", encoding="utf-8") as h:
    h.write("package_path\tsource\tsha256\n")
    for c in copied: h.write("\t".join(c) + "\n")
# every file of the study folder is now in the package
missing = [str(f.relative_to(S)) for f in S.rglob("*") if f.is_file() and not (PKG / "study" / f.relative_to(S)).is_file()
           and f.relative_to(S) != Path("HANDOVER.md")]   # the package root holds the current HANDOVER.md
check("FULL: every file of the study folder is in the package (study/)", not missing, {"missing": missing})
(PKG / "evidence/server_checks.json").write_text(json.dumps({"all_pass": all(c["pass"] for c in checks), "checks": checks}, indent=1))
print(json.dumps({"all_pass": all(c["pass"] for c in checks), "failed": [c for c in checks if not c["pass"]],
                  "copied": len(copied), "raw_included": len(omitted), "raw_bytes": sum(o[4] for o in omitted)}, indent=1))
