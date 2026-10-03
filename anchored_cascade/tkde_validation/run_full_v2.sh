#!/bin/bash
# Full LER-v2.0 rerun campaign: every experiment the paper reports, rebuilt on the passage-faithful pipeline.
# Runs unattended after the corrected open-domain rerun (AV4) finishes. One GPU job at a time.
# Each stage: real-model smoke run (tiny subset, separate directory) -> full run (3 attempts, resumable,
# fingerprint-guarded) -> scoring in the background on CPU. A failed stage is marked and skipped; the queue
# goes on. Markers: FULL_V2/<stage>.done | <stage>.failed ; log: FULL_V2/logs/driver.log
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=RECOVER_ANCHORED_CASCADE_V1/tkde_validation
V=reports/ler_tkde_validation_v1
OUT=$V/FULL_V2; LOG=$OUT/logs; mkdir -p "$LOG" "$OUT/_smoke"
log() { echo "$(date -Is) $*" >> "$LOG/driver.log"; }
cohort() { local s=$1 d=reports/recover_untouched_test_v1/cohorts/seed$1
  echo "--dataset-file hotpotqa=$d/hotpotqa_test500_seed$s.jsonl --dataset-file 2wiki=$d/2wiki_test500_seed$s.jsonl --dataset-file musique=$d/musique_test500_seed$s.jsonl"; }
E1="--dataset-file hotpotqa=reports/exp_e1_efficiency/cohort/hotpotqa_e1.jsonl --dataset-file 2wiki=reports/exp_e1_efficiency/cohort/2wiki_e1.jsonl --dataset-file musique=reports/exp_e1_efficiency/cohort/musique_e1.jsonl"
E4="--dataset-file hotpotqa=reports/experiments/e4_cohort/hotpotqa_e4.jsonl --dataset-file 2wiki=reports/experiments/e4_cohort/2wiki_e4.jsonl --dataset-file musique=reports/experiments/e4_cohort/musique_e4.jsonl"
QWEN="--ollama-model qwen3:30b --expected-digest ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226"
ALL_ARMS=LER_k2,LER_k1,LER_k3,LER_k4,LER_k4_noretry,Q_NOLINK,Q_LINK,COND_NOLINK,LINK_ONLY,RANDOM,ORACLE,LEGACY,NORETRY,VERIFY,STAGE1,STAGES12,K_ADAPTIVE
SC="$PY $TV/score_full_v2.py --root ."
UNI="$PY $TV/uniform_v2_runner.py --root ."
ARM="$PY $TV/arms_v2_runner.py --root ."

# stage NAME "FULL COMMAND" "SMOKE COMMAND"   (commands are eval'd; smoke must exit 0)
stage() {
  local name=$1 full=$2 smoke=$3
  if [ -f "$OUT/$name.done" ]; then log "$name already done"; return 0; fi
  if [ -n "$smoke" ]; then
    log "$name smoke start"
    if ! eval "$smoke" >> "$LOG/$name.smoke.log" 2>&1; then log "$name SMOKE FAILED (see $name.smoke.log) - stage skipped"; touch "$OUT/$name.failed"; return 1; fi
    log "$name smoke ok"
  fi
  for attempt in 1 2 3; do
    log "$name attempt $attempt start"; eval "$full" >> "$LOG/$name.log" 2>&1; local rc=$?
    log "$name attempt $attempt rc=$rc"
    if [ $rc -eq 0 ]; then touch "$OUT/$name.done"; rm -f "$OUT/$name.failed"; return 0; fi
    if [ $rc -eq 4 ] || [ $rc -eq 2 ]; then break; fi
    sleep 60
  done
  log "$name FAILED"; touch "$OUT/$name.failed"; return 1
}
unload_qwen() { curl -s -X POST http://localhost:11434/api/generate -d '{"model":"qwen3:30b","keep_alive":0}' > /dev/null; sleep 20
                log "qwen3:30b unloaded; GPU now $(nvidia-smi --query-gpu=memory.used --format=csv,noheader 2>/dev/null)"; }
bg_score() { ( eval "$1" >> "$LOG/scoring.log" 2>&1 && echo "$(date -Is) scored: $2" >> "$LOG/scoring.log" || echo "$(date -Is) SCORING FAILED: $2" >> "$LOG/scoring.log" ) & }

log "full campaign driver start pid $$ - waiting for $V/AV4/all.done"
while [ ! -f "$V/AV4/all.done" ]; do sleep 300; done
log "AV4 finished"

# ---- 0. score the corrected open-domain rerun --------------------------------------------------------
for P in 20 50; do bg_score "$PY $TV/score_av4.py --root . --run $V/AV4/P$P --cohort-seed 101" "AV4 P$P"; done

# ---- 1. budget sweep on cohort 2: k = 2, 3, 4 in one execution (the paper's cohort-2 sweep) -----------
stage ksweep_c102 "$ARM $(cohort 102) --backbone-run $V/AV2_AV3/cohort102 --arms LER_k2,LER_k3,LER_k4 --out $OUT/ksweep_c102" \
  "$ARM $(cohort 102) --backbone-run $V/AV2_AV3/cohort102 --arms LER_k2,LER_k3,LER_k4 --limit-triggers 1 --out $OUT/_smoke/ksweep_c102"
[ -f "$OUT/ksweep_c102.done" ] && bg_score "$SC --kind arms --run $OUT/ksweep_c102 --backbone-run $V/AV2_AV3/cohort102 $(cohort 102)" ksweep_c102

# ---- 2. published adaptive policies on the 300-question set (and our policy on the same set) ---------
stage e4_ours_bb "$UNI $E4 --select topk --K 4 --out $OUT/e4/ours_backbone" "$UNI $E4 --select topk --K 4 --limit-per-dataset 1 --out $OUT/_smoke/e4_ours_bb"
stage e4_ours_ler "$ARM $E4 --backbone-run $OUT/e4/ours_backbone --arms LER_k2 --out $OUT/e4/ours_ler" ""
stage e4_ircot "$PY $TV/e4_v2_runner.py --root . $E4 --method ircot --out $OUT/e4/ircot" "$PY $TV/e4_v2_runner.py --root . $E4 --method ircot --limit-per-dataset 1 --out $OUT/_smoke/e4_ircot"
stage e4_arag "$PY $TV/e4_v2_runner.py --root . $E4 --method adaptive_rag --out $OUT/e4/adaptive_rag" "$PY $TV/e4_v2_runner.py --root . $E4 --method adaptive_rag --limit-per-dataset 1 --out $OUT/_smoke/e4_arag"
if [ -f "$OUT/e4_ours_ler.done" ] && [ -f "$OUT/e4_ircot.done" ] && [ -f "$OUT/e4_arag.done" ]; then
  bg_score "$SC --kind e4 --run $OUT/e4/ircot --run $OUT/e4/adaptive_rag --ours-arms $OUT/e4/ours_ler --ours-backbone $OUT/e4/ours_backbone $E4" e4
fi

# ---- 3. independent-model audit of admitted LER answers (evidence exactly as the reader saw it) -------
for s in 101; do      # cohort 1 only, as in the paper's audit (Qwen writes ~3,300 tokens per verdict)
  stage judge_c$s "$PY $TV/judge_v2.py --root . --run $V/AV2_AV3/cohort$s --out $OUT/judge/c$s" \
    "$PY $TV/judge_v2.py --root . --run $V/AV2_AV3/cohort$s --limit 2 --out $OUT/_smoke/judge_c$s"
  [ -f "$OUT/judge_c$s.done" ] && bg_score "$SC --kind judge --run $OUT/judge/c$s $(cohort $s)" judge_c$s
done
unload_qwen

# ---- 4. ablations: 17 arms on cohort 1's abstentions, one execution ----------------------------------
stage ablations_c101 "$ARM $(cohort 101) --backbone-run $V/AV2_AV3/cohort101 --arms $ALL_ARMS --allow-gold-diagnostic --out $OUT/ablations_c101" \
  "$ARM $(cohort 101) --backbone-run $V/AV2_AV3/cohort101 --arms $ALL_ARMS --allow-gold-diagnostic --limit-triggers 1 --out $OUT/_smoke/ablations_c101"
[ -f "$OUT/ablations_c101.done" ] && bg_score "$SC --kind arms --run $OUT/ablations_c101 --backbone-run $V/AV2_AV3/cohort101 $(cohort 101)" ablations_c101

# ---- 5. context and cost study on the 300-question set ------------------------------------------------
UNC="--max-docs-for-prompt 25 --no-sentence-filter --max-candidate-spans 200 --simple-prompt"
ctx_run() { stage "ctx_$1" "$UNI $E1 $2 --out $OUT/context/$1" "$UNI $E1 $2 --limit-per-dataset 1 --out $OUT/_smoke/ctx_$1"
            [ -f "$OUT/ctx_$1.done" ] && bg_score "$SC --kind uniform --run $OUT/context/$1 $E1" "ctx_$1"; }
for K in 2 4 6 8 10; do ctx_run "top${K}_shipped" "--select topk --K $K"; done
ctx_run all_shipped "--select all"
ctx_run top4_ctx4096 "--select topk --K 4 --num-ctx 4096"
ctx_run top4_ctx131072 "--select topk --K 4 --num-ctx 131072"
ctx_run all_cap25 "--select all --max-docs-for-prompt 25"
ctx_run all_cap25_nofilter "--select all --max-docs-for-prompt 25 --no-sentence-filter"
ctx_run all_cap25_spans200 "--select all --max-docs-for-prompt 25 --max-candidate-spans 200"
ctx_run all_cap25_simpleprompt "--select all --max-docs-for-prompt 25 --simple-prompt"
ctx_run all_unconstrained "--select all $UNC"
ctx_run all_cap25_gold_first "--select all --max-docs-for-prompt 25 --doc-order gold_first --allow-gold-diagnostic"
ctx_run all_cap25_gold_last "--select all --max-docs-for-prompt 25 --doc-order gold_last --allow-gold-diagnostic"
ctx_run all_cap25_random "--select all --max-docs-for-prompt 25 --doc-order random"
ctx_run top10_cap25 "--select topk --K 10 --max-docs-for-prompt 25"
for K in 4 8 16; do ctx_run "top${K}_unconstrained" "--select topk --K $K $UNC"; done
for B in top4_shipped top4_unconstrained; do
  if [ -f "$OUT/ctx_$B.done" ]; then
    stage "ler_on_$B" "$ARM $E1 --backbone-run $OUT/context/$B --arms LER_k2,LER_k4 --out $OUT/context/ler_on_$B" ""
    if [ -f "$OUT/ler_on_$B.done" ]; then
      for A in LER_k2 LER_k4; do bg_score "$SC --kind compose --run $OUT/context/ler_on_$B --arm $A --backbone-run $OUT/context/$B --reference-run $OUT/context/top4_unconstrained $E1" "ler_on_${B}_$A"; done
    fi
  fi
done

# ---- 6. second reader family (Qwen3-30B-A3B) on cohort 3, end to end ---------------------------------
stage qwen_c103_bb "$UNI $(cohort 103) $QWEN --select topk --K 4 --out $OUT/qwen_c103/backbone" \
  "$UNI $(cohort 103) $QWEN --select topk --K 4 --limit-per-dataset 1 --out $OUT/_smoke/qwen_c103_bb"
if [ -f "$OUT/qwen_c103_bb.done" ]; then
  stage qwen_c103_ler "$ARM $(cohort 103) $QWEN --backbone-run $OUT/qwen_c103/backbone --arms LER_k2 --out $OUT/qwen_c103/ler" ""
  [ -f "$OUT/qwen_c103_ler.done" ] && bg_score "$SC --kind compose --run $OUT/qwen_c103/ler --arm LER_k2 --backbone-run $OUT/qwen_c103/backbone $(cohort 103)" qwen_c103
fi
unload_qwen

# ---- 7. resource profiling (no dense model anywhere in the closed-pool pipeline) ----------------------
PR="$PY RECOVER_ANCHORED_CASCADE_V1/profile_resources.py"
prof() { stage "prof_$1" "$PR --label '$1' --out $OUT/profiling/$1 -- $2" ""; }
prof top4_shipped "$UNI $E1 --select topk --K 4 --limit-per-dataset 20 --out $OUT/profiling/runs/top4_shipped"
prof top16_unconstrained "$UNI $E1 --select topk --K 16 $UNC --limit-per-dataset 20 --out $OUT/profiling/runs/top16_unconstrained"
prof all_unconstrained "$UNI $E1 --select all $UNC --limit-per-dataset 20 --out $OUT/profiling/runs/all_unconstrained"
[ -f "$OUT/prof_top4_shipped.done" ] && prof ler_repair "$ARM $E1 --backbone-run $OUT/profiling/runs/top4_shipped --arms LER_k2 --out $OUT/profiling/runs/ler_repair"

# ---- 8. prompt-length and context-window micro-benchmark (historical E11a), idle GPU, gemma only ------
wait
mkdir -p "$OUT/microbench"; curl -s http://localhost:11434/api/tags > "$OUT/microbench/ollama_tags.json"
stage microbench "$PY RECOVER_ANCHORED_CASCADE_V1/exp_e11_cost_profile.py --out $OUT/microbench --model gemma4:latest --require-idle" ""

touch "$OUT/all.done"; log "full campaign driver done"
