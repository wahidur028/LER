"""CPU end-to-end test of the CR-v1 analysis on mock executions (no model; never results).

Runs nine limited executions (2 questions per dataset) and a smoke against mock_ollama.py into a scratch study
directory, then analyze_common_reader.py twice with small replicate counts, and checks the outputs.

    python tkde_validation/common_reader_v1/test_cr_analysis.py --root . --work /tmp/cr_analysis_test
"""
from __future__ import annotations
import argparse, csv, json, os, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent; PY = sys.executable; FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""), flush=True)
    if not ok: FAILS.append(name)


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--port", type=int, default=11501); ap.add_argument("--skip-runs", action="store_true"); a = ap.parse_args()
    root, work = a.root.resolve(), a.work.resolve()
    if not a.skip_runs:
        if work.exists(): shutil.rmtree(work)
        (work / "study").mkdir(parents=True)
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    mock = None if a.skip_runs else subprocess.Popen([PY, str(HERE.parent / "mock_ollama.py"), "--port", str(a.port)], stdout=(work / "mock.log").open("w"),
                            stderr=subprocess.STDOUT, cwd=root)
    time.sleep(0 if a.skip_runs else 3)
    V = "reports/ler_tkde_validation_v1"
    proto = work / "PROTOCOL_snapshot.md"           # a fixed snapshot, so editing the draft cannot change the hash mid-test
    if not proto.exists(): shutil.copy(root / V / "common_reader_v1/PROTOCOL_DRAFT.md", proto)
    try:
        for c in (() if a.skip_runs else ("101", "102", "103")):
            d = f"reports/recover_untouched_test_v1/cohorts/seed{c}"
            base = [PY, str(HERE / "cr_runner.py"), "--root", str(root), "--cohort", c, "--backbone-run", f"{V}/AV2_AV3/cohort{c}",
                    "--dataset-file", f"hotpotqa={d}/hotpotqa_test500_seed{c}.jsonl", "--dataset-file", f"2wiki={d}/2wiki_test500_seed{c}.jsonl",
                    "--dataset-file", f"musique={d}/musique_test500_seed{c}.jsonl", "--protocol", str(proto),
                    "--ollama-base-url", f"http://localhost:{a.port}", "--device", "cpu"]
            runs = [(e, ["--execution", str(e), "--limit-per-dataset", "2", "--allow-limited"], f"c{c}_e{e}") for e in (1, 2, 3)]
            if c == "101":
                runs.append((0, ["--execution", "0", "--question-ids", f"{V}/common_reader_v1/smoke_questions.json"], "_smoke"))
            for e, extra, name in runs:
                rc = subprocess.run(base + extra + ["--out", str(work / "study" / name)], cwd=root, env=env,
                                    stdout=(work / f"{name}.log").open("w"), stderr=subprocess.STDOUT).returncode
                check(f"mock execution {name} exits 0", rc == 0, rc)
    finally:
        if mock: mock.terminate(); mock.wait()
    aenv = {**env, "CR_DIR": str(work / "study"), "CR_REPLICATES": "300", "CR_TWO_STAGE_REPLICATES": "100", "CR_ALLOW_LIMITED": "1"}
    outs = []
    for i in (1, 2):
        p = subprocess.run([PY, str(HERE / "analyze_common_reader.py")], cwd=root, env=aenv, capture_output=True, text=True)
        (work / f"analysis_run{i}.log").write_text(p.stdout + p.stderr)
        check(f"analysis run {i} exits 0", p.returncode == 0, (p.returncode, (p.stdout + p.stderr)[-600:]))
        outs.append((work / "study/analysis/paired_contrasts.csv").read_text() if (work / "study/analysis/paired_contrasts.csv").exists() else "")
    check("analysis deterministic (paired_contrasts identical across runs)", outs[0] == outs[1] and outs[0] != "")
    AN = work / "study/analysis"
    val = json.loads((AN / "validation.json").read_text()) if (AN / "validation.json").exists() else {}
    failed = [x["check"] for x in val.get("checks", []) if not x["pass"]]
    check("validation PASS on mock executions", val.get("status") == "PASS", failed)
    pc = list(csv.DictReader((AN / "paired_contrasts.csv").open()))
    prim = [r for r in pc if r["role"] == "PRIMARY"]
    check("exactly two primary rows: LER - TOP6 and LER - TOP8, F1, aggregate, with 97.5% and a decision",
          sorted(r["contrast"] for r in prim) == ["LER - TOP6", "LER - TOP8"] and all(r["metric"] == "f1" and r["population"] == "aggregate"
          and r["ci97.5_lo"] and r["decision_97.5"] for r in prim))
    check("97.5% intervals contain the 95% intervals", all(float(r["ci97.5_lo"]) <= float(r["ci95_lo"]) and float(r["ci97.5_hi"]) >= float(r["ci95_hi"]) for r in pc if r.get("ci95_lo")))
    check("prespecified bridge_comparison sensitivity present", any(r["population"] == "aggregate_excluding_2wiki_bridge_comparison" for r in pc))
    pe = list(csv.DictReader((AN / "per_execution_contrasts.csv").open()))
    check("per-execution contrasts: 9 executions + 3 execution-index aggregates, 6 contrasts x 3 metrics each",
          len(pe) == 12 * 18 and len({r["unit"] for r in pe}) == 12)
    tr = list(csv.DictReader((AN / "transitions_vs_top4.csv").open()))
    sums = [r for r in tr if r["unit"] == "sum over executions"]
    tot = lambda r: sum(int(v) for k, v in r.items() if k not in ("policy", "unit") and v)
    check("transitions: every question-execution classified once per policy", all(tot(r) == 9 * 6 for r in sums), [tot(r) for r in sums])
    ler = next(r for r in sums if r["policy"] == "LER")
    check("LER never changes or withdraws a TOP4 answer", all(not ler.get(k) or int(ler[k]) == 0 for k in
          ("exact -> abstain", "non-exact -> abstain", "exact -> non-exact", "non-exact -> exact", "changed, F1 up", "changed, F1 down", "changed, same F1")))
    rs = list(csv.DictReader((AN / "resources.csv").open()))
    r4 = next(r for r in rs if r["policy"] == "TOP4" and r["scope"] == "all"); rl = next(r for r in rs if r["policy"] == "LER" and r["scope"] == "all")
    check("LER resources >= TOP4 resources (TOP4 counted once inside LER)", float(rl["reader_calls_per_question"]) >= float(r4["reader_calls_per_question"])
          and float(rl["input_tokens_per_question"]) >= float(r4["input_tokens_per_question"]))
    check("measured and component times both reported", all(r.get("measured_s_per_question") and r.get("component_s_per_question") for r in rs if r["policy"] in ("TOP4", "TOP6", "TOP8", "LER")))
    mem = list(csv.DictReader((AN / "memory.csv").open()))
    check("memory rows labelled (shared provisioning vs attributable per call)", all(r["label"] for r in mem) and any("attributable" in r["label"] for r in mem))
    cache = list(csv.DictReader((AN / "cache.csv").open()))
    check("cached-token and by-position timing summaries present", any(r["role"].startswith("cached tokens:") for r in cache)
          and any(r["role"].startswith("first attempt by unit position") for r in cache))
    check("component-exclusion diagnostic labelled as such (no 'cache-free' column)", any("diag_component_exclusion_s_per_question" in r for r in rs)
          and not any("minus_prompt_eval" in k for r in rs for k in r))
    lv = list(csv.DictReader((AN / "policy_levels.csv").open()))
    check("levels: 4 policies x 4 metrics with per-execution columns", len(lv) == 16 and all(r.get("c103_e3") for r in lv))
    print(f"\n{'ALL PASS' if not FAILS else 'FAILURES: ' + ', '.join(FAILS)}")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
