"""CR-v1 rescoring under the post-freeze scoring update (SCORING_UPDATE.md). CPU only; no model calls.

Runs the frozen common_reader_v1/analyze_common_reader.py unchanged, in a fresh process, on a read-only shadow of the
study (the nine execution folders and profile/ are symlinks; only the shadow's analysis/ is written):

    python run_cr_rescoring.py --refs existing   -> outputs/existing/analysis/   (reproduction gate: A and C)
    python run_cr_rescoring.py --refs aliases    -> outputs/aliases/analysis/    (B and D; changed (EM, F1) logged)
    python run_cr_rescoring.py --hash before|after -> frozen_before.sha256 / frozen_after.sha256

The reference patch (alias_sensitivity_v1/code/alias_patch.py) is installed in both runs; without ALIAS_REFS it
changes nothing. The analysis imports score_v2.GoldV2 at call time, so the patched class is the one used.
"""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"
CR = V / "common_reader_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
CODE = TV / "common_reader_v1"
PATCH = V / "alias_sensitivity_v1/code"
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PY = "/home/jovyan/anaconda3/envs/care/bin/python"
EXECS = [f"c{c}_e{e}" for e in (1, 2, 3) for c in (101, 102, 103)]


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def frozen_files() -> list[Path]:
    """The frozen study, its code and the shared scorers: everything this rescoring must leave unchanged."""
    fs = [p for p in sorted(CR.rglob("*")) if p.is_file()]
    fs += [p for p in sorted(CODE.glob("*")) if p.is_file()]
    fs += [TV / "score_v2.py", ROOT / "cessa_phase1/evaluation/metrics_answer.py", PATCH / "alias_patch.py", ALIAS]
    return fs


def write_hashes(tag: str) -> None:
    lines = [f"{sha(p)}  {p.relative_to(ROOT)}" for p in frozen_files()]
    (BASE / f"frozen_{tag}.sha256").write_text("\n".join(lines) + "\n"); print(tag, len(lines), "files")


def shadow(dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    for name in EXECS + ["profile"]:
        t = dst / name
        if not t.exists(): t.symlink_to(CR / name)
    if (dst / "analysis").exists(): raise SystemExit(f"{dst / 'analysis'} exists; refusing to overwrite")


def run(refs: str) -> int:
    out = BASE / "outputs" / refs
    shadow(out)
    env = {**os.environ, "CR_DIR": str(out), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "STEP": f"CR-v1:{refs}"}
    env.pop("ALIAS_REFS", None); env.pop("CHANGE_LOG", None)
    if refs == "aliases":
        env["ALIAS_REFS"] = str(ALIAS); env["CHANGE_LOG"] = str(out / "changed_scores.jsonl")
    code = (f"import sys, json; sys.path[:0] = {[str(PATCH), str(CODE), str(TV), str(TV.parent)]!r}; "
            "import alias_patch; info = alias_patch.install(); print('PATCH', json.dumps(info), flush=True); "
            "import analyze_common_reader as m; raise SystemExit(m.main())")
    with open(out / "run_log.txt", "w") as log:
        p = subprocess.run(["nice", "-n", "19", PY, "-B", "-c", code], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    (out / "run_info.json").write_text(json.dumps({"refs": refs, "returncode": p.returncode, "analysis_script_sha256": sha(CODE / "analyze_common_reader.py"),
                                                   "alias_patch_sha256": sha(PATCH / "alias_patch.py"), "alias_refs_sha256": sha(ALIAS) if refs == "aliases" else None},
                                                  indent=1))
    print(refs, "rc", p.returncode); return p.returncode


def main() -> int:
    ap = argparse.ArgumentParser(); g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--refs", choices=["existing", "aliases"]); g.add_argument("--hash", choices=["before", "after"])
    a = ap.parse_args()
    if a.hash: write_hashes(a.hash); return 0
    return run(a.refs)


if __name__ == "__main__":
    raise SystemExit(main())
