#!/usr/bin/env python3
"""Copy-only export of the residual-abstention analysis folder for independent audit.

Refuses to run unless outputs/VERIFICATION.json and outputs/SUMMARY.json were written by the current scripts and all
their checks pass. Copies files (never modifies a source), writes MANIFEST.tsv (published path -> source path,
SHA-256, bytes), INPUT_IDENTITIES.tsv and README.md, zips, refuses to overwrite, and re-verifies the ZIP.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/build_export.py
"""
import hashlib
import json
import platform
import shutil
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
RECOVER = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
NAME = "LER_RESIDUAL_ABSTENTION_EXPORT_2026-11-09"
DEST = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/GPT_Feedback") / f"{NAME}.zip"
STAGE = Path(sys.argv[1]) / NAME if len(sys.argv) > 1 else None
DEPS = ["RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py", "RECOVER_ANCHORED_CASCADE_V1/reader.py",
        "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/v2_common.py", "cessa_phase1/evaluation/benchmark_loader.py",
        "cessa_phase1/evaluation/metrics_answer.py"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    if STAGE is None:
        sys.exit("usage: build_export.py <empty staging dir>")
    if DEST.exists():
        sys.exit(f"refusing to overwrite {DEST}")
    if STAGE.exists():
        sys.exit(f"staging dir exists: {STAGE}")
    V = json.loads((OUT / "outputs/VERIFICATION.json").read_text())
    S = json.loads((OUT / "outputs/SUMMARY.json").read_text())
    assert V["verify_script_sha256"] == sha(HERE / "verify_export.py"), "VERIFICATION.json is stale"
    assert S["script_sha256"] == sha(HERE / "analyze_residual.py"), "SUMMARY.json is stale"
    assert all(c["pass"] for c in V["checks"]) and all(c["pass"] for c in S["checks"]), "a check fails"
    files = [p for p in sorted(OUT.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    plan = [(str(p.relative_to(OUT)), p) for p in files] + [(f"dependencies/{d}", RECOVER / d) for d in DEPS]
    STAGE.mkdir(parents=True)
    man = ["published_path\tsource_path\tsha256\tbytes"]
    for rel, src in plan:
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        h = sha(src)
        assert sha(dst) == h, rel
        man.append(f"{rel}\t{src}\t{h}\t{src.stat().st_size}")
    ids = ["path_relative_to_RECOVER\trole\tsha256\tbytes\trecorded_hash_matches"]
    for x in V["facts"]["identity"]:
        ids.append(f"{x['path']}\t{x['role']}\t{x['sha256']}\t{x['bytes']}\t{'; '.join(x['recorded_hash_matches'])}")
    (STAGE / "INPUT_IDENTITIES.tsv").write_text("\n".join(ids) + "\n")
    n_pass = sum(c["pass"] for c in V["checks"])
    readme = f"""# Residual-abstention analysis export ({NAME})

Why LER leaves 804 of the 1,462 initial abstentions unanswered (recovery study: AV2_AV3 cohorts 101-103,
LER_MATCHED arm, Gemma 4 E4B reader). One study population; the whole-pool, four-policy and CR-v1 executions are used only
as descriptive overlays. Saved records only; no inference; no frozen code, result or manuscript was changed.

Read first: FINDINGS.md (answer), RULES.md (classification rules, denominators, reconciliation), VERIFICATION.md
(the five pre-export questions; {n_pass}/{len(V['checks'])} checks in outputs/VERIFICATION.json).

Contents
* code/analyze_residual.py   generating script (writes records/ and outputs/SUMMARY.json; 23 reproduction checks)
* code/make_tables.py        tables, LaTeX table, examples (outputs/TABLES.md, table_residual_abstentions.tex, EXAMPLES.md)
* code/verify_export.py      independent re-derivation of every rule (outputs/VERIFICATION.json)
* code/build_export.py       this export (copy only)
* records/triggers_1462.csv  one row per initial abstention (also .jsonl, which keeps nested miss_detail)
* outputs/manuscript_text.tex draft text (not inserted into any manuscript)
* dependencies/              copies of the imported project code, at their paths relative to RECOVER/
* INPUT_IDENTITIES.tsv       every input file: path, role, SHA-256, and the earlier record its hash matches
* MANIFEST.tsv               every file in this ZIP: original source path and SHA-256 (MANIFEST.tsv and README.md
                             themselves, and INPUT_IDENTITIES.tsv, are generated here and not listed)

The raw run records are not included (they stay on the server); they are identified by INPUT_IDENTITIES.tsv. Earlier
audit exports (LER_AUDIT_EXPORT_2026-11-05_*) contain copies of the four-policy, CR-v1 and cohort 102/103 inputs.

Reproduce on the server (CPU, under a minute):
    /home/jovyan/anaconda3/envs/care/bin/python -I code/analyze_residual.py
    /home/jovyan/anaconda3/envs/care/bin/python -I code/make_tables.py
    /home/jovyan/anaconda3/envs/care/bin/python -I code/verify_export.py

Built with Python {platform.python_version()} on {platform.platform()}.
"""
    (STAGE / "README.md").write_text(readme)
    (STAGE / "MANIFEST.tsv").write_text("\n".join(man) + "\n")
    members = sorted(p for p in STAGE.rglob("*") if p.is_file())
    with zipfile.ZipFile(DEST, "x", zipfile.ZIP_DEFLATED) as z:
        for p in members:
            z.write(p, f"{NAME}/{p.relative_to(STAGE)}")
    # re-verify from the ZIP
    want = {l.split("\t")[0]: l.split("\t")[2] for l in man[1:]}
    with zipfile.ZipFile(DEST) as z:
        got = {n[len(NAME) + 1:]: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
    bad = [k for k, h in want.items() if got.get(k) != h]
    assert not bad, bad
    extra = sorted(set(got) - set(want))
    assert extra == ["INPUT_IDENTITIES.tsv", "MANIFEST.tsv", "README.md"], extra
    zh = sha(DEST)
    Path(str(DEST) + ".sha256").write_text(f"{zh}  {DEST.name}\n")
    print(f"{DEST}\n{zh}\n{len(want)} manifest files verified from the ZIP; {len(got)} members")


if __name__ == "__main__":
    main()
