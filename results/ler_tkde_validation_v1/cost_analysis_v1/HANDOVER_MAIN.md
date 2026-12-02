# Handover: cost analysis v1 — end-to-end accuracy, tokens, time, GPU and memory of nine passage policies

**Date:** 2026-11-30.
**Prepared by:** Claude Code (Opus 5.5), for the author of LER.
**Audience:** a person or agent who must check this analysis without access to the conversation.
**Study folder (server):** `RECOVER/reports/ler_tkde_validation_v1/cost_analysis_v1/`.
**Code folder (server):** `RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1/`.
**Package:** `LER/GPT_Feedback/LER_COST_ANALYSIS_V1_2026-11-30.zip`. It contains this report, all outputs, all code, the
per-question export and `MANIFEST.sha256`.

**Status:**
- CPU only, from saved data. No model and no GPU job ran for this analysis.
- No manuscript file was changed.
- Every number in sections 7–8 and in Appendices A–F comes from a generated file. Section 0 repeats numbers from
  those files.
- `RESULTS.md` is an earlier hand-written narrative of the same analysis. **If any number in `RESULTS.md` or in
  section 0 differs from a CSV file, the CSV file is correct.**

---

## 0. Key findings (read this first)
1. **C, the conditional LER of the paper, has the highest accuracy and the highest cost.**
   - C gets F1 64.13%. U2 gets 62.71%, and Top-8 gets 61.53%.
   - C − U2 = +1.42 F1 points [95%: +0.95, +1.89].
   - C − Top-8 = +2.61 points [+1.86, +3.34].
   - C uses 3,024 tokens, 2.00 reader calls and 11.63 s from query to answer for each question.
   - U2 uses 2,138 tokens and 7.92 s, and Top-8 uses 2,544 tokens and 8.04 s.
2. **The LER selection is better than the plain ranking at the same passage budget.**
   - With 6 passages and a retry, U2 − Top-6 = +5.57 F1 points [+4.74, +6.42], with 139 fewer tokens.
   - With no retry, U1 − Top-6_1 = +5.47 points [+4.63, +6.32], with 36 fewer tokens.
3. **C has a long time tail.**
   - The median end-to-end time of C is 6.7 s, almost the same as the other policies.
   - Its p90 is 24.6 s and its p99 is 34.6 s. For U2 they are 13.9 s and 19.4 s.
   - The cause: 38.0% of C runs use 2 reads, and each read can have one retry.
4. **The reader GPU time is almost all the cost.**
   - The GPU works for 98.5–98.8% of the end-to-end time in every policy.
   - The CPU-side time is 0.07–0.15 s for each question.
   - The memory is almost the same for all policies:
     - reader model 3.18 GB;
     - cross-encoder 2.12 GB, plus less than 0.36 GB extra for the LER selection;
     - whole-GPU peak 8.4–9.1 GB of 40 GB.
5. **Penalty for answers that are not exact.**
   - With c = 1, C, U1 and U2 are equal: C − U2 = −0.43 points [−1.33, +0.49].
   - With c = 2, C is worse than U2 (−1.97 [−3.36, −0.56]) and worse than U1 (−3.08 [−4.53, −1.62]).
6. **The "whole pool for every question" policy was NOT run with this reader.**
   - Section 8 gives a cost estimate only.
   - In an earlier frame (AV2/AV3), a whole-pool repair after NOT_FOUND was more accurate than LER by 1.2–1.8 F1
     points on each cohort.

---

## 1. Purpose and requests (author, 2026-11-30)
1. **First request:** "cost analysis" of seven policies, with an end-to-end comparison. The seven policies are:
   - Top-4, Top-6, Top-8, all passages;
   - U1, U2;
   - the conditional LER repair.
   The author also asked to add other conditions that remain.
2. **Second request:** add CPU and GPU use, memory, delay and the total end-to-end time from query to final
   response, all in one place.
3. **Third request:** this handover, "with as much detail as possible so that any person or agent can validate this
   report".

**What the analysis added:**
- **The "_1" policies (Top-4_1, Top-6_1, Top-8_1).** U1 has no retry, but Top-k includes a retry. The "_1" policies
  give a fair comparison with U1.
- **Selection contrasts at the same passage budget:** U2 − Top-6/Top-8 and U1 − Top-6_1/Top-8_1.
- **The whole-pool policy for every question has no data** with this reader. This handover gives an estimate only
  (section 8).

---

## 2. Data lineage

### 2.1 Source runs (all on the same 4,500 questions)
| Source | Policies used here | Runs | Dates (UTC) | Protocol (SHA-256) | Reader calls in each run (9 runs) |
|---|---|---|---|---|---|
| CR-v1, `common_reader_v1/c10{1,2,3}_e{1,2,3}/` | Top-4, Top-6, Top-8, C (`LER` unit), and the "_1" policies (from `requests.jsonl`) | 9 | 2026-10-21 05:35 to 2026-10-25 12:06 | `PROTOCOL.md` 6df4ceb3… | 6,862–6,972 |
| CAO-v1, `conditional_vs_always_on_v1/runs/U/c10{1,2,3}_e{1,2,3}/` | U1, U2 | 9 | 2026-11-25 02:23 to 2026-11-26 08:12 | `PROTOCOL_U.md` 77571e9d… | 1,882–1,926 |

**Questions:**
- Cohorts 101, 102 and 103.
- Each cohort has 500 questions from each of HotpotQA, 2WikiMultihopQA and MuSiQue.
- The files are `reports/recover_untouched_test_v1/cohorts/seed10x/{dataset}_test500_seed10x.jsonl`.
- Both sources use the same question set in each cohort and execution (validation check 2).

**Frozen inputs:**
- The pools and the question-only ranking are frozen inputs from `AV2_AV3/cohort10x/backbone.jsonl`.
- E0 is the first 4 passages of that ranking.

### 2.2 Fixed configuration (from the run manifests; the same in both sources)
**Reader:**
- `gemma4:latest`, 8.0B, Q4_K_M, digest `c6eb396d…`.
- Ollama 0.34.2, with `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_KEEP_ALIVE=-1`.
- Options: `num_ctx` 32,768, temperature 0, top_k 1, top_p 1.0, seed 42.

**Reader contract:**
- `GroundedReader`, policy P1 (`READER_CONTRACT.md`, sha 913d82f6…).
- There is one retry, with a re-read instruction, only when the cleaned first answer is NOT_FOUND.
- P1 admission is applied. A rejected answer becomes NOT_FOUND, with no retry.
- Passages longer than 1,800 characters are cut in the prompt.

**Cross-encoder:**
- `models/hf/bge-reranker-v2-m3-complete` on CUDA.
- Batch 8 for the question ranking and 16 for the LER selection.

**LER selection:**
- Query: the question, then "Already known:", then "<title>: <first 220 characters>" for each E0 passage.
- Order of candidates: linked passages first, then by score, then by pool order.
- k = 2.

**Hardware:**
- 1 × NVIDIA A100-SXM4-40GB, driver 575.57.08.
- Intel Xeon Gold 6330 (112 threads).
- The container moved to a new host on 2026-11-11, between the two sources. The GPU model and driver are the same
  (`adapted_baselines_900_v1/logs/INFRA_EVENTS.md`).
- The decode speed is 8.00–8.06 ms for each output token in both sources (`LEVELS.csv`,
  `decode_ms_per_output_token`).

---

## 3. Policies (exact definitions)
| Policy | Definition | Retry | Source of each value |
|---|---|---|---|
| **TOP4 / TOP6 / TOP8** | One read of the first 4 / 6 / 8 passages of the question ranking. If the pool is smaller, the whole pool is read. | Yes | CR-v1 `steps.TOPk`: answer, `cost`, `displayed_passages`, `prompt_eval_s`, `eval_s`; policy time `unit_wall_s.TOPk` |
| **TOP4_1 / TOP6_1 / TOP8_1** | The first request of TOPk only. The answer is the TOPk answer if TOPk made 1 call; otherwise NOT_FOUND (the first answer was NOT_FOUND). Same rule as U1. | No | Tokens and Ollama durations from the first request id in `requests.jsonl`. Time = `unit_wall_s.TOPk` − `wall_s` of the retry request (a reconstruction) |
| **U1** | Always-on: E0 + 2 LER passages (6) for every question, in one read; first request only. The answer is U2's answer if U2 made 1 call; otherwise NOT_FOUND. | No | CAO-v1 row `U1` (tokens, calls, `policy_time_s`), and the first request in `requests.jsonl` |
| **U2** | The same 6 passages as U1, with the standard retry. | Yes | CAO-v1 row `U2` and `steps.U` |
| **C** | Conditional LER: TOP4 read first. Only if the TOP4 final answer is NOT_FOUND (model abstention or rejected answer), LER adds 2 passages, and the reader reads E0 + 2 with its own retry. Otherwise C = TOP4. | Yes, in each read | CR-v1 `LER.answer`; cost = `steps.TOP4.cost` + `steps.LER_REPAIR.cost` when triggered; time `unit_wall_s.LER` |
| **Whole pool, every question** | **Not run.** See section 8. | — | — |

**Selector equality.** The U selection is the same as the C repair selection on all 5,127 triggered
question-executions:
- the same query, ranking, link flags and added passages;
- the same prompt characters;
- a maximum score difference of 0.0.

This was checked in CAO-v1 (`conditional_vs_always_on_v1/analysis/validation.json`). It was not checked again here.

---

## 4. Metric definitions

### 4.1 Unit and aggregation
- **Unit:** one question-execution (policy p, cohort c, execution e, question q). There are 13,500 for each policy.
- **Value for each question:** the mean over the 3 executions.
- **Aggregate:** the mean over the 9 groups (cohort × dataset) of the group means. Each group has 500 questions, so
  this is the same as the mean over the 4,500 questions.
- The percentiles, the maximum, the GPU share and the decode speed use all 13,500 question-executions of a policy.

### 4.2 Accuracy
| Name | Definition |
|---|---|
| `em`, `f1` | Project scorer, variant B: the maximum `exact_match` / `token_f1` of `cessa_phase1/evaluation/metrics_answer.py` over the references. The references are the gold answer plus `answer_aliases`, and for 2Wiki also `alias_sensitivity_v1/mapping/alias_refs.json`. NOT_FOUND = 0 |
| `coverage` (answered) | 1 if the answer is not NOT_FOUND |
| `wrong_zero_f1` | Answered and F1 = 0 |
| `nonexact` | Answered and EM = 0 (= coverage − em) |
| `abstain` | 1 − coverage |
| `utility_c` | (1 + c)·em − c·coverage = exact − c·(answered but not exact), for c = 0.5, 1, 2 |
| `answer_precision_em` | em / coverage |

### 4.3 Tokens and calls
| Name | Definition |
|---|---|
| `input_tokens`, `output_tokens` | Ollama `prompt_eval_count` and `eval_count`, summed over the requests of the policy. Output tokens include the hidden reasoning of the model |
| `reader_calls` | Number of reader requests (TOPk, U2: 1–2; C: 1–4; "_1" and U1: 1) |
| `reads` | Number of distinct passage sets read (C: 2 if triggered, otherwise 1; all others: 1) |
| `retries` | `reader_calls` − `reads` |
| `ce_pairs` | Cross-encoder pairs of the LER selection (C: only when triggered; U: always). The shared question ranking adds `qrank_ce_pairs` (mean 13.314) to every policy |
| `passages_final` | Passages shown in the final read |
| `tokens_per_exact` | `total_tokens` / `em` (tokens for each exact answer) |
| `extra_tokens_per_extra_exact` | (tokens(p) − tokens(Top-4)) × 4,500 / (exact(p) − exact(Top-4)) for each run |

### 4.4 Time, GPU and CPU side (seconds for each question)
| Name | Definition |
|---|---|
| `policy_s` | The policy clock of the source run. CR-v1: from the first reader request of the unit to the final answer; for C it includes the TOP4 read, the LER selection and the repair read. CAO-v1 U2: from the start of the selection to the final answer. U1: selection + first request (the CAO-v1 reconstruction). "_1": see section 3 |
| `prep_s`, `qrank_s` | Shared question preparation and question-only ranking (cross-encoder over the whole pool). These are outside every policy clock and are the same for all policies of one source run |
| `e2e_s` | `prep_s` + `qrank_s` + `policy_s` = time from the query to the final answer. The retrieval that builds the pool and model loading are not included |
| `selection_s`, `selection_ce_s` | LER selection time and its cross-encoder part (C: only when triggered) |
| `reader_prompt_s`, `reader_gen_s` | Ollama `prompt_eval_duration` and `eval_duration`, summed over the requests |
| `gpu_s` | `qrank_ce_s` + `selection_ce_s` + `reader_prompt_s` + `reader_gen_s` |
| `other_s` (CPU side) | `e2e_s` − `gpu_s`: Python code, HTTP, parsing, admission and waits |
| `gpu_share` | Σ`gpu_s` / Σ`e2e_s`. This is the part of the time in which the GPU works for the question. **It is not the GPU use in percent** |
| `questions_per_hour_e2e` | 3,600 / `e2e_s`, for one request at a time |
| `decode_ms_per_output_token` | 1,000 × Σ`reader_gen_s` / Σ`output_tokens` (not given for U1) |

### 4.5 Memory
| Item | Source |
|---|---|
| Reader in GPU memory | Ollama `size_vram` = 3,418,252,901 bytes (`conditional_vs_always_on_v1/logs/ollama_settings.json`, recorded 2026-11-25) |
| Cross-encoder weights | torch allocation before the scoring call (`qrank_ce_mem_base`) = 2,174.07 MB, the same in all rows |
| Cross-encoder extra memory | `ce_mem_peak` − `ce_mem_base` for each call (question ranking: every row; selection: C when triggered, U always) |
| Whole-GPU memory, runner RAM, Ollama RAM | CR-v1 profiler, every 2 s (`common_reader_v1/profile/cr_c10x_ey_resources.json`, `analysis/memory.csv`). The four CR-v1 policies ran in one process pair, so these values cannot be divided by policy. They were not recorded for the U runs |
| 1 GB | 1,024 MB |

### 4.6 Paired contrasts
- **Contrast:** Δ = first policy − second policy, for each question (3-execution means).
- **Bootstrap:** stratified by the 9 cohort × dataset groups.
- **Draw stream:** 20,000 replicates; `random.Random(20261002)`, with one `randrange(n)` for each draw. For each
  replicate, the groups are in the order (101, hotpotqa), (101, 2wiki), (101, musique), (102, …), (103, …). This is the
  same draw stream as CR-v1 and CAO-v1.
- **Interval:** the 95% interval uses the `quant` rule of `common_reader_v1/analyze_common_reader.py`. Its sign is
  "positive", "negative" or "includes 0".
- **Populations:** the aggregate (9 groups) and each dataset (3 groups).
- **Contrasts:**
  - C − each of the 8 other policies;
  - U1 − Top-4_1, U1 − Top-6_1, U1 − Top-8_1;
  - U2 − Top-4, U2 − Top-6, U2 − Top-8.
- **Metrics:** 12 for each contrast, which gives 504 rows.
- **Multiplicity:** no adjustment is made. The intervals are descriptive.

---

## 5. Computation (scripts, order and commands)
Run all commands from `RECOVER/` with `/home/jovyan/anaconda3/envs/care/bin/python -I`.

| Step | Script (code folder) | Reads | Writes (study folder) | Runtime |
|---|---|---|---|---|
| 1 | `analyze_costs.py` | CR-v1 rows and requests; U rows; gold files; alias refs; published level files (for checks) | `LEVELS.csv`, `DATASET_LEVELS.csv`, `EFFICIENCY_VS_TOP4.csv`, `CONTRASTS_VS_C.csv`, `WHOLE_POOL_ESTIMATE.json`, `validation.json` | about 95 s (20,000 replicates) |
| 2 | `analyze_compute.py` | The same rows and requests; `LEVELS.csv`; `common_reader_v1/analysis/memory.csv`; `ollama_settings.json` | `COMPUTE_LEVELS.csv`, `COMPUTE_MEMORY.json`, `ALL_IN_ONE.md`, `ALL_IN_ONE.csv`, `validation_compute.json` | about 8 s |
| 3 | `export_per_question.py` | The same inputs | `export/per_question.csv` (121,500 rows), `export/references.jsonl` (4,500), `export/run_facts.json`, `export/INPUT_HASHES.sha256` (51 input files) | about 1 min |
| 4 | `recompute_from_export.py --root reports/ler_tkde_validation_v1/cost_analysis_v1` | The export and the step 1–2 outputs **only** (numpy; no project code) | `recompute_report.json` | about 1.5 min |
| 5 | `build_handover.py` | `HANDOVER_MAIN.md`, `ALL_IN_ONE.md`, the CSV/JSON outputs, one CR-v1 and one U row file (Appendix F) | `HANDOVER.md` | < 10 s |

**Deterministic outputs.** All CSV files, `ALL_IN_ONE.*`, `COMPUTE_MEMORY.json`, `WHOLE_POOL_ESTIMATE.json`, the export
files and `HANDOVER.md` are deterministic. A rerun gives the same bytes. The `validation*.json` and
`recompute_report.json` files contain a runtime field, so their bytes change.

---

## 6. Validation done

### 6.1 Server checks, step 1 (`validation.json`: 6 of 6 pass)
1. 9 × 1,500 CR-v1 rows and 9 × 1,500 U rows.
2. The same question set in each cohort and execution.
3. The same question set in all 3 executions.
4. The "_1" first-request records agree with the step records:
   - the first request has the same tokens as the step when there was no retry;
   - there are exactly 2 requests, the second of kind "retry", when there was a retry;
   - 0 differences.
5. The "_1" times are positive.
6. **Reproduction of the published values to 1e-6.**
   - F1 and EM of Top-4/6/8 and C: `common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_levels.csv`.
   - Tokens and policy time of Top-4/6/8 and C: `common_reader_v1/analysis/resources.csv`.
   - F1, tokens and policy time of U1, U2 and C: `conditional_vs_always_on_v1/analysis/RESOURCE_COMPARISON.csv`.

### 6.2 Server checks, step 2 (`validation_compute.json`: 5 of 5 pass)
1. 13,500 question-executions for each policy.
2. The policy time equals `LEVELS.csv` for every policy (difference < 1e-9).
3. GPU time ≤ end-to-end time on every question-execution.
4. One cross-encoder resident size (2,174.07 MB).
5. The question-ranking pairs are the same in the CR-v1 and U rows of every question-execution (mean 13.314).

### 6.3 Standalone recompute (`recompute_report.json`: 73 of 73 pass with 20,000 replicates)
1. **Export completeness:** 121,500 rows and 4,500 reference sets. Every policy × execution × question is present.
2. **Independent rescoring:** a verbatim copy of the project scorer rescores all 121,500 answers. There are 0
   differences in EM, F1, answered and `wrong_zero_f1`.
3. **Internal consistency:**
   - retries = calls − reads;
   - 1 ≤ reads ≤ 2, and calls ≤ 2 × reads;
   - GPU time ≤ end-to-end time;
   - U1 and Top-k_1 follow the first-request rule;
   - C = Top-4 when C made one read.
4. **Recomputation from the export alone, compared with the delivered files to 1e-9:**
   - every column of `LEVELS.csv` (9 policies);
   - `DATASET_LEVELS.csv` (27 rows);
   - `EFFICIENCY_VS_TOP4.csv` (8);
   - `COMPUTE_LEVELS.csv` (9);
   - `COMPUTE_MEMORY.json`;
   - `ALL_IN_ONE.csv` (9).
5. **All 504 contrast rows:** delta, 95% interval and sign recomputed with the same draw stream. All are equal to the
   delivered values.

### 6.4 Earlier checks that this analysis uses but did not repeat
- **CR-v1 alias rescoring:** 54,000 answers rescored independently, 0 mismatches (`common_reader_v1_alias_scoring/checks/`).
- **CAO-v1 checks:** 30/30 pass, including run integrity, frozen hashes, the selector equality on 5,127 triggers, and
  row tokens equal to the request log.
- **The C time boundary:** the C time contains the TOP4 time, the selection time and the repair read time
  (`common_reader_v1_alias_scoring/CR_V1_ALIAS_FINDINGS.md`, section 1).

---

## 7. Results (generated tables; the same text as `ALL_IN_ONE.md`)

<<ALL_IN_ONE>>

### 7.1 Key paired contrasts (from `CONTRASTS_VS_C.csv`, aggregate, 95%; all rows in Appendix E)
| Contrast | ΔF1 (points) | ΔTokens | ΔPolicy time (s) |
|---|---|---|---|
| C − Top-4 | +12.67 [+11.80, +13.54] | +1,063 [+1,025, +1,101] | +3.83 [+3.70, +3.97] |
| C − Top-6 | +6.99 [+6.16, +7.84] | +747 [+707, +788] | +3.65 [+3.50, +3.81] |
| C − Top-8 | +2.61 [+1.86, +3.34] | +480 [+439, +521] | +3.59 [+3.43, +3.75] |
| C − U1 | +3.80 [+3.25, +4.36] | +1,378 [+1,324, +1,432] | +5.43 [+5.23, +5.63] |
| C − U2 | +1.42 [+0.95, +1.89] | +886 [+845, +926] | +3.70 [+3.55, +3.86] |
| U2 − Top-6 | +5.57 [+4.74, +6.42] | −139 [−155, −122] | −0.05 [−0.11, +0.01] |
| U1 − Top-6_1 | +5.47 [+4.63, +6.32] | −36 [−40, −31] | +0.27 [+0.24, +0.29] |
| U2 − Top-8 | +1.19 [+0.45, +1.93] | −406 [−424, −388] | −0.12 [−0.18, −0.05] |
| U1 − Top-8_1 | +1.56 [+0.80, +2.31] | −299 [−305, −293] | +0.03 [+0.00, +0.06] |

The end-to-end time contrast is equal to the policy-time contrast plus the difference of the shared parts. The shared
parts are about the same in both sources: 0.17 s (Table 3).

---

## 8. "All passages" (whole pool)

### 8a. Whole pool for every question — not run
The estimate comes from `WHOLE_POOL_ESTIMATE.json`.

**Input tokens:**
- A linear fit of the CR-v1 Top-4/6/8 data (execution 1) gives input tokens for each reader call ≈ 244.99 + 124.66 ×
  passages.
- The mean pool size is HotpotQA 9.95, 2Wiki 10.00 and MuSiQue 19.99.
- Thus one call has about 1,490 / 1,490 / 2,740 input tokens, with a mean of about 1,900.
- This is a lower limit, because a whole-pool read does not cut passages at 1,800 characters.

**My assumptions (not data):**
- about 1.25 calls (the trend from Top-4 to Top-8 is 1.39, 1.33, 1.28);
- about 935 output tokens (Top-6 and Top-8 have 935).

**The estimate:**
- about 3,300 tokens and 8.0–8.5 s for each question;
- about 10 GPU hours for each execution of 4,500 questions.

The accuracy is unknown. A run needs a protocol and the approval of the author.

### 8b. Whole pool as the repair after NOT_FOUND — a different frame
**Source:** `AV2_AV3/REPORT_THREE_COHORTS.md`, sha 37a565f5…, section 2 table and section 3.
- This frame uses the earlier AV2/AV3 pipeline and the project scorer before the alias update.
- Do not compare its numbers directly with sections 7 and 7.1.

**Accuracy (LER − whole-pool repair, F1):**
- cohort 101: −0.0123 [−0.0223, −0.0023];
- cohort 102: −0.0175 [−0.0274, −0.0076];
- cohort 103: −0.0119 [−0.0212, −0.0028];
- mean: −0.0139.

**Cost:**
- On the 1,462 triggers, LER uses 2,723 total tokens and the whole pool uses 4,436 for each trigger (61%).
- LER uses 1,596 prompt tokens and the whole pool uses 3,229 (49%).
- The summed request time is 10.6 s against 11.5 s.
- A second source is `resource_accounting_nov24/outputs/four_policy_resources.md` (sha 0a72e446…), line 9–10. It gives
  F1 0.6332 against 0.6499, and 2,616 against 3,170 tokens and 10.04 against 10.52 s for each question.
- The two sources use different aggregations, so their values are slightly different.

---

## 9. Limits and required disclosures
1. **Two session periods:** C, Top-k and "_1" come from October 2026, and U1 and U2 from November 2026. The GPU model,
   driver, reader digest, Ollama version and configuration are the same. The decode speed is the same (8.00–8.06 ms
   for each output token). But they are different sessions, so the time contrasts between the two sources include
   session differences.
2. **Reconstructed times:** the "_1" time is a reconstruction (step time − wall time of the retry request), and so is
   the U1 time.
3. **C without a retry cannot be made from the saved data.** The repair ran only after the TOP4 retry.
4. **Not measured in any run:** CPU use in percent, GPU use in percent, power and energy. GPU time is the Ollama and
   cross-encoder time. It is not GPU use. The runs sent one request at a time and used less than 10 GB of the 40 GB
   GPU. Thus the throughput values are for one request at a time, not for a batched server.
5. **Not included in the end-to-end time:** the retrieval that builds the closed pool (the pools are fixed inputs) and
   model loading (warm models).
6. **Memory by policy:** this cannot be divided for the CR-v1 policies (one process pair). It was not recorded for the
   U runs, except the cross-encoder allocations.
7. **Multiplicity:** there is no adjustment over the 504 contrast rows. The pre-registered primary contrasts of CR-v1
   (C − Top-6, C − Top-8) and CAO-v1 (C − U2) are reproduced here unchanged.
8. **The whole pool for every question is not run.** Section 8a is an estimate with stated assumptions.
9. **Scope:** closed pools of 10–20 passages; one reader model; three datasets.

---

## 10. How to validate this report

### 10.1 With the ZIP only (no server; Python 3.8+ and numpy)
```bash
unzip LER_COST_ANALYSIS_V1_2026-11-30.zip && cd LER_COST_ANALYSIS_V1_2026-11-30
LC_ALL=C sha256sum -c MANIFEST.sha256             # every packaged file (expect: all OK; LC_ALL=C prints "OK" in English)
python3 code/recompute_from_export.py --root .    # expect {"all_pass": true, "n_checks": 73, "n_failed": 0, "replicates": 20000}
python3 code/recompute_from_export.py --root . --reps 200 --out /tmp/quick.json   # quick test: deltas only, about 30 s
```
The script reads only `export/` and `outputs/`. It writes `recompute_report.json`, which lists each check and any
difference.

### 10.2 On the server (full chain from the raw runs)
```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
LC_ALL=C sha256sum -c reports/ler_tkde_validation_v1/cost_analysis_v1/export/INPUT_HASHES.sha256   # 51 input files unchanged
P=/home/jovyan/anaconda3/envs/care/bin/python; C=RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1
$P -I $C/analyze_costs.py && $P -I $C/analyze_compute.py && $P -I $C/export_per_question.py
$P -I $C/recompute_from_export.py --root reports/ler_tkde_validation_v1/cost_analysis_v1
```
```bash
LC_ALL=C sha256sum -c reports/ler_tkde_validation_v1/cost_analysis_v1/MANIFEST.sha256   # server paths; outputs, export and code
```
After a rerun, all files except `validation.json`, `validation_compute.json` and `recompute_report.json` must be
byte-identical. Those three contain a runtime field. The ZIP has its own `MANIFEST.sha256`, with package paths.

### 10.3 Spot checks for a reviewer
1. **Appendix F** traces one triggered C question-execution through the saved rows and request ids. Check by `grep`
   in the `rows.jsonl` and `requests.jsonl` that it names.
2. **The C cost is TOP4 plus the repair.** For any CR-v1 row with `steps.LER_REPAIR.triggered = true`, C tokens =
   `steps.TOP4.cost` + `steps.LER_REPAIR.cost`. For untriggered rows, C = TOP4.
3. **Trigger rate:** in `per_question.csv`, the share of C rows with `reads = 2` is 38.0% (5,127 / 13,500).
4. **U1 answers:** a U1 answer is NOT_FOUND on every row where U2 made 2 calls (3,667 rows, 27.2%; see CAO-v1).
5. **Top-8 pool size:** the HotpotQA questions with fewer than 8 passages show `passages_final` < 8 (36 rows =
   12 questions × 3 runs; CR-v1 protocol section 4).

---

## 11. Files
**Study folder `cost_analysis_v1/`:**
- `HANDOVER.md` (this file, generated) and `HANDOVER_MAIN.md` (its hand-written part);
- `RESULTS.md` (hand-written narrative; the CSV files are correct where they differ);
- `ALL_IN_ONE.md` / `.csv`;
- `LEVELS.csv`, `DATASET_LEVELS.csv`, `EFFICIENCY_VS_TOP4.csv`, `CONTRASTS_VS_C.csv`, `COMPUTE_LEVELS.csv`;
- `COMPUTE_MEMORY.json`, `WHOLE_POOL_ESTIMATE.json`;
- `validation.json`, `validation_compute.json`, `recompute_report.json`;
- `export/` (`per_question.csv`, `references.jsonl`, `run_facts.json`, `INPUT_HASHES.sha256`);
- `run.log`, `recompute_run.log`.

**Code folder:**
- `analyze_costs.py`, `analyze_compute.py`, `export_per_question.py`, `recompute_from_export.py`, `build_handover.py`.

**ZIP layout:**
- `HANDOVER.md`, `MANIFEST.sha256`;
- `outputs/` (all study-folder outputs except `export/`);
- `export/`;
- `code/` (the 5 scripts).

**External reports quoted (not read by the scripts):**
- `AV2_AV3/REPORT_THREE_COHORTS.md` (sha 37a565f5…);
- `resource_accounting_nov24/outputs/four_policy_resources.md` (sha 0a72e446…);
- `READER_CONTRACT.md` (sha 913d82f6…).

## 12. Open items (decisions for the author)
1. **Whole pool for every question (section 8a):** this needs a protocol and about 10 GPU hours for each execution.
2. **A short profile run:** it measures CPU use, GPU use and energy, for example 30 questions for each policy, with
   `nvidia-smi` and process sampling. It needs GPU time and approval.
3. **Manuscript:** no text was drafted, and no LaTeX table was made.
