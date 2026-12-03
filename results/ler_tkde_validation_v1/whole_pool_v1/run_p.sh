#!/usr/bin/env bash
# WP-v1: run the whole-pool policies P1+P2 for the 9 executions in the frozen order (PROTOCOL_P.md section 6); resumable
# (re-run this script after any stop). For each execution it records the ui_server.log byte offset and runs the resource
# sampler next to the runner.
set -u
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
STUDY=$ROOT/reports/ler_tkde_validation_v1/whole_pool_v1
CODE=RECOVER_ANCHORED_CASCADE_V1/tkde_validation/whole_pool_v1
UILOG=$ROOT/reports/ler_tkde_validation_v1/policy_inference_nov24/ui_server.log
cd "$ROOT"
[ -f "$STUDY/PROTOCOL_P.sha256" ] || { echo "protocol not frozen"; exit 2; }
( cd "$STUDY" && LC_ALL=C sha256sum -c PROTOCOL_P.sha256 >/dev/null ) || { echo "protocol changed after freeze"; exit 2; }
for E in 1 2 3; do for C in 101 102 103; do
  OUT=$STUDY/runs/P/c${C}_e${E}
  if grep -q "STATUS=COMPLETE" "$OUT/status.txt" 2>/dev/null; then echo "skip c${C}_e${E} (complete)"; continue; fi
  mkdir -p "$OUT"
  D=reports/recover_untouched_test_v1/cohorts/seed$C
  echo "$(date -u +%FT%TZ) c${C}_e${E} ui_server_log_offset=$(stat -c %s "$UILOG" 2>/dev/null || echo NA)" >> "$STUDY/logs/ui_log_offsets.txt"
  echo "$(date -u +%FT%TZ) start c${C}_e${E}"
  $PY -I $CODE/pool_runner.py --mode run --root . \
    --cohort $C --execution $E --backbone-run reports/ler_tkde_validation_v1/AV2_AV3/cohort$C \
    --dataset-file hotpotqa=$D/hotpotqa_test500_seed$C.jsonl --dataset-file 2wiki=$D/2wiki_test500_seed$C.jsonl \
    --dataset-file musique=$D/musique_test500_seed$C.jsonl \
    --protocol reports/ler_tkde_validation_v1/whole_pool_v1/PROTOCOL_P.md --out "$OUT" \
    > "$STUDY/logs/p_c${C}_e${E}.log" 2>&1 &
  RPID=$!
  $PY -I $CODE/resource_sampler.py --pid $RPID --out "$STUDY/logs/res_c${C}_e${E}.csv" --interval 2 \
    > "$STUDY/logs/sampler_c${C}_e${E}.log" 2>&1 &
  wait $RPID; rc=$?
  echo "$(date -u +%FT%TZ) end c${C}_e${E} rc=$rc"
  [ $rc -eq 0 ] || { echo "stopping: c${C}_e${E} returned $rc"; exit $rc; }
done; done
echo "$(date -u +%FT%TZ) ALL P EXECUTIONS COMPLETE"
