#!/usr/bin/env bash
# Untouched-test experimental campaign for the Anchored Recovery Cascade.
#
#   TIER 1  frozen backbone on every seed cohort, then the recommended cascade  -> headline result
#   TIER 2  ablations on one seed's triggers                                    -> mechanism attribution
#   TIER 3  analysis                                                            -> manuscript tables
#
# Every stage is resumable: a run whose status.txt says PASS is skipped, and an interrupted run
# continues from the rows already on disk. Nothing is ever overwritten.
#
#   bash campaign.sh smoke     tiny end-to-end rehearsal (6 questions), verifies the whole chain
#   bash campaign.sh tier1     backbone + main cascade on all seeds
#   bash campaign.sh tier2     ablations
#   bash campaign.sh analyse   manuscript tables
#   bash campaign.sh all       tier1, tier2, analyse
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
CAMP="${CAMP:-$ROOT/reports/recover_untouched_test_v1}"
SEEDS="${SEEDS:-101 102 103}"
ABL_SEED="${ABL_SEED:-seed101}"
PER_DATASET="${PER_DATASET:-500}"
STAGE="${1:-all}"

cd "$ROOT"
mkdir -p "$CAMP/logs"

log()  { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*"; }
die()  { printf '[%s] ERROR %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; exit 1; }

passed() { [[ -f "$1/status.txt" ]] && head -1 "$1/status.txt" | grep -q "STATUS=PASS"; }

ds_flags() {   # ds_flags <cohort_dir> <unused> <seed>  -- resolves each dataset file by glob,
  local dir="$1" s="$3"                                 #    because sizes can differ per dataset
  local out="" f
  for ds in hotpotqa 2wiki musique; do
    f=$(ls "$dir"/${ds}_test*_seed${s}.jsonl 2>/dev/null | head -1)
    [[ -n "$f" ]] || die "no cohort file for $ds seed$s under $dir"
    out="$out --dataset-file ${ds}=$f"
  done
  echo "$out"
}

gold_flags() { # same files, passed as the oracle label source
  local dir="$1" s="$2" out="" f
  for ds in hotpotqa 2wiki musique; do
    f=$(ls "$dir"/${ds}_test*_seed${s}.jsonl 2>/dev/null | head -1)
    out="$out --oracle-gold-file ${ds}=$f"
  done
  echo "$out"
}

require_ollama() {
  curl -fsS --max-time 10 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 \
    || die "Ollama is not answering on :11434. Start it first."
}

# ---------------------------------------------------------------- backbone + main
run_seed() {   # run_seed <seed> <per_dataset> <cohort_dir>
  local s="$1" n="$2" cdir="$3"
  local sd="$CAMP/seed$s"
  local flags; flags="$(ds_flags "$cdir" "$n" "$s")"

  if passed "$sd/backbone"; then
    log "seed$s backbone already PASS, skipping"
  else
    log "seed$s backbone: $((n*3)) questions"
    # shellcheck disable=SC2086
    $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$sd/backbone" \
        --source "untouched_seed$s" $flags \
        > "$CAMP/logs/seed${s}_backbone.log" 2>&1
    passed "$sd/backbone" || die "seed$s backbone did not pass; see $CAMP/logs/seed${s}_backbone.log"
  fi

  local man="$sd/backbone/trigger_manifest.jsonl"
  [[ -s "$man" ]] || die "no trigger manifest at $man"
  log "seed$s triggers: $(wc -l < "$man")"

  if passed "$sd/main_stage2"; then
    log "seed$s main cascade already PASS, skipping"
  else
    log "seed$s main cascade (stage 2 only, k=2, ce_evidence_link)"
    # shellcheck disable=SC2086
    $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$man" \
        --output-dir "$sd/main_stage2" --stages 2 --k-add 2 --rank-mode ce_evidence_link \
        $flags > "$CAMP/logs/seed${s}_main_stage2.log" 2>&1
    passed "$sd/main_stage2" || die "seed$s main cascade did not pass"
  fi
}

# ---------------------------------------------------------------- ablations
run_ablation() {   # run_ablation <name> <manifest> <flags> <extra args...>
  local name="$1" man="$2" flags="$3"; shift 3
  local d="$CAMP/ablations/$name"
  if passed "$d"; then log "  ablation $name already PASS, skipping"; return; fi
  log "  ablation $name: $*"
  # shellcheck disable=SC2086
  $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$man" --output-dir "$d" \
      $flags "$@" > "$CAMP/logs/abl_${name}.log" 2>&1
  passed "$d" || log "  !! ablation $name FAILED, see $CAMP/logs/abl_${name}.log"
}

tier2() {
  local s="${ABL_SEED#seed}" n="$PER_DATASET"
  local cdir="$CAMP/cohorts/seed$s"
  local man="$CAMP/seed$s/backbone/trigger_manifest.jsonl"
  [[ -s "$man" ]] || die "tier2 needs $man; run tier1 first"
  local flags; flags="$(ds_flags "$cdir" "$n" "$s")"
  local gold; gold="$(gold_flags "$cdir" "$s")"
  log "TIER 2 ablations on $ABL_SEED ($(wc -l < "$man") triggers)"

  # -- what the recovery step ranks with (the mechanism question) ----------
  run_ablation rank_ce_evidence_nolink "$man" "$flags" --stages 2 --k-add 2 --rank-mode ce_evidence
  run_ablation rank_ce_question_link   "$man" "$flags" --stages 2 --k-add 2 --rank-mode ce_question_link
  run_ablation rank_ce_question        "$man" "$flags" --stages 2 --k-add 2 --rank-mode ce_question
  run_ablation rank_link_only          "$man" "$flags" --stages 2 --k-add 2 --rank-mode link_only
  run_ablation rank_random             "$man" "$flags" --stages 2 --k-add 2 --rank-mode random
  # shellcheck disable=SC2086
  run_ablation rank_oracle             "$man" "$flags" --stages 2 --k-add 2 --rank-mode oracle $gold

  # -- how much evidence to add -------------------------------------------
  run_ablation k1 "$man" "$flags" --stages 2 --k-add 1 --rank-mode ce_evidence_link
  run_ablation k3 "$man" "$flags" --stages 2 --k-add 3 --rank-mode ce_evidence_link
  run_ablation k4 "$man" "$flags" --stages 2 --k-add 4 --rank-mode ce_evidence_link

  # -- the cascade structure and the reader --------------------------------
  run_ablation stage1_only    "$man" "$flags" --stages 1
  run_ablation stages_1and2   "$man" "$flags" --stages 1,2 --k-add 2 --rank-mode ce_evidence_link
  run_ablation reader_legacy  "$man" "$flags" --stages 2 --k-add 2 --reader legacy
  run_ablation reader_noretry "$man" "$flags" --stages 2 --k-add 2 --no-retry
  run_ablation reader_verify  "$man" "$flags" --stages 2 --k-add 2 --verify
  log "TIER 2 complete"
}

# ---------------------------------------------------------------- stages
case "$STAGE" in
  smoke)
    require_ollama
    log "SMOKE: 2 questions per dataset, one seed, one ablation"
    SM="$CAMP/_smoke"
    rm -rf "$SM"; mkdir -p "$SM/cohorts/seed999"
    for ds in hotpotqa 2wiki musique; do
      src="$ROOT/data/benchmarks/official/${ds}_dev.jsonl"
      head -2 "$src" > "$SM/cohorts/seed999/${ds}_test2_seed999.jsonl"
    done
    flags="$(ds_flags "$SM/cohorts/seed999" 2 999)"
    # shellcheck disable=SC2086
    $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$SM/seed999/backbone" \
        --source smoke $flags 2>&1 | tail -6
    man="$SM/seed999/backbone/trigger_manifest.jsonl"
    if [[ -s "$man" ]]; then
      # shellcheck disable=SC2086
      $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$man" \
          --output-dir "$SM/seed999/main_stage2" --stages 2 --k-add 2 $flags 2>&1 | tail -5
      # shellcheck disable=SC2086
      $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$man" \
          --output-dir "$SM/ablations/rank_link_only" --stages 2 --k-add 2 \
          --rank-mode link_only $flags 2>&1 | tail -3
      cp -r "$SM/cohorts" "$SM/cohorts_for_report" 2>/dev/null
      $PY "$PKG/manuscript_report.py" --root "$ROOT" --campaign "$SM" \
          --ablation-seed seed999 2>&1 | tail -6
    else
      log "SMOKE: backbone abstained on nothing, so the cascade had no triggers (still a valid pass)"
    fi
    log "SMOKE COMPLETE -> $SM"
    ;;
  tier1)
    require_ollama
    for s in $SEEDS; do run_seed "$s" "$PER_DATASET" "$CAMP/cohorts/seed$s"; done
    log "TIER 1 complete"
    ;;
  tier2)
    require_ollama
    tier2
    ;;
  analyse)
    $PY "$PKG/manuscript_report.py" --root "$ROOT" --campaign "$CAMP" --ablation-seed "$ABL_SEED"
    ;;
  all)
    require_ollama
    for s in $SEEDS; do run_seed "$s" "$PER_DATASET" "$CAMP/cohorts/seed$s"; done
    log "TIER 1 complete"
    tier2
    $PY "$PKG/manuscript_report.py" --root "$ROOT" --campaign "$CAMP" --ablation-seed "$ABL_SEED"
    log "CAMPAIGN COMPLETE"
    ;;
  *)
    die "unknown stage '$STAGE'; use smoke | tier1 | tier2 | analyse | all"
    ;;
esac
