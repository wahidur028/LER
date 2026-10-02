#!/bin/bash
# AV2/AV3 driver: cohorts 101 -> 102 -> 103 under ONE frozen configuration, no edits between cohorts.
# Resumes after technical failures only when the run fingerprint matches (runner exits 4 otherwise).
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
OUT=reports/ler_tkde_validation_v1/AV2_AV3
mkdir -p $OUT/logs
echo "driver start $(date -Is) pid $$" >> $OUT/logs/driver.log
for s in 101 102 103; do
  [ -f $OUT/cohort$s.done ] && continue
  for attempt in 1 2 3; do
    echo "cohort $s attempt $attempt start $(date -Is)" >> $OUT/logs/driver.log
    $PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/ler_v2_runner.py --root . --cohort-seed $s --out $OUT/cohort$s >> $OUT/logs/cohort$s.log 2>&1
    rc=$?
    echo "cohort $s attempt $attempt rc=$rc $(date -Is)" >> $OUT/logs/driver.log
    if [ $rc -eq 0 ]; then touch $OUT/cohort$s.done; break; fi
    if [ $rc -eq 4 ]; then echo "fingerprint refusal - stopping" >> $OUT/logs/driver.log; exit 4; fi
    sleep 60
  done
  [ -f $OUT/cohort$s.done ] || { echo "cohort $s failed 3 attempts - stopping" >> $OUT/logs/driver.log; exit 2; }
done
touch $OUT/all.done
echo "driver done $(date -Is)" >> $OUT/logs/driver.log
