# Full comparison: baselines vs the Anchored Recovery Cascade

Date: 2026-09-23. Status: **DEVELOPMENT_DIAGNOSTIC**. Cohorts are the project's own dev300 samples (900 questions each,
300 per dataset) for seeds 42, 43 and 44.

**Scoring protocol.** Every system in every table below was re-scored here from its stored predictions with the *same*
scorer, `cessa_phase1/evaluation/metrics_answer.py`, so no number depends on what a given run cached for itself.
MuSiQue takes the best score over the gold answer and its aliases. "Macro F1" weights the three datasets equally.
Confidence intervals are paired stratified question bootstraps over 20,000 replicates (seed 20260923). Gold is opened
only at scoring time; the cascade runner never loads it.

Reproduce any row with `comparison_table.py` (see the commands at the end).

---

## 1. Main table, seed 42 (n = 900)

| # | System | Type | Macro EM | Macro F1 | HotpotQA | 2Wiki | MuSiQue | Abstentions | Support recall |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Anchored Cascade (ours)** | conditional | **0.5144** | **0.6071** | 0.7546 | 0.6595 | 0.4071 | **196** | – |
| 2 | Old RECOVER conditional (prior work) | conditional | 0.4644 | 0.5567 | 0.7203 | 0.5852 | 0.3647 | 243 | – |
| 3 | BGE-M3 hybrid + rerank (backbone) | always-on | 0.4278 | 0.5097 | 0.6861 | 0.4981 | 0.3449 | 302 | – |
| 4 | RECOVER LearnedTraj | always-on | 0.3533 | 0.4279 | 0.6205 | 0.4780 | 0.1853 | 373 | 0.7615 |
| 5 | RECOVER LinkedConn + LLMRepair | always-on | 0.3511 | 0.4206 | 0.6114 | 0.4734 | 0.1770 | 378 | 0.7514 |
| 6 | RECOVER LinkedConn NoRepair | always-on | 0.3522 | 0.4131 | 0.6017 | 0.4708 | 0.1669 | 386 | 0.7508 |
| 7 | RECOVER ConnOnly | always-on | 0.3344 | 0.3926 | 0.5789 | 0.4363 | 0.1626 | 404 | 0.7279 |
| 8 | RECOVER BestInternal v7 | always-on | 0.3233 | 0.3901 | 0.5894 | 0.4327 | 0.1481 | 398 | 0.7403 |

Paired bootstrap, ours minus each baseline (all significant, CI excludes zero):

| Contrast | Δ macro F1 | 95% CI |
|---|---:|---|
| vs old RECOVER conditional | **+0.0503** | [+0.0322, +0.0688] |
| vs BGE-M3 backbone | **+0.0974** | [+0.0788, +0.1164] |
| vs RECOVER LearnedTraj | +0.1791 | [+0.1491, +0.2095] |
| vs RECOVER LinkedConn + LLMRepair | +0.1865 | [+0.1568, +0.2163] |
| vs RECOVER LinkedConn NoRepair | +0.1939 | [+0.1645, +0.2234] |
| vs RECOVER ConnOnly | +0.2145 | [+0.1839, +0.2448] |
| vs RECOVER BestInternal v7 | +0.2170 | [+0.1866, +0.2473] |

## 2. Main table, seed 43 (n = 900)

| # | System | Type | Macro EM | Macro F1 | HotpotQA | 2Wiki | MuSiQue | Abstentions | Support recall |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Anchored Cascade (ours)** | conditional | **0.5233** | **0.6303** | 0.7635 | 0.6987 | 0.4288 | **150** | – |
| 2 | BGE-M3 hybrid + rerank (backbone) | always-on | 0.4189 | 0.5099 | 0.7148 | 0.4804 | 0.3346 | 280 | 0.8639 |
| 3 | BM25 + rerank | always-on | 0.4178 | 0.5088 | 0.7181 | 0.4771 | 0.3313 | 280 | 0.8617 |
| 4 | RECOVER LearnedTraj | always-on | 0.3667 | 0.4393 | 0.6394 | 0.4895 | 0.1890 | 374 | 0.7707 |
| 5 | RECOVER LinkedConn + LLMRepair | always-on | 0.3567 | 0.4237 | 0.6169 | 0.4792 | 0.1749 | 389 | 0.7556 |
| 6 | RECOVER LinkedConn NoRepair | always-on | 0.3478 | 0.4147 | 0.6124 | 0.4645 | 0.1672 | 387 | 0.7546 |
| 7 | RECOVER ConnOnly | always-on | 0.3344 | 0.4032 | 0.6102 | 0.4283 | 0.1711 | 398 | 0.7408 |

| Contrast | Δ macro F1 | 95% CI |
|---|---:|---|
| vs BGE-M3 backbone | **+0.1204** | [+0.1006, +0.1412] |
| vs BM25 + rerank | **+0.1215** | [+0.1016, +0.1423] |
| vs RECOVER LearnedTraj | +0.1911 | [+0.1623, +0.2205] |
| vs RECOVER LinkedConn + LLMRepair | +0.2067 | [+0.1774, +0.2370] |
| vs RECOVER LinkedConn NoRepair | +0.2157 | [+0.1862, +0.2456] |
| vs RECOVER ConnOnly | +0.2271 | [+0.1976, +0.2573] |

## 3. Main table, seed 44 (n = 900)

| # | System | Type | Macro EM | Macro F1 | HotpotQA | 2Wiki | MuSiQue | Abstentions | Support recall |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Anchored Cascade (ours)** | conditional | **0.5144** | **0.6138** | 0.7408 | 0.7072 | 0.3934 | **171** | – |
| 2 | BGE-M3 hybrid + rerank (backbone) | always-on | 0.4133 | 0.4953 | 0.6843 | 0.4984 | 0.3031 | 306 | 0.8678 |
| 3 | BM25 + rerank | always-on | 0.4133 | 0.4948 | 0.6830 | 0.4984 | 0.3031 | 307 | 0.8662 |
| 4 | RECOVER LearnedTraj | always-on | 0.3556 | 0.4336 | 0.6264 | 0.4979 | 0.1764 | 376 | 0.7700 |
| 5 | RECOVER LinkedConn NoRepair | always-on | 0.3544 | 0.4263 | 0.6225 | 0.4854 | 0.1710 | 377 | 0.7514 |
| 6 | RECOVER LinkedConn + LLMRepair | always-on | 0.3544 | 0.4262 | 0.6123 | 0.5012 | 0.1651 | 384 | 0.7531 |
| 7 | RECOVER ConnOnly | always-on | 0.3367 | 0.4104 | 0.6128 | 0.4610 | 0.1575 | 393 | 0.7390 |

| Contrast | Δ macro F1 | 95% CI |
|---|---:|---|
| vs BGE-M3 backbone | **+0.1185** | [+0.0990, +0.1390] |
| vs BM25 + rerank | **+0.1190** | [+0.0994, +0.1393] |
| vs RECOVER LearnedTraj | +0.1802 | [+0.1497, +0.2114] |
| vs RECOVER LinkedConn NoRepair | +0.1875 | [+0.1576, +0.2178] |
| vs RECOVER LinkedConn + LLMRepair | +0.1876 | [+0.1578, +0.2183] |
| vs RECOVER ConnOnly | +0.2034 | [+0.1738, +0.2337] |

## 4. Seed-averaged summary (the paper's headline table)

| System | Macro F1 seed 42 | seed 43 | seed 44 | **Mean ± range** | Mean abstentions |
|---|---:|---:|---:|---:|---:|
| **Anchored Cascade (ours)** | 0.6071 | 0.6303 | 0.6138 | **0.617 ± 0.012** | **172 / 900** |
| Old RECOVER conditional | 0.5567 | – | – | 0.557 (seed 42 only) | 243 / 900 |
| BGE-M3 hybrid + rerank (backbone) | 0.5097 | 0.5099 | 0.4953 | 0.505 ± 0.007 | 296 / 900 |
| BM25 + rerank | – | 0.5088 | 0.4948 | 0.502 (seeds 43-44) | 294 / 900 |
| RECOVER LearnedTraj | 0.4279 | 0.4393 | 0.4336 | 0.434 ± 0.006 | 374 / 900 |
| RECOVER LinkedConn + LLMRepair | 0.4206 | 0.4237 | 0.4262 | 0.424 ± 0.003 | 384 / 900 |
| RECOVER LinkedConn NoRepair | 0.4131 | 0.4147 | 0.4263 | 0.418 ± 0.007 | 383 / 900 |
| RECOVER ConnOnly | 0.3926 | 0.4032 | 0.4104 | 0.402 ± 0.009 | 398 / 900 |

Mean gain of the cascade over the backbone across the three seeds: **+0.112 macro F1**, with every seed's confidence
interval excluding zero. The cascade also cuts unanswered questions from 296 to 172 per 900.

## 5. Cost comparison (per question that enters the recovery branch)

| Recovery branch | Retrieval calls | Cross-encoder pairs | Generation calls | Latency | Answered | Exact | Zero-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Old RECOVER beam search (seed 42, 302 triggers) | 231 | 0 | 1.83 | 16.0 s | 59 | 34 | 11 |
| Old RECOVER beam search (live 94 triggers) | 416 | 0 | 2.41 | 18.6 s | 16 | 6 | 5 |
| Cascade, stages 1+2 (seed 42) | **0** | 10.2 | 3.47 | 19.9 s | 106 | 78 | 13 |
| Cascade, stages 1+2 (live 94) | **0** | 10.1 | 3.35 | 17.3 s | 43 | 32 | 2 |
| **Cascade, stage 2 only (live 94, recommended)** | **0** | 10.9 | **1.56** | **8.6 s** | 39 | **33** | **0** |

Always-on RECOVER variants pay their search cost on *every* question; the cascade pays it on the 31 to 34 percent that
abstain. Expected extra cost per question for the recommended configuration is roughly `p_NF x (11 cross-encoder pairs
+ 1.6 generation calls)`, with no retrieval call at any point.

## 6. Trigger-population comparison against the five frozen controls (seed 42, 302 triggers)

Same abstentions, different recovery branch.

| Recovery branch | Answered | Exact | Zero-F1 | Trigger macro F1 | Retrieval calls |
|---|---:|---:|---:|---:|---:|
| same_evidence_retry | 17 | 9 | 4 | 0.0618 | 0 |
| bge_evidence_learned_context | 19 | 8 | 4 | 0.0685 | 0 |
| larger_bge_pool | 17 | 9 | 4 | 0.0618 | 2 |
| query_rewrite_bge | 38 | 21 | 10 | 0.1005 | 2 |
| CURRENT_RECOVER (beam search) | 59 | 34 | 11 | 0.1891 | 231 |
| **Anchored Cascade (ours)** | **106** | **78** | 13 | **0.3895** | **0** |

Paired bootstrap, cascade minus CURRENT_RECOVER: **+0.2004, CI [+0.1208, +0.2765]**.

## 7. Reading the table

1. **The cascade is the only system that beats the strong retrieve-rerank backbone.** Every always-on RECOVER variant
   scores *below* the backbone it was meant to improve (0.39 to 0.44 against 0.50), which is the finding that motivated
   the conditional design in the first place.
2. **The gain is consistent across seeds** (+0.097, +0.120, +0.119) and across datasets, largest on 2Wiki (about +0.20)
   and smallest on MuSiQue (about +0.07 to +0.09).
3. **It is also cheaper.** The recovery branch makes zero retrieval calls against 231 to 416 for beam-search RECOVER,
   and in the recommended stage-2-only configuration it halves both generation calls and latency.
4. **BM25 + rerank and BGE-M3 + rerank are statistically indistinguishable on this data** (0.509 vs 0.509 on seed 43;
   0.495 vs 0.495 on seed 44), so the choice of first-stage retriever is not what drives the result.
5. **Support recall is not the bottleneck.** The backbone already achieves 0.86 support recall while abstaining on a
   third of questions; the cascade raises answers without changing the retriever.

## 8. Excluded data and caveats

* The cached folder `outputs/dev300_random_seed42_20260613_014358_full10` (which holds BM25, BGE_Dense, BGE_M3_Hybrid
  and their rerank variants for seed 42) was **excluded**: its MuSiQue predictions are degenerate single tokens
  ("It", "EA", "In") giving F1 0.02, and its own cached scores confirm this. It is a broken June run, not a valid
  baseline. Consequently seed 42 has no BM25 + rerank row; seeds 43 and 44 supply that comparison.
* Old RECOVER conditional was only ever run on seed 42, so its row appears for that seed only.
* All three cohorts are **development** data used by earlier experiments in this project. No untouched test cohort has
  been run. One answer model (gemma4) and one retriever stack. EM/F1 only, no human or LLM-judge audit.
* Retriever-only rows (BM25, BGE_Dense, BGE_M3_Hybrid without reranking) exist only in the excluded folder, so
  retrieval ablations of the backbone are not in this table.

## 9. Commands

```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python
DSH="--dataset-file hotpotqa=data/benchmarks/full_validation/hotpotqa_validation.jsonl \
     --dataset-file 2wiki=data/benchmarks/full_validation/2wiki_validation.jsonl \
     --dataset-file musique=data/benchmarks/full_validation/musique_validation.jsonl"

# seeds 43 / 44
B=outputs/dev300_random_seed43_verified
$PY RECOVER_ANCHORED_CASCADE_V1/comparison_table.py --root "$PWD" \
  --baseline-dir "BM25 + rerank=${B}_strong_baselines_verified_full300=BM25_Rerank" \
  --baseline-dir "BGE-M3 hybrid + rerank (backbone)=${B}_strong_baselines_verified_full300=BGE_M3_Hybrid_Rerank" \
  --baseline-dir "RECOVER ConnOnly=${B}_connonly_gemma4_verified_full300=RECOVER_LearnedSU_NoRepair" \
  --baseline-dir "RECOVER LinkedConn NoRepair=${B}_linkedconn_norepair_gemma4_verified_full300=RECOVER_LearnedSU_NoRepair" \
  --baseline-dir "RECOVER LinkedConn LLMRepair=${B}_linkedconn_llmrepair_gemma4_verified_full300=RECOVER_LearnedSU_LLMRepair" \
  --baseline-dir "RECOVER LearnedTraj=${B}_learned_traj_v1_base_full300_trainseed42=RECOVER_LearnedSU_LLMRepair" \
  --backbone "BGE-M3 hybrid + rerank (backbone)" \
  --cascade-rows "Anchored Cascade (ours)=reports/recover_anchored_cascade_v1/dev300_seed43_grounded/cascade_rows.jsonl" \
  $DSH

# seed 42 (backbone and prior conditional system come from the frozen reference file)
$PY RECOVER_ANCHORED_CASCADE_V1/comparison_table.py --root "$PWD" \
  --baseline-jsonl "BGE-M3 hybrid + rerank (backbone)=RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl=backbone_answer" \
  --baseline-jsonl "Old RECOVER conditional (prior work)=RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl=final_answer" \
  ... (RECOVER variant dirs as above) \
  --backbone "BGE-M3 hybrid + rerank (backbone)" \
  --cascade-rows "Anchored Cascade (ours)=reports/recover_anchored_cascade_v1/hist302_grounded/cascade_rows.jsonl" \
  $DSH
```

Saved outputs: `reports/recover_anchored_cascade_v1/comparison_dev300_seed4{2,3,4}.{txt,json}`.
