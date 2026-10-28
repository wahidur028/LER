"""Export the alias-inclusive (variant B) per-question scored rows of the fresh four-policy study for offline
reproduction. Source: the alias harness output alias_sensitivity_v1/outputs/aliases/E2/four_policy/analysis/policy_scores.csv
(rescored saved answers; not tracked in the repository, which tracks only the original variant-A rows). The export
keeps identifiers, policy, source and scores and drops the answer text.
    python export_fourpolicy_scores_B.py [--root ROOT] -> outputs/fourpolicy_policy_scores_B.csv (+ .sha256)"""
import csv, hashlib, argparse, os
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument("--root", default=os.environ.get("LER_PROJECT_ROOT", "/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")); a = ap.parse_args()
V = Path(a.root) / "reports/ler_tkde_validation_v1"; src = V / "alias_sensitivity_v1/outputs/aliases/E2/four_policy/analysis/policy_scores.csv"; ref = V / "review_closure_v1/four_policy/analysis/policy_scores.csv"
out = Path(__file__).resolve().parent.parent / "outputs/fourpolicy_policy_scores_B.csv"
rows = list(csv.DictReader(open(src, encoding="utf-8"))); A = {(r["cohort"], r["dataset"], r["example_id"], r["policy"]): r for r in csv.DictReader(open(ref, encoding="utf-8"))}
assert len(rows) == 18000 and {(r["cohort"], r["dataset"], r["example_id"], r["policy"]) for r in rows} == set(A)
same_answer = sum(1 for r in rows if A[(r["cohort"], r["dataset"], r["example_id"], r["policy"])]["answer"] == r["answer"])
changed = sum(1 for r in rows if A[(r["cohort"], r["dataset"], r["example_id"], r["policy"])]["f1"] != r["f1"])
keep = ["cohort", "dataset", "example_id", "policy", "source", "f1", "em", "f1_official", "em_official"]
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=keep); w.writeheader(); w.writerows([{k: r[k] for k in keep} for r in rows])
h = hashlib.sha256(out.read_bytes()).hexdigest(); hs = hashlib.sha256(src.read_bytes()).hexdigest()
(out.with_suffix(".csv.sha256")).write_text(f"{h}  {out.name}\n# source {hs}  {src.relative_to(Path(a.root))}\n")
print(f"rows {len(rows)}; answers identical to variant-A rows: {same_answer}/18000; f1 changed A->B: {changed}; sha256 {h[:16]}")
