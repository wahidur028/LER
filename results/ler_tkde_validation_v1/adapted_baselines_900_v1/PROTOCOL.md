# Adapted baselines on 900 questions: protocol (v1)

**Frozen 2026-11-10, before any new scored inference.** Instructions: `LER/GPT_Feedback/LER_900_Adapted_Baselines_Claude_Instructions.md`.
Prerequisite reconciliation: `../baseline_consolidation_nov10/`. This plan is new and specified after earlier results on cohort 2
were known. It is not a preregistration of any historical comparison, and it does not replace their correction schemes.

## 1. Population

900 unique questions, 100 per cohort × dataset cell, all drawn from the 4,500-question evaluation population (cohorts
101–103). These questions were examined in earlier studies: they are not unseen, and they are not a new held-out set.
- **Manifest:** `manifest/manifest_900.csv`, SHA-256 `7e7e5019…` (`manifest/MANIFEST_900.sha256`).
- **Generation:** `code/make_sample.py`; all 16 checks pass.

**Cohort 102 (inherited, 300).** These are the existing adapted-baseline questions, `reports/experiments/e4_cohort/*_e4.jsonl`, created 2026-09-29 by
`run_all_experiments.sh` as `head -100` of each cohort-102 file.
- `build_test_cohort.py` writes cohort files in sorted-ID order, so the selection is the 100 smallest IDs per dataset.
- The selection is outcome-independent, but it is **not random**. For MuSiQue, IDs begin with the hop count, so all 100 are 2-hop questions; the full cohort is 47% 2-hop.
- The HotpotQA and 2Wiki type mixes are close to their full cohorts.
- The sample is kept unchanged and disclosed. The 900 questions are therefore not described as a random sample.

**Cohorts 101 and 103 (new, 600).** For each dataset, 100 questions are drawn without replacement with Python 3.10.19
`random.Random(20261110).sample`.
- The IDs are taken in cohort-file (sorted) order, and a single RNG is consumed in the fixed stratum order 101 HotpotQA, 2Wiki, MuSiQue, then 103.
- Selected rows are copied byte-identical into `inputs/cohort{101,103}/`.
- No outcome, abstention, ICR availability, title match or difficulty was consulted.
- MuSiQue hop mix: 51/37/12 (2/3/4-hop) in cohort 101 and 51/28/21 in cohort 103.

## 2. Methods and canonical records

**Canonical rule.** For each method and question, the canonical record is the **earliest complete execution under a compatible finalized
implementation**. It is outcome-independent; eligibility is decided by code and configuration checks.

**Execution count.** One scored execution per method and question. No uniform repetition count was committed by the 300-question study: its baselines had 1 execution, LER and Iter-RetGen 3. Extra saved executions are a separate sensitivity analysis.

| Row | Cohort 102 (reused) | Cohorts 101, 103 |
|---|---|---|
| LER | `AV2_AV3/cohort102` (2026-10-02, `ler_v2_runner` LER_MATCHED) | `AV2_AV3/cohort101`, `/cohort103` (reused) |
| ICR-Q (matched selector) | `addexp_v1_oct28/runs/study12/exec1/cohort102` | `study12/exec1/cohort101`, `/cohort103` (reused) |
| IRCoT, Adaptive-RAG-style | `FULL_V2/e4/{ircot,adaptive_rag}` (2026-10-04) | new runs, same runner and configuration |
| Search-o1 | `FULL_V2/e4/search_o1` (2026-10-06; think = false, prefill, as pre-registered) | new run, same |
| THOR | `FULL_V2/e4/thor` (2026-10-07; the crashed first attempt is excluded) | new run, same |
| Iter-RetGen T = 1, 2, 3 | `addexp_v1_oct28/runs/study3/exec1/iterretgen` | new runs, same frozen protocol, cumulative endpoints |

**LER compatibility.** The LER records are compatible because:
- `ler_v2_runner` and the fresh `uniform_v2_runner` + `arms_v2_runner` pipeline produce identical E0, rankings, added passages and first prompts. This was verified on real runs: 2,431 trigger pairs and 1,500 backbone questions.
- Reader digest c6eb396d, with identical options.

**ICR-Q compatibility.** ICR-Q execution 1 reused exactly these initial answers, triggers, E0 and pools, with the same
GroundedReader contract: 1,800-character clip, retry, P1 admission.

**Questions without a trigger** keep the canonical initial answer.

**Sensitivity analysis, not in the table:**
- the fresh cohort-2 LER (`study3` exec1–3, F1 0.6262);
- ICR-Q on its 89 triggers (`baseline_consolidation_nov10`);
- study12 ICR exec2–3;
- Iter-RetGen exec2–3;
- the archived 2026-10-04 LER.

## 3. New runs (cohorts 101, 103)

**Scope.** Five runners × 2 cohorts, each over that cohort's 300 questions. Runners and configuration are identical to the cohort-102 manifests; this is checked at smoke time. Same Ollama process, `gemma4:latest` digest c6eb396d, options temperature 0, top-p 1, top-k 1, seed 42, `num_ctx` 32,768, `OLLAMA_NUM_PARALLEL=1`.

**Schedule (fixed, counterbalanced):**
- Cohort 101: IRCoT, Adaptive-RAG, Search-o1, Iter-RetGen, THOR.
- Cohort 103: the reverse order.

**Smoke tests.** One question per dataset on cohort-101 inputs, written to `_smoke/`. They are excluded from all analysis.

**Technical failures.** A runner exit that is not zero triggers an Ollama health check and resumption by key, up to 2 retries.
- Request errors and missing rows are logged as infrastructure failures, never as abstentions.
- Valid but unfavourable outputs are never retried.
- The table is not finalized while any method lacks records.

## 4. Scores

**Scorer.** Project EM/F1 (`score_v2.GoldV2.score`) with variant-B references (2Wiki aliases from `alias_refs.json`). All saved outputs are rescored with it.

**Estimates.** Let x be a question's F1 (or EM).
- dataset_mean[m,c,d] = mean over the 100 questions in the cell.
- cohort_macro[m,c] = mean of the 3 dataset means.
- reported mean = mean of the 3 cohort macros.
- SD = sample SD (ddof = 1) of the 3 cohort macros: descriptive variation across cohorts, not a standard error.
- Resources use the same mean ± SD across the three cohort means of per-question use.

## 5. Paired inference

**Family.** Eight primary F1 contrasts: LER minus IRCoT, Adaptive-RAG-style, Search-o1, THOR, Iter-RetGen T = 1, T = 2, T = 3, and ICR-Q.

**Bootstrap.** Joint paired bootstrap of question IDs within the 9 cohort × dataset strata, with the equally weighted macro recomputed in each replicate:
- 20,000 replicates, analysis seed 20261111;
- percentile intervals, Bonferroni 99.375% (familywise 0.05), plus unadjusted 95%.

**EM contrasts.** These are secondary: unadjusted 95% intervals only.

**Interpretation.** The intervals describe question-sampling uncertainty, conditional on the recorded outputs.

## 6. Resources

**LLM tokens.** Ollama `prompt_eval_count` + `eval_count` over all generation requests: initial reading, planning, repair and retries. Server-produced thinking output is counted.

**LLM calls.** The count of generation requests. ICR attention forward passes are not calls; their time is part of selection.

**Denominator.** Per question, end to end, over all 900. Initial reading is counted once, and repair only when triggered. Iter-RetGen costs are cumulative through t.

**Policy time.** Summed client request latency of all LLM calls, plus method-dependent ranking or selection compute:
- cross-encoder scoring (`ce_s`), including LER's conditioned scoring;
- ICR `selection_s`.

It excludes model loading, process start-up and common pool preparation. This is a **sum of phase durations, not a measured end-to-end wall clock**. Cohort-102 timings and all LER/ICR timings are historical: 2026-10-02 to 10-29. Cohort-101/103 baseline timings are new. Serving conditions differ across campaigns.

## 7. Planning estimates (from cohort-2 records; not results)

**New inference** (600 questions):

| Method | Calls | Tokens | GPU time |
|---|---:|---:|---:|
| IRCoT | ≈2,280 | 2.75 M | 2.9 h |
| Adaptive-RAG-style | ≈2,320 | 2.38 M | 2.7 h |
| Search-o1 | ≈3,190 | 4.70 M | 1.4 h |
| THOR | ≈18,610 | 23.97 M | 25.6 h |
| Iter-RetGen | ≈1,800 | 6.05 M | 2.4 h |
| **Total** | | | **≈35 h** |

**Planning precision at n = 900.** The 95% half-widths are about 0.018–0.029 F1, and the 99.375% half-widths about 0.025–0.040. These come from cohort-2 per-question differences against the fresh LER, assuming similar spread. The sample size will not be changed and no run will be stopped on significance.
