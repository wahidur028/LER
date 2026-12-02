#!/usr/bin/env bash
# Post-hoc ICR-Q repair on the fresh LER reference's 89 frozen abstentions (see PROTOCOL_ADDENDUM.md).
# Executions e = 1..3, sequential; resumable (selection_runner skips completed keys, refuses a changed fingerprint).
set -uo pipefail
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
A=$ROOT/reports/ler_tkde_validation_v1/addexp_v1_oct28
B=$ROOT/reports/ler_tkde_validation_v1/baseline_consolidation_nov10
PY=/home/jovyan/anaconda3/envs/care/bin/python
E4=reports/experiments/e4_cohort
cd $ROOT
mkdir -p $B/logs
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 5 > $B/logs/gpu.csv &
GPUMON=$!
rc=0
for e in 1 2 3; do
  echo "$(date -u +%FT%TZ) start exec $e" >> $B/logs/driver.log
  $PY -B $A/code/selection_runner.py --out $B/runs/icr_q/exec$e --backbone-run $A/runs/study3/exec$e/ler_backbone \
    --dataset-file hotpotqa=$E4/hotpotqa_e4.jsonl --dataset-file 2wiki=$E4/2wiki_e4.jsonl --dataset-file musique=$E4/musique_e4.jsonl \
    --arms S_ICR_Q --exec-index $e > $B/logs/icr_exec$e.log 2>&1
  r=$?; echo "$(date -u +%FT%TZ) exec $e exit $r" >> $B/logs/driver.log
  [ $r -ne 0 ] && { rc=$r; break; }
done
kill $GPUMON 2>/dev/null
echo "$(date -u +%FT%TZ) done rc=$rc" >> $B/logs/driver.log
exit $rc
