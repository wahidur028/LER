#!/usr/bin/env python3
"""Freeze the 900-question sample (CPU only; reads question files only, never method outcomes).

Cohort 102 (inherited, 300): the existing adapted-baseline questions, reports/experiments/e4_cohort/{ds}_e4.jsonl,
built by RECOVER_ANCHORED_CASCADE_V1/run_all_experiments.sh as `head -100` of each cohort-102 file. Cohort files are
written in sorted-ID order by build_test_cohort.py, so this is the 100 smallest IDs per dataset (outcome-independent,
not random; for MuSiQue all 100 are 2-hop). Kept unchanged, as instructed.
Cohorts 101 and 103 (new, 600): 100 questions per dataset drawn without replacement from the 500-question cohort file,
Python random.Random(20261110).sample over the IDs in file (sorted) order; one RNG consumed in the fixed stratum order
(101: hotpotqa, 2wiki, musique; then 103: hotpotqa, 2wiki, musique). Selected rows are written byte-identical, in file
order. The sampling seed is separate from the generation seed (42) and the bootstrap seed.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/make_sample.py
"""
import csv
import hashlib
import json
import platform
import random
import sys
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
OUT = Path(__file__).resolve().parents[1]
COH = ROOT / "reports/recover_untouched_test_v1/cohorts"
E4 = ROOT / "reports/experiments/e4_cohort"
DS = ("hotpotqa", "2wiki", "musique")
SEED = 20261110


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lines(p):
    return [l for l in open(p, encoding="utf-8") if l.strip()]


def qid(line):
    r = json.loads(line)
    return str(r.get("_id") or r.get("id"))


def qtype(ds, line):
    r = json.loads(line)
    return str(r.get("type")) if ds != "musique" else qid(line).split("__")[0][:4]


def main():
    inp = OUT / "inputs"
    if (OUT / "manifest/manifest_900.csv").exists():
        sys.exit("manifest exists; refusing to redraw")
    rng = random.Random(SEED)
    rows, files, checks = [], {}, []
    for c in (101, 102, 103):
        for ds in DS:
            src = COH / f"seed{c}/{ds}_test500_seed{c}.jsonl"
            all_lines = lines(src)
            ids = [qid(l) for l in all_lines]
            checks.append((f"cohort {c} {ds}: source file has 500 questions in sorted-ID order", len(ids) == 500 and ids == sorted(ids)))
            if c == 102:
                sel_lines = lines(E4 / f"{ds}_e4.jsonl")
                checks.append((f"cohort 102 {ds}: inherited file equals the first 100 rows of the cohort file", sel_lines == all_lines[:100]))
                dst = E4 / f"{ds}_e4.jsonl"; block = "inherited_cohort2"
            else:
                chosen = set(rng.sample(ids, 100))
                sel_lines = [l for l in all_lines if qid(l) in chosen]
                dst = inp / f"cohort{c}/{ds}_c{c}_s100.jsonl"; dst.parent.mkdir(parents=True, exist_ok=True)
                with open(dst, "w", encoding="utf-8") as f:
                    f.writelines(sel_lines)
                block = "new_sampled"
            files[f"{c}/{ds}"] = {"path": str(dst.relative_to(ROOT)), "sha256": sha(dst), "source": str(src.relative_to(ROOT)), "source_sha256": sha(src)}
            pos = {q: i for i, q in enumerate(ids)}
            for l in sel_lines:
                rows.append({"cohort": c, "dataset": ds, "example_id": qid(l), "block": block, "qtype": qtype(ds, l), "source_row": pos[qid(l)]})
    keys = [(r["dataset"], r["example_id"]) for r in rows]
    checks += [("900 questions", len(rows) == 900), ("900 unique (dataset, id)", len(set(keys)) == 900),
               ("nine cells of exactly 100", all(sum(1 for r in rows if r["cohort"] == c and r["dataset"] == d) == 100 for c in (101, 102, 103) for d in DS)),
               ("cohort memberships disjoint", all(len({r["cohort"] for r in rows if (r["dataset"], r["example_id"]) == k}) == 1 for k in set(keys)))]
    bad = [n for n, ok in checks if not ok]
    if bad:
        sys.exit(f"FAILED: {bad}")
    (OUT / "manifest").mkdir(parents=True, exist_ok=True)
    with open(OUT / "manifest/manifest_900.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    types = {}
    for r in rows:
        types.setdefault(f"{r['cohort']}/{r['dataset']}", {}).setdefault(r["qtype"], 0)
        types[f"{r['cohort']}/{r['dataset']}"][r["qtype"]] += 1
    meta = {"sampling_seed": SEED, "rng": f"Python {platform.python_version()} random.Random (Mersenne Twister), random.sample",
            "stratum_order": ["101/hotpotqa", "101/2wiki", "101/musique", "103/hotpotqa", "103/2wiki", "103/musique"],
            "initial_order": "cohort file order (sorted question IDs)", "files": files, "question_types": types,
            "checks": [{"check": n, "pass": ok} for n, ok in checks], "manifest_sha256": sha(OUT / "manifest/manifest_900.csv"),
            "script_sha256": sha(Path(__file__))}
    (OUT / "manifest/manifest_meta.json").write_text(json.dumps(meta, indent=1))
    (OUT / "manifest/MANIFEST_900.sha256").write_text(f"{meta['manifest_sha256']}  manifest_900.csv\n")
    print(f"{len(checks)}/{len(checks)} checks pass; manifest sha256 {meta['manifest_sha256']}")
    for k, v in types.items():
        print(k, v)


if __name__ == "__main__":
    main()
