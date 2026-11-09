#!/usr/bin/env bash
# Answerability campaign (ANSWERABILITY_PROTOCOL_DRAFT.md). NOT RUN during preparation.
# Launch only after the author approves the protocol and the GPU is free:
#   ANSWERABILITY_LAUNCH_APPROVED=1 NO_OTHER_OLLAMA_CLIENTS=1 bash code/run_answerability.sh smoke   # ~10 min, 5 pairs
#   ANSWERABILITY_LAUNCH_APPROVED=1 NO_OTHER_OLLAMA_CLIENTS=1 bash code/run_answerability.sh main    # 10.5-15.3 GPU h
# Frozen pipeline = addexp Study 3 path: uniform_v2_runner (K=4, rerank, top-k) -> arms_v2_runner on its abstentions with
# LER_k2 and Q_NOLINK (Append two) in one run per condition. Answerable and unanswerable members share ids, so each
# condition runs separately. Executions 1..3; odd executions run answerable first, even ones unanswerable first.
# Resumable: runners skip completed keys and refuse to resume under a different configuration fingerprint.
set -uo pipefail
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
W=$ROOT/reports/ler_tkde_validation_v1/answerability_hv_v1_nov02
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=$ROOT/RECOVER_ANCHORED_CASCADE_V1/tkde_validation
OLLAMA=/home/jovyan/.local/ollama/bin/ollama
IN=$W/answerability/runtime
MODE=${1:-}
LOG=$W/answerability/logs/driver_${MODE}.log

[ "$MODE" = smoke ] || [ "$MODE" = main ] || { echo "usage: $0 smoke|main"; exit 2; }
[ "${ANSWERABILITY_LAUNCH_APPROVED:-0}" = 1 ] || { echo "refusing: set ANSWERABILITY_LAUNCH_APPROVED=1 only after protocol approval"; exit 2; }
[ "${NO_OTHER_OLLAMA_CLIENTS:-0}" = 1 ] || { echo "refusing: confirm no other session (e.g. DCR) is using Ollama: NO_OTHER_OLLAMA_CLIENTS=1"; exit 2; }
cd $ROOT
sha256sum -c --quiet $W/answerability/FROZEN_CODE.sha256 || { echo "refusing: frozen code changed"; exit 3; }
(cd $W/answerability && sha256sum -c --quiet SAMPLE_HASHES.sha256) || { echo "refusing: sample files changed"; exit 3; }
others=$(nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader 2>/dev/null | grep -vi ollama || true)
[ -z "$others" ] || { echo "refusing: GPU used by another process: $others"; exit 4; }
mkdir -p $W/answerability/logs

ollama_ok() { curl -sf http://localhost:11434/api/tags | grep -q c6eb396dbd59; }
ensure_ollama() {
  ollama_ok && return 0
  echo "$(date -u +%FT%TZ) ollama not responding; starting" >> $LOG
  OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 nohup $OLLAMA serve >> $W/answerability/logs/ollama_serve.log 2>&1 &
  curl -s --retry 60 --retry-connrefused --retry-delay 2 http://localhost:11434/api/version > /dev/null
  ollama_ok
}
step() {  # name, status file, command...
  local name=$1 st=$2; shift 2
  if [ -f "$st" ] && grep -q "STATUS=COMPLETE" "$st"; then echo "$(date -u +%FT%TZ) skip $name (complete)" >> $LOG; return 0; fi
  for attempt in 1 2 3; do
    ensure_ollama || { echo "$(date -u +%FT%TZ) $name: ollama unavailable" >> $LOG; continue; }
    echo "$(date -u +%FT%TZ) start $name attempt $attempt" >> $LOG
    "$@" >> $W/answerability/logs/$name.log 2>&1
    if [ -f "$st" ] && grep -q "STATUS=COMPLETE" "$st"; then echo "$(date -u +%FT%TZ) done $name" >> $LOG; return 0; fi
    echo "$(date -u +%FT%TZ) $name attempt $attempt ended without COMPLETE" >> $LOG
  done
  echo "$(date -u +%FT%TZ) FAILED $name" >> $LOG; exit 1
}
files() { echo "--dataset-file hotpotqa=$IN/empty.jsonl --dataset-file 2wiki=$IN/empty.jsonl --dataset-file musique=$IN/musique_$1.jsonl"; }
condition() {  # execution dir, condition (answerable|unanswerable), extra backbone args (repair reads only the backbone's triggers)
  local O=$1/$2 c=$2; shift 2
  step $(basename $1)_${c}_backbone $O/backbone/status.txt $PY $TV/uniform_v2_runner.py --root . --out $O/backbone $(files $c) "$@"
  step $(basename $1)_${c}_repair $O/repair/status.txt $PY $TV/arms_v2_runner.py --root . --backbone-run $O/backbone $(files $c) \
    --arms LER_k2,Q_NOLINK --out $O/repair
}

echo "$(date -u +%FT%TZ) driver start $MODE pid $$" >> $LOG
if [ "$MODE" = smoke ]; then
  condition $W/answerability/runs_smoke/smoke answerable --limit-per-dataset 5
  condition $W/answerability/runs_smoke/smoke unanswerable --limit-per-dataset 5
else
  for e in 1 2 3; do
    D=$W/answerability/runs/exec$e
    if [ $((e % 2)) -eq 1 ]; then condition $D answerable; condition $D unanswerable
    else condition $D unanswerable; condition $D answerable; fi
  done
fi
echo "$(date -u +%FT%TZ) ALL COMPLETE $MODE" >> $LOG
