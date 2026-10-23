"""Revision r2 verification of the post hoc 2Wiki alias sensitivity archive (CPU only; writes only here).

    python verify_r2.py      -> verification.json, hashes.json (this folder)

1 archive integrity   every entry of alias_sensitivity_v1/outputs_manifest.sha256 still matches its file
2 originals           every entry of alias_sensitivity_v1/originals_after.sha256 (1,180 original results, scoring
                      code and frozen question files, incl. all saved predictions) still matches
3 summaries           summarize.py rerun from the archived outputs into a temporary folder reproduces every archived
                      summary table byte for byte
4 reference map       build_alias_map.py rerun from downloads/data_ids.zip reproduces alias_refs.json,
                      reference_mapping.csv and join_report.json byte for byte
5 evaluator identity  validate_vs_evaluator.py rerun with the alias references reproduces the archived record
                      (variant D 2Wiki EM/F1 == authors' update_answer for every non-abstained saved prediction)
6 historical AV0      outputs/historical_av0 copies equal the E8 run outputs (not in the r1 manifest), and the
                      existing-reference copy equals the original AV0/AV0_SCORE_COMPARISON.csv
hashes.json           scorer, patch, evaluator, reference-map, dataset-member, specification, summary-table and
                      historical AV0 hashes
"""
from __future__ import annotations
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1"); ARC = V / "alias_sensitivity_v1"
ROOT = V.parents[1]; PY = "/home/jovyan/anaconda3/envs/care/bin/python"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def check_manifest(manifest: Path, base: Path) -> dict:
    bad, n = [], 0
    for line in manifest.read_text().splitlines():
        h, rel = line.split("  ", 1); n += 1
        p = base / rel
        if not p.exists() or sha(p) != h: bad.append(rel)
    return {"entries": n, "mismatched_or_missing": bad[:20], "n_bad": len(bad), "pass": not bad}


def main() -> int:
    res = {}
    res["1_archive_integrity"] = check_manifest(ARC / "outputs_manifest.sha256", ARC)
    res["2_originals"] = check_manifest(ARC / "originals_after.sha256", ROOT)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        code = (f"import sys; sys.path.insert(0, {str(ARC / 'code')!r}); import summarize as s; from pathlib import Path; "
                f"s.S = Path({str(td / 'summary')!r}); s.main()")
        p = subprocess.run(["nice", "-n", "19", PY, "-c", code], capture_output=True, text=True)
        files = sorted(x.name for x in (ARC / "outputs/summary").iterdir())
        same = {f: (td / "summary" / f).exists() and sha(td / "summary" / f) == sha(ARC / "outputs/summary" / f) for f in files}
        res["3_summaries"] = {"rc": p.returncode, "files": same, "pass": p.returncode == 0 and all(same.values())}
        p = subprocess.run(["nice", "-n", "19", PY, "-I", str(ARC / "code/build_alias_map.py"), "--zip", str(ARC / "downloads/data_ids.zip"),
                            "--out", str(td / "mapping")], capture_output=True, text=True)
        same = {f: sha(td / "mapping" / f) == sha(ARC / "mapping" / f) for f in ("alias_refs.json", "reference_mapping.csv", "join_report.json")}
        res["4_reference_map"] = {"rc": p.returncode, "files": same, "pass": p.returncode == 0 and all(same.values())}
        p = subprocess.run(["nice", "-n", "19", PY, str(ARC / "code/validate_vs_evaluator.py"), "--alias-refs", str(ARC / "mapping/alias_refs.json"),
                            "--out", str(td / "val.json")], capture_output=True, text=True)
        new, old = json.loads((td / "val.json").read_text()), json.loads((ARC / "outputs/validation_evaluator_alias_refs.json").read_text())
        res["5_evaluator_identity"] = {"rc": p.returncode, "predictions_compared": new["predictions_compared"], "mismatches": new["mismatches"],
                                       "synthetic_mismatches": new["synthetic_mismatches"], "equal_to_archived_record": new == old,
                                       "pass": p.returncode == 0 and new["status"] == "PASS" and new == old}
    run = "E8/root/reports/ler_tkde_validation_v1/AV0/AV0_SCORE_COMPARISON.csv"
    av0 = {"existing": (ARC / "outputs/historical_av0/AV0_SCORE_COMPARISON_existing_refs.csv", ARC / "outputs/existing" / run),
           "alias": (ARC / "outputs/historical_av0/AV0_SCORE_COMPARISON_alias_refs.csv", ARC / "outputs/aliases" / run)}
    same = {r: sha(c) == sha(s) for r, (c, s) in av0.items()}
    orig = sha(av0["existing"][0]) == sha(V / "AV0/AV0_SCORE_COMPARISON.csv")
    res["6_historical_av0"] = {"copies_equal_run_outputs": same, "existing_refs_equal_original_AV0": orig, "pass": all(same.values()) and orig}
    jr =json.loads((ARC / "mapping/join_report.json").read_text())
    TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
    hashes = {
        "scorers (unchanged, shared)": {"score_v2.py": sha(TV / "score_v2.py"), "cessa_phase1/evaluation/metrics_answer.py": sha(ROOT / "cessa_phase1/evaluation/metrics_answer.py"),
                                        "av0_rescore.py": sha(TV / "av0_rescore.py")},
        "alias harness": {p.name: sha(p) for p in sorted((ARC / "code").glob("*.py"))},
        "derived analysis copies": {p.name: sha(p) for p in sorted((ARC / "code/derived").glob("*"))},
        "authors' evaluator": {"2wikimultihop_evaluate_v1.1.py": sha(ARC / "downloads/2wikimultihop_evaluate_v1.1.py")},
        "reference map": {f: sha(ARC / "mapping" / f) for f in ("alias_refs.json", "reference_mapping.csv", "join_report.json")},
        "dataset (not redistributed)": {"data_ids.zip": jr["zip_sha256"], "data_ids/dev.json": jr["dev_sha256"], "data_ids/id_aliases.json": jr["alias_sha256"]},
        "specification": {"SPEC.md": sha(ARC / "SPEC.md")},
        "summary tables": {p.name: sha(p) for p in sorted((ARC / "outputs/summary").iterdir())},
        "historical AV0 comparison": {p.name: sha(p) for p in sorted((ARC / "outputs/historical_av0").iterdir())},
        "archive manifests": {f: sha(ARC / f) for f in ("outputs_manifest.sha256", "originals_before.sha256", "originals_after.sha256")},
    }
    res["all_pass"] = all(v["pass"] for k, v in res.items() if isinstance(v, dict) and "pass" in v)
    (HERE / "verification.json").write_text(json.dumps(res, indent=1)); (HERE / "hashes.json").write_text(json.dumps(hashes, indent=1))
    print(json.dumps({k: (v["pass"] if isinstance(v, dict) and "pass" in v else v) for k, v in res.items()}))
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
