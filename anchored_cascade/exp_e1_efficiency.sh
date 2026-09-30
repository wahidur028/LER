#!/usr/bin/env bash
# E1 — Efficiency: is Local Evidence Repair cheaper than simply giving the reader more context?
#
# Arms, all on the same held-out subset:
#   all        no retrieval, no reranking: the whole candidate pool goes to the reader
#   topk K     retrieve + rerank, keep K documents            K in {2,4,6,8,10}
#   LER k      the K=4 backbone plus k repaired documents on abstentions only   k in {2,4}
#
# Measures per question: prompt / completion / total tokens (from Ollama's own counters),
# generation calls, cross-encoder pairs, retrieval calls, wall-clock, GPU memory, throughput.
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
OUT="${OUT:-$ROOT/reports/exp_e1_efficiency}"
SRC_COHORT="${SRC_COHORT:-$ROOT/reports/recover_untouched_test_v1/cohorts/seed102}"
N="${N:-100}"                     # questions per dataset
READER="${READER:-gemma4:latest}"

cd "$ROOT"; mkdir -p "$OUT/logs" "$OUT/cohort"
log() { printf '[%s] %s\n' "$(date -u +%H:%M:%S)" "$*"; }
passed() { [[ -f "$1/status.txt" ]] && head -1 "$1/status.txt" | grep -q "STATUS=PASS"; }

# ---- subset: first N of each dataset from a held-out cohort not used for ablations -------------
for ds in hotpotqa 2wiki musique; do
  src=$(ls "$SRC_COHORT"/${ds}_test*.jsonl 2>/dev/null | head -1)
  if [[ -z "$src" ]]; then
    # cohort files are not redistributed; rebuild from ids against the full dev set
    ids=$(ls "$SRC_COHORT"/${ds}_ids_*.txt | head -1)
    idk=$([[ "$ds" == "2wiki" ]] && echo _id || echo id)
    $PY - "$ids" "$ROOT/data/benchmarks/full_validation/${ds}_validation.jsonl" "$idk" "$N" \
        > "$OUT/cohort/${ds}_e1.jsonl" <<'PY'
import json, sys
ids = [l.strip() for l in open(sys.argv[1]) if l.strip()][: int(sys.argv[4])]
keep = set(ids)
for line in open(sys.argv[2], encoding="utf-8"):
    if not line.strip(): continue
    r = json.loads(line)
    if str(r.get(sys.argv[3]) or r.get("id") or r.get("_id")) in keep:
        sys.stdout.write(line)
PY
  else
    head -"$N" "$src" > "$OUT/cohort/${ds}_e1.jsonl"
  fi
  log "cohort $ds: $(wc -l < "$OUT/cohort/${ds}_e1.jsonl") questions"
done
DS="--dataset-file hotpotqa=$OUT/cohort/hotpotqa_e1.jsonl \
    --dataset-file 2wiki=$OUT/cohort/2wiki_e1.jsonl \
    --dataset-file musique=$OUT/cohort/musique_e1.jsonl"

# ---- arm 1: no reranking, whole pool -----------------------------------------------------------
if passed "$OUT/ctx_all"; then log "ctx_all already PASS"; else
  log "ARM all — whole candidate pool to the reader"
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$OUT/ctx_all" \
      --context-mode all --ollama-model "$READER" --source e1_all $DS \
      > "$OUT/logs/ctx_all.log" 2>&1
fi

# ---- arm 2: rerank, K sweep --------------------------------------------------------------------
for K in 2 4 6 8 10; do
  d="$OUT/ctx_top$K"
  if passed "$d"; then log "ctx_top$K already PASS"; continue; fi
  log "ARM topk K=$K"
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$d" \
      --context-mode topk --max-evidence "$K" --ollama-model "$READER" --source "e1_top$K" $DS \
      > "$OUT/logs/ctx_top$K.log" 2>&1
done

# ---- arm 3: LER on the K=4 backbone's abstentions ----------------------------------------------
MAN="$OUT/ctx_top4/trigger_manifest.jsonl"
if [[ -s "$MAN" ]]; then
  for k in 2 4; do
    d="$OUT/ler_k$k"
    if passed "$d"; then log "ler_k$k already PASS"; continue; fi
    log "ARM LER k=$k on $(wc -l < "$MAN") abstentions"
    # shellcheck disable=SC2086
    $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$MAN" --output-dir "$d" \
        --stages 2 --k-add "$k" --rank-mode ce_evidence_link --ollama-model "$READER" $DS \
        > "$OUT/logs/ler_k$k.log" 2>&1
  done
else
  log "WARNING: no trigger manifest from the K=4 arm; LER arms skipped"
fi

echo E1_DONE > "$OUT/e1.done"
log "E1 COMPLETE -> $OUT"
