#!/bin/bash
# AV4 driver: waits for the AV2/AV3 driver to finish (marker file, never pgrep), then a GPU smoke,
# then P=20 and P=50 under one frozen configuration. Keeps the GPU to one job at a time.
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
OUT=reports/ler_tkde_validation_v1/AV4
mkdir -p $OUT/logs
echo "av4 driver start $(date -Is) pid $$ - waiting for AV2_AV3/all.done" >> $OUT/logs/driver.log
while [ ! -f reports/ler_tkde_validation_v1/AV2_AV3/all.done ]; do sleep 300; done
echo "AV2/AV3 finished; smoke $(date -Is)" >> $OUT/logs/driver.log
$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/opendomain_v2_runner.py --root . --pool-size 20 --limit-per-dataset 2 --out $OUT/_smoke >> $OUT/logs/smoke.log 2>&1
if ! grep -q "STATUS=COMPLETE" $OUT/_smoke/status.txt 2>/dev/null; then echo "SMOKE FAILED - stopping $(date -Is)" >> $OUT/logs/driver.log; exit 2; fi
echo "smoke ok $(date -Is)" >> $OUT/logs/driver.log
for P in 20 50; do
  [ -f $OUT/P$P.done ] && continue
  for attempt in 1 2 3; do
    echo "P=$P attempt $attempt start $(date -Is)" >> $OUT/logs/driver.log
    $PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/opendomain_v2_runner.py --root . --pool-size $P --out $OUT/P$P >> $OUT/logs/P$P.log 2>&1
    rc=$?; echo "P=$P attempt $attempt rc=$rc $(date -Is)" >> $OUT/logs/driver.log
    if [ $rc -eq 0 ]; then touch $OUT/P$P.done; break; fi
    if [ $rc -eq 4 ]; then echo "fingerprint refusal - stopping" >> $OUT/logs/driver.log; exit 4; fi
    sleep 60
  done
  [ -f $OUT/P$P.done ] || { echo "P=$P failed - stopping" >> $OUT/logs/driver.log; exit 2; }
done
touch $OUT/all.done; echo "av4 driver done $(date -Is)" >> $OUT/logs/driver.log
