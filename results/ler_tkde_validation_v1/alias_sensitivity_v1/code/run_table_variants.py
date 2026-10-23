"""Variants A-D for the two analyses that read the four-policy score table (CPU only).

    python run_table_variants.py --variant A|B|C|D

E4 (Supplement S17): s17_verification/analyze_saved_data.py; E3b (bridge-comparison exclusion):
question_type_exclusion/analyze_exclusion.py. Each original script is copied into code/derived/ with exact,
asserted text edits, recorded in derived/EDITS.md:
  S17      input/output folders from environment variables; the four "reproduced" checks (archived F1 values)
           run only for variant A.
  exclusion  the two checks that bind the input to the archived file (score-file hash, full replication) run only
           for variant A.
Score table per variant (predictions are the same answers in every variant):
  A  archived four_policy/analysis/policy_scores.csv (project em/f1; existing references)
  B  outputs/aliases/E2/four_policy/analysis/policy_scores.csv (project em/f1; official 2Wiki aliases)
  C  archived table with em:=em_official, f1:=f1_official (alternative normaliser; existing references)
  D  aliases table with em:=em_official, f1:=f1_official (alternative normaliser; official aliases)
For E3b the score columns are passed unchanged (the script itself reports f1, em and f1_official), so A covers A and C,
and B covers B and D.
"""
from __future__ import annotations
import argparse, csv, os, shutil, subprocess
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"); V = ROOT / "reports/ler_tkde_validation_v1"; RC = V / "review_closure_v1"
A = V / "alias_sensitivity_v1"; CODE = A / "code"; DER = CODE / "derived"; PY = "/home/jovyan/anaconda3/envs/care/bin/python"
S17_INPUTS = {"cost_reconciliation.json": RC / "accounting/cost_reconciliation.json", "factorial_raw.json": RC / "mechanism/factorial_raw.json",
              "four_policy_protocol.txt": RC / "four_policy/PROTOCOL.md", "question_type_map.csv": RC / "question_types/question_type_map.csv",
              "refusal_provenance.json": RC / "refusal_provenance.json", "refusal_provenance_triggers.csv": RC / "refusal_provenance_triggers.csv",
              "repair_outputs.jsonl": RC / "four_policy/analysis/repair_outputs.jsonl", "request_ledger.csv": RC / "four_policy/analysis/request_ledger.csv",
              "resources.csv": RC / "four_policy/analysis/resources.csv", "source_paired_contrasts.csv": RC / "four_policy/analysis/paired_contrasts.csv",
              "source_validation.json": RC / "four_policy/analysis/validation.json", "title_link_diagnostics.csv": RC / "mechanism/title_link_diagnostics.csv"}


def derive(src: Path, dst: Path, edits: list[tuple[str, str]]) -> None:
    s = src.read_text()
    for a, b in edits:
        assert s.count(a) == 1, (src, a[:60]); s = s.replace(a, b)
    dst.parent.mkdir(parents=True, exist_ok=True); dst.write_text(s)


def build_derived() -> None:
    derive(RC / "s17_verification/analyze_saved_data.py", DER / "s17_variant.py", [
        ("INP, OUT = ROOT / 'inputs', ROOT / 'results'", "import os\nINP, OUT = Path(os.environ['S17_INPUTS']), Path(os.environ['S17_OUT'])"),
        ("check('original baseline reproduced', abs(wide.F0.mean() - .5033) < .00005)",
         "if os.environ.get('S17_REQUIRE_ORIGINAL') == '1': check('original baseline reproduced', abs(wide.F0.mean() - .5033) < .00005)"),
        ("    check(policy + ' F1 reproduced', abs(wide[f'F{POLICIES.index(policy)}'].mean() - target) < .00005)",
         "    if os.environ.get('S17_REQUIRE_ORIGINAL') == '1': check(policy + ' F1 reproduced', abs(wide[f'F{POLICIES.index(policy)}'].mean() - target) < .00005)")])
    derive(RC / "question_type_exclusion/analyze_exclusion.py", DER / "exclusion_variant.py", [
        ("    check('score-file SHA256 matches supplied type-map metadata', sha_bytes(score_bytes) == meta['sources']['policy_scores']['sha256'])",
         "    import os\n    if os.environ.get('EXCL_REQUIRE_ORIGINAL') == '1': check('score-file SHA256 matches supplied type-map metadata', sha_bytes(score_bytes) == meta['sources']['policy_scores']['sha256'])"),
        ("                        check(f'full replication:{p}:{m}', max(abs(delta-float(ref['delta'])),abs(lo-float(ref['ci95_lo'])),abs(hi-float(ref['ci95_hi']))) < 1e-12)",
         "                        if os.environ.get('EXCL_REQUIRE_ORIGINAL') == '1': check(f'full replication:{p}:{m}', max(abs(delta-float(ref['delta'])),abs(lo-float(ref['ci95_lo'])),abs(hi-float(ref['ci95_hi']))) < 1e-12)")])
    (DER / "EDITS.md").write_text(
        "# Edits to the copied analysis scripts (post hoc alias sensitivity)\n\n"
        "- `s17_variant.py` = `review_closure_v1/s17_verification/analyze_saved_data.py` with: input and output folders taken from "
        "`S17_INPUTS` / `S17_OUT`; the checks 'original baseline reproduced' and '<policy> F1 reproduced' (archived F1 values) run "
        "only when `S17_REQUIRE_ORIGINAL=1` (variant A). Nothing else changes.\n"
        "- `exclusion_variant.py` = `review_closure_v1/question_type_exclusion/analyze_exclusion.py` with: the checks "
        "'score-file SHA256 matches supplied type-map metadata' and 'full replication:*' run only when `EXCL_REQUIRE_ORIGINAL=1` "
        "(variant A). Nothing else changes.\n")


def score_table(variant: str, dst: Path) -> Path:
    src = RC / "four_policy/analysis/policy_scores.csv" if variant in "AC" else A / "outputs/aliases/E2/four_policy/analysis/policy_scores.csv"
    assert src.exists(), src
    if variant in "AB": shutil.copy2(src, dst); return dst
    rows = list(csv.DictReader(open(src, encoding="utf-8", newline="")))
    for r in rows: r["em"], r["f1"] = r["em_official"], r["f1_official"]
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return dst


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--variant", choices=list("ABCD"), required=True); a = ap.parse_args()
    build_derived()
    env = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    out = A / f"outputs/tables_{a.variant}"; inp = out / "s17_inputs"; inp.mkdir(parents=True, exist_ok=True)
    for name, p in S17_INPUTS.items():
        t = inp / name
        if not t.exists(): t.symlink_to(p)
    score_table(a.variant, inp / "policy_scores.csv")
    (out / "s17_results").mkdir(exist_ok=True)
    e = {**env, "S17_INPUTS": str(inp), "S17_OUT": str(out / "s17_results"), "S17_REQUIRE_ORIGINAL": "1" if a.variant == "A" else "0"}
    p = subprocess.run(["nice", "-n", "19", PY, "-I", str(DER / "s17_variant.py")], env=e, capture_output=True, text=True, cwd=str(out))
    (out / "s17_log.txt").write_text(p.stdout + p.stderr); print("S17", a.variant, "rc", p.returncode, flush=True)
    if a.variant in "AB":
        Q = RC / "question_type_exclusion"
        e = {**env, "EXCL_REQUIRE_ORIGINAL": "1" if a.variant == "A" else "0"}
        p = subprocess.run(["nice", "-n", "19", PY, "-I", str(DER / "exclusion_variant.py"), "--map-zip", str(Q / "inputs/LER_question_type_map.zip"),
                            "--scores", str(inp / "policy_scores.csv"), "--manifest-root", str(Q / "inputs/manifests"),
                            "--reference-contrasts", str(Q / "inputs/original_paired_contrasts.csv"), "--out", str(out / "exclusion_results")],
                           env=e, capture_output=True, text=True, cwd=str(out))
        (out / "exclusion_log.txt").write_text(p.stdout + p.stderr); print("exclusion", a.variant, "rc", p.returncode, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
