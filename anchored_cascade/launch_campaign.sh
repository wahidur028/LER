#!/usr/bin/env bash
# Wait for the exposure scan, draw the untouched cohorts, then run the whole campaign unattended.
#
#   nohup bash launch_campaign.sh > reports/recover_untouched_test_v1/launch.log 2>&1 &
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
CAMP="${CAMP:-$ROOT/reports/recover_untouched_test_v1}"
SEEDS="${SEEDS:-101 102 103}"
PER_DATASET="${PER_DATASET:-500}"
EXPOSURE_LOG="${EXPOSURE_LOG:-$ROOT/reports/recover_untouched_test_v1_exposure.log}"
# Which registry the cohorts are drawn from. Default: exposure relevant to THIS method.
EXPOSURE_DIR="${EXPOSURE_DIR:-$CAMP/exposure_cascade}"

cd "$ROOT"
log() { printf '[%s] %s\n' "$(date -u +%F' '%H:%M:%S)" "$*"; }

# ---------------------------------------------------------------- 1. exposure
if [[ ! -f "$EXPOSURE_DIR/exposure_manifest.json" ]]; then
  log "waiting for the exposure scan to finish"
  while pgrep -f "build_exposure.py" >/dev/null 2>&1; do sleep 60; done
fi
[[ -f "$EXPOSURE_DIR/exposure_manifest.json" ]] || { log "FATAL: no exposure manifest at $EXPOSURE_DIR"; exit 1; }

log "exposure registry:"
$PY - "$EXPOSURE_DIR/exposure_manifest.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))["datasets"]
for ds, v in d.items():
    print(f"    {ds:10} universe={v['universe']:6d} exposed={v['exposed']:6d} untouched={v['untouched']:6d}")
    if v["exposed"] == 0:
        raise SystemExit(f"FATAL: {ds} shows zero exposed questions, which cannot be right.")
PY
[[ $? -eq 0 ]] || exit 1

# ---------------------------------------------------------------- 2. cohorts
if [[ -f "$CAMP/cohorts/cohort_manifest.json" ]]; then
  log "cohorts already built, reusing them"
else
  log "drawing disjoint untouched cohorts (target ${PER_DATASET}/dataset/seed, seeds: $SEEDS)"
  # shellcheck disable=SC2086
  $PY "$PKG/build_test_cohort.py" --root "$ROOT" \
      --exposure "$EXPOSURE_DIR" --out "$CAMP/cohorts" \
      --per-dataset "$PER_DATASET" --seeds $SEEDS || { log "FATAL: cohort build failed"; exit 1; }
fi

TOTAL=$($PY - "$CAMP/cohorts/cohort_manifest.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
print(sum(v["n"] for v in m["files"].values()))
PY
)
log "total questions to run through the backbone: $TOTAL"

# ---------------------------------------------------------------- 3. campaign
log "starting TIER 1 (backbone + main cascade on every seed)"
SEEDS="$SEEDS" PER_DATASET="$PER_DATASET" CAMP="$CAMP" PY="$PY" \
  bash "$PKG/campaign.sh" tier1 || { log "FATAL: tier 1 failed"; exit 1; }

log "starting TIER 2 (ablations)"
SEEDS="$SEEDS" PER_DATASET="$PER_DATASET" CAMP="$CAMP" PY="$PY" \
  bash "$PKG/campaign.sh" tier2

log "building manuscript tables"
SEEDS="$SEEDS" PER_DATASET="$PER_DATASET" CAMP="$CAMP" PY="$PY" \
  bash "$PKG/campaign.sh" analyse

echo "CAMPAIGN_DONE" > "$CAMP/campaign.done"
log "CAMPAIGN COMPLETE -> $CAMP/analysis/manuscript_tables.md"
