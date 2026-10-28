"""Closure item 4(b): study -> input -> script -> output manifest for the current main manuscript and supplement.
For every passage-faithful study the manifest lists the archived inputs (server path, size, sha256), whether the file
is tracked in the LER repository (mapped path) or exists only in the private archive, the executable/protocol files,
the scoring version, the run-manifest metadata (model digest, Python, platform, start time, fingerprint) and the
expected outputs with hashes. Historical (RECOVER-era) studies are listed only under their original labels with the
repository paths the supplement cites. Restricted inputs (benchmark question/passage text) are flagged and kept out of
the public-release allowlist.

    python build_reproduction_manifest.py [--root RECOVER_ROOT] [--repo LER_REPO] -> outputs/REPRODUCTION_MANIFEST.{json,md}
"""
from __future__ import annotations
import argparse, glob, hashlib, json, os, subprocess, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", default=os.environ.get("LER_PROJECT_ROOT", "/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"))
ap.add_argument("--repo", default=os.environ.get("LER_REPO", "/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER"))
a = ap.parse_args(); ROOT, REPO = Path(a.root), Path(a.repo); OUT = Path(__file__).resolve().parent.parent / "outputs"
V = "reports/ler_tkde_validation_v1"; TV = "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
tracked = set(subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True).stdout.split("\n"))


def repo_path(p: str):
    if p.startswith(V + "/"): return "results/ler_tkde_validation_v1/" + p[len(V) + 1:]
    if p.startswith(TV + "/"): return "anchored_cascade/tkde_validation/" + p[len(TV) + 1:]
    if p.startswith("reports/recover_untouched_test_v1/cohorts/"): return "data/heldout_cohorts/" + p.split("/")[-2] + "/" + p.split("/")[-1].replace("_test500_", "_ids_").replace(".jsonl", ".txt")
    return None


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()


RESTRICTED = ("recover_untouched_test_v1/cohorts", "exp_e1_efficiency/cohort", "experiments/e4_cohort", "corpus_", "/backbone.jsonl", "/repair.jsonl", "/requests.jsonl", "/rows.jsonl", "/baseline_rows.jsonl", "/judgements.jsonl", "repair_outputs.jsonl")


def files(patterns):
    out = []
    for pat in patterns:
        hits = sorted(glob.glob(str(ROOT / pat)))
        if not hits: out.append({"path": pat, "exists": False})
        for h in hits:
            if Path(h).is_dir(): continue
            rel = str(Path(h).relative_to(ROOT)); rp = repo_path(rel); st = Path(h).stat()
            out.append({"path": rel, "exists": True, "bytes": st.st_size, "sha256": sha(h), "repo_path": rp, "tracked_in_repo": bool(rp and rp in tracked),
                        "restricted": any(x in rel for x in RESTRICTED)})
    return out


def manifest_meta(patterns):
    meta = []
    for pat in patterns:
        for h in sorted(glob.glob(str(ROOT / pat))):
            m = json.load(open(h)); meta.append({"manifest": str(Path(h).relative_to(ROOT)), **{k: m.get(k) for k in ("started", "model_digest", "python", "platform", "fingerprint", "ollama_version", "method_version", "schema_version")},
                                                 "code_sha256": m.get("code"), "inputs_sha256": m.get("inputs")})
    return meta


COH = [f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for c in (101, 102, 103) for ds in ("hotpotqa", "2wiki", "musique")]
E4 = ["reports/exp_e1_efficiency/cohort/*_e1.jsonl"]
SCORER = [f"{TV}/score_v2.py", f"{V}/alias_sensitivity_v1/mapping/alias_refs.json", f"{V}/alias_sensitivity_v1/mapping/reference_mapping.csv", f"{V}/alias_sensitivity_v1/mapping/join_report.json"]
STUDIES = [
 {"id": "answer_recovery", "name": "Answer recovery and whole-pool comparison (2 Oct 2026)", "manuscript": "main tab:main, tab:perdataset, tab:cost, tab:cost-datasets; supp S3 (tab:v2-overall .. tab:v2-mechanism, tab:visibility-outcomes, tab:v2-class-outcomes), tab:v2-costs, tab:v2-cost-totals, tab:v2-marginal, tab:v2-trace",
  "inputs": COH + [f"{V}/AV2_AV3/cohort10{c}/{f}" for c in (1, 2, 3) for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl", "run_manifest.json")],
  "scripts": [f"{TV}/ler_v2_runner.py", f"{TV}/score_v2.py", f"{TV}/v2_common.py", f"{TV}/post_queue_analysis.py"], "protocol": [f"{V}/protocol_frozen.json", f"{V}/READER_CONTRACT.md", f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/AV2_AV3/cohort10{c}/scores/{f}" for c in (1, 2, 3) for f in ("scores.json", "evidence_transitions.csv")] + [f"{V}/AV2_AV3/REPORT_THREE_COHORTS.md", f"{V}/AV6/post_queue/*.json", f"{V}/alias_sensitivity_v1_variantB_main/variant_B_main_values.csv", f"{V}/alias_sensitivity_v1_variantB_supplement/supp_values.csv"],
  "manifests": [f"{V}/AV2_AV3/cohort10?/run_manifest.json"]},
 {"id": "alias_scoring", "name": "2Wiki alias-inclusive scoring (variant B; manuscript scoring since 26 Oct)", "manuscript": "all 2Wiki-dependent numbers; supp S2 protocol",
  "inputs": SCORER, "scripts": [f"{V}/alias_sensitivity_v1/code/*.py", f"{V}/alias_sensitivity_v1_variantB_main/build_variant_B_main.py", f"{V}/alias_sensitivity_v1_variantB_supplement/supp_export.py"], "protocol": [f"{V}/alias_sensitivity_v1_r3/REPORT_r3.md"],
  "outputs": [f"{V}/alias_sensitivity_v1/outputs/tables_B/*/*.csv"], "manifests": []},
 {"id": "four_policy", "name": "Complete four-policy selection (19 Oct 2026)", "manuscript": "main tab:ablation (fresh), tab:four-policy*; supp S9 (tab:four-policy-accuracy .. tab:four-policy-full-cost), tab:four-policy-trace, tab:four-policy-raw-trace",
  "inputs": COH + [f"{V}/review_closure_v1/four_policy/cohort10{c}/{f}" for c in (1, 2, 3) for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json")] + [f"{V}/review_closure_v1/question_types/question_type_map.csv"],
  "scripts": [f"{V}/review_closure_v1/four_policy/scripts/arms_v2_runner.py", f"{V}/review_closure_v1/four_policy/scripts/run_four_policy.sh", f"{V}/review_closure_v1/four_policy/scripts/rc_common.py", f"{TV}/review_closure_v1/analyze_four_policy.py"],
  "protocol": [f"{V}/review_closure_v1/four_policy/PROTOCOL.md"],
  "outputs": [f"{V}/review_closure_v1/four_policy/analysis/{f}" for f in ("policy_scores.csv", "paired_contrasts.csv", "cohort_accuracy.csv", "dataset_accuracy.csv", "validation.json", "raw_record_hashes.json", "request_ledger.csv", "resources.csv", "memory_profile.csv", "repair_outputs.jsonl")],
  "manifests": [f"{V}/review_closure_v1/four_policy/cohort10?/run_manifest.json"]},
 {"id": "common_reader", "name": "Common-reader comparison CR-v1 (21-25 Oct 2026)", "manuscript": "main tab:common-reader; supp S18 (tab:cr-accuracy .. tab:cr-resources)",
  "inputs": COH + [f"{V}/common_reader_v1/c10{c}_e{e}/{f}" for c in (1, 2, 3) for e in (1, 2, 3) for f in ("rows.jsonl", "requests.jsonl", "run_manifest.json")],
  "scripts": [f"{TV}/common_reader_v1/analyze_common_reader.py", f"{TV}/common_reader_v1/cr_runner.py", f"{V}/common_reader_v1_alias_scoring/code/*.py"], "protocol": [f"{V}/common_reader_v1/PROTOCOL_v1.0.md", f"{V}/common_reader_v1/PROTOCOL_v1.0.sha256", f"{V}/common_reader_v1_alias_scoring/SCORING_UPDATE.md"],
  "outputs": [f"{V}/common_reader_v1/analysis/*", f"{V}/common_reader_v1_alias_scoring/outputs/aliases/analysis/*"], "manifests": [f"{V}/common_reader_v1/c10?_e?/run_manifest.json"]},
 {"id": "question_type_sensitivity", "name": "Question-type sensitivity (post hoc, 21 Oct)", "manuscript": "main bridge-exclusion sentence; supp tab:question-type-sensitivity",
  "inputs": [f"{V}/review_closure_v1/question_type_exclusion/inputs/*", f"{V}/review_closure_v1/question_types/question_type_map.csv"], "scripts": [f"{V}/review_closure_v1/question_type_exclusion/analyze_exclusion.py"], "protocol": [f"{V}/review_closure_v1/question_type_exclusion/REPRODUCTION.md"],
  "outputs": [f"{V}/review_closure_v1/question_type_exclusion/results/*", f"{V}/review_closure_v1/question_type_exclusion/SHA256SUMS.json"], "manifests": []},
 {"id": "penalty_s17", "name": "Error-penalty and acceptance sensitivity (S17)", "manuscript": "supp S17 (tab:penalty-coverage .. tab:penalty-p2)",
  "inputs": [f"{V}/review_closure_v1/s17_verification/source_archives.sha256"], "scripts": [f"{V}/review_closure_v1/s17_verification/analyze_saved_data.py"], "protocol": [f"{V}/review_closure_v1/s17_verification/ANALYSIS_PLAN.txt"],
  "outputs": [f"{V}/review_closure_v1/s17_verification/reproduced_results/*"], "manifests": []},
 {"id": "ablations", "name": "Component ablations, cohort 1 (5 Oct 2026) and factorial mechanism", "manuscript": "main tab:component-ablation etc.; supp tab:ablfull, tab:ablfull-resources, tab:abldeltas, tab:factorial, tab:factorial-dataset(-contrasts), tab:ranking-three-cohort (cohort 1 rows)",
  "inputs": COH[:3] + [f"{V}/FULL_V2/ablations_c101/{f}" for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json")], "scripts": [f"{TV}/arms_v2_runner.py", f"{TV}/score_full_v2.py", f"{TV}/review_closure_v1/analyze_factorial.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/ablations_c101/scores_arms.json", f"{V}/review_closure_v1/mechanism/*", f"{V}/AV6/post_queue/four_arm_contrasts_v2.json"], "manifests": [f"{V}/FULL_V2/ablations_c101/run_manifest.json"]},
 {"id": "conditional_top8", "name": "Earlier conditional-budget control (8 Oct 2026)", "manuscript": "supp tab:conditional-expansion(-contrasts)",
  "inputs": COH[:3] + [f"{V}/review_closure_v1/conditional_top8/{f}" for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json")], "scripts": [f"{TV}/review_closure_v1/analyze_conditional_top8.py"], "protocol": [f"{V}/review_closure_v1/PROTOCOL_conditional_top8.md"],
  "outputs": [f"{V}/review_closure_v1/conditional_top8_analysis/*"], "manifests": [f"{V}/review_closure_v1/conditional_top8/run_manifest.json"]},
 {"id": "confirmation", "name": "Earlier three-block selection confirmation, cohorts 2-3 (16 Oct protocol)", "manuscript": "supp tab:ranking-three-cohort(-contrasts) cohorts 2-3; main tab:ablation cohorts 2-3",
  "inputs": COH[3:] + [f"{V}/review_closure_v1/confirm/cohort10{c}/block{b}/{f}" for c in (2, 3) for b in (1, 2, 3) for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json")], "scripts": [f"{TV}/review_closure_v1/analyze_confirmation.py"], "protocol": [f"{V}/review_closure_v1/confirm/PROTOCOL_confirmation_cohorts_2_3.md"],
  "outputs": [f"{V}/review_closure_v1/confirm/confirmation_scores.csv", f"{V}/review_closure_v1/confirm/confirmation_comparison.json", f"{V}/alias_sensitivity_v1_variantB_main/tab_ablation_B/*"], "manifests": [f"{V}/review_closure_v1/confirm/cohort10?/block?/run_manifest.json"]},
 {"id": "ksweep", "name": "Budget replication (k sweep, cohort 2, 4 Oct 2026)", "manuscript": "supp tab:ksweep and prose",
  "inputs": COH[3:6] + [f"{V}/AV2_AV3/cohort102/backbone.jsonl"] + [f"{V}/FULL_V2/ksweep_c102/{f}" for f in ("repair.jsonl", "requests.jsonl", "run_manifest.json")], "scripts": [f"{TV}/arms_v2_runner.py", f"{TV}/score_full_v2.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/ksweep_c102/scores_arms.json"], "manifests": [f"{V}/FULL_V2/ksweep_c102/run_manifest.json"]},
 {"id": "adapted_baselines", "name": "Matched adaptations on 300 questions (IRCoT, Adaptive-RAG, Search-o1, THOR)", "manuscript": "main tab:baselines; supp tab:e4ds, tab:e4cost, tab:baseline-contract",
  "inputs": E4 + [f"{V}/FULL_V2/e4/{d}/*.jsonl" for d in ("adaptive_rag", "ircot", "search_o1", "thor", "ours_backbone", "ours_ler")] + [f"{V}/FULL_V2/e4/*/run_manifest.json"],
  "scripts": [f"{TV}/e4_v2_runner.py", f"{TV}/searcho1_v2_runner.py", f"{TV}/thor_v2_runner.py", f"{TV}/score_full_v2.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/e4/ircot/scores_e4.json", f"{V}/FULL_V2/e4/ours_backbone/scores_*.json", f"{V}/FULL_V2/e4/ours_ler/scores_*.json"], "manifests": [f"{V}/FULL_V2/e4/*/run_manifest.json"]},
 {"id": "context_cost", "name": "Context and cost studies on 300 questions (6 Oct 2026)", "manuscript": "supp tab:window, tab:constraints, tab:position, tab:ksweepclean, tab:e1, tab:aggregate, tab:microlen, tab:microctx, tab:resources, tab:four-policy-profiles",
  "inputs": E4 + [f"{V}/FULL_V2/context/*/*.jsonl", f"{V}/FULL_V2/context/*/run_manifest.json"], "scripts": [f"{TV}/uniform_v2_runner.py", f"{TV}/arms_v2_runner.py", f"{TV}/score_full_v2.py", "RECOVER_ANCHORED_CASCADE_V1/profile_resources.py", "RECOVER_ANCHORED_CASCADE_V1/exp_e11_cost_profile.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/context/*/scores_*.json", f"{V}/FULL_V2/profiling/*/*_resources.json", f"{V}/FULL_V2/microbench/*.json"], "manifests": [f"{V}/FULL_V2/context/*/run_manifest.json"]},
 {"id": "second_reader", "name": "Second reader (Qwen3-30B, cohort 3)", "manuscript": "main tab:generalization; supp tab:qwends",
  "inputs": COH[6:] + [f"{V}/FULL_V2/qwen_c103/*/*.jsonl", f"{V}/FULL_V2/qwen_c103/*/run_manifest.json"], "scripts": [f"{TV}/uniform_v2_runner.py", f"{TV}/arms_v2_runner.py", f"{TV}/score_full_v2.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/qwen_c103/*/scores_*.json"], "manifests": [f"{V}/FULL_V2/qwen_c103/*/run_manifest.json"]},
 {"id": "open_retrieval", "name": "Corrected open retrieval, cohort 1, P = 20 / 50 (3-4 Oct 2026)", "manuscript": "main tab:retrieval-diagnostics; supp tab:e3tax, tab:e3ds",
  "inputs": COH[:3] + [f"{V}/AV4/P{p}/{f}" for p in (20, 50) for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl", "run_manifest.json", "corpus_stats.json")] + [f"{V}/AV4/P{p}/corpus_*.jsonl" for p in (20, 50)],
  "scripts": [f"{TV}/opendomain_v2_runner.py", f"{TV}/score_av4.py"], "protocol": [f"{V}/RERUN_SCOPE.md"], "outputs": [f"{V}/AV4/P*/scores/scores.json"], "manifests": [f"{V}/AV4/P*/run_manifest.json"]},
 {"id": "judge", "name": "Model-judge audit, cohort 1", "manuscript": "supp tab:judgematrix, tab:judgefn, tab:judgeexact",
  "inputs": [f"{V}/FULL_V2/judge/c101/judgements.jsonl", f"{V}/FULL_V2/judge/c101/requests.jsonl", f"{V}/FULL_V2/judge/c101/run_manifest.json"], "scripts": [f"{TV}/judge_v2.py", f"{TV}/score_full_v2.py"], "protocol": [f"{V}/RERUN_SCOPE.md"],
  "outputs": [f"{V}/FULL_V2/judge/c101/scores_judge.json"], "manifests": [f"{V}/FULL_V2/judge/c101/run_manifest.json"]},
 {"id": "classAB", "name": "Exploratory Class-A/B analysis (26 Oct 2026, v2)", "manuscript": "main Class-A/B sentences; supp sup:classab (tab:classab-outcomes, tab:classab-contrasts, tab:classab-contributions)",
  "inputs": COH + [f"{V}/AV2_AV3/cohort10{c}/{f}" for c in (1, 2, 3) for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl")] + [f"{V}/review_closure_v1/four_policy/cohort10{c}/{f}" for c in (1, 2, 3) for f in ("repair.jsonl", "requests.jsonl")],
  "scripts": [f"{V}/classAB_v2_oct26/work/classAB_analysis.py"], "protocol": [f"{V}/classAB_v2_oct26/README.md"],
  "outputs": [f"{V}/classAB_v2_oct26/values.json", f"{V}/classAB_v2_oct26/validation.json", f"{V}/classAB_v2_oct26/tables/*.csv", f"{V}/classAB_v2_oct26/INPUT_HASHES.sha256", f"{V}/classAB_v2_oct26/PACKAGE_FILES.sha256"], "manifests": []},
 {"id": "dataset_statistics", "name": "Frozen-sample characterization", "manuscript": "supp tab:supp-dataset-statistics",
  "inputs": COH, "scripts": [f"{V}/review_closure_v1/scripts/dataset_statistics.py"], "protocol": [], "outputs": [f"{V}/review_closure_v1/dataset_statistics/*"], "manifests": []},
 {"id": "audit_closure", "name": "Independent audit (26 Oct) and closure (27 Oct) CPU verifications", "manuscript": "all verified numbers (claim ledger)",
  "inputs": [f"{V}/audit_v2_oct26/inputs/INPUT_HASHES.sha256", f"{V}/closure_oct27/inputs/INPUT_HASHES.sha256"], "scripts": [f"{V}/audit_v2_oct26/work/*.py", f"{V}/closure_oct27/work/*.py"], "protocol": [f"{V}/closure_oct27/inputs/LER_Claude_audit_closure_instructions.txt"],
  "outputs": [f"{V}/audit_v2_oct26/work/*.json", f"{V}/closure_oct27/outputs/*.json"], "manifests": []},
]
HIST = [{"label": "Historical implementation (RECOVER-era; supplement tables suffixed -hist and S12 development evidence)", "repo_paths": ["results/heldout/", "results/experiments/", "results/exp_e1_efficiency/", "results/exp_e9_*", "results/exp_e11_cost_profile/", "results/exp_e12_resources/", "results/dev300_*", "results/hist302_*", "results/live94_*", "docs/TECHNICAL_REPORT.md"],
         "note": "Tracked in the repository under their original labels (151 RECOVER-era .jsonl row files; SHA256SUMS.txt); scored by supplement_numbers.py / score_e*.py as cited in the supplement's historical trace table. Not re-verified in this task."}]

t0 = time.time(); man = {"generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "root": str(ROOT), "repo": str(REPO), "repo_head": subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
                         "scoring_version": {p: (sha(ROOT / p) if (ROOT / p).exists() else None) for p in SCORER}, "studies": [], "historical": HIST}
for s in STUDIES:
    rec = {k: s[k] for k in ("id", "name", "manuscript")}
    rec["inputs"] = files(s["inputs"]); rec["scripts"] = files(s["scripts"]); rec["protocol"] = files(s["protocol"]); rec["outputs"] = files(s["outputs"]); rec["run_manifests"] = manifest_meta(s["manifests"])
    ins = [f for f in rec["inputs"] if f["exists"]]
    rec["summary"] = {"inputs": len(ins), "inputs_tracked": sum(f["tracked_in_repo"] for f in ins), "inputs_restricted": sum(f["restricted"] for f in ins), "inputs_bytes": sum(f["bytes"] for f in ins), "missing_inputs": [f["path"] for f in rec["inputs"] if not f["exists"]],
                      "outputs": len([f for f in rec["outputs"] if f["exists"]]), "outputs_tracked": sum(f.get("tracked_in_repo", False) for f in rec["outputs"]), "scripts_tracked": f"{sum(f.get('tracked_in_repo', False) for f in rec['scripts'])}/{len([f for f in rec['scripts'] if f['exists']])}",
                      "model_digests": sorted({m["model_digest"] for m in rec["run_manifests"] if m.get("model_digest")}), "started": sorted({m["started"][:10] for m in rec["run_manifests"] if m.get("started")})}
    rec["summary"]["clean_checkout_can"] = ("re-run the paired bootstraps and tables from the tracked scored rows / score summaries only" if rec["summary"]["outputs_tracked"] else "nothing: outputs not tracked") + ("; cannot rescore answers or recompute resources (raw rows are private-archive only)" if rec["summary"]["inputs_tracked"] < rec["summary"]["inputs"] else "")
    man["studies"].append(rec); print(s["id"], rec["summary"]["inputs"], "inputs", rec["summary"]["inputs_tracked"], "tracked", round(rec["summary"]["inputs_bytes"] / 1e6), "MB", f"{time.time() - t0:.0f}s")
(OUT / "REPRODUCTION_MANIFEST.json").write_text(json.dumps(man, indent=1))
lines = ["# Reproduction manifest (closure item 4b) — generated " + man["generated_utc"], "", f"Archive root: `{ROOT}`; repository: `{REPO}` at `{man['repo_head']}`. Scoring version: `score_v2.py` sha256 `{man['scoring_version'][SCORER[0]][:16]}…` with alias map `alias_refs.json` `{man['scoring_version'][SCORER[1]][:16]}…` (variant B).",
         "", "Tracked = file (or its mapped copy) is in the LER repository; private = exists only in the lab archive; restricted = benchmark question/passage text or raw prompts that embed it (rights check pending before any release).", "",
         "| Study | Manuscript use | Inputs (tracked / restricted / total, MB) | Scripts tracked | Protocol | Run manifests (model digest, dates) | Outputs tracked / total | Clean checkout can |", "|---|---|---|---|---|---|---|---|"]
for r in man["studies"]:
    s = r["summary"]; prot = ", ".join(Path(p["path"]).name for p in r["protocol"] if p["exists"]) or "—"
    lines.append(f"| {r['name']} | {r['manuscript']} | {s['inputs_tracked']} / {s['inputs_restricted']} / {s['inputs']}, {s['inputs_bytes'] / 1e6:.0f} MB | {s['scripts_tracked']} | {prot} | {len(r['run_manifests'])} ({', '.join(d[:12] for d in s['model_digests']) or '—'}; {', '.join(s['started']) or '—'}) | {s['outputs_tracked']} / {s['outputs']} | {s['clean_checkout_can']} |")
lines += ["", "## Historical studies (original labels only)", ""] + [f"* **{h['label']}** — {', '.join('`' + p + '`' for p in h['repo_paths'])}. {h['note']}" for h in HIST]
lines += ["", "## Per-file detail", "", "`REPRODUCTION_MANIFEST.json` lists every input, script, protocol and output file with size, sha256, mapped repository path, tracked flag and restricted flag, plus each run manifest's model digest, Python, platform, start time, fingerprint and code hashes."]
(OUT / "REPRODUCTION_MANIFEST.md").write_text("\n".join(lines)); print("wrote", OUT / "REPRODUCTION_MANIFEST.md", f"{time.time() - t0:.0f}s")
