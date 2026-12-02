#!/usr/bin/env bash
# GO-v1 dev gate (PROTOCOL_GO.md section 6): 4 runs on the 30 dev questions, one at a time, then the decision script.
# Resumable: re-run this script after any stop (the runner skips saved rows; complete runs are skipped).
set -u
STUDY=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/graph_ontology_baselines_v1
CODE=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/graph_ontology_baselines_v1
PY=/home/jovyan/anaconda3/envs/graphrag/bin/python
( cd "$STUDY" && LC_ALL=C sha256sum -c PROTOCOL_GO.sha256 >/dev/null ) || { echo "protocol or ontology changed after freeze"; exit 2; }
cd "$CODE"
for RUN in hipporag_N ograg_N hipporag_T ograg_T; do
  M=${RUN%_*}; MODE=${RUN#*_}; OUT=$STUDY/gate/$RUN
  if grep -q "STATUS=COMPLETE" "$OUT/status.txt" 2>/dev/null; then echo "skip $RUN (complete)"; continue; fi
  mkdir -p "$OUT"; echo "$(date -u +%FT%TZ) start $RUN"
  PYTHONHASHSEED=0 $PY go_runner.py --method $M --split dev30 --mode $MODE --out "$OUT" > "$STUDY/gate/$RUN.log" 2>&1
  rc=$?; echo "$(date -u +%FT%TZ) end $RUN rc=$rc"
  [ $rc -eq 0 ] || { echo "stopping: $RUN returned $rc"; exit $rc; }
done
$PY go_gate.py > "$STUDY/gate/go_gate.log" 2>&1; echo "$(date -u +%FT%TZ) gate decision rc=$?"
cat "$STUDY/gate/GATE_REPORT.md"
echo "$(date -u +%FT%TZ) GATE DONE"
