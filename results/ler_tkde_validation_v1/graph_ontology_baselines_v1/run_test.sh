#!/usr/bin/env bash
# GO-v1 test runs (PROTOCOL_GO.md v1.2 sections 3-5, 7, 9): the 900 questions, OG-RAG then HippoRAG 2, each in the mode
# chosen by the dev gate (gate/GATE_DECISION.json; the runner refuses any other mode), one execution, with the common
# final reader inline (section 7). Resumable: re-run this script after any stop.
set -u
STUDY=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/graph_ontology_baselines_v1
CODE=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/graph_ontology_baselines_v1
PY=/home/jovyan/anaconda3/envs/graphrag/bin/python
( cd "$STUDY" && LC_ALL=C sha256sum -c PROTOCOL_GO.sha256 >/dev/null ) || { echo "protocol or ontology changed after freeze"; exit 2; }
[ -f "$STUDY/gate/GATE_DECISION.json" ] || { echo "no gate decision"; exit 2; }
cd "$CODE"
for M in ograg hipporag; do
  MODE=$($PY -c "import json;print(json.load(open('$STUDY/gate/GATE_DECISION.json'))['mode']['$M'])")
  OUT=$STUDY/runs/${M}_${MODE}
  if grep -q "STATUS=COMPLETE" "$OUT/status.txt" 2>/dev/null; then echo "skip $M (complete)"; continue; fi
  mkdir -p "$OUT"; echo "$(date -u +%FT%TZ) start $M mode $MODE"
  PYTHONHASHSEED=0 $PY go_runner.py --method $M --split test900 --mode $MODE --common-reader --out "$OUT" > "$STUDY/runs/${M}_${MODE}.log" 2>&1
  rc=$?; echo "$(date -u +%FT%TZ) end $M rc=$rc"
  [ $rc -eq 0 ] || { echo "stopping: $M returned $rc"; exit $rc; }
done
echo "$(date -u +%FT%TZ) TEST RUNS DONE"
