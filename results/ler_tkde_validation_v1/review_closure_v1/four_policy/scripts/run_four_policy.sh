#!/bin/bash
# Four-policy comparison campaign (review_closure_v1/four_policy/PROTOCOL.md): waits until no other runner uses the
# GPU, runs the smoke (cohort 1, 1 trigger/dataset, all four arms), logs a runtime estimate, then one block per
# cohort (1, 2, 3) under profile_resources.py (2 s sampling). One GPU job at a time. Log: four_policy/logs/driver.log
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
ARM="$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/arms_v2_runner.py --root ."
PR="$PY RECOVER_ANCHORED_CASCADE_V1/profile_resources.py"
V=reports/ler_tkde_validation_v1; OUT=$V/review_closure_v1/four_policy; mkdir -p $OUT/logs $OUT/profile
LOG=$OUT/logs/driver.log; ARMS="LER_k2,Q_NOLINK,Q_TOP8_CONDITIONAL,LINK_ONLY"
log() { echo "$(date -Is) $*" >> "$LOG"; }
cohort() { local s=$1 d=reports/recover_untouched_test_v1/cohorts/seed$1
  echo "--dataset-file hotpotqa=$d/hotpotqa_test500_seed$s.jsonl --dataset-file 2wiki=$d/2wiki_test500_seed$s.jsonl --dataset-file musique=$d/musique_test500_seed$s.jsonl"; }
gpu_busy() {   # another runner process, or sustained GPU utilization, means another job owns the GPU
  pgrep -f "arm_runner_v2.py|arms_v2_runner.py|uniform_v2_runner.py|ler_v2_runner.py|e4_v2_runner.py|searcho1_v2_runner.py|thor_v2_runner.py|exp_e11_cost_profile.py|opendomain_v2_runner.py" > /dev/null && return 0
  local u; for i in 1 2 3; do u=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1); [ "${u:-0}" -gt 15 ] && return 0; sleep 10; done
  return 1
}
log "driver start pid $$"
while gpu_busy; do log "GPU in use by another job; waiting"; sleep 300; done
log "GPU free"
if [ ! -f $OUT/smoke.done ]; then
  log "smoke start"
  $ARM $(cohort 101) --backbone-run $V/AV2_AV3/cohort101 --arms "$ARMS" --limit-triggers 1 --out $OUT/_smoke/cohort101 > $OUT/logs/smoke.log 2>&1
  rc=$?; log "smoke rc=$rc"
  [ $rc -eq 0 ] || { log "SMOKE FAILED; stopping"; exit 1; }
  W=$(grep JOB_WALL_S_THIS_INVOCATION $OUT/_smoke/cohort101/status.txt | cut -d= -f2)
  log "runtime estimate from smoke: ${W}s for 12 trigger-arms -> $(python3 -c "print(round($W/12*5848/3600,1))") h for 5,848 invocations"
  touch $OUT/smoke.done
fi
for c in 101 102 103; do
  name=cohort$c
  [ -f $OUT/$name.done ] && { log "$name already done"; continue; }
  for attempt in 1 2; do
    log "$name attempt $attempt start"
    $PR --label four_policy_$name --out $OUT/profile --interval 2 -- $ARM $(cohort $c) --backbone-run $V/AV2_AV3/cohort$c --arms "$ARMS" --out $OUT/$name >> $OUT/logs/$name.log 2>&1
    rc=$?; log "$name attempt $attempt rc=$rc"
    if [ $rc -eq 0 ] || grep -q "^STATUS=COMPLETE" $OUT/$name/status.txt 2>/dev/null; then touch $OUT/$name.done; break; fi
    grep -q "REFUSING" $OUT/logs/$name.log && { log "$name REFUSED (fingerprint); stopping"; exit 4; }
    sleep 60
  done
  [ -f $OUT/$name.done ] || { log "$name FAILED twice; stopping"; exit 1; }
done
touch $OUT/all.done; log "driver done"
