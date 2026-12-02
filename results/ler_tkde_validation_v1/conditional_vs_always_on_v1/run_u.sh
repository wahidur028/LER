#!/usr/bin/env bash
# CAO-v1 part 1: run always-on policies U1+U2 for the 9 executions in the frozen order; resumable (re-run this script after any stop).
set -u
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
STUDY=$ROOT/reports/ler_tkde_validation_v1/conditional_vs_always_on_v1
cd "$ROOT"
[ -f "$STUDY/PROTOCOL_U.sha256" ] || { echo "protocol not frozen"; exit 2; }
sha256sum -c "$STUDY/PROTOCOL_U.sha256" >/dev/null || { echo "protocol changed after freeze"; exit 2; }
for E in 1 2 3; do for C in 101 102 103; do
  OUT=$STUDY/runs/U/c${C}_e${E}
  if grep -q "STATUS=COMPLETE" "$OUT/status.txt" 2>/dev/null; then echo "skip c${C}_e${E} (complete)"; continue; fi
  D=reports/recover_untouched_test_v1/cohorts/seed$C
  echo "$(date -u +%FT%TZ) start c${C}_e${E}"
  $PY -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/aon_runner.py --mode run --root . \
    --cohort $C --execution $E --backbone-run reports/ler_tkde_validation_v1/AV2_AV3/cohort$C \
    --dataset-file hotpotqa=$D/hotpotqa_test500_seed$C.jsonl --dataset-file 2wiki=$D/2wiki_test500_seed$C.jsonl \
    --dataset-file musique=$D/musique_test500_seed$C.jsonl \
    --protocol reports/ler_tkde_validation_v1/conditional_vs_always_on_v1/PROTOCOL_U.md --out "$OUT" \
    > "$STUDY/logs/u_c${C}_e${E}.log" 2>&1
  rc=$?; echo "$(date -u +%FT%TZ) end c${C}_e${E} rc=$rc"
  [ $rc -eq 0 ] || { echo "stopping: c${C}_e${E} returned $rc"; exit $rc; }
done; done
echo "$(date -u +%FT%TZ) ALL U EXECUTIONS COMPLETE"
