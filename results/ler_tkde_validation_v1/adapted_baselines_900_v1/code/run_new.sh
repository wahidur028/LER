#!/usr/bin/env bash
# New baseline inference for cohorts 101 and 103 (PROTOCOL.md section 3).
#   bash code/run_new.sh smoke   -> 1 question per dataset (cohort 101 inputs) per runner into _smoke/ (excluded from analysis)
#   bash code/run_new.sh main    -> full runs, fixed counterbalanced schedule; resumable; up to 2 retries per step
set -uo pipefail
MODE=${1:?smoke|main}
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
R=$ROOT/reports/ler_tkde_validation_v1
X=$R/adapted_baselines_900_v1
TV=$ROOT/RECOVER_ANCHORED_CASCADE_V1/tkde_validation
A=$R/addexp_v1_oct28
PY=/home/jovyan/anaconda3/envs/care/bin/python
LOG=$X/logs/driver_$MODE.log
cd $ROOT
mkdir -p $X/logs
log() { echo "$(date -u +%FT%TZ) $*" >> $LOG; }
df() { local c=$1; echo "--dataset-file hotpotqa=$X/inputs/cohort$c/hotpotqa_c${c}_s100.jsonl --dataset-file 2wiki=$X/inputs/cohort$c/2wiki_c${c}_s100.jsonl --dataset-file musique=$X/inputs/cohort$c/musique_c${c}_s100.jsonl"; }
cmd() {   # method cohort outdir extra
  local m=$1 c=$2 o=$3 extra=${4:-}
  case $m in
    ircot)      echo "$PY -B $TV/e4_v2_runner.py --root . $(df $c) --method ircot --out $o $extra" ;;
    arag)       echo "$PY -B $TV/e4_v2_runner.py --root . $(df $c) --method adaptive_rag --out $o $extra" ;;
    search_o1)  echo "$PY -B $TV/searcho1_v2_runner.py --root . $(df $c) --continuation prefill --think false --out $o $extra" ;;
    iterretgen) echo "$PY -B $A/code/iterretgen_runner.py --out $o $(df $c) --exec-index 1 $extra" ;;
    thor)       echo "$PY -B $TV/thor_v2_runner.py --root . $(df $c) --think default --out $o $extra" ;;
  esac
}
healthy() { curl -s -m 10 localhost:11434/api/version > /dev/null; }
step() {  # method cohort outdir extra
  local m=$1 c=$2 o=$3 extra=${4:-} n
  if grep -q "STATUS=COMPLETE" $o/status.txt 2>/dev/null; then log "skip $m c$c (complete)"; return 0; fi
  for n in 1 2 3; do
    healthy || { log "ollama not healthy before $m c$c attempt $n"; sleep 60; }
    log "start $m c$c attempt $n"
    eval "$(cmd $m $c $o "$extra")" >> $X/logs/${MODE}_${m}_c$c.log 2>&1
    local rc=$?; log "end $m c$c attempt $n rc=$rc"
    grep -q "STATUS=COMPLETE" $o/status.txt 2>/dev/null && return 0
  done
  log "FAILED $m c$c after 3 attempts"; return 1
}
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 30 >> $X/logs/gpu_$MODE.csv &
GPUMON=$!
trap 'kill $GPUMON 2>/dev/null' EXIT
if [ "$MODE" = smoke ]; then
  for m in ircot arag search_o1 iterretgen thor; do step $m 101 $X/_smoke/$m "--limit-per-dataset 1"; done
else
  for m in ircot arag search_o1 iterretgen thor; do step $m 101 $X/runs/c101/$m || exit 1; done
  for m in thor iterretgen search_o1 arag ircot; do step $m 103 $X/runs/c103/$m || exit 1; done
fi
log "ALL DONE ($MODE)"
