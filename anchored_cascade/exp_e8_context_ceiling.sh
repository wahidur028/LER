#!/usr/bin/env bash
# E8 — Why does more context stop helping? Three candidate explanations, separated.
#
# In E1 accuracy rose with the number of reranked documents and then stopped dead: K=8 and K=10 scored
# identically, and handing the reader the whole pool was the WORST arm of all. Three things could
# cause that, and they are very different findings:
#
#   H1  MODEL CONTEXT LIMIT   the prompt exceeds what the reader can attend to
#   H2  IMPLEMENTATION CAP    the reader's own code refuses to place more than 8 documents
#   H3  DISTRACTION           the model can see everything but is misled by irrelevant passages
#
# H1 is already refuted by arithmetic: gemma4 has a 131,072-token window (qwen3 262,144), Ollama
# serves 32,768, and the largest E1 prompt averaged 1,754 tokens — under 6% of the served window.
# This experiment separates H2 from H3 by lifting the implementation cap from 8 to 25 and re-running
# the arms where it binds. If accuracy still fails to improve, the cause is distraction, not capacity.
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
E1="${E1:-$ROOT/reports/exp_e1_efficiency}"
OUT="${OUT:-$ROOT/reports/exp_e8_context_ceiling}"
READER="${READER:-gemma4:latest}"

cd "$ROOT"; mkdir -p "$OUT/logs"
log() { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*"; }
passed() { [[ -f "$1/status.txt" ]] && head -1 "$1/status.txt" | grep -q "STATUS=PASS"; }

# same 300-question subset as E1, so every arm is directly comparable
DS="--dataset-file hotpotqa=$E1/cohort/hotpotqa_e1.jsonl \
    --dataset-file 2wiki=$E1/cohort/2wiki_e1.jsonl \
    --dataset-file musique=$E1/cohort/musique_e1.jsonl"
for f in hotpotqa 2wiki musique; do
  [[ -s "$E1/cohort/${f}_e1.jsonl" ]] || { log "FATAL: missing E1 cohort $f"; exit 1; }
done

log "waiting for the main experiment driver so the GPU is not shared"
MARKER="$ROOT/reports/experiments/experiments.done"
while [[ ! -f "$MARKER" ]]; do sleep 60; done   # marker file, not pgrep: pgrep -f also matches monitoring shells

# ---- lift the implementation cap on the arms where it binds -------------------------------------
# K<=8 arms are unaffected by the cap and are reused from E1.
for spec in "all:0" "top10:10" "top20:20"; do
  name="${spec%%:*}"; K="${spec##*:}"
  d="$OUT/cap25_$name"
  if passed "$d"; then log "cap25_$name already PASS"; continue; fi
  if [[ "$name" == "all" ]]; then
    MODE=(--context-mode all)
  else
    MODE=(--context-mode topk --max-evidence "$K")
  fi
  log "ARM $name with max_docs_for_prompt=25"
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$d" \
      "${MODE[@]}" --max-docs-for-prompt 25 --ollama-model "$READER" --source "e8_$name" $DS \
      > "$OUT/logs/cap25_$name.log" 2>&1
done

# ---- control: K=10 at the original cap of 8, to confirm the cap was what bound ------------------
if ! passed "$OUT/cap8_top10"; then
  log "CONTROL K=10 with the original cap of 8"
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$OUT/cap8_top10" \
      --context-mode topk --max-evidence 10 --max-docs-for-prompt 8 \
      --ollama-model "$READER" --source e8_cap8_top10 $DS > "$OUT/logs/cap8_top10.log" 2>&1
fi

echo E8_DONE > "$OUT/e8.done"
log "E8 COMPLETE -> $OUT"
