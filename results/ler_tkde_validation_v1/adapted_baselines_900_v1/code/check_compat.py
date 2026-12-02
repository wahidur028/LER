#!/usr/bin/env python3
"""Compatibility and completeness check of new runs against the cohort-102 reference runs (CPU only).

For each new run directory: configuration (except dataset files, output path, limit and exec index), code hashes, model
digest and reader options must equal the reference run's; rows, request errors and status are reported.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/check_compat.py smoke|main
"""
import json
import sys
from collections import Counter
from pathlib import Path

R = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1")
X = R / "adapted_baselines_900_v1"
REF = {"ircot": R / "FULL_V2/e4/ircot", "arag": R / "FULL_V2/e4/adaptive_rag", "search_o1": R / "FULL_V2/e4/search_o1",
       "thor": R / "FULL_V2/e4/thor", "iterretgen": R / "addexp_v1_oct28/runs/study3/exec1/iterretgen"}
ROWS = {"iterretgen": "iterretgen.jsonl"}
IGNORE = {"dataset_file", "limit_per_dataset", "exec_index", "out"}


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if Path(p).exists() else []


def main(mode):
    dirs = [(m, X / "_smoke" / m, 3) for m in REF] if mode == "smoke" else \
           [(m, X / f"runs/c{c}" / m, 300) for c in (101, 103) for m in REF]
    ok_all = True
    report = []
    for m, d, n_expect in dirs:
        ref = json.loads((REF[m] / "run_manifest.json").read_text())
        if not (d / "run_manifest.json").exists():
            report.append({"run": str(d.relative_to(X)), "status": "MISSING"}); ok_all = False; continue
        new = json.loads((d / "run_manifest.json").read_text())
        cfg_diff = {k: (ref["config"].get(k), new["config"].get(k)) for k in set(ref["config"]) | set(new["config"])
                    if k not in IGNORE and ref["config"].get(k) != new["config"].get(k)}
        code_diff = {k: (ref["code"].get(k, "")[:8], new["code"].get(k, "")[:8]) for k in set(ref["code"]) | set(new["code"])
                     if ref["code"].get(k) != new["code"].get(k)}
        rows = jl(d / ROWS.get(m, "baseline_rows.jsonl"))
        reqs = jl(d / "requests.jsonl")
        opts = Counter(json.dumps(q.get("options"), sort_keys=True) for q in reqs)
        ref_opts = Counter(json.dumps(q.get("options"), sort_keys=True) for q in jl(REF[m] / "requests.jsonl"))
        status = (d / "status.txt").read_text().split("\n")[0] if (d / "status.txt").exists() else "no status"
        r = {"run": str(d.relative_to(X)), "status": status, "rows": len(rows), "rows_expected": n_expect,
             "unique_keys": len({(x["dataset"], x["example_id"]) for x in rows}), "requests": len(reqs),
             "request_errors": sum(1 for q in reqs if q.get("error")), "models": dict(Counter(q.get("model") for q in reqs)),
             "option_sets_new_not_in_reference": [o for o in opts if o not in ref_opts],
             "config_diff": cfg_diff, "code_diff": code_diff,
             "digest_equal": ref["config"].get("expected_digest") == new["config"].get("expected_digest")}
        r["ok"] = (status == "STATUS=COMPLETE" and r["rows"] == n_expect == r["unique_keys"] and r["request_errors"] == 0
                   and not cfg_diff and not code_diff and r["digest_equal"] and not r["option_sets_new_not_in_reference"]
                   and set(r["models"]) == {"gemma4:latest"})
        ok_all &= r["ok"]
        report.append(r)
    (X / f"outputs/compat_{mode}.json").parent.mkdir(parents=True, exist_ok=True)
    (X / f"outputs/compat_{mode}.json").write_text(json.dumps(report, indent=1))
    for r in report:
        print(json.dumps({k: v for k, v in r.items() if k not in ("models",)})[:600])
    print("ALL OK" if ok_all else "NOT OK")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
