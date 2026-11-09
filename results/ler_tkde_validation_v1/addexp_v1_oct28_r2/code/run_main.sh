#!/usr/bin/env bash
# Main inference for the frozen protocol (PROTOCOL.md). Resumable: every runner skips completed keys and refuses to
# resume under a different configuration fingerprint; re-running this script continues where it stopped.
# Order: for e = 1..3: Study 1/2 execution e (cohorts 101, 102, 103), then Study 3 execution e
# (fresh LER = frozen uniform backbone + frozen LER_k2 repair; Iter-RetGen), with the Study 3 arm order alternating
# (e odd: LER first; e even: Iter-RetGen first). Each step is retried up to 3 times after an Ollama health check.
set -uo pipefail
ROOT=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
C=$ROOT/reports/ler_tkde_validation_v1/addexp_v1_oct28
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=$ROOT/RECOVER_ANCHORED_CASCADE_V1/tkde_validation
OLLAMA=/home/jovyan/.local/ollama/bin/ollama
LOG=$C/logs/main_driver.log
cd $ROOT

ollama_ok() { curl -sf http://localhost:11434/api/tags | grep -q c6eb396dbd59; }
ensure_ollama() {
  ollama_ok && return 0
  echo "$(date -u +%FT%TZ) ollama not responding; starting" >> $LOG
  OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 nohup $OLLAMA serve >> $C/logs/ollama_serve.log 2>&1 &
  curl -s --retry 60 --retry-connrefused --retry-delay 2 http://localhost:11434/api/version > /dev/null
  ollama_ok
}
step() {  # name, status file, command...
  local name=$1 st=$2; shift 2
  if [ -f "$st" ] && grep -q "STATUS=COMPLETE" "$st"; then echo "$(date -u +%FT%TZ) skip $name (complete)" >> $LOG; return 0; fi
  for attempt in 1 2 3; do
    ensure_ollama || { echo "$(date -u +%FT%TZ) $name: ollama unavailable" >> $LOG; continue; }
    echo "$(date -u +%FT%TZ) start $name attempt $attempt" >> $LOG
    "$@" >> $C/logs/$name.log 2>&1
    if [ -f "$st" ] && grep -q "STATUS=COMPLETE" "$st"; then echo "$(date -u +%FT%TZ) done $name" >> $LOG; return 0; fi
    echo "$(date -u +%FT%TZ) $name attempt $attempt ended without COMPLETE" >> $LOG
  done
  echo "$(date -u +%FT%TZ) FAILED $name" >> $LOG; exit 1
}
cf() { local c=$1; for ds in hotpotqa 2wiki musique; do printf -- "--dataset-file %s=reports/recover_untouched_test_v1/cohorts/seed%s/%s_test500_seed%s.jsonl " $ds $c $ds $c; done; }
S5="--dataset-file hotpotqa=reports/experiments/e4_cohort/hotpotqa_e4.jsonl --dataset-file 2wiki=reports/experiments/e4_cohort/2wiki_e4.jsonl --dataset-file musique=reports/experiments/e4_cohort/musique_e4.jsonl"

echo "$(date -u +%FT%TZ) driver start pid $$" >> $LOG
for e in 1 2 3; do
  for c in 101 102 103; do
    O=$C/runs/study12/exec$e/cohort$c
    step s12_e${e}_c$c $O/status.txt $PY $C/code/selection_runner.py --out $O \
      --backbone-run reports/ler_tkde_validation_v1/AV2_AV3/cohort$c $(cf $c) --exec-index $e
  done
  O=$C/runs/study3/exec$e
  ler() {
    step s3_e${e}_backbone $O/ler_backbone/status.txt $PY $TV/uniform_v2_runner.py --root . --out $O/ler_backbone $S5
    step s3_e${e}_repair $O/ler_repair/status.txt $PY $TV/arms_v2_runner.py --root . --backbone-run $O/ler_backbone $S5 \
      --arms LER_k2 --out $O/ler_repair
  }
  irg() { step s3_e${e}_iterretgen $O/iterretgen/status.txt $PY $C/code/iterretgen_runner.py --out $O/iterretgen $S5 --exec-index $e; }
  if [ $((e % 2)) -eq 1 ]; then ler; irg; else irg; ler; fi
done
echo "$(date -u +%FT%TZ) ALL COMPLETE" >> $LOG
