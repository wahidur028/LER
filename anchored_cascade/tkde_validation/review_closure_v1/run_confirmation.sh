#!/bin/bash
# Confirmation of the matched-budget selection contrast on cohorts 2 and 3 (review_closure_v1/confirm/PROTOCOL_*.md).
# Smoke (cohort 2, 1 trigger/dataset) -> cohort 2 blocks 1-3 -> cohort 3 blocks 1-3, back to back, one GPU job at a
# time. Each block is a separately recorded execution with its own arm-list order (counterbalanced through the
# runner's per-trigger rotation). An interrupted block is resumed once by the same command. Log: confirm/logs/driver.log
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
ARM="$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/arms_v2_runner.py --root ."
V=reports/ler_tkde_validation_v1; OUT=$V/review_closure_v1/confirm; mkdir -p $OUT/logs
LOG=$OUT/logs/driver.log
log() { echo "$(date -Is) $*" >> "$LOG"; }
cohort() { local s=$1 d=reports/recover_untouched_test_v1/cohorts/seed$1
  echo "--dataset-file hotpotqa=$d/hotpotqa_test500_seed$s.jsonl --dataset-file 2wiki=$d/2wiki_test500_seed$s.jsonl --dataset-file musique=$d/musique_test500_seed$s.jsonl"; }
ORDER=("LER_k2,Q_NOLINK,LINK_ONLY" "Q_NOLINK,LINK_ONLY,LER_k2" "LINK_ONLY,LER_k2,Q_NOLINK")

log "driver start pid $$"
if [ ! -f $OUT/smoke.done ]; then
  log "smoke start"
  $ARM $(cohort 102) --backbone-run $V/AV2_AV3/cohort102 --arms "${ORDER[0]}" --limit-triggers 1 --out $OUT/_smoke/cohort102 > $OUT/logs/smoke.log 2>&1
  rc=$?; log "smoke rc=$rc"
  [ $rc -eq 0 ] && touch $OUT/smoke.done || { log "SMOKE FAILED; stopping"; exit 1; }
fi
for c in 102 103; do
  for b in 1 2 3; do
    name=cohort${c}_block$b; d=$OUT/cohort$c/block$b
    [ -f $OUT/$name.done ] && { log "$name already done"; continue; }
    for attempt in 1 2; do
      log "$name attempt $attempt start (arms ${ORDER[$((b-1))]})"
      $ARM $(cohort $c) --backbone-run $V/AV2_AV3/cohort$c --arms "${ORDER[$((b-1))]}" --out $d >> $OUT/logs/$name.log 2>&1
      rc=$?; log "$name attempt $attempt rc=$rc"
      [ $rc -eq 0 ] && { touch $OUT/$name.done; break; }
      [ $rc -eq 4 ] && { log "$name REFUSED (fingerprint); stopping"; exit 4; }
      sleep 60
    done
    [ -f $OUT/$name.done ] || { log "$name FAILED twice; stopping"; exit 1; }
  done
done
touch $OUT/all.done; log "driver done"
