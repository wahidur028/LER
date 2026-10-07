#!/bin/bash
# Finalization of the full LER-v2.0 rerun campaign (CPU only, no inference).
#   1. the scoring the driver does not do: the IRCoT/Adaptive-RAG comparison's backbone alone and repair step alone,
#      and the Qwen run's trigger-level statistics;
#   2. any driver scoring that is missing or older than the scorer (score files are deterministic);
#   3. the four-arm ranking-signal contrasts (post_queue_analysis.py --part four_arm);
#   4. FULL_V2/RESULTS_SUMMARY.md and results_summary.json (full_v2_summary.py).
# A score file is built only when every stage it depends on is done. Safe to run before the campaign ends
# (it scores what is finished). Log: FULL_V2/logs/finalize.log
set -u
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
TV=RECOVER_ANCHORED_CASCADE_V1/tkde_validation
V=reports/ler_tkde_validation_v1
OUT=$V/FULL_V2; LOG=$OUT/logs/finalize.log
cohort() { local s=$1 d=reports/recover_untouched_test_v1/cohorts/seed$1
  echo "--dataset-file hotpotqa=$d/hotpotqa_test500_seed$s.jsonl --dataset-file 2wiki=$d/2wiki_test500_seed$s.jsonl --dataset-file musique=$d/musique_test500_seed$s.jsonl"; }
E1="--dataset-file hotpotqa=reports/exp_e1_efficiency/cohort/hotpotqa_e1.jsonl --dataset-file 2wiki=reports/exp_e1_efficiency/cohort/2wiki_e1.jsonl --dataset-file musique=reports/exp_e1_efficiency/cohort/musique_e1.jsonl"
E4="--dataset-file hotpotqa=reports/experiments/e4_cohort/hotpotqa_e4.jsonl --dataset-file 2wiki=reports/experiments/e4_cohort/2wiki_e4.jsonl --dataset-file musique=reports/experiments/e4_cohort/musique_e4.jsonl"
SC="$PY $TV/score_full_v2.py --root ."
log() { echo "$(date -Is) $*" | tee -a "$LOG"; }

# score OUTFILE "STAGES IT NEEDS" "COMMAND" ["FILES THAT FORCE A RESCORE WHEN NEWER"]
score() {
  local out=$1 need=$2 cmd=$3 deps=${4:-} s f
  for s in $need; do [ -f "$OUT/$s.done" ] || { log "skip $out (stage $s not done)"; return 0; }; done
  local stale=0; for f in $deps; do [ -f "$f" ] && [ "$f" -nt "$out" ] && stale=1; done
  if [ -f "$out" ] && [ "$out" -nt "$TV/score_full_v2.py" ] && [ $stale -eq 0 ]; then log "up to date: $out"; return 0; fi
  log "scoring $out"
  if eval "$cmd" >> "$LOG" 2>&1 && [ -f "$out" ]; then log "ok: $out"; else log "SCORING FAILED: $out"; fi
}

log "finalize start"
while pgrep -f "score_full_v2.py|score_av4.py" > /dev/null; do log "a scorer is still running; waiting"; sleep 60; done

score $OUT/ksweep_c102/scores_arms.json ksweep_c102 "$SC --kind arms --run $OUT/ksweep_c102 --backbone-run $V/AV2_AV3/cohort102 $(cohort 102)"
score $OUT/e4/ours_backbone/scores_uniform.json e4_ours_bb "$SC --kind uniform --run $OUT/e4/ours_backbone $E4"
score $OUT/e4/ours_ler/scores_arms.json "e4_ours_bb e4_ours_ler" "$SC --kind arms --run $OUT/e4/ours_ler --backbone-run $OUT/e4/ours_backbone $E4"
EXTRA_E4=""; EXTRA_DEPS=""     # recent baselines (RERUN_SCOPE amendment 3), included once their run is done
for m in search_o1 thor; do
  [ -f $OUT/e4_$m.done ] && { EXTRA_E4="$EXTRA_E4 --run $OUT/e4/$m"; EXTRA_DEPS="$EXTRA_DEPS $OUT/e4/$m/baseline_rows.jsonl"; }
done
score $OUT/e4/ircot/scores_e4.json "e4_ours_bb e4_ours_ler e4_ircot e4_arag" \
  "$SC --kind e4 --run $OUT/e4/ircot --run $OUT/e4/adaptive_rag$EXTRA_E4 --ours-arms $OUT/e4/ours_ler --ours-backbone $OUT/e4/ours_backbone $E4" \
  "$EXTRA_DEPS"
score $OUT/judge/c101/scores_judge.json judge_c101 "$SC --kind judge --run $OUT/judge/c101 $(cohort 101)"
score $OUT/ablations_c101/scores_arms.json ablations_c101 "$SC --kind arms --run $OUT/ablations_c101 --backbone-run $V/AV2_AV3/cohort101 $(cohort 101)"
for c in top2_shipped top4_shipped top6_shipped top8_shipped top10_shipped all_shipped top4_ctx4096 top4_ctx131072 all_cap25 \
         all_cap25_nofilter all_cap25_spans200 all_cap25_simpleprompt all_unconstrained all_cap25_gold_first all_cap25_gold_last \
         all_cap25_random top10_cap25 top4_unconstrained top8_unconstrained top16_unconstrained; do
  score $OUT/context/$c/scores_uniform.json ctx_$c "$SC --kind uniform --run $OUT/context/$c $E1"
done
for B in top4_shipped top4_unconstrained; do
  for A in LER_k2 LER_k4; do
    score $OUT/context/ler_on_$B/scores_compose_$A.json "ctx_$B ctx_top4_unconstrained ler_on_$B" \
      "$SC --kind compose --run $OUT/context/ler_on_$B --arm $A --backbone-run $OUT/context/$B --reference-run $OUT/context/top4_unconstrained $E1"
  done
done
score $OUT/qwen_c103/ler/scores_compose_LER_k2.json "qwen_c103_bb qwen_c103_ler" \
  "$SC --kind compose --run $OUT/qwen_c103/ler --arm LER_k2 --backbone-run $OUT/qwen_c103/backbone $(cohort 103)"
score $OUT/qwen_c103/ler/scores_arms.json "qwen_c103_bb qwen_c103_ler" \
  "$SC --kind arms --run $OUT/qwen_c103/ler --backbone-run $OUT/qwen_c103/backbone $(cohort 103)"

for P in 20 50; do
  if [ -f $V/AV4/P$P.done ] && [ ! -f $V/AV4/P$P/scores/scores.json ]; then
    log "scoring AV4 P$P"; $PY $TV/score_av4.py --root . --run $V/AV4/P$P --cohort-seed 101 >> "$LOG" 2>&1 || log "SCORING FAILED: AV4 P$P"
  fi
done
if [ -f $OUT/ablations_c101.done ]; then
  log "four-arm contrasts"; $PY $TV/post_queue_analysis.py --root . --part four_arm >> "$LOG" 2>&1 || log "FAILED: four-arm contrasts"
fi
log "rerun variability (exploratory)"; $PY $TV/post_queue_analysis.py --root . --part rerun_variability >> "$LOG" 2>&1 || log "FAILED: rerun variability"
log "results summary"; $PY $TV/full_v2_summary.py --root . 2>&1 | tee -a "$LOG"
log "finalize end"
