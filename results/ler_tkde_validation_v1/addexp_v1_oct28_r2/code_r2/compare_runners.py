"""r2 record of what the saved files show about the archived LER run (FULL_V2/e4, 2026-10-04) and the fresh Study 3 LER run.
Read-only, no model. Requests are paired by question, role and order within that pair. The verdict is fixed at UNVERIFIED because
these records cannot establish equivalence; see NOT_ESTABLISHED. Writes analysis/secondary/s5_runner_comparison.json."""
from __future__ import annotations
import hashlib, json, subprocess
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; C = HERE.parent; V = C.parent
ORIG = V / "addexp_v1_oct28"; ARCH = V / "FULL_V2/e4"; FRESH = ORIG / "runs/study3/exec1"
LER_REPO = V.parents[2] / "LER"; RUNNER = "anchored_cascade/tkde_validation/arms_v2_runner.py"
STAGES = {"backbone": ("ours_backbone", "ler_backbone"), "repair": ("ours_ler", "ler_repair")}
NOT_ESTABLISHED = ["Reading the arms_v2_runner.py diff is not a behavioural test of the two versions.",
                   "Each manifest hashes only 5 or 6 files, so other modules on the import path are not covered.",
                   "The fresh campaign records Ollama 0.34.2 (ENVIRONMENT.txt); no version recorded at the time of the archived run was found, and neither records server restarts.",
                   "Identical prompts gave different responses, and these records do not show why."]


def jl(p: Path) -> list: return [json.loads(x) for x in p.open()]
def base(d: dict) -> dict: return {Path(k).name: v for k, v in d.items()}


def diff_fields(a: dict, f: dict, prefix: str = "") -> list:
    out = []
    for k in sorted(set(a) | set(f)):
        if k == "code": continue
        x, y = a.get(k), f.get(k)
        if isinstance(x, dict) and isinstance(y, dict): out += diff_fields(x, y, f"{prefix}{k}.")
        elif x != y: out.append(f"{prefix}{k}")
    return out


def by_key(rows: list) -> dict:
    d = defaultdict(list)
    for r in rows: d[(*r["key"], r["role"])].append(r)
    return d


def compare_requests(a: list, f: list) -> dict:
    da, df = by_key(a), by_key(f); n = {k: 0 for k in ("pairs", "prompt_same", "system_same", "options_same", "model_same", "response_same", "response_differs_on_same_prompt")}
    for k in set(da) & set(df):
        for x, y in zip(da[k], df[k]):
            same = x["prompt_sha256"] == y["prompt_sha256"] and x["system"] == y["system"] and x["options"] == y["options"] and x["model"] == y["model"]
            n["pairs"] += 1; n["prompt_same"] += x["prompt_sha256"] == y["prompt_sha256"]; n["system_same"] += x["system"] == y["system"]
            n["options_same"] += x["options"] == y["options"]; n["model_same"] += x["model"] == y["model"]
            n["response_same"] += x["raw"] == y["raw"]; n["response_differs_on_same_prompt"] += same and x["raw"] != y["raw"]
    return {"archived_requests": len(a), "fresh_requests": len(f), "shared_question_role_keys": len(set(da) & set(df)),
            "keys_only_archived": len(set(da) - set(df)), "keys_only_fresh": len(set(df) - set(da)),
            "unpaired_archived_requests": len(a) - n["pairs"], "unpaired_fresh_requests": len(f) - n["pairs"], **n}


def git_runner(commit: str) -> dict:
    blob = subprocess.run(["git", "-C", str(LER_REPO), "show", f"{commit}:{RUNNER}"], capture_output=True, check=True).stdout
    return {"commit": commit, "sha256": hashlib.sha256(blob).hexdigest()}


def main() -> int:
    stages = {}
    for s, (arch, fresh) in STAGES.items():
        ma, mf = json.load(open(ARCH / arch / "run_manifest.json")), json.load(open(FRESH / fresh / "run_manifest.json"))
        ca, cf = base(ma["code"]), base(mf["code"])
        stages[s] = {"code_files_same": sorted(k for k in ca if ca[k] == cf.get(k)),
                     "code_files_differ": {k: {"archived": ca.get(k), "fresh": cf.get(k)} for k in sorted(set(ca) | set(cf)) if ca.get(k) != cf.get(k)},
                     "manifest_fields_differ": diff_fields(ma, mf), "model_digest_same": ma["model_digest"] == mf["model_digest"],
                     "requests": compare_requests(jl(ARCH / arch / "requests.jsonl"), jl(FRESH / fresh / "requests.jsonl"))}
    old, new = git_runner("50a0f1c"), git_runner("a2c33c7")
    code = stages["repair"]["code_files_differ"].get("arms_v2_runner.py", {})
    report = {"schema_version": "addexp_v1_oct28_r2.s5_runner_comparison.v1", "verdict": "UNVERIFIED",
              "statement": "Equivalence of the archived and fresh LER runners is not established by these records.",
              "archived_run": "FULL_V2/e4 (2026-10-04)", "fresh_run": "runs/study3/exec1 (2026-10-29)", "stages": stages,
              "repair_runner_source": {"archived": old, "fresh": new, "archived_hash_matches_manifest": old["sha256"] == code.get("archived"),
                                       "fresh_hash_matches_manifest": new["sha256"] == code.get("fresh"),
                                       "diff_by_source_reading": "timing fields, a new Q_TOP8_CONDITIONAL arm not used by this run, and added output fields; no line of the LER_k2 selection or reader call changes"},
              "not_established": NOT_ESTABLISHED}
    (C / "analysis/secondary/s5_runner_comparison.json").write_text(json.dumps(report, indent=1))
    for s, x in stages.items(): print(s, "differ:", list(x["code_files_differ"]), x["manifest_fields_differ"], x["requests"])
    print(report["verdict"], report["repair_runner_source"]["archived_hash_matches_manifest"], report["repair_runner_source"]["fresh_hash_matches_manifest"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
