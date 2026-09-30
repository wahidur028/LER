#!/usr/bin/env bash
# E9 — "Just give the model a longer context." Does that work? A controlled decomposition.
#
# E1 found that accuracy rises with the number of reranked documents, stops at K=8, and COLLAPSES
# when the whole pool is passed. The intuitive explanation is that the model cannot handle long
# context. That explanation is testable, and there are four competing mechanisms:
#
#   M1 SERVED CONTEXT WINDOW   Ollama serves 32,768 tokens; gemma4 natively supports 131,072.
#                              Sweep num_ctx at fixed K.  If M1 were the cause, raising it helps.
#   M2 PROMPT DOCUMENT CAP     the reader places at most 8 documents in its prompt (hard-coded).
#   M3 PIPELINE DEGRADATION    the reader keeps only 7 keyword-chosen sentences per document and
#                              offers the model a fixed list of 45 candidate answer spans. Both
#                              degrade as document count grows — more documents compete for the
#                              same 45 slots, and the sentence filter discards more text.
#   M4 MODEL DISTRACTION       the model genuinely reasons worse with irrelevant passages present.
#
# Only M4 is a statement about the language model. M1-M3 are properties of the surrounding system.
# Separating them tells us whether "longer context" is the right prescription at all.
#
# Group C uses gold placement and is an ORACLE diagnostic, never a deployable configuration.
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
E1="${E1:-$ROOT/reports/exp_e1_efficiency}"
OUT="${OUT:-$ROOT/reports/exp_e9_why_context_fails}"
READER="${READER:-gemma4:latest}"

cd "$ROOT"; mkdir -p "$OUT/logs"
log() { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*"; }
passed() { [[ -f "$1/status.txt" ]] && head -1 "$1/status.txt" | grep -q "STATUS=PASS"; }

DS="--dataset-file hotpotqa=$E1/cohort/hotpotqa_e1.jsonl \
    --dataset-file 2wiki=$E1/cohort/2wiki_e1.jsonl \
    --dataset-file musique=$E1/cohort/musique_e1.jsonl"
GF="--gold-file hotpotqa=$E1/cohort/hotpotqa_e1.jsonl \
    --gold-file 2wiki=$E1/cohort/2wiki_e1.jsonl \
    --gold-file musique=$E1/cohort/musique_e1.jsonl"
for f in hotpotqa 2wiki musique; do
  [[ -s "$E1/cohort/${f}_e1.jsonl" ]] || { log "FATAL: missing E1 cohort $f"; exit 1; }
done

run() {   # run <name> <args...>
  local name="$1"; shift
  local d="$OUT/$name"
  if passed "$d"; then log "  $name already PASS"; return; fi
  log "  $name"
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$d" \
      --ollama-model "$READER" --source "e9_$name" "$@" $DS > "$OUT/logs/$name.log" 2>&1
  passed "$d" || log "  !! $name FAILED, see $OUT/logs/$name.log"
}

log "waiting for earlier experiment drivers so the GPU is not shared"
MARKER="$ROOT/reports/exp_e8_context_ceiling/e8.done"
while [[ ! -f "$MARKER" ]]; do sleep 60; done   # marker file, not pgrep

# ---- M1: does the SERVED context window matter at all? (fixed K=4) -----------------------------
log "GROUP A — served context window sweep at K=4"
run a_ctx4096   --context-mode topk --max-evidence 4 --num-ctx 4096
run a_ctx32768  --context-mode topk --max-evidence 4 --num-ctx 32768
run a_ctx131072 --context-mode topk --max-evidence 4 --num-ctx 131072

# ---- M2 + M3: lift each pipeline constraint one at a time, whole pool ---------------------------
log "GROUP B — lift the pipeline constraints one at a time (whole pool)"
run b0_cap25            --context-mode all --max-docs-for-prompt 25
run b1_nofilter         --context-mode all --max-docs-for-prompt 25 --no-sentence-filter
run b2_spans200         --context-mode all --max-docs-for-prompt 25 --max-candidate-spans 200
run b3_simpleprompt     --context-mode all --max-docs-for-prompt 25 --simple-prompt
run b4_all_constraints  --context-mode all --max-docs-for-prompt 25 --no-sentence-filter \
                        --max-candidate-spans 200 --simple-prompt

# ---- M4: position sensitivity, oracle placement (diagnostic only) ------------------------------
log "GROUP C — position sensitivity with oracle placement (NOT a deployable setting)"
# shellcheck disable=SC2086
run c1_gold_first --context-mode all --max-docs-for-prompt 25 --doc-order gold_first $GF
# shellcheck disable=SC2086
run c2_gold_last  --context-mode all --max-docs-for-prompt 25 --doc-order gold_last  $GF
run c3_random     --context-mode all --max-docs-for-prompt 25 --doc-order random

# ---- Does more context help ONCE the pipeline no longer degrades? ------------------------------
log "GROUP D — context sweep with every pipeline constraint removed"
for K in 4 8 16; do
  run "d_K${K}_unconstrained" --context-mode topk --max-evidence "$K" --max-docs-for-prompt 25 \
      --no-sentence-filter --max-candidate-spans 200 --simple-prompt
done
# d_all_unconstrained is b4_all_constraints

echo E9_DONE > "$OUT/e9.done"
log "E9 COMPLETE -> $OUT"
