#!/usr/bin/env bash
# E2 … E7 — everything the technical report says is still required, run in value order.
# E1 (efficiency) is launched separately by exp_e1_efficiency.sh; this waits for it first.
#
#   nohup bash run_all_experiments.sh > reports/all_experiments.log 2>&1 &
#
# Every stage is resumable: a run whose status.txt says PASS is skipped.
set -uo pipefail

ROOT="${ROOT:-/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER}"
PKG="$ROOT/RECOVER_ANCHORED_CASCADE_V1"
PY="${PY:-/home/jovyan/anaconda3/envs/care/bin/python}"
CAMP="$ROOT/reports/recover_untouched_test_v1"
EXP="${EXP:-$ROOT/reports/experiments}"
JUDGE_MODEL="${JUDGE_MODEL:-qwen3:30b}"
SECOND_READER="${SECOND_READER:-qwen3:30b}"

cd "$ROOT"; mkdir -p "$EXP/logs"
log()  { printf '[%s] %s\n' "$(date -u +%F' '%H:%M:%S)" "$*"; }
passed() { [[ -f "$1/status.txt" ]] && head -1 "$1/status.txt" | grep -q "STATUS=PASS"; }

# cohort files are not kept on disk after the release trim; rebuild by id when missing
cohort_files() {   # cohort_files <seed>
  # NOTE: separate `local` statements are required. Within a single `local a=.. b=..$a..`,
  # bash expands $a before assigning it, silently producing a truncated path.
  local s="$1"
  local dir="$CAMP/cohorts/seed$s"
  local out=""
  local f
  [[ -d "$dir" ]] || { echo "COHORT DIR MISSING: $dir" >&2; return 1; }
  for ds in hotpotqa 2wiki musique; do
    f=$(ls "$dir"/${ds}_test*_seed${s}.jsonl 2>/dev/null | head -1)
    if [[ -z "$f" ]]; then
      f="$dir/${ds}_test500_seed${s}.jsonl"
      local idk; idk=$([[ "$ds" == "2wiki" ]] && echo _id || echo id)
      $PY - "$dir/${ds}_ids_seed${s}.txt" \
            "$ROOT/data/benchmarks/full_validation/${ds}_validation.jsonl" "$idk" > "$f" <<'PY'
import json, sys
keep = {l.strip() for l in open(sys.argv[1]) if l.strip()}
for line in open(sys.argv[2], encoding="utf-8"):
    if not line.strip(): continue
    r = json.loads(line)
    if str(r.get(sys.argv[3]) or r.get("id") or r.get("_id")) in keep:
        sys.stdout.write(line)
PY
    fi
    [[ -s "$f" ]] || { echo "COHORT FILE EMPTY OR MISSING for $ds seed$s: $f" >&2; return 1; }
    out="$out --dataset-file ${ds}=$f"
  done
  echo "$out"
}

log "waiting for E1 to finish before competing for the GPU"
while pgrep -f "exp_e1_efficiency.sh" >/dev/null 2>&1; do sleep 120; done
log "E1 finished; starting E2"

DS101="$(cohort_files 101)" || { log "FATAL: seed101 cohort unusable"; exit 1; }
DS102="$(cohort_files 102)" || { log "FATAL: seed102 cohort unusable"; exit 1; }
DS103="$(cohort_files 103)" || { log "FATAL: seed103 cohort unusable"; exit 1; }
for v in "$DS101" "$DS102" "$DS103"; do
  [[ "$v" == *"=/"* ]] || { log "FATAL: cohort flags look wrong: $v"; exit 1; }
done
log "cohort files resolved:"; printf '    %s\n' $DS101 | head -3

# ============================================================== E2 second reader
log "E2 — second reader family ($SECOND_READER) on the seed103 cohort"
if ! passed "$EXP/e2_backbone_qwen"; then
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$EXP/e2_backbone_qwen" \
      --ollama-model "$SECOND_READER" --source e2_qwen $DS103 > "$EXP/logs/e2_backbone.log" 2>&1
fi
if [[ -s "$EXP/e2_backbone_qwen/trigger_manifest.jsonl" ]] && ! passed "$EXP/e2_ler_qwen"; then
  # shellcheck disable=SC2086
  $PY "$PKG/cascade_runner.py" --root "$ROOT" \
      --manifest "$EXP/e2_backbone_qwen/trigger_manifest.jsonl" --output-dir "$EXP/e2_ler_qwen" \
      --stages 2 --k-add 2 --rank-mode ce_evidence_link --ollama-model "$SECOND_READER" \
      $DS103 > "$EXP/logs/e2_ler.log" 2>&1
fi
log "E2 done"

# ============================================================== E3 open domain
log "E3 — open-domain union corpus on the seed101 cohort"
for P in 20 50; do
  if ! passed "$EXP/e3_backbone_P$P"; then
    # shellcheck disable=SC2086
    $PY "$PKG/opendomain_runner.py" --root "$ROOT" --output-dir "$EXP/e3_backbone_P$P" \
        --pool-size "$P" --source "e3_P$P" $DS101 > "$EXP/logs/e3_backbone_P$P.log" 2>&1
  fi
  MAN="$EXP/e3_backbone_P$P/trigger_manifest.jsonl"
  if [[ -s "$MAN" ]] && ! passed "$EXP/e3_ler_P$P"; then
    CORP="--corpus-file hotpotqa=$EXP/e3_backbone_P$P/corpus_hotpotqa.jsonl \
          --corpus-file 2wiki=$EXP/e3_backbone_P$P/corpus_2wiki.jsonl \
          --corpus-file musique=$EXP/e3_backbone_P$P/corpus_musique.jsonl"
    # shellcheck disable=SC2086
    $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$MAN" \
        --output-dir "$EXP/e3_ler_P$P" --stages 2 --k-add 2 --rank-mode ce_evidence_link \
        $CORP $DS101 > "$EXP/logs/e3_ler_P$P.log" 2>&1
  fi
done
log "E3 done"

# ============================================================== E6 k sweep, independent seed
log "E6 — pre-registered k sweep on seed102 triggers (k was selected on seed101)"
MAN102="$CAMP/seed102/backbone/trigger_manifest.jsonl"
for k in 2 3 4; do
  d="$EXP/e6_k${k}_seed102"
  if passed "$d"; then continue; fi
  # shellcheck disable=SC2086
  $PY "$PKG/cascade_runner.py" --root "$ROOT" --manifest "$MAN102" --output-dir "$d" \
      --stages 2 --k-add "$k" --rank-mode ce_evidence_link $DS102 \
      > "$EXP/logs/e6_k$k.log" 2>&1
done
log "E6 done"

# ============================================================== E5 judge
log "E5 — automatic correctness and grounding audit with $JUDGE_MODEL"
if [[ ! -f "$EXP/e5_judge/judge_summary.json" ]]; then
  # shellcheck disable=SC2086
  $PY "$PKG/exp_e5_judge.py" --root "$ROOT" \
      --rows "$CAMP/seed101/main_stage2/cascade_rows.jsonl" --out "$EXP/e5_judge" \
      --judge-model "$JUDGE_MODEL" --sample 150 $DS101 > "$EXP/logs/e5_judge.log" 2>&1
fi
log "E5 done (human half still pending)"

# ============================================================== E7 adaptive k
log "E7 — adaptive k on seed101 triggers"
if ! passed "$EXP/e7_adaptive_seed101"; then
  # shellcheck disable=SC2086
  $PY "$PKG/cascade_runner.py" --root "$ROOT" \
      --manifest "$CAMP/seed101/backbone/trigger_manifest.jsonl" \
      --output-dir "$EXP/e7_adaptive_seed101" --stages 2 --k-adaptive --k-add-max 4 \
      --rank-mode ce_evidence_link $DS101 > "$EXP/logs/e7_adaptive.log" 2>&1
fi
log "E7 done"

# ============================================================== E4 baselines
log "E4 — IRCoT and Adaptive-RAG on a 300-question subset of seed102"
mkdir -p "$EXP/e4_cohort"
for ds in hotpotqa 2wiki musique; do
  src=$(echo "$DS102" | tr ' ' '\n' | grep "^${ds}=" | cut -d= -f2)
  head -100 "$src" > "$EXP/e4_cohort/${ds}_e4.jsonl"
done
DS_E4="--dataset-file hotpotqa=$EXP/e4_cohort/hotpotqa_e4.jsonl \
       --dataset-file 2wiki=$EXP/e4_cohort/2wiki_e4.jsonl \
       --dataset-file musique=$EXP/e4_cohort/musique_e4.jsonl"
for m in ircot adaptive_rag; do
  if passed "$EXP/e4_$m"; then continue; fi
  # shellcheck disable=SC2086
  $PY "$PKG/exp_e4_baselines.py" --root "$ROOT" --output-dir "$EXP/e4_$m" --method "$m" \
      $DS_E4 > "$EXP/logs/e4_$m.log" 2>&1
done
# matched-subset backbone + LER so E4 is compared like-for-like
if ! passed "$EXP/e4_ours_backbone"; then
  # shellcheck disable=SC2086
  $PY "$PKG/backbone_runner.py" --root "$ROOT" --output-dir "$EXP/e4_ours_backbone" \
      --source e4_ours $DS_E4 > "$EXP/logs/e4_ours_backbone.log" 2>&1
fi
if [[ -s "$EXP/e4_ours_backbone/trigger_manifest.jsonl" ]] && ! passed "$EXP/e4_ours_ler"; then
  # shellcheck disable=SC2086
  $PY "$PKG/cascade_runner.py" --root "$ROOT" \
      --manifest "$EXP/e4_ours_backbone/trigger_manifest.jsonl" --output-dir "$EXP/e4_ours_ler" \
      --stages 2 --k-add 2 --rank-mode ce_evidence_link $DS_E4 > "$EXP/logs/e4_ours_ler.log" 2>&1
fi
log "E4 done"

echo ALL_EXPERIMENTS_DONE > "$EXP/experiments.done"
log "ALL EXPERIMENTS COMPLETE -> $EXP"
