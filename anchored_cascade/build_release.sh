#!/usr/bin/env bash
# Build a clean, publishable copy of the Anchored Recovery Cascade work.
#
# Copies ONLY what is needed to understand, run and verify the method. Nothing is moved or deleted
# from the project; this script only reads from it and writes into $DEST.
#
# Usage: bash build_release.sh [DEST]           (default: ../recover-anchored-cascade-release)
set -euo pipefail

SRC="${SRC:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
DEST="${1:-$SRC/../recover-anchored-cascade-release}"
PKG="RECOVER_ANCHORED_CASCADE_V1"

test -d "$SRC/$PKG" || { echo "ERROR=source package not found: $SRC/$PKG" >&2; exit 2; }
if [[ -e "$DEST" ]]; then
  echo "ERROR=destination already exists: $DEST" >&2
  echo "Remove it or pass a different path; this script never overwrites." >&2
  exit 2
fi
mkdir -p "$DEST"
DEST="$(cd "$DEST" && pwd)"
echo "SRC=$SRC"
echo "DEST=$DEST"

# ---------------------------------------------------------------- core package
# All clean .py files; excludes __pycache__ and the 23 *.bak_* / *.pre_* / *.before_* snapshots.
mkdir -p "$DEST/cessa_phase1"
(cd "$SRC" && find cessa_phase1 -name "*.py" \
    ! -name "*.bak*" ! -name "*.pre_*" ! -name "*.before_*" \
    ! -path "*__pycache__*" -print0) \
  | (cd "$SRC" && xargs -0 -I{} cp --parents {} "$DEST/")
echo "core python files: $(find "$DEST/cessa_phase1" -name '*.py' | wc -l)"

# ------------------------------------------------------------- cascade package
mkdir -p "$DEST/anchored_cascade"
for f in cascade_runner.py hop_completion.py reader.py make_manifest.py score_cascade.py \
         end_to_end.py end_to_end_baseline.py comparison_table.py per_dataset_table.py \
         self_test.py build_release.sh common.py; do
  cp "$SRC/$PKG/$f" "$DEST/anchored_cascade/$f"
done

# ------------------------------------------------------------------------ docs
mkdir -p "$DEST/docs"
cp "$SRC/$PKG/DESIGN_AND_PROTOCOL.md"        "$DEST/docs/"
cp "$SRC/$PKG/RESULTS_DEV300_THREE_SEEDS.md" "$DEST/docs/"
cp "$SRC/$PKG/RESULTS_PER_DATASET.md"        "$DEST/docs/"
cp "$SRC/$PKG/COMPARISON_TABLE.md"           "$DEST/docs/"
cp "$SRC/$PKG/reports/Multi hop RAG recovery SOTA survey.md" "$DEST/docs/LITERATURE_SURVEY_AND_SOTA.md"
cp "$SRC/RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL/RESEARCH_PROTOCOL.md" "$DEST/docs/PRIOR_RESEARCH_PROTOCOL.md"
cp "$SRC/RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL/LITERATURE_MATRIX.md" "$DEST/docs/PRIOR_LITERATURE_MATRIX.md"
# NOTE: the raw literature-survey working notes (research_notes/) are deliberately NOT released.
# They are internal records containing citations the survey flagged as unverified.
# They stay on the server at $PKG/research_notes/.

# ----------------------------------------------------------------- diagnostics
mkdir -p "$DEST/diagnostics"
cp "$SRC/reports/recover_conditional_false_abstention_final/diagnostics_20260922/"*.py  "$DEST/diagnostics/"
cp "$SRC/reports/recover_conditional_false_abstention_final/diagnostics_20260922/"*.txt "$DEST/diagnostics/"
cp "$SRC/reports/recover_conditional_false_abstention_final/diagnostics_20260922/README.md" "$DEST/diagnostics/"

# --------------------------------------------------------------------- results
# Per-trigger prediction rows, run manifests, status files and all scoring outputs.
# Zip duplicates of the run directories and per-dataset memory dumps are skipped.
R="$SRC/reports/recover_anchored_cascade_v1"
mkdir -p "$DEST/results"
cp "$R/trigger_manifest.jsonl" "$R/trigger_manifest_seed43_44.jsonl" "$DEST/results/"
for d in live94_grounded hist302_grounded dev300_seed43_grounded dev300_seed44_grounded \
         live94_stage2only live94_noretry live94_k1 live94_nolink live94_verify live94_legacy \
         hist302_stage2only dev300_seed43_stage2only dev300_seed44_stage2only; do
  [[ -d "$R/$d" ]] || continue
  mkdir -p "$DEST/results/$d"
  for f in cascade_rows.jsonl run_manifest.json status.txt progress.json; do
    [[ -f "$R/$d/$f" ]] && cp "$R/$d/$f" "$DEST/results/$d/"
  done
done
cp "$R/"*_scores.txt "$R/"*_scores.json "$DEST/results/" 2>/dev/null || true
cp "$R/"*_end_to_end.txt "$DEST/results/" 2>/dev/null || true
cp "$R/comparison_dev300_seed"*.txt "$R/comparison_dev300_seed"*.json "$DEST/results/" 2>/dev/null || true
cp "$R/per_dataset_seed"*.txt "$R/per_dataset_seed"*.json "$DEST/results/" 2>/dev/null || true

# Frozen reference of the prior conditional system (backbone + old RECOVER answers, seed 42).
mkdir -p "$DEST/results/prior_work"
cp "$SRC/RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl" "$DEST/results/prior_work/"
cp "$SRC/RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/PROVENANCE_AUDIT.json"  "$DEST/results/prior_work/"
cp "$SRC/reports/recover_controlled_mechanism_collection_v1/run_20260910_053040/control_rows.jsonl" "$DEST/results/prior_work/five_control_rows.jsonl"
cp "$SRC/reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl" "$DEST/results/prior_work/live300_conditional_rows.jsonl"

# ------------------------------------------------------------------------ data
# The 300-question live cohort only (100 per dataset). The full dev sets used by the seed cohorts
# are NOT redistributed; fetch_data.sh explains how to obtain them from the original releases.
mkdir -p "$DEST/data/benchmarks/official"
cp "$SRC/data/benchmarks/official/hotpotqa_dev.jsonl" \
   "$SRC/data/benchmarks/official/2wiki_dev.jsonl" \
   "$SRC/data/benchmarks/official/musique_dev.jsonl" "$DEST/data/benchmarks/official/"

# Question-id lists so the seed cohorts can be rebuilt from the original dev sets.
mkdir -p "$DEST/data/cohort_ids"
python3 - "$SRC" "$DEST" <<'PY'
import json, sys, pathlib
src, dest = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out = dest / "data" / "cohort_ids"
def dump(name, keys):
    with (out / f"{name}.txt").open("w", encoding="utf-8") as h:
        for ds, qid in sorted(keys):
            h.write(f"{ds}\t{qid}\n")
    print(f"  {name}: {len(keys)} ids")
ref = {(r["dataset"], r["example_id"]) for r in
       (json.loads(l) for l in (src / "RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl").open(encoding="utf-8") if l.strip())}
dump("dev300_seed42_cohort", ref)
for s in (43, 44):
    d = src / f"outputs/dev300_random_seed{s}_verified_strong_baselines_verified_full300"
    keys = set()
    for ds in ("hotpotqa", "2wiki", "musique"):
        f = d / f"{ds}_BGE_M3_Hybrid_Rerank_rows.jsonl"
        if f.exists():
            for l in f.open(encoding="utf-8"):
                if l.strip():
                    keys.add((ds, str(json.loads(l)["example_id"])))
    if keys:
        dump(f"dev300_seed{s}_cohort", keys)
PY

# --------------------------------------------------------- cached baseline rows
# Predictions of every baseline on the seed cohorts, so the comparison tables can be
# recomputed without re-running any model.
mkdir -p "$DEST/results/baselines"
python3 - "$SRC" "$DEST" <<'PY'
import json, sys, pathlib, shutil
src, dest = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out = dest / "results" / "baselines"
FOLDERS = {
    43: {"strong_baselines_verified_full300": ["BGE_M3_Hybrid_Rerank", "BM25_Rerank"],
         "connonly_gemma4_verified_full300": ["RECOVER_LearnedSU_NoRepair"],
         "linkedconn_norepair_gemma4_verified_full300": ["RECOVER_LearnedSU_NoRepair"],
         "linkedconn_llmrepair_gemma4_verified_full300": ["RECOVER_LearnedSU_LLMRepair"],
         "learned_traj_v1_base_full300_trainseed42": ["RECOVER_LearnedSU_LLMRepair"]},
}
FOLDERS[44] = FOLDERS[43]
KEEP = ("example_id", "question", "predicted_answer", "selected_doc_ids", "support_recall", "dataset", "method")
total = 0
for seed, folders in FOLDERS.items():
    for folder, methods in folders.items():
        d = src / f"outputs/dev300_random_seed{seed}_verified_{folder}"
        if not d.exists():
            continue
        for method in methods:
            for ds in ("hotpotqa", "2wiki", "musique"):
                f = d / f"{ds}_{method}_rows.jsonl"
                if not f.exists():
                    continue
                tgt = out / f"seed{seed}" / folder
                tgt.mkdir(parents=True, exist_ok=True)
                with (tgt / f.name).open("w", encoding="utf-8") as h:
                    for l in f.open(encoding="utf-8"):
                        if l.strip():
                            r = json.loads(l)
                            h.write(json.dumps({k: r[k] for k in KEEP if k in r}, ensure_ascii=False, sort_keys=True) + "\n")
                            total += 1
# seed 42 RECOVER variants
B = "outputs/dev300_random_seed42_20260613_014358"
for folder, method in [("connonly_gemma4_verified_full300", "RECOVER_LearnedSU_NoRepair"),
                       ("linkedconn_norepair_gemma4_verified_full300", "RECOVER_LearnedSU_NoRepair"),
                       ("linkedconn_llmrepair_gemma4_verified_full300", "RECOVER_LearnedSU_LLMRepair"),
                       ("learned_traj_v1_base_full300_trainseed42", "RECOVER_LearnedSU_LLMRepair"),
                       ("best_internal_v7_full300", "RECOVER_LearnedSU_LLMRepair")]:
    d = src / f"{B}_{folder}"
    if not d.exists():
        continue
    for ds in ("hotpotqa", "2wiki", "musique"):
        f = d / f"{ds}_{method}_rows.jsonl"
        if not f.exists():
            continue
        tgt = out / "seed42" / folder
        tgt.mkdir(parents=True, exist_ok=True)
        with (tgt / f.name).open("w", encoding="utf-8") as h:
            for l in f.open(encoding="utf-8"):
                if l.strip():
                    r = json.loads(l)
                    h.write(json.dumps({k: r[k] for k in KEEP if k in r}, ensure_ascii=False, sort_keys=True) + "\n")
                    total += 1
print(f"  baseline prediction rows copied: {total}")
PY

# ------------------------------------------------------------------- top matter
cp "$SRC/requirements.txt" "$DEST/requirements.txt" 2>/dev/null || true

echo
echo "SIZE=$(du -sh "$DEST" | cut -f1)"
echo "FILES=$(find "$DEST" -type f | wc -l)"
echo "BUILD=OK"
