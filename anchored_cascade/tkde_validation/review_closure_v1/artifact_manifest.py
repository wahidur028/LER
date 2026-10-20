"""Review closure, section 0 and AV6 item "final artifact manifest": for every executed LER-v2.0 run (AV2_AV3, AV4,
FULL_V2 incl. Search-o1 and THOR, and this review's supplementary execution), record which raw files exist (sha256),
whether each code and input hash recorded in its run_manifest.json still matches the file on disk, and the model
digest it recorded. Writes availability_manifest.json and run_environment.json (archived evidence separated from
facts queried today). Smoke, archived-invalid and failed runs are excluded. CPU only.

    python tkde_validation/review_closure_v1/artifact_manifest.py
"""
from __future__ import annotations
import json, os, subprocess, sys, time
from pathlib import Path
from rc_common import OUT, ROOT, V, sha, write_json

SKIP = ("_smoke", "_failed", "AV4_invalid", "profiling/runs")
RAW = ("backbone.jsonl", "repair.jsonl", "requests.jsonl", "baseline_rows.jsonl", "rows.jsonl", "judgments.jsonl")


def resolve(p: str) -> Path:
    q = Path(p)
    if q.is_absolute(): return q
    for base in (ROOT, ROOT / "RECOVER_ANCHORED_CASCADE_V1" / "tkde_validation", ROOT / "RECOVER_ANCHORED_CASCADE_V1"):
        if (base / q).exists(): return base / q
    return ROOT / q


LER = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER")


def git_has(path_in_repo_candidates, h) -> str:
    """Is a file with this sha256 committed at LER HEAD under one of the candidate paths?"""
    import hashlib
    for c in path_in_repo_candidates:
        r = subprocess.run(["git", "-C", str(LER), "show", f"HEAD:{c}"], capture_output=True)
        if r.returncode == 0 and hashlib.sha256(r.stdout).hexdigest() == h: return c
    return ""


def main():
    runs, problems = [], []
    for mp in sorted(V.rglob("run_manifest.json")):
        rel = str(mp.relative_to(V))
        if any(s in rel for s in SKIP): continue
        m = json.loads(mp.read_text()); d = mp.parent
        code = {f: {"recorded": h, "current": sha(resolve(f)) if resolve(f).exists() else "MISSING"} for f, h in (m.get("code") or {}).items()}
        for f, v in code.items():
            v["match"] = v["recorded"] == v["current"]
            if not v["match"]:
                name = Path(f).name
                v["recorded_version_in_git_LER_HEAD"] = git_has([f"anchored_cascade/tkde_validation/{name}", f"anchored_cascade/{name}",
                                                                 f"cessa_phase1/{f.split('cessa_phase1/', 1)[-1]}"], v["recorded"]) or "NOT FOUND"
        cfg = m.get("config") or {}
        dsf = {}
        for x in cfg.get("dataset_file") or []:
            ds, p = x.split("=", 1); dsf[ds] = resolve(p)
        if not dsf and cfg.get("cohort_seed"):
            s = cfg["cohort_seed"]
            dsf = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{s}/{ds}_test500_seed{s}.jsonl" for ds in ("hotpotqa", "2wiki", "musique")}
        inputs = {}
        for k, h in (m.get("inputs") or {}).items():
            path = dsf.get(k)
            if k == "backbone" and cfg.get("backbone_run"): path = resolve(cfg["backbone_run"]) / "backbone.jsonl"
            if path is None and Path(k).is_absolute() and Path(k).is_dir(): path = Path(k) / "repair.jsonl"   # judge_v2 convention
            cur = sha(path) if path and path.exists() else "UNRESOLVED"
            inputs[k] = {"recorded": h, "path": str(path) if path else None, "current": cur, "match": cur == h}
        raw = {f: {"sha256": sha(d / f), "lines": sum(1 for _ in open(d / f))} for f in RAW if (d / f).exists()}
        status = (d / "status.txt").read_text().strip().splitlines() if (d / "status.txt").exists() else ["MISSING status.txt"]
        code_changed = [f for f, v in code.items() if not v["match"]]
        input_changed = [k for k, v in inputs.items() if not v["match"]]
        runs.append({"run": rel.rsplit("/run_manifest.json", 1)[0], "fingerprint": m.get("fingerprint"),
                     "model_digest": m.get("model_digest"), "method_version": m.get("method_version"),
                     "started": m.get("started"), "python": m.get("python"), "platform": m.get("platform"),
                     "status": status, "raw_files": raw, "code": code, "inputs": inputs,
                     "code_changed_since_run": code_changed, "inputs_changed_since_run": input_changed})
    write_json(OUT / "availability_manifest.json", {
        "definition": __doc__, "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "runs": runs,
        "summary": {"runs": len(runs),
                    "runs_with_changed_code_files": {r["run"]: {f: r["code"][f].get("recorded_version_in_git_LER_HEAD") for f in r["code_changed_since_run"]}
                                                     for r in runs if r["code_changed_since_run"]},
                    "note_on_changed_code": "arms_v2_runner.py changed on 2026-10-08 only by adding the review-closure arm "
                                            "Q_TOP8_CONDITIONAL; the recorded version of every FULL_V2 arms run is committed at "
                                            "LER HEAD. AV1/e0_check_cohort101 used a v2_common.py edited before the first commit; "
                                            "that version is not preserved (code identity unverifiable for this early diagnostic).",
                    "runs_with_changed_inputs": [r["run"] for r in runs if r["inputs_changed_since_run"]],
                    "runs_missing_raw_records": [r["run"] for r in runs if not r["raw_files"]],
                    "model_digests": sorted({r["model_digest"] for r in runs if r["model_digest"]})}})

    def q(cmd):
        try: return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception as e: return f"UNAVAILABLE ({type(e).__name__})"
    tags = json.loads((V / "FULL_V2/microbench/ollama_tags.json").read_text())
    env = {"definition": "Each field: value, source, and whether it is ARCHIVED (recorded during the runs) or CURRENT "
                         "(queried on " + time.strftime("%Y-%m-%d") + "; not proof of the historical configuration).",
           "fields": {
               "reader_model": {"value": {m["name"]: {"digest": m["digest"], **m.get("details", {})} for m in tags["models"]},
                                "source": "FULL_V2/microbench/ollama_tags.json (Ollama /api/tags snapshot, 2026-10-06) and every "
                                          "run_manifest.json model_digest", "status": "ARCHIVED"},
               "decoding_options": {"value": "temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32768 on every reader request; "
                                             "Search-o1 adds num_predict 8192 and stop strings",
                                    "source": "options field of every requests.jsonl record", "status": "ARCHIVED"},
               "thinking_mode": {"value": "not sent (server default) for backbone, LER, whole-pool, ablation, context, IRCoT, "
                                          "Adaptive-RAG, judge and Qwen runs; 'think': false for Search-o1; default for THOR",
                                 "source": "request bodies / think field in requests.jsonl", "status": "ARCHIVED"},
               "python_and_os": {"value": sorted({(r["python"] or "").split()[0] + " | " + (r["platform"] or "") for r in runs}),
                                 "source": "run_manifest.json python/platform", "status": "ARCHIVED"},
               "ollama_server": {"value": {"version": q(["/home/jovyan/.local/ollama/bin/ollama", "--version"]),
                                           "binary_mtime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(os.path.getmtime("/home/jovyan/.local/ollama/bin/ollama"))),
                                           "serving_process_started": q(["ps", "-o", "lstart=", "-p", "3862"]),
                                           "serving_process_env": [l for l in Path("/proc/3862/environ").read_bytes().decode(errors="ignore").split("\0")
                                                                   if l.startswith("OLLAMA")] if Path("/proc/3862/environ").exists() else "UNAVAILABLE"},
                                 "source": "the serving process (pid 3862) started 2026-09-22, before the campaign (2026-10-02), "
                                           "and still running; binary unchanged since 2026-09-17",
                                 "status": "CURRENT query of the process that served every run (continuity, not an archived log)"},
               "concurrency": {"value": "one request at a time (OLLAMA_NUM_PARALLEL=1; serial runners; one GPU job at a time)",
                               "source": "serving process environment; runner code", "status": "CURRENT + code"},
               "gpu": {"value": q(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"]),
                       "source": "nvidia-smi", "status": "CURRENT (GPU type/driver were not archived by the runs)"},
               "cuda_driver": {"value": q(["bash", "-c", "nvidia-smi | grep -o 'CUDA Version: [0-9.]*'"]), "source": "nvidia-smi", "status": "CURRENT"},
               "python_libraries": {"value": q([sys.executable, "-c", "import torch,transformers;print('torch',torch.__version__,'cuda',torch.version.cuda,'transformers',transformers.__version__)"]),
                                    "source": "the runner environment (care)", "status": "CURRENT (not archived by the runs)"},
               "cross_encoder": {"value": "models/hf/bge-reranker-v2-m3-complete, max_length 512, fp32, batch 8 (backbone) / 16 (repair)",
                                 "source": "run_manifest.json config and runner code", "status": "ARCHIVED (config) + code"},
               "cache_behaviour": {"value": "Ollama keep-alive -1 (models stay loaded); prompt-prefix cache behaviour not logged",
                                   "source": "serving process environment", "status": "PARTLY UNKNOWN"},
               "timing_boundaries": {"value": "wall_s = client-side time of one /api/chat request; ce_s = cross-encoder scoring time; "
                                              "summed latency = sum of request wall_s + ce_s; job wall time not part of policy costs",
                                     "source": "v2_common.Recorder and runner code", "status": "ARCHIVED (code)"}}}
    write_json(OUT / "run_environment.json", env)
    s = json.loads((OUT / "availability_manifest.json").read_text())["summary"]
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
