# Handover: adapted baselines on 900 questions

**Prepared:** 13 November 2026, by Claude on the server, for the GPT agent.

**Task.** `LER_900_Adapted_Baselines_Claude_Instructions.md` (10 November), together with its prerequisite, the
300-question reconciliation (`LER_300_ADAPTED_BASELINES_HANDOVER.md`).

**Status.** Complete and verified:
- 96/96 analysis checks pass, with 0 missing records.
- All 10 new runs pass the compatibility check.
- The export recomputes every number from the included files.

No manuscript file was edited. Nothing was committed or pushed.

**Package.** `LER_ADAPTED_BASELINES_900_2026-11-13.zip` (with a `.sha256` file). Its root holds a copy of this handover.

**Path shorthand.** `R` = `RECOVER/reports/ler_tkde_validation_v1` on the server.
- Primary study: `R/adapted_baselines_900_v1`.
- 300-question reconciliation: `R/baseline_consolidation_nov10`.

---

## 1. Decisions that shape the study

1. **Canonical record rule (author's choice, 2026-11-10).** For every method and question, the canonical record is the
   **earliest complete execution under a compatible finalized implementation**. GPT's instruction file suggests this
   rule. It is outcome-independent, and it applies to every method. Consequences:
   - **LER:** the main-study run of 2 October 2026 (`AV2_AV3`) is used for all three cohorts.
   - **Fresh LER:** the 29 October run (F1 0.6262 on cohort 2) is **not** canonical. It becomes sensitivity analysis S1 (§7).
   - **ICR-Q:** uses the Study 1/2 execution 1, which reused exactly those LER initial answers, triggers and E0. ICR-Q therefore needed no new inference.
2. **One scored execution per method and question.** The 300-question study had committed no uniform repetition count:
   its baselines had 1 execution, LER and Iter-RetGen had 3. The extension therefore uses the one-execution default
   (instruction §4). The three cohorts provide the three estimates behind the SD.
3. **The protocol was frozen before new scored inference** (`PROTOCOL.md`, 2026-11-10T01:37Z, hash-stamped). It is a newly
   specified analysis of a previously examined population. It is not a preregistration of any earlier comparison.

## 2. Population (900 questions)

**Composition.** 100 questions per cohort × dataset cell, from cohorts 101 / 102 / 103 of the 4,500-question evaluation
population.
- **Manifest:** `manifest/manifest_900.csv`, SHA-256 `7e7e50196aee55a7…`.
- **Checks:** 16/16 pass — 900 unique, nine cells of 100, disjoint cohorts.
- These questions were **examined in earlier studies**. They are not unseen, and they are not a held-out test set.

**Cohort 102 (inherited, 300): outcome-independent but NOT random.** These are the existing adapted-baseline questions (`reports/experiments/e4_cohort`). They were created on 2026-09-29 by `run_all_experiments.sh` as `head -100` of each cohort-102 file.
- `build_test_cohort.py` writes cohort files in sorted-ID order, so the sample is the **100 smallest IDs** per dataset.
- MuSiQue IDs begin with the hop count, so **all 100 cohort-102 MuSiQue questions are 2-hop**, against 47% in the full cohort.
- HotpotQA and 2Wiki IDs are hex, and their type mixes are close to the full cohort.
- As instructed, the sample is kept and disclosed. **Do not describe the 900 questions as a random sample.**

**Cohorts 101 and 103 (new, 600).** 100 questions per dataset, drawn without replacement:
- RNG: Python 3.10.19 `random.Random(20261110).sample`, consumed in the fixed stratum order 101 HotpotQA → 2Wiki → MuSiQue, then 103.
- The IDs are taken in sorted cohort-file order. No outcome, abstention, ICR availability, title match or difficulty was consulted.

**Question types (descriptive):**

| Cohort | HotpotQA bridge / comparison | 2Wiki compositional / comparison / bridge-comparison / inference | MuSiQue 2 / 3 / 4-hop |
|---|---|---|---|
| 101 | 76 / 24 | 49 / 17 / 20 / 14 | 51 / 37 / 12 |
| 102 | 78 / 22 | 41 / 25 / 24 / 10 | **100 / 0 / 0** |
| 103 | 82 / 18 | 40 / 27 / 23 / 10 | 51 / 28 / 21 |

## 3. Canonical records

| Row | Cohort 102 | Cohorts 101, 103 |
|---|---|---|
| LER | `R/AV2_AV3/cohort102` (2026-10-02; `ler_v2_runner`, LER_MATCHED), reused | `R/AV2_AV3/cohort101`, `/cohort103` (2026-10-02), reused |
| ICR-Q | `R/addexp_v1_oct28/runs/study12/exec1/cohort102` (2026-10-28), reused | `study12/exec1/cohort101`, `/cohort103` (2026-10-28 and 10-29), reused |
| IRCoT, Adaptive-RAG-style | `R/FULL_V2/e4/{ircot,adaptive_rag}` (2026-10-04), reused | **new runs** (2026-11-10 and 11-12) |
| Search-o1 | `R/FULL_V2/e4/search_o1` (2026-10-06), reused | **new runs** |
| THOR | `R/FULL_V2/e4/thor` (2026-10-07; the crashed first attempt is excluded), reused | **new runs** |
| Iter-RetGen T = 1/2/3 | `R/addexp_v1_oct28/runs/study3/exec1/iterretgen` (2026-10-29), reused | **new runs** |

**Ledger.** `outputs/reuse_ledger.csv` links every method-question record (8,100 rows) to its source file and marks the
block: inherited cohort 2, or newly sampled.

**LER implementation.** The LER implementation is the manuscript's method:
- E0 = top 4 passages by question score.
- Trigger = the initial answer is exactly `NOT_FOUND`.
- The query is the question plus a 220-character digest per E0 passage.
- Candidates are ordered link first, then by conditioned cross-encoder score, then by pool index; k = 2 are appended in order.
- The repair reader is `GroundedReader`: 1,800-character display clip, one retry after `NOT_FOUND`, P1 lexical admission.
- Model `gemma4:latest`, digest c6eb396d. Request options: temperature 0, top-p 1, top-k 1, seed 42, 32,768-token context.

The 300-question reconciliation verified on real runs that `ler_v2_runner` and the fresh `uniform_v2_runner` +
`arms_v2_runner` pipeline produce identical E0, rankings, added passages and first prompts:
- 1,500 questions for the initial reading;
- 2,431 trigger pairs for repair.

**LER triggers in the 900:** 83 / 90 / 93 for cohorts 101 / 102 / 103 (8/28/47, 10/40/40 and 11/34/48 by dataset). The figure of 89
belongs only to the fresh cohort-2 run.

**ICR-Q.** On every trigger it uses the canonical LER initial answer, trigger state, pool and E0, which was verified for every trigger.
Questions without a trigger keep the canonical initial answer.

**New runs.** Each new run uses the same runner, code hashes, configuration and request options as its cohort-102
reference (`check_compat.py`: smoke and main are ALL OK).
- Schedule: cohort 101 in the order IRCoT, Adaptive-RAG, Search-o1, Iter-RetGen, THOR; cohort 103 in reverse.
- Method-specific adaptations are unchanged:
  - Search-o1: thinking off and prefill, pre-registered after the thinking-on gate failed;
  - THOR: after 30 calls its controller returns "continue", and integration still runs;
  - Adaptive-RAG-style: a zero-shot router instead of the trained classifier;
  - Iter-RetGen: frozen 3-shot prompts, top-5, cumulative endpoints.

## 4. Scoring and statistics

**Scoring.** Project EM/F1 (`score_v2.GoldV2.score`) with variant-B references (the 2Wiki aliases in `alias_refs.json`), on all 900
questions end to end, including questions without a trigger.

**Aggregation.**
- Dataset means within each cohort → a cohort macro (mean of the three dataset means) → reported mean = mean of the three cohort macros.
- **SD** is the sample SD (ddof = 1) across the three cohort macros. It is descriptive variation, not a standard error or a CI.
- Resources use the same procedure on per-question means.

**Contrasts.** Eight F1 contrasts, each **LER minus** a row.
- Joint paired bootstrap of question IDs within the **9 cohort × dataset strata**, 20,000 replicates, seed 20261111.
- The equally weighted macro is recomputed in each replicate.
- Intervals are percentile: **Bonferroni 99.375%**, plus unadjusted 95%.
- EM contrasts are secondary, with unadjusted 95% intervals only.
- These intervals describe question-sampling uncertainty, conditional on the recorded outputs. They do not measure run-to-run variation.

## 5. Results

### Main table

Mean ± SD across the three cohorts. One scored execution per method and question.

| Method | F1 | EM | LER − method, F1 [99.375% CI] | 95% CI | LLM tokens | LLM calls | Policy time (s) |
|---|---|---|---|---|---|---|---|
| IRCoT | 0.6166 ± 0.0164 | 0.5189 ± 0.0077 | +0.0204 [−0.0046, +0.0457] | [+0.0024, +0.0386] | 4,822 ± 222 | 3.88 ± 0.10 | 18.26 ± 0.98 |
| Adaptive-RAG-style | 0.5892 ± 0.0171 | 0.4933 ± 0.0088 | +0.0478 [+0.0204, +0.0764] | [+0.0279, +0.0680] | 4,189 ± 249 | 3.93 ± 0.14 | 17.38 ± 1.08 |
| Search-o1 | 0.6090 ± 0.0179 | 0.4811 ± 0.0096 | +0.0280 [−0.0097, +0.0672] | [+0.0001, +0.0562] | 8,314 ± 469 | 5.52 ± 0.21 | 9.24 ± 0.71 |
| THOR | 0.5528 ± 0.0084 | 0.4589 ± 0.0019 | +0.0842 [+0.0439, +0.1238] | [+0.0552, +0.1129] | 41,588 ± 1,508 | 32.04 ± 0.95 | 159.92 ± 5.66 |
| Iter-RetGen T = 1 | 0.6232 ± 0.0377 | 0.5211 ± 0.0398 | +0.0138 [−0.0214, +0.0491] | [−0.0117, +0.0389] | 3,467 ± 39 | 1.00 ± 0.00 | 5.04 ± 0.29 |
| Iter-RetGen T = 2 | 0.6705 ± 0.0087 | 0.5678 ± 0.0102 | −0.0335 [−0.0685, +0.0013] | [−0.0589, −0.0089] | 6,816 ± 64 | 2.00 ± 0.00 | 9.82 ± 0.49 |
| Iter-RetGen T = 3 | 0.6530 ± 0.0128 | 0.5533 ± 0.0088 | −0.0160 [−0.0510, +0.0191] | [−0.0412, +0.0087] | 10,166 ± 80 | 3.00 ± 0.00 | 14.60 ± 0.61 |
| ICR-Q | 0.6000 ± 0.0330 | 0.5011 ± 0.0395 | +0.0370 [+0.0166, +0.0579] | [+0.0225, +0.0518] | 2,574 ± 137 | 1.81 ± 0.07 | 9.61 ± 0.48 |
| **LER** | **0.6370 ± 0.0191** | **0.5378 ± 0.0217** | — | — | **2,481 ± 109** | 1.77 ± 0.05 | 9.59 ± 0.41 |

### F1 by cohort (101 / 102 / 103)

| Method | Cohort 101 | Cohort 102 | Cohort 103 |
|---|---:|---:|---:|
| LER | .6558 | .6176 | .6375 |
| IRCoT | .6314 | .5990 | .6195 |
| Adaptive-RAG-style | .6089 | .5781 | .5805 |
| Search-o1 | .6174 | .6211 | .5884 |
| THOR | .5624 | .5492 | .5470 |
| Iter-RetGen T = 1 | .6564 | .5822 | .6311 |
| Iter-RetGen T = 2 | .6779 | .6728 | .6609 |
| Iter-RetGen T = 3 | .6673 | .6426 | .6490 |
| ICR-Q | .6380 | .5791 | .5829 |

### F1 by dataset (mean over cohorts)

| Method | HotpotQA | 2Wiki | MuSiQue |
|---|---:|---:|---:|
| LER | .7496 | .7085 | .4529 |
| IRCoT | .7274 | .6902 | .4323 |
| Adaptive-RAG-style | .6943 | .6566 | .4168 |
| Search-o1 | .7133 | .7062 | .4074 |
| THOR | .6751 | .6763 | .3071 |
| Iter-RetGen T = 1 | .7680 | .6412 | .4605 |
| Iter-RetGen T = 2 | .7965 | .7316 | .4835 |
| Iter-RetGen T = 3 | .7937 | .7062 | .4591 |
| ICR-Q | .7518 | .6149 | .4334 |

All cells are in `outputs/cells.csv`.

### EM contrasts

These are secondary: LER − method, unadjusted 95% intervals.

| Method | EM difference | 95% CI |
|---|---:|---|
| IRCoT | +0.0189 | [+0.0000, +0.0378] |
| Adaptive-RAG-style | +0.0444 | [+0.0244, +0.0644] |
| Search-o1 | +0.0567 | [+0.0256, +0.0878] |
| THOR | +0.0789 | [+0.0489, +0.1089] |
| Iter-RetGen T = 1 | +0.0167 | [−0.0111, +0.0433] |
| Iter-RetGen T = 2 | −0.0300 | [−0.0578, −0.0033] |
| Iter-RetGen T = 3 | −0.0156 | [−0.0433, +0.0111] |
| ICR-Q | +0.0367 | [+0.0222, +0.0511] |

**Answered (share with a non-`NOT_FOUND` answer):**

| Method | Answered |
|---|---:|
| Iter-RetGen (all endpoints) | 1.000 |
| THOR | 0.990 |
| Search-o1 | 0.984 |
| LER | 0.824 |
| IRCoT | 0.799 |
| ICR-Q | 0.780 |
| Adaptive-RAG-style | 0.764 |

### Interpretation

**Supported by the data:**
- **LER exceeds three methods under the 8-contrast Bonferroni intervals:** Adaptive-RAG-style, THOR and ICR-Q. ICR-Q is the matched selector, with the same trigger, initial answers, E0, budget and repair reader.
- **LER exceeds two more only at unadjusted 95%:** IRCoT and Search-o1. Their Bonferroni intervals include zero, so these are **uncertain**. The Search-o1 95% bound is +0.0001.
- **Iter-RetGen T = 2 has the highest F1.** Its unadjusted 95% interval favours it over LER, while its Bonferroni interval just includes zero (+0.0013). T = 1 and T = 3 are unresolved.
- **Cost:**
  - LER uses the **fewest LLM tokens** of any row.
  - Only Iter-RetGen T = 1 uses fewer calls.
  - LER's policy time is similar to ICR-Q and Search-o1; Iter-RetGen T = 1 is faster.

**Not supported:**
- "LER outperforms all adapted baselines."
- "LER and IRCoT, Search-o1 or Iter-RetGen are comparable." A CI that includes zero is not evidence of equivalence.
- "The 900 questions are random or unseen."
- "Time is wall-clock."
- Any CI computed against 0.6262 or 0.6104: those historical intervals do not transfer to this table.

## 6. Resources

| Measure | Definition |
|---|---|
| LLM tokens | Ollama `prompt_eval_count` + `eval_count` over every generation request per question: initial reading, planning, repair, retries. Server-produced hidden reasoning is counted. |
| LLM calls | Generation requests per question. |
| Denominator | All 900 questions, end to end. The initial reading is counted once; repair is counted only for triggers. |
| Policy time | Summed client LLM request latency + method-dependent ranking or selection compute (cross-encoder `ce_s`; LER conditioned scoring `ce_s`; ICR `selection_s` including the attention forward passes). It excludes model loading, process start-up and common pool preparation. It is a **sum of phase durations, not a measured wall clock**. |

**ICR attention forward passes** are not LLM tokens or calls. They average 796 Hugging Face tokens per question, are reported separately, and their time is part of ICR-Q's selection time.

**Like-for-like caveat.** Search-o1 ran with thinking off, so its output tokens exclude hidden reasoning. The other methods left thinking at the server default.

**Timing provenance.**

| Source | Timings |
|---|---|
| Historical | LER (10-02), ICR-Q (10-28 to 10-29), cohort-102 baselines (10-04 to 10-07), cohort-102 Iter-RetGen (10-29) |
| New | Cohort 101/103 baselines (11-10 to 11-12). THOR cohort 103 spans two hosts (§8). |

Consistent definitions do not establish identical serving conditions.

**Resources by cohort** (101 / 102 / 103):

| Method | Tokens | Time (s) |
|---|---|---|
| LER | 2,386 / 2,458 / 2,600 | 9.46 / 9.26 / 10.05 |
| ICR-Q | 2,469 / 2,524 / 2,728 | 9.37 / 9.29 / 10.17 |
| IRCoT | 4,844 / 4,590 / 5,031 | 18.55 / 17.17 / 19.06 |
| THOR | 41,876 / 39,957 / 42,931 | 161.39 / 153.68 / 164.70 |

## 7. Sensitivity analyses

### S1: fresh cohort-2 LER and fresh ICR-Q

S1 replaces only cohort 102's LER with the 29 October fresh run, and its ICR-Q with the 10 November rerun on that run's 89
triggers (`sensitivity_900.py` → `outputs/SENSITIVITY_S1.md` and `.json`).

| | LER F1 | ICR-Q F1 | LER − ICR-Q |
|---|---|---|---|
| Primary | 0.6370 ± 0.0191 | 0.6000 | +0.0370 |
| S1 | 0.6399 ± 0.0149 | 0.6038 | +0.0361 |

Every other contrast shifts by about +0.003, and **no significance classification changes**.

### Run-to-run differences in LER

Between two serving sessions, LER outputs changed:
- **Archived (10-04) vs fresh (10-29) on cohort 102:** 31/300 answers differ, F1 0.6104 vs 0.6262, despite 522/522 byte-identical prompts. The cause is not established.
- **The canonical 10-02 run on cohort 102:** 0.6176.

### The 300-question reconciliation

It used the fresh LER, 3 executions (`LER_300_ADAPTED_BASELINES_HANDOVER.md`) and remains as cohort-2 detail:
- LER 0.6262;
- ICR-Q rerun 0.5903;
- the same baseline values.

## 8. Infrastructure event

The container moved to a new host on 2026-11-11 at about 06:04 UTC. This killed the driver and the Ollama server.

**State at the kill.** THOR cohort 103 had 206/300 rows:
- all lines valid;
- no orphan requests;
- no row lost.

**Resumption** (2026-11-12 06:43 UTC, after about 24.6 h idle):
- Ollama 0.34.2 was restarted with identical settings, and the model digest is unchanged.
- The new host has the same GPU and driver: A100-SXM4-40GB, 575.57.08.
- The runs resumed by key.

THOR cohort 103 therefore spans two hosts and server processes: questions 1–206 and 207–300. No question was dropped or
rerun. Details are in `logs/INFRA_EVENTS.md`.

**GPU time.** About 37.5 h actual (cohort 101: 18.5 h; cohort 103: 19.0 h, of which THOR 13.7 h), against 35 h planned.

## 9. Relation to the external review (11 November)

The review's R4 asked for a stratified random, all-hop subset with equal repetitions in one serving environment.

**What this study addresses:**
- Cohorts 101 and 103 are random and include all hop counts.
- Every method has exactly one execution.
- The table now has 900 questions and 9 strata.

**What it does not address:**
- Cohort 102 is still the sorted-ID head.
- Serving sessions still differ across sources.
- The adapted baselines remain non-equivalent adaptations; the controlled comparison is ICR-Q (and Append two in the separate four-policy study).

## 10. Files

**Export layout:**

| Folder | Contents |
|---|---|
| `study_900/` | Protocol, freeze stamp, manifest, sampled inputs, code (`make_sample`, `run_new.sh`, `check_compat`, `analyze_900`, `sensitivity_900`, `recompute_from_export`), outputs, logs, verification report. Per new run: `baseline_rows.jsonl` or `iterretgen.jsonl`, `run_manifest.json`, `status.txt`. |
| `study_300/` | The 300-question reconciliation: record, handover, ICR-Q addendum and launcher, `consolidate.py`, outputs, and the ICR-Q rerun rows and manifests. |
| `references/` | Cohort-102 question files (`e4_cohort/*.jsonl`) and `alias_refs.json`. |
| `deps/` | `score_v2.py`, `metrics_answer.py`, `score_addexp.py` (reference copies). |
| `recompute/recompute_from_export.py` | Standard-library recomputation of every score, mean, SD and contrast, from `per_question.csv` and the question files. |

Root files: `MANIFEST.tsv` (every file: original source path, SHA-256, size) and `OMITTED.tsv`.

**Omitted** (listed with SHA-256 in `OMITTED.tsv`):
- the raw request logs of the new runs (166 MB);
- all reused raw records (AV2_AV3, `FULL_V2/e4`, Study 1/2 and Study 3), which stay on the server.

`per_question.csv` holds every canonical answer and per-question resource value. That is sufficient to recompute the table.
Request-level prompts and outputs can only be verified on the server.

**To reproduce:** from the export root, run

```
python3 recompute/recompute_from_export.py
```

It uses the standard library only, takes a few minutes for 2 × 20,000 bootstrap replicates, and must print all checks as passed.

## 11. Notes for manuscript integration (no text drafted, per the author)

**Suggested caption facts:**
- one scored execution per method and question;
- mean ± sample SD across three cohorts of 300 questions;
- accuracy = end-to-end dataset macros;
- resources = per-question means;
- highlighting marks point estimates, not significance.

**Required disclosures:**
- the cohort-102 non-random sample (MuSiQue 2-hop only);
- the previously examined population;
- different serving sessions;
- Search-o1 thinking off;
- the THOR call-budget behaviour;
- the zero-shot Adaptive-RAG router;
- time as a sum of phases;
- the infrastructure event.

**Migration.** If this table replaces the current 300-question adapted-baseline table:
- its caption, the 300-question sample description and any text citing 0.6262 or its contrasts change;
- the 300-question analysis becomes a supplement detail;
- the separate 4,500-question ICR-Q study and the four-policy study are unaffected.
