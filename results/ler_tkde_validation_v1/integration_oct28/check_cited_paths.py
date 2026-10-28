"""Resolve every artifact path cited by the canonical supplement against the files tracked in this repository.

    python results/ler_tkde_validation_v1/integration_oct28/check_cited_paths.py [--repo REPO] [--tex manuscript/supplementary.tex] [--out CSV]

Resolution follows the supplement's own conventions: code paths relative to anchored_cascade/tkde_validation/ (or
anchored_cascade/ for "parent directory" scripts); evidence paths relative to results/ler_tkde_validation_v1/; the
follow-up table relative to review_closure_v1/ and its four_policy/; the historical table repository-relative.
Bare filenames take the directory named in the same sentence (CONTEXT below).

Statuses
  RESOLVED            every expanded pattern matches tracked files
  RESOLVED_BY_CONTEXT a bare filename resolved through the directory its sentence names
  PRIVATE_BY_DESIGN   raw prompt/response records; the supplement states that they stay in the private archive
  TEXT_MISMATCH       the cited path differs from the repository layout; the actual tracked location is given
  NOT_AVAILABLE       no such file in the repository (or the archive)
  UNRESOLVED          none of the above (a failure)
Exit status 0 when no path is UNRESOLVED.
"""
from __future__ import annotations
import argparse, csv, fnmatch, itertools, re, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
ap.add_argument("--tex", default="manuscript/supplementary.tex")
ap.add_argument("--out", default=None)
a = ap.parse_args(); REPO = Path(a.repo).resolve()
lines = (REPO / a.tex).read_text(encoding="utf-8").splitlines()
gl = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True)
if gl.returncode == 0 and gl.stdout.strip():
    tracked = [t for t in gl.stdout.split("\n") if t]; SOURCE = "git ls-files"
else:   # clean export without .git: every exported file counts as tracked
    tracked = sorted(str(p.relative_to(REPO)) for p in REPO.rglob("*") if p.is_file()); SOURCE = "filesystem (no git metadata)"
NOT_PATHS = {"c431f504b547d8e6", "e72fa2b4fe1a6f3e", "BAAI/bge-m3", "BAAI/bge-reranker-v2-m3"}
ROOTS = {"reports/": "server tree root (named in a caption)", "anchored_cascade/tkde_validation/": "code root", "results/ler_tkde_validation_v1/": "evidence root", "four_policy/": "follow-up root"}
FP = "results/ler_tkde_validation_v1/review_closure_v1/four_policy/"
CONTEXT = {"cohort_accuracy.csv": FP + "analysis/", "dataset_accuracy.csv": FP + "analysis/", "across_cohort_summary.csv": FP + "analysis/",
           "resources.csv": FP + "analysis/", "memory_profile.csv": FP + "analysis/", "policy_scores.csv": FP + "analysis/", "raw_record_hashes.json": FP + "analysis/",
           "validation.json": FP + "analysis/", "rows_recovery.csv": "results/ler_tkde_validation_v1/classAB_v2_oct26/tables/",
           "rows_fourpolicy.csv": "results/ler_tkde_validation_v1/classAB_v2_oct26/tables/", "work/reconstruct_dev_evidence.py": "results/ler_tkde_validation_v1/dev_evidence_oct27/"}
PRIVATE = {"repair.jsonl", "requests.jsonl", "analysis/repair_outputs.jsonl"}
MISMATCH = {
  "results/heldout/cohorts/seed10*/": ("data/heldout_cohorts/seed10*/", "cohort id lists are tracked under data/heldout_cohorts/; the question files are not redistributed"),
  "results/experiments/e6_*, e7_*": ("results/experiments/experiments/e6_*, e7_*", "tracked one level deeper"),
  "results/experiments/e4_*/": ("results/experiments/experiments/e4_*/", "tracked one level deeper"),
  "results/experiments/e2_*_qwen/": ("results/experiments/experiments/e2_*_qwen/", "tracked one level deeper"),
  "results/experiments/e3_*/": ("results/experiments/experiments/e3_*/", "tracked one level deeper"),
  "results/experiments/e5_judge/": ("results/experiments/experiments/e5_judge/", "tracked one level deeper"),
  "results/exp_e9_*/": ("results/experiments/exp_e9_*/", "tracked under results/experiments/"),
  "results/exp_e1_efficiency/": ("results/experiments/exp_e1_efficiency/", "tracked under results/experiments/"),
  "results/exp_e11_cost_profile/": ("results/experiments/exp_e11_cost_profile/", "tracked under results/experiments/"),
  "results/exp_e12_resources/": ("results/experiments/exp_e12_resources/", "tracked under results/experiments/"),
  "results/penalized_contrasts.csv": ("results/ler_tkde_validation_v1/review_closure_v1/s17_verification/reproduced_results/penalized_contrasts.csv", "tracked as reproduced_results/ inside s17_verification/"),
  "results/policy_outcomes.csv": ("results/ler_tkde_validation_v1/review_closure_v1/s17_verification/reproduced_results/policy_outcomes.csv", "tracked as reproduced_results/ inside s17_verification/"),
  "results/strict_filter.csv": ("results/ler_tkde_validation_v1/review_closure_v1/s17_verification/reproduced_results/strict_filter.csv", "tracked as reproduced_results/ inside s17_verification/"),
}
NOT_AVAILABLE = {"FULL_V2/qwen_c103/{backbone,ler}/scores_*.json": "only ler/scores_*.json exists (repository and archive); the Qwen backbone scores are inside ler/scores_arms.json and ler/scores_compose_LER_k2.json"}
BASES = ["", "results/ler_tkde_validation_v1/", "anchored_cascade/tkde_validation/", "anchored_cascade/", "results/ler_tkde_validation_v1/review_closure_v1/", FP,
         "anchored_cascade/tkde_validation/review_closure_v1/", "anchored_cascade/tkde_validation/common_reader_v1/", "results/ler_tkde_validation_v1/review_closure_v1/s17_verification/",
         "results/ler_tkde_validation_v1/review_closure_v1/four_policy/scripts/"]
def expand(p):
    parts = re.split(r"(\{[^{}]*\})", p)
    combos = itertools.product(*[x[1:-1].split(",") if x.startswith("{") else [x] for x in parts])
    out = []
    for c in combos:
        for piece in "".join(c).split(", "):
            if out and "/" not in piece and "*" in piece: piece = out[-1].rsplit("/", 1)[0] + "/" + piece
            out.append(piece)
    return out
def matches(pattern):
    q = pattern.rstrip("/")
    return [t for t in tracked if fnmatch.fnmatch(t, q) or fnmatch.fnmatch(t, q + "/*") or t.startswith(q + "/")]
mentions = []
for i, l in enumerate(lines, 1):
    if l.lstrip().startswith("%"): continue
    for m in re.finditer(r"\\path\{((?:[^{}]|\{[^{}]*\})*)\}", l): mentions.append((i, m.group(1)))
    for m in re.finditer(r"\\texttt\{((?:[^{}]|\{[^{}]*\})*)\}", l):
        t = m.group(1).replace("\\_", "_")
        if re.search(r"\.(py|sh|md|json|jsonl|csv|txt)\b|/$", t): mentions.append((i, t))
rows = []
for line, p in mentions:
    if p in NOT_PATHS: continue
    if p in ROOTS: rows.append({"line": line, "cited": p, "status": "RESOLVED", "repository_location": p, "note": ROOTS[p]}); continue
    if p in PRIVATE: rows.append({"line": line, "cited": p, "status": "PRIVATE_BY_DESIGN", "repository_location": "", "note": "raw records stay in the private archive; digests in four_policy/analysis/raw_record_hashes.json"}); continue
    if p in MISMATCH:
        actual, note = MISMATCH[p]; ok = all(matches(x) for x in expand(actual))
        rows.append({"line": line, "cited": p, "status": "TEXT_MISMATCH" if ok else "UNRESOLVED", "repository_location": actual, "note": note}); continue
    if p in NOT_AVAILABLE: rows.append({"line": line, "cited": p, "status": "NOT_AVAILABLE", "repository_location": "", "note": NOT_AVAILABLE[p]}); continue
    if p in CONTEXT:
        hit = matches(CONTEXT[p] + p)
        rows.append({"line": line, "cited": p, "status": "RESOLVED_BY_CONTEXT" if hit else "UNRESOLVED", "repository_location": hit[0] if hit else "", "note": "bare name; directory from the same sentence"}); continue
    pats = expand(p); locs = []
    for q in pats:
        hit = next((matches(b + q) for b in BASES if matches(b + q)), [])
        locs.append(hit[0] if hit else None)
    ok = all(locs)
    rows.append({"line": line, "cited": p, "status": "RESOLVED" if ok else "UNRESOLVED", "repository_location": "; ".join(sorted({x.rsplit("/", 1)[0] + "/" if len(pats) > 1 else x for x in locs if x})), "note": "" if ok else f"{sum(1 for x in locs if not x)} of {len(pats)} expanded patterns unmatched"})
out = Path(a.out) if a.out else Path(__file__).resolve().parent / "cited_paths_supplementary.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["line", "cited", "status", "repository_location", "note"]); w.writeheader(); w.writerows(rows)
from collections import Counter
c = Counter(r["status"] for r in rows)
print(f"{len(rows)} path mentions in {a.tex} (file list from {SOURCE}): {dict(c)}  -> {out}")
for r in rows:
    if r["status"] not in ("RESOLVED", "RESOLVED_BY_CONTEXT"): print(f"  L{r['line']} {r['status']}: {r['cited']} -> {r['repository_location'] or '-'} ({r['note']})")
sys.exit(1 if c.get("UNRESOLVED") else 0)
