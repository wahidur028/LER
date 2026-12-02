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

Same 4,500 questions, same reader (gemma4 8B Q4_K_M by Ollama 0.34.2, one request at a time), 3 runs for each question. Values are means for each question unless the column says otherwise. Generated by `analyze_compute.py` from `LEVELS.csv` and the saved rows.

**Hardware:** 1 × NVIDIA A100-SXM4-40GB; Intel Xeon Gold 6330 (112 CPU threads). Cross-encoder bge-reranker-v2-m3 on the GPU.

### Table 1. Accuracy

| Policy | Passages in final read | F1 | EM | Answered | Wrong (F1 = 0) | Exact answers in each run (of 4,500) | Score c=1 | Score c=2 |
|---|---|---|---|---|---|---|---|---|
| Top-4 | 4.00 | 51.5% | 44.2% | 62.0% | 6.1% | 1,990 | 0.264 | 0.086 |
| Top-6 | 5.99 | 57.1% | 49.3% | 68.6% | 6.6% | 2,218 | 0.300 | 0.107 |
| Top-8 | 7.99 | 61.5% | 53.6% | 73.6% | 7.2% | 2,414 | 0.336 | 0.137 |
| Top-4, no retry | 4.00 | 49.5% | 42.7% | 59.1% | 5.3% | 1,920 | 0.262 | 0.098 |
| Top-6, no retry | 5.99 | 54.9% | 47.4% | 65.3% | 5.9% | 2,133 | 0.295 | 0.117 |
| Top-8, no retry | 7.99 | 58.8% | 51.2% | 69.6% | 6.3% | 2,304 | 0.328 | 0.143 |
| U1 | 5.99 | 60.3% | 52.7% | 71.0% | 6.0% | 2,372 | 0.344 | 0.162 |
| U2 | 5.99 | 62.7% | 54.7% | 74.5% | 6.8% | 2,461 | 0.349 | 0.151 |
| C (conditional LER) | 4.76 | 64.1% | 55.8% | 77.2% | 7.8% | 2,511 | 0.344 | 0.131 |

### Table 2. Tokens and calls

| Policy | Input tokens | Output tokens | Total tokens | Reader calls | Retries | Runs with 2 reads | Cross-encoder pairs (ranking + selection) | Tokens for each exact answer |
|---|---|---|---|---|---|---|---|---|
| Top-4 | 1,041 | 920 | 1,961 | 1.39 | 0.39 | 0.0% | 13.3 | 4,434 |
| Top-6 | 1,341 | 935 | 2,277 | 1.33 | 0.33 | 0.0% | 13.3 | 4,620 |
| Top-8 | 1,609 | 935 | 2,544 | 1.28 | 0.28 | 0.0% | 13.3 | 4,743 |
| Top-4, no retry | 732 | 656 | 1,388 | 1.00 | 0.00 | 0.0% | 13.3 | 3,254 |
| Top-6, no retry | 990 | 692 | 1,682 | 1.00 | 0.00 | 0.0% | 13.3 | 3,549 |
| Top-8, no retry | 1,231 | 714 | 1,945 | 1.00 | 0.00 | 0.0% | 13.3 | 3,799 |
| U1 | 951 | 696 | 1,646 | 1.00 | 0.00 | 0.0% | 22.6 | 3,123 |
| U2 | 1,238 | 900 | 2,138 | 1.27 | 0.27 | 0.0% | 22.6 | 3,909 |
| C (conditional LER) | 1,656 | 1,368 | 3,024 | 2.00 | 0.62 | 38.0% | 17.5 | 5,419 |

### Table 3. Time from the query to the final answer (seconds)

| Policy | Preparation | Question ranking (GPU) | LER selection (of which GPU) | Reader: prompt reading (GPU) | Reader: generation (GPU) | Other (CPU side) | **End to end** | p50 | p90 | p99 | Max |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Top-4 | 0.001 | 0.17 | 0.00 (0.00) | 0.16 | 7.36 | 0.10 | **7.79** | 6.5 | 13.1 | 18.1 | 24.1 |
| Top-6 | 0.001 | 0.17 | 0.00 (0.00) | 0.19 | 7.52 | 0.10 | **7.97** | 6.5 | 13.8 | 19.5 | 27.2 |
| Top-8 | 0.001 | 0.17 | 0.00 (0.00) | 0.23 | 7.54 | 0.10 | **8.04** | 6.5 | 14.2 | 19.8 | 28.2 |
| Top-4, no retry | 0.001 | 0.17 | 0.00 (0.00) | 0.11 | 5.25 | 0.07 | **5.60** | 5.4 | 7.6 | 10.3 | 13.9 |
| Top-6, no retry | 0.001 | 0.17 | 0.00 (0.00) | 0.13 | 5.56 | 0.07 | **5.93** | 5.7 | 8.0 | 10.9 | 16.3 |
| Top-8, no retry | 0.001 | 0.17 | 0.00 (0.00) | 0.17 | 5.76 | 0.07 | **6.17** | 5.9 | 8.3 | 11.1 | 17.1 |
| U1 | 0.001 | 0.17 | 0.19 (0.18) | 0.18 | 5.58 | 0.09 | **6.20** | 6.0 | 8.3 | 11.2 | 16.7 |
| U2 | 0.001 | 0.17 | 0.19 (0.18) | 0.23 | 7.22 | 0.12 | **7.92** | 6.5 | 13.9 | 19.4 | 28.8 |
| C (conditional LER) | 0.001 | 0.17 | 0.09 (0.09) | 0.26 | 10.96 | 0.15 | **11.63** | 6.7 | 24.6 | 34.6 | 48.7 |

### Table 4. GPU and CPU use

| Policy | GPU seconds for each question | GPU share of the end-to-end time | CPU-side seconds for each question | GPU seconds for each exact answer | End-to-end seconds for each exact answer | Questions for each hour (one GPU) |
|---|---|---|---|---|---|---|
| Top-4 | 7.69 | 98.8% | 0.10 | 17.4 | 17.6 | 462 |
| Top-6 | 7.87 | 98.8% | 0.10 | 16.0 | 16.2 | 452 |
| Top-8 | 7.94 | 98.8% | 0.10 | 14.8 | 15.0 | 448 |
| Top-4, no retry | 5.53 | 98.7% | 0.07 | 13.0 | 13.1 | 643 |
| Top-6, no retry | 5.86 | 98.8% | 0.07 | 12.4 | 12.5 | 607 |
| Top-8, no retry | 6.10 | 98.8% | 0.07 | 11.9 | 12.0 | 584 |
| U1 | 6.10 | 98.5% | 0.09 | 11.6 | 11.8 | 581 |
| U2 | 7.80 | 98.5% | 0.12 | 14.3 | 14.5 | 455 |
| C (conditional LER) | 11.48 | 98.7% | 0.15 | 20.6 | 20.8 | 310 |

### Table 5. Memory

| Item | Value | Which policies |
|---|---|---|
| Reader model in GPU memory (gemma4:latest 8.0B Q4_K_M, context 32,768 tokens) | 3.18 GB | All |
| Cross-encoder weights in GPU memory | 2.12 GB | All (question ranking) |
| Cross-encoder extra GPU memory, question ranking | mean 99 MB, max 178 MB | All |
| Cross-encoder extra GPU memory, LER selection | C: mean 228 MB, max 357 MB (5,127 calls); U: mean 187 MB, max 356 MB (13,500 calls) | C (after NOT_FOUND only), U1, U2 |
| Whole-GPU memory in use, peak (CR-v1 runs; before the run 5.2 GB) | 8.4–9.1 GB | Top-k and C (one process pair for the 4 CR-v1 policies); not recorded for the U runs |
| Runner process RAM (CPU), peak | 1.6–2.3 GB | CR-v1 runs |
| Ollama process RAM (CPU), peak | 11.5–12.4 GB | CR-v1 runs |

### Notes and limits
- **GPU time** is the sum of the cross-encoder time and the reader prompt-reading and generation times that Ollama reports. **CPU-side time** is the end-to-end time minus the GPU time: Python code, HTTP calls, answer parsing, admission and waits.
- **GPU share** is the part of the end-to-end time in which the GPU works for this question. It is not the GPU use in percent. The runs sent one request at a time (OLLAMA_NUM_PARALLEL = 1) and used less than 10 GB of the 40 GB GPU, so the questions-for-each-hour values are for one request at a time.
- **Memory units:** 1 GB = 1,024 MB. The reader size is the Ollama `size_vram` value; the other GPU values are the nvidia-smi and torch values that the runs recorded.
- **Not recorded in any run:** CPU use in percent, GPU use in percent, power and energy. A short profile run with the reader can measure them (needs approval).
- **Not included in the end-to-end time:** the retrieval that builds the passage pool (the pools are fixed inputs of these closed-pool studies) and model loading (models stay loaded).
- **Memory for each policy:** the four CR-v1 policies ran in one process pair, so the whole-GPU peak cannot be divided by policy. The only memory that changes by policy is the extra cross-encoder memory for the LER selection (C and U). The reader uses the same 32,768-token context for all policies.
- **Top-k, no retry:** the time is the step time minus the wall time of the retry request (a reconstruction). U1 time is the CAO-v1 reconstruction.
- **Runs:** CR-v1 in October and CAO-v1 in November. The GPU model and driver are the same, and the decode speed is the same (8.0 ms for each output token).
- **Whole pool for every question:** not run with this reader; see `RESULTS.md` section 8.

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

---

## Appendix A. Machine-generated levels (`LEVELS.csv`, all columns; means for each question over 4,500 questions × 3 runs)

| policy | f1 | em | coverage | exact | nonexact | wrong_zero_f1 | abstain | utility_c0.5 | utility_c1 |
|---|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.5147 | 0.4423 | 0.6202 | 0.4423 | 0.1779 | 0.0613 | 0.3798 | 0.3533 | 0.2644 |
| TOP6 | 0.5714 | 0.4928 | 0.6856 | 0.4928 | 0.1928 | 0.0664 | 0.3144 | 0.3964 | 0.3000 |
| TOP8 | 0.6153 | 0.5364 | 0.7363 | 0.5364 | 0.1999 | 0.0721 | 0.2637 | 0.4364 | 0.3364 |
| TOP4_1 | 0.4954 | 0.4266 | 0.5910 | 0.4266 | 0.1644 | 0.0533 | 0.4090 | 0.3444 | 0.2621 |
| TOP6_1 | 0.5487 | 0.4739 | 0.6526 | 0.4739 | 0.1787 | 0.0587 | 0.3474 | 0.3846 | 0.2953 |
| TOP8_1 | 0.5877 | 0.5120 | 0.6964 | 0.5120 | 0.1844 | 0.0627 | 0.3036 | 0.4198 | 0.3276 |
| U1 | 0.6033 | 0.5272 | 0.7099 | 0.5272 | 0.1827 | 0.0602 | 0.2901 | 0.4358 | 0.3444 |
| U2 | 0.6271 | 0.5469 | 0.7450 | 0.5469 | 0.1981 | 0.0684 | 0.2550 | 0.4478 | 0.3487 |
| C | 0.6413 | 0.5580 | 0.7716 | 0.5580 | 0.2136 | 0.0781 | 0.2284 | 0.4512 | 0.3444 |

| policy | utility_c2 | total_tokens | input_tokens | output_tokens | reader_calls | retries | reads | ce_pairs | passages_final |
|---|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.0864 | 1,961.1 | 1,041.1 | 920.0 | 1.3865 | 0.3865 | 1.0000 | 0.0000 | 3.9980 |
| TOP6 | 0.1072 | 2,276.6 | 1,341.2 | 935.4 | 1.3273 | 0.3273 | 1.0000 | 0.0000 | 5.9947 |
| TOP8 | 0.1365 | 2,544.1 | 1,609.4 | 934.7 | 1.2822 | 0.2822 | 1.0000 | 0.0000 | 7.9896 |
| TOP4_1 | 0.0977 | 1,388.3 | 732.0 | 656.3 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 3.9980 |
| TOP6_1 | 0.1166 | 1,681.9 | 989.5 | 692.4 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 5.9947 |
| TOP8_1 | 0.1433 | 1,945.2 | 1,231.2 | 714.0 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 7.9896 |
| U1 | 0.1617 | 1,646.3 | 950.7 | 695.6 | 1.0000 | 0.0000 | 1.0000 | 9.3160 | 5.9947 |
| U2 | 0.1506 | 2,138.0 | 1,237.6 | 900.5 | 1.2716 | 0.2716 | 1.0000 | 9.3160 | 5.9947 |
| C | 0.1309 | 3,023.9 | 1,656.0 | 1,367.8 | 1.9958 | 0.6160 | 1.3798 | 4.2163 | 4.7567 |

| policy | policy_s | exact_per_execution | wrong_zero_f1_per_execution | abstain_per_execution | answer_precision_em | two_read_share | tokens_per_exact | s_per_exact | calls_per_exact |
|---|---|---|---|---|---|---|---|---|---|
| TOP4 | 7.6214 | 1,990.3 | 276.0 | 1,709 | 0.7131 | 0.0000 | 4,433.8 | 17.23 | 3.1348 |
| TOP6 | 7.8010 | 2,217.7 | 298.7 | 1,414.7 | 0.7188 | 0.0000 | 4,619.5 | 15.83 | 2.6934 |
| TOP8 | 7.8689 | 2,413.7 | 324.7 | 1,186.7 | 0.7285 | 0.0000 | 4,743.1 | 14.67 | 2.3906 |
| TOP4_1 | 5.4330 | 1,919.7 | 240.0 | 1,840.3 | 0.7218 | 0.0000 | 3,254.3 | 12.74 | 2.3442 |
| TOP6_1 | 5.7626 | 2,132.7 | 264.3 | 1,563.3 | 0.7262 | 0.0000 | 3,548.8 | 12.16 | 2.1100 |
| TOP8_1 | 5.9973 | 2,304 | 282.0 | 1,366.3 | 0.7352 | 0.0000 | 3,799.2 | 11.71 | 1.9531 |
| U1 | 6.0280 | 2,372.3 | 271.0 | 1,305.3 | 0.7426 | 0.0000 | 3,122.9 | 11.43 | 1.8969 |
| U2 | 7.7511 | 2,461.0 | 308 | 1,147.3 | 0.7340 | 0.0000 | 3,909.5 | 14.17 | 2.3252 |
| C | 11.46 | 2,511.0 | 351.3 | 1,028.0 | 0.7232 | 0.3798 | 5,419.1 | 20.53 | 3.5767 |

| policy | f1_sd_exec | f1_by_exec | tokens_p50 | s_p50 | tokens_p90 | s_p90 | tokens_p99 | s_p99 | s_max |
|---|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.0019 | [0.5167, 0.5143, 0.513] | 1,589 | 6.3152 | 3,258.1 | 12.93 | 4,124 | 17.82 | 23.78 |
| TOP6 | 0.0006 | [0.5721, 0.5713, 0.5708] | 1,845 | 6.3588 | 3,898 | 13.63 | 4,983.1 | 19.19 | 26.86 |
| TOP8 | 0.0012 | [0.6145, 0.6166, 0.6147] | 2,109.5 | 6.3814 | 4,452.1 | 13.98 | 5,766.0 | 19.60 | 27.82 |
| TOP4_1 | 0.0009 | [0.4944, 0.4963, 0.4955] | 1,360 | 5.2129 | 1,772 | 7.3878 | 2,176.0 | 10.07 | 13.63 |
| TOP6_1 | 0.0038 | [0.5523, 0.549, 0.5447] | 1,659 | 5.5438 | 2,137 | 7.7785 | 2,627.0 | 10.70 | 15.95 |
| TOP8_1 | 0.0015 | [0.587, 0.5894, 0.5867] | 1,932 | 5.7678 | 2,491.1 | 8.0980 | 3,028.0 | 10.89 | 16.85 |
| U1 | 0.0030 | [0.6017, 0.6016, 0.6067] | 1,622 | 5.8234 | 2,092 | 8.0880 | 2,569.0 | 10.92 | 16.56 |
| U2 | 0.0025 | [0.6252, 0.6264, 0.6299] | 1,744 | 6.3474 | 3,767 | 13.65 | 4,842.1 | 19.11 | 28.61 |
| C | 0.0018 | [0.6433, 0.6398, 0.641] | 1,626 | 6.5211 | 6,598.1 | 24.34 | 8,649.0 | 34.32 | 48.44 |

| policy | decode_ms_per_output_token | questions_per_hour |
|---|---|---|
| TOP4 | 8.0025 | 472.4 |
| TOP6 | 8.0388 | 461.5 |
| TOP8 | 8.0644 | 457.5 |
| TOP4_1 | 7.9990 | 662.6 |
| TOP6_1 | 8.0348 | 624.7 |
| TOP8_1 | 8.0605 | 600.3 |
| U1 | — | 597.2 |
| U2 | 8.0198 | 464.4 |
| C | 8.0161 | 314.3 |

## Appendix B. Machine-generated levels by dataset (`DATASET_LEVELS.csv`)

| policy | dataset | f1 | em | coverage | wrong_zero_f1 | total_tokens | reader_calls | policy_s | passages_final |
|---|---|---|---|---|---|---|---|---|---|
| TOP4 | hotpotqa | 0.7107 | 0.5860 | 0.8616 | 0.0793 | 1,585.0 | 1.1400 | 6.2937 | 3.9940 |
| TOP4 | 2wiki | 0.5176 | 0.4664 | 0.5820 | 0.0342 | 1,898.4 | 1.4182 | 7.0517 | 4.0000 |
| TOP4 | musique | 0.3157 | 0.2744 | 0.4171 | 0.0704 | 2,399.8 | 1.6013 | 9.5187 | 4.0000 |
| TOP6 | hotpotqa | 0.7240 | 0.5938 | 0.8767 | 0.0776 | 1,939.4 | 1.1240 | 6.6018 | 5.9840 |
| TOP6 | 2wiki | 0.6271 | 0.5700 | 0.7027 | 0.0404 | 2,038.2 | 1.3089 | 6.8588 | 6.0000 |
| TOP6 | musique | 0.3632 | 0.3147 | 0.4776 | 0.0811 | 2,852.2 | 1.5491 | 9.9424 | 6.0000 |
| TOP8 | hotpotqa | 0.7422 | 0.6124 | 0.9000 | 0.0820 | 2,267.1 | 1.1069 | 6.7717 | 7.9687 |
| TOP8 | 2wiki | 0.7147 | 0.6560 | 0.7931 | 0.0424 | 2,102.2 | 1.2233 | 6.5945 | 8.0000 |
| TOP8 | musique | 0.3889 | 0.3407 | 0.5158 | 0.0920 | 3,262.9 | 1.5164 | 10.24 | 8.0000 |
| TOP4_1 | hotpotqa | 0.6948 | 0.5727 | 0.8364 | 0.0711 | 1,374.9 | 1.0000 | 5.4554 | 3.9940 |
| TOP4_1 | 2wiki | 0.5055 | 0.4564 | 0.5653 | 0.0307 | 1,311.6 | 1.0000 | 4.9004 | 4.0000 |
| TOP4_1 | musique | 0.2859 | 0.2507 | 0.3713 | 0.0582 | 1,478.3 | 1.0000 | 5.9433 | 4.0000 |
| TOP6_1 | hotpotqa | 0.7058 | 0.5789 | 0.8536 | 0.0738 | 1,706.9 | 1.0000 | 5.7754 | 5.9840 |
| TOP6_1 | 2wiki | 0.6107 | 0.5569 | 0.6791 | 0.0358 | 1,521.9 | 1.0000 | 5.1377 | 6.0000 |
| TOP6_1 | musique | 0.3295 | 0.2860 | 0.4251 | 0.0667 | 1,816.7 | 1.0000 | 6.3748 | 6.0000 |
| TOP8_1 | hotpotqa | 0.7184 | 0.5920 | 0.8689 | 0.0769 | 2,029.4 | 1.0000 | 6.0246 | 7.9687 |
| TOP8_1 | 2wiki | 0.6947 | 0.6382 | 0.7653 | 0.0364 | 1,680.7 | 1.0000 | 5.2957 | 8.0000 |
| TOP8_1 | musique | 0.3500 | 0.3058 | 0.4549 | 0.0747 | 2,125.5 | 1.0000 | 6.6717 | 8.0000 |
| U1 | hotpotqa | 0.7330 | 0.6084 | 0.8773 | 0.0716 | 1,666.6 | 1.0000 | 5.9580 | 5.9840 |
| U1 | 2wiki | 0.7268 | 0.6687 | 0.7984 | 0.0378 | 1,494.2 | 1.0000 | 5.3512 | 6.0000 |
| U1 | musique | 0.3502 | 0.3044 | 0.4540 | 0.0713 | 1,778.2 | 1.0000 | 6.7749 | 6.0000 |
| U2 | hotpotqa | 0.7490 | 0.6220 | 0.9016 | 0.0784 | 1,851.5 | 1.1004 | 6.6308 | 5.9840 |
| U2 | 2wiki | 0.7446 | 0.6831 | 0.8227 | 0.0420 | 1,816.6 | 1.1924 | 6.4180 | 6.0000 |
| U2 | musique | 0.3879 | 0.3356 | 0.5109 | 0.0849 | 2,746.0 | 1.5220 | 10.20 | 6.0000 |
| C | hotpotqa | 0.7618 | 0.6273 | 0.9227 | 0.0847 | 1,950.1 | 1.3478 | 7.6130 | 4.2682 |
| C | 2wiki | 0.7481 | 0.6864 | 0.8349 | 0.0498 | 2,846.0 | 2.0033 | 10.38 | 4.8360 |
| C | musique | 0.4141 | 0.3602 | 0.5571 | 0.0998 | 4,275.4 | 2.6362 | 16.37 | 5.1658 |

## Appendix C. Machine-generated efficiency against Top-4 (`EFFICIENCY_VS_TOP4.csv`)

| policy | extra_exact_per_execution_vs_TOP4 | extra_f1_points_vs_TOP4 | extra_tokens_per_question_vs_TOP4 | extra_s_per_question_vs_TOP4 | extra_tokens_per_extra_exact | extra_s_per_extra_exact | extra_tokens_per_f1_point |
|---|---|---|---|---|---|---|---|
| TOP6 | 227.3 | 5.6746 | 315.5 | 0.1796 | 6,245.5 | 3.5555 | 55.60 |
| TOP8 | 423.3 | 10.06 | 583.0 | 0.2476 | 6,197.5 | 2.6316 | 57.95 |
| TOP4_1 | -70.67 | -1.9271 | -572.8 | -2.1883 | 36,474.4 | 139.4 | 297.2 |
| TOP6_1 | 142.3 | 3.4009 | -279.2 | -1.8587 | -8,827.1 | -58.77 | -82.10 |
| TOP8_1 | 313.7 | 7.3045 | -15.86 | -1.6240 | -227.6 | -23.30 | -2.1715 |
| U1 | 382.0 | 8.8671 | -314.7 | -1.5933 | -3,707.7 | -18.77 | -35.50 |
| U2 | 470.7 | 11.25 | 177.0 | 0.1297 | 1,692.0 | 1.2404 | 15.73 |
| C | 520.7 | 12.67 | 1,062.8 | 3.8343 | 9,185.5 | 33.14 | 83.90 |

## Appendix D. Machine-generated time and GPU levels (`COMPUTE_LEVELS.csv`) and memory (`COMPUTE_MEMORY.json`)

| policy | prep_s | qrank_s | selection_s | selection_ce_s | reader_prompt_s | reader_gen_s | policy_s | e2e_s | gpu_s | other_s |
|---|---|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.1630 | 7.3620 | 7.6214 | 7.7911 | 7.6939 | 0.0972 |
| TOP6 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.1851 | 7.5192 | 7.8010 | 7.9707 | 7.8732 | 0.0975 |
| TOP8 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.2346 | 7.5378 | 7.8689 | 8.0386 | 7.9413 | 0.0974 |
| TOP4_1 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.1117 | 5.2495 | 5.4330 | 5.6028 | 5.5301 | 0.0727 |
| TOP6_1 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.1285 | 5.5629 | 5.7626 | 5.9324 | 5.8603 | 0.0720 |
| TOP8_1 | 0.0007 | 0.1690 | 0.0000 | 0.0000 | 0.1705 | 5.7556 | 5.9973 | 6.1670 | 6.0950 | 0.0720 |
| U1 | 0.0007 | 0.1686 | 0.1855 | 0.1840 | 0.1753 | 5.5763 | 6.0280 | 6.1974 | 6.1042 | 0.0932 |
| U2 | 0.0007 | 0.1686 | 0.1855 | 0.1840 | 0.2264 | 7.2214 | 7.7511 | 7.9204 | 7.8003 | 0.1201 |
| C | 0.0007 | 0.1690 | 0.0865 | 0.0858 | 0.2593 | 10.96 | 11.46 | 11.63 | 11.48 | 0.1468 |

| policy | gpu_share | e2e_p50 | e2e_p90 | e2e_p99 | e2e_max | questions_per_hour_e2e | gpu_s_per_exact | e2e_s_per_exact |
|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.9875 | 6.4815 | 13.13 | 18.08 | 24.06 | 462.1 | 17.40 | 17.62 |
| TOP6 | 0.9878 | 6.5303 | 13.84 | 19.45 | 27.19 | 451.7 | 15.98 | 16.17 |
| TOP8 | 0.9879 | 6.5462 | 14.20 | 19.84 | 28.16 | 447.8 | 14.81 | 14.99 |
| TOP4_1 | 0.9870 | 5.3800 | 7.5864 | 10.28 | 13.92 | 642.5 | 12.96 | 13.13 |
| TOP6_1 | 0.9879 | 5.7065 | 7.9728 | 10.94 | 16.29 | 606.8 | 12.37 | 12.52 |
| TOP8_1 | 0.9883 | 5.9257 | 8.3128 | 11.11 | 17.10 | 583.7 | 11.90 | 12.05 |
| U1 | 0.9850 | 5.9805 | 8.2957 | 11.18 | 16.74 | 580.9 | 11.58 | 11.76 |
| U2 | 0.9848 | 6.5033 | 13.88 | 19.42 | 28.79 | 454.5 | 14.26 | 14.48 |
| C | 0.9874 | 6.6814 | 24.58 | 34.59 | 48.72 | 309.7 | 20.57 | 20.83 |

```json
{
 "ce_resident_mb": [
  2174.06787109375
 ],
 "qrank_ce_extra_mb_mean": 99.45893211082176,
 "qrank_ce_extra_mb_max": 178.14892578125,
 "selection_ce_extra_mb": {
  "C": {
   "calls": 5127,
   "mean": 228.12649246254512,
   "max": 356.56201171875
  },
  "U": {
   "calls": 13500,
   "mean": 187.3480201099537,
   "max": 356.125
  }
 },
 "cr_device_gpu_mb_baseline": [
  5329.0,
  5333.0
 ],
 "cr_device_gpu_mb_peak": [
  8643.0,
  9341.0
 ],
 "cr_runner_rss_mb_peak": [
  1632.0078125,
  2392.1640625
 ],
 "cr_ollama_rss_mb_peak": [
  11824.03515625,
  12686.19140625
 ],
 "reader_vram_mb": 3259.899998664856,
 "reader": "gemma4:latest 8.0B Q4_K_M",
 "reader_context": 32768,
 "qrank_ce_pairs_mean": 13.314
}
```

## Appendix E. Machine-generated paired contrasts (`CONTRASTS_VS_C.csv`; Δ = first policy − second policy; 95% bootstrap interval)

### E.aggregate

| Contrast | Metric | Δ | 95% low | 95% high | Sign |
|---|---|---|---|---|---|
| C - TOP4 | f1 | +0.126676 | +0.118006 | +0.135423 | positive |
| C - TOP4 | em | +0.115704 | +0.107185 | +0.124222 | positive |
| C - TOP4 | coverage | +0.151333 | +0.142000 | +0.160667 | positive |
| C - TOP4 | wrong_zero_f1 | +0.016741 | +0.013778 | +0.019852 | positive |
| C - TOP4 | utility_c0.5 | +0.097889 | +0.089037 | +0.106889 | positive |
| C - TOP4 | utility_c1 | +0.080074 | +0.070222 | +0.090000 | positive |
| C - TOP4 | utility_c2 | +0.044444 | +0.031556 | +0.057185 | positive |
| C - TOP4 | total_tokens | +1062.799407 | +1025.306889 | +1100.730963 | positive |
| C - TOP4 | input_tokens | +614.936148 | +592.415037 | +637.568889 | positive |
| C - TOP4 | output_tokens | +447.863259 | +431.975926 | +463.929556 | positive |
| C - TOP4 | reader_calls | +0.609259 | +0.588222 | +0.630593 | positive |
| C - TOP4 | policy_s | +3.834318 | +3.698743 | +3.971193 | positive |
| C - TOP6 | f1 | +0.069930 | +0.061614 | +0.078394 | positive |
| C - TOP6 | em | +0.065185 | +0.056815 | +0.073630 | positive |
| C - TOP6 | coverage | +0.085926 | +0.077185 | +0.094741 | positive |
| C - TOP6 | wrong_zero_f1 | +0.011704 | +0.007037 | +0.016370 | positive |
| C - TOP6 | utility_c0.5 | +0.054815 | +0.045037 | +0.064519 | positive |
| C - TOP6 | utility_c1 | +0.044444 | +0.032593 | +0.056148 | positive |
| C - TOP6 | utility_c2 | +0.023704 | +0.006741 | +0.040222 | positive |
| C - TOP6 | total_tokens | +747.288074 | +707.062222 | +787.502444 | positive |
| C - TOP6 | input_tokens | +314.832296 | +291.760296 | +338.170148 | positive |
| C - TOP6 | output_tokens | +432.455778 | +414.370370 | +450.768000 | positive |
| C - TOP6 | reader_calls | +0.668444 | +0.644074 | +0.692963 | positive |
| C - TOP6 | policy_s | +3.654697 | +3.502131 | +3.808866 | positive |
| C - TOP8 | f1 | +0.026069 | +0.018558 | +0.033395 | positive |
| C - TOP8 | em | +0.021630 | +0.014000 | +0.029037 | positive |
| C - TOP8 | coverage | +0.035259 | +0.027407 | +0.042889 | positive |
| C - TOP8 | wrong_zero_f1 | +0.005926 | +0.001185 | +0.010667 | positive |
| C - TOP8 | utility_c0.5 | +0.014815 | +0.005778 | +0.023741 | positive |
| C - TOP8 | utility_c1 | +0.008000 | -0.003037 | +0.019111 | includes 0 |
| C - TOP8 | utility_c2 | -0.005630 | -0.021704 | +0.010519 | includes 0 |
| C - TOP8 | total_tokens | +479.778741 | +438.795407 | +520.971185 | positive |
| C - TOP8 | input_tokens | +46.660593 | +22.923630 | +70.566000 | positive |
| C - TOP8 | output_tokens | +433.118148 | +414.186519 | +452.073333 | positive |
| C - TOP8 | reader_calls | +0.713556 | +0.687852 | +0.739778 | positive |
| C - TOP8 | policy_s | +3.586751 | +3.427876 | +3.745979 | positive |
| C - TOP4_1 | f1 | +0.145948 | +0.136710 | +0.155084 | positive |
| C - TOP4_1 | em | +0.131407 | +0.122444 | +0.140370 | positive |
| C - TOP4_1 | coverage | +0.180519 | +0.170519 | +0.190519 | positive |
| C - TOP4_1 | wrong_zero_f1 | +0.024741 | +0.021185 | +0.028444 | positive |
| C - TOP4_1 | utility_c0.5 | +0.106852 | +0.097333 | +0.116407 | positive |
| C - TOP4_1 | utility_c1 | +0.082296 | +0.071630 | +0.092963 | positive |
| C - TOP4_1 | utility_c2 | +0.033185 | +0.018889 | +0.047259 | positive |
| C - TOP4_1 | total_tokens | +1635.582148 | +1581.199704 | +1690.504148 | positive |
| C - TOP4_1 | input_tokens | +924.033333 | +891.971111 | +956.224370 | positive |
| C - TOP4_1 | output_tokens | +711.548815 | +687.917852 | +735.557111 | positive |
| C - TOP4_1 | reader_calls | +0.995778 | +0.963333 | +1.028593 | positive |
| C - TOP4_1 | policy_s | +6.022644 | +5.823209 | +6.224968 | positive |
| C - TOP6_1 | f1 | +0.092668 | +0.084055 | +0.101442 | positive |
| C - TOP6_1 | em | +0.084074 | +0.075481 | +0.092815 | positive |
| C - TOP6_1 | coverage | +0.118963 | +0.109852 | +0.128296 | positive |
| C - TOP6_1 | wrong_zero_f1 | +0.019333 | +0.014667 | +0.024000 | positive |
| C - TOP6_1 | utility_c0.5 | +0.066630 | +0.056741 | +0.076704 | positive |
| C - TOP6_1 | utility_c1 | +0.049185 | +0.037185 | +0.061111 | positive |
| C - TOP6_1 | utility_c2 | +0.014296 | -0.002815 | +0.031333 | includes 0 |
| C - TOP6_1 | total_tokens | +1341.998000 | +1287.816963 | +1396.751037 | positive |
| C - TOP6_1 | input_tokens | +666.532444 | +634.648741 | +698.583778 | positive |
| C - TOP6_1 | output_tokens | +675.465556 | +651.808593 | +699.510889 | positive |
| C - TOP6_1 | reader_calls | +0.995778 | +0.963333 | +1.028593 | positive |
| C - TOP6_1 | policy_s | +5.693041 | +5.493561 | +5.895768 | positive |
| C - TOP8_1 | f1 | +0.053631 | +0.045643 | +0.061506 | positive |
| C - TOP8_1 | em | +0.046000 | +0.038000 | +0.053926 | positive |
| C - TOP8_1 | coverage | +0.075185 | +0.066593 | +0.083481 | positive |
| C - TOP8_1 | wrong_zero_f1 | +0.015407 | +0.010593 | +0.020222 | positive |
| C - TOP8_1 | utility_c0.5 | +0.031407 | +0.022037 | +0.040741 | positive |
| C - TOP8_1 | utility_c1 | +0.016815 | +0.005333 | +0.028296 | positive |
| C - TOP8_1 | utility_c2 | -0.012370 | -0.028889 | +0.004074 | includes 0 |
| C - TOP8_1 | total_tokens | +1078.660889 | +1024.762889 | +1133.092074 | positive |
| C - TOP8_1 | input_tokens | +424.893778 | +393.108815 | +456.823926 | positive |
| C - TOP8_1 | output_tokens | +653.767111 | +630.255778 | +677.563333 | positive |
| C - TOP8_1 | reader_calls | +0.995778 | +0.963333 | +1.028593 | positive |
| C - TOP8_1 | policy_s | +5.458353 | +5.260989 | +5.658296 | positive |
| C - U1 | f1 | +0.038006 | +0.032469 | +0.043575 | positive |
| C - U1 | em | +0.030815 | +0.025111 | +0.036667 | positive |
| C - U1 | coverage | +0.061630 | +0.055704 | +0.067556 | positive |
| C - U1 | wrong_zero_f1 | +0.017852 | +0.013481 | +0.022296 | positive |
| C - U1 | utility_c0.5 | +0.015407 | +0.008037 | +0.022778 | positive |
| C - U1 | utility_c1 | +0.000000 | -0.009556 | +0.009556 | includes 0 |
| C - U1 | utility_c2 | -0.030815 | -0.045333 | -0.016222 | negative |
| C - U1 | total_tokens | +1377.538074 | +1323.840000 | +1431.859852 | positive |
| C - U1 | input_tokens | +705.347778 | +673.738741 | +736.914667 | positive |
| C - U1 | output_tokens | +672.190296 | +648.780000 | +695.999630 | positive |
| C - U1 | reader_calls | +0.995778 | +0.963333 | +1.028593 | positive |
| C - U1 | policy_s | +5.427642 | +5.230272 | +5.628748 | positive |
| C - U2 | f1 | +0.014199 | +0.009511 | +0.018936 | positive |
| C - U2 | em | +0.011111 | +0.006148 | +0.016222 | positive |
| C - U2 | coverage | +0.026519 | +0.021852 | +0.031185 | positive |
| C - U2 | wrong_zero_f1 | +0.009630 | +0.005481 | +0.013852 | positive |
| C - U2 | utility_c0.5 | +0.003407 | -0.003407 | +0.010259 | includes 0 |
| C - U2 | utility_c1 | -0.004296 | -0.013333 | +0.004889 | includes 0 |
| C - U2 | utility_c2 | -0.019704 | -0.033556 | -0.005630 | negative |
| C - U2 | total_tokens | +885.824889 | +845.153037 | +926.372593 | positive |
| C - U2 | input_tokens | +418.461111 | +395.127185 | +441.625111 | positive |
| C - U2 | output_tokens | +467.363778 | +449.122519 | +485.763630 | positive |
| C - U2 | reader_calls | +0.724148 | +0.699037 | +0.749556 | positive |
| C - U2 | policy_s | +3.704578 | +3.550650 | +3.860133 | positive |
| U1 - TOP4_1 | f1 | +0.107942 | +0.098109 | +0.117691 | positive |
| U1 - TOP4_1 | em | +0.100593 | +0.090815 | +0.110296 | positive |
| U1 - TOP4_1 | coverage | +0.118889 | +0.108593 | +0.129185 | positive |
| U1 - TOP4_1 | wrong_zero_f1 | +0.006889 | +0.002519 | +0.011333 | positive |
| U1 - TOP4_1 | utility_c0.5 | +0.091444 | +0.080556 | +0.102222 | positive |
| U1 - TOP4_1 | utility_c1 | +0.082296 | +0.069704 | +0.094667 | positive |
| U1 - TOP4_1 | utility_c2 | +0.064000 | +0.046741 | +0.081111 | positive |
| U1 - TOP4_1 | total_tokens | +258.044074 | +253.028370 | +263.087111 | positive |
| U1 - TOP4_1 | input_tokens | +218.685556 | +215.609556 | +221.847333 | positive |
| U1 - TOP4_1 | output_tokens | +39.358519 | +35.732444 | +43.031407 | positive |
| U1 - TOP4_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP4_1 | policy_s | +0.595002 | +0.565325 | +0.624865 | positive |
| U1 - TOP6_1 | f1 | +0.054662 | +0.046309 | +0.063151 | positive |
| U1 - TOP6_1 | em | +0.053259 | +0.044963 | +0.061556 | positive |
| U1 - TOP6_1 | coverage | +0.057333 | +0.048593 | +0.066222 | positive |
| U1 - TOP6_1 | wrong_zero_f1 | +0.001481 | -0.002667 | +0.005630 | includes 0 |
| U1 - TOP6_1 | utility_c0.5 | +0.051222 | +0.041926 | +0.060444 | positive |
| U1 - TOP6_1 | utility_c1 | +0.049185 | +0.038148 | +0.060000 | positive |
| U1 - TOP6_1 | utility_c2 | +0.045111 | +0.029630 | +0.060296 | positive |
| U1 - TOP6_1 | total_tokens | -35.540074 | -40.290148 | -30.705111 | negative |
| U1 - TOP6_1 | input_tokens | -38.815333 | -42.038667 | -35.576444 | negative |
| U1 - TOP6_1 | output_tokens | +3.275259 | -0.091481 | +6.706444 | includes 0 |
| U1 - TOP6_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP6_1 | policy_s | +0.265398 | +0.237801 | +0.293358 | positive |
| U1 - TOP8_1 | f1 | +0.015626 | +0.008028 | +0.023132 | positive |
| U1 - TOP8_1 | em | +0.015185 | +0.007556 | +0.022667 | positive |
| U1 - TOP8_1 | coverage | +0.013556 | +0.005481 | +0.021556 | positive |
| U1 - TOP8_1 | wrong_zero_f1 | -0.002444 | -0.006889 | +0.001852 | includes 0 |
| U1 - TOP8_1 | utility_c0.5 | +0.016000 | +0.007222 | +0.024741 | positive |
| U1 - TOP8_1 | utility_c1 | +0.016815 | +0.006222 | +0.027407 | positive |
| U1 - TOP8_1 | utility_c2 | +0.018444 | +0.003407 | +0.033704 | positive |
| U1 - TOP8_1 | total_tokens | -298.877185 | -304.568889 | -293.079926 | negative |
| U1 - TOP8_1 | input_tokens | -280.454000 | -284.968222 | -276.051556 | negative |
| U1 - TOP8_1 | output_tokens | -18.423185 | -21.986741 | -14.870296 | negative |
| U1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP8_1 | policy_s | +0.030710 | +0.001187 | +0.059826 | positive |
| U2 - TOP4 | f1 | +0.112477 | +0.102825 | +0.122073 | positive |
| U2 - TOP4 | em | +0.104593 | +0.094963 | +0.114222 | positive |
| U2 - TOP4 | coverage | +0.124815 | +0.114667 | +0.135037 | positive |
| U2 - TOP4 | wrong_zero_f1 | +0.007111 | +0.002444 | +0.011852 | positive |
| U2 - TOP4 | utility_c0.5 | +0.094481 | +0.083519 | +0.105222 | positive |
| U2 - TOP4 | utility_c1 | +0.084370 | +0.071407 | +0.097111 | positive |
| U2 - TOP4 | utility_c2 | +0.064148 | +0.046148 | +0.081926 | positive |
| U2 - TOP4 | total_tokens | +176.974519 | +159.840444 | +194.387037 | positive |
| U2 - TOP4 | input_tokens | +196.475037 | +186.542519 | +206.399704 | positive |
| U2 - TOP4 | output_tokens | -19.500519 | -27.904222 | -10.921778 | negative |
| U2 - TOP4 | reader_calls | -0.114889 | -0.125185 | -0.104593 | negative |
| U2 - TOP4 | policy_s | +0.129740 | +0.060053 | +0.201291 | positive |
| U2 - TOP6 | f1 | +0.055731 | +0.047351 | +0.064235 | positive |
| U2 - TOP6 | em | +0.054074 | +0.045852 | +0.062519 | positive |
| U2 - TOP6 | coverage | +0.059407 | +0.050519 | +0.068296 | positive |
| U2 - TOP6 | wrong_zero_f1 | +0.002074 | -0.002370 | +0.006593 | includes 0 |
| U2 - TOP6 | utility_c0.5 | +0.051407 | +0.042037 | +0.060926 | positive |
| U2 - TOP6 | utility_c1 | +0.048741 | +0.037481 | +0.059926 | positive |
| U2 - TOP6 | utility_c2 | +0.043407 | +0.027333 | +0.059111 | positive |
| U2 - TOP6 | total_tokens | -138.536815 | -155.261704 | -121.795630 | negative |
| U2 - TOP6 | input_tokens | -103.628815 | -113.927111 | -93.519481 | negative |
| U2 - TOP6 | output_tokens | -34.908000 | -42.656444 | -27.199556 | negative |
| U2 - TOP6 | reader_calls | -0.055704 | -0.064667 | -0.046889 | negative |
| U2 - TOP6 | policy_s | -0.049881 | -0.114765 | +0.014472 | includes 0 |
| U2 - TOP8 | f1 | +0.011870 | +0.004518 | +0.019252 | positive |
| U2 - TOP8 | em | +0.010519 | +0.003111 | +0.018000 | positive |
| U2 - TOP8 | coverage | +0.008741 | +0.000889 | +0.016519 | positive |
| U2 - TOP8 | wrong_zero_f1 | -0.003704 | -0.008370 | +0.000889 | includes 0 |
| U2 - TOP8 | utility_c0.5 | +0.011407 | +0.002593 | +0.020259 | positive |
| U2 - TOP8 | utility_c1 | +0.012296 | +0.001259 | +0.023185 | positive |
| U2 - TOP8 | utility_c2 | +0.014074 | -0.001926 | +0.029852 | includes 0 |
| U2 - TOP8 | total_tokens | -406.046148 | -424.014148 | -388.082667 | negative |
| U2 - TOP8 | input_tokens | -371.800519 | -383.575556 | -359.929111 | negative |
| U2 - TOP8 | output_tokens | -34.245630 | -41.998296 | -26.454593 | negative |
| U2 - TOP8 | reader_calls | -0.010593 | -0.018667 | -0.002444 | negative |
| U2 - TOP8 | policy_s | -0.117827 | -0.182233 | -0.052901 | negative |

### E.dataset_hotpotqa

| Contrast | Metric | Δ | 95% low | 95% high | Sign |
|---|---|---|---|---|---|
| C - TOP4 | f1 | +0.051085 | +0.041467 | +0.061098 | positive |
| C - TOP4 | em | +0.041333 | +0.032444 | +0.050667 | positive |
| C - TOP4 | coverage | +0.061111 | +0.050444 | +0.072444 | positive |
| C - TOP4 | wrong_zero_f1 | +0.005333 | +0.002889 | +0.008444 | positive |
| C - TOP4 | utility_c0.5 | +0.031444 | +0.021889 | +0.041444 | positive |
| C - TOP4 | utility_c1 | +0.021556 | +0.010444 | +0.032889 | positive |
| C - TOP4 | utility_c2 | +0.001778 | -0.014000 | +0.017111 | includes 0 |
| C - TOP4 | total_tokens | +365.084000 | +318.752889 | +413.038444 | positive |
| C - TOP4 | input_tokens | +209.288222 | +182.188222 | +237.252222 | positive |
| C - TOP4 | output_tokens | +155.795778 | +135.997111 | +176.435111 | positive |
| C - TOP4 | reader_calls | +0.207778 | +0.181778 | +0.234667 | positive |
| C - TOP4 | policy_s | +1.319348 | +1.151968 | +1.493911 | positive |
| C - TOP6 | f1 | +0.037807 | +0.027304 | +0.048540 | positive |
| C - TOP6 | em | +0.033556 | +0.022444 | +0.044889 | positive |
| C - TOP6 | coverage | +0.046000 | +0.036000 | +0.056444 | positive |
| C - TOP6 | wrong_zero_f1 | +0.007111 | +0.000000 | +0.014222 | positive |
| C - TOP6 | utility_c0.5 | +0.027333 | +0.013000 | +0.041778 | positive |
| C - TOP6 | utility_c1 | +0.021111 | +0.002667 | +0.039556 | positive |
| C - TOP6 | utility_c2 | +0.008667 | -0.018667 | +0.036000 | includes 0 |
| C - TOP6 | total_tokens | +10.779111 | -39.660667 | +61.761111 | includes 0 |
| C - TOP6 | input_tokens | -112.637556 | -140.877556 | -84.170222 | negative |
| C - TOP6 | output_tokens | +123.416667 | +100.215778 | +146.853556 | positive |
| C - TOP6 | reader_calls | +0.223778 | +0.193111 | +0.254889 | positive |
| C - TOP6 | policy_s | +1.011267 | +0.817452 | +1.206365 | positive |
| C - TOP8 | f1 | +0.019582 | +0.009658 | +0.029925 | positive |
| C - TOP8 | em | +0.014889 | +0.004000 | +0.025778 | positive |
| C - TOP8 | coverage | +0.022667 | +0.013778 | +0.031778 | positive |
| C - TOP8 | wrong_zero_f1 | +0.002667 | -0.005111 | +0.010444 | includes 0 |
| C - TOP8 | utility_c0.5 | +0.011000 | -0.003111 | +0.025444 | includes 0 |
| C - TOP8 | utility_c1 | +0.007111 | -0.011111 | +0.025556 | includes 0 |
| C - TOP8 | utility_c2 | -0.000667 | -0.027556 | +0.026667 | includes 0 |
| C - TOP8 | total_tokens | -316.996000 | -370.406667 | -263.376000 | negative |
| C - TOP8 | input_tokens | -428.519556 | -458.816667 | -398.112000 | negative |
| C - TOP8 | output_tokens | +111.523556 | +86.731333 | +136.753778 | positive |
| C - TOP8 | reader_calls | +0.240889 | +0.208000 | +0.274444 | positive |
| C - TOP8 | policy_s | +0.841325 | +0.635129 | +1.051703 | positive |
| C - TOP4_1 | f1 | +0.066990 | +0.056295 | +0.078198 | positive |
| C - TOP4_1 | em | +0.054667 | +0.044667 | +0.065111 | positive |
| C - TOP4_1 | coverage | +0.086222 | +0.073778 | +0.099111 | positive |
| C - TOP4_1 | wrong_zero_f1 | +0.013556 | +0.009333 | +0.018222 | positive |
| C - TOP4_1 | utility_c0.5 | +0.038889 | +0.028111 | +0.050000 | positive |
| C - TOP4_1 | utility_c1 | +0.023111 | +0.010444 | +0.035778 | positive |
| C - TOP4_1 | utility_c2 | -0.008444 | -0.026444 | +0.009111 | includes 0 |
| C - TOP4_1 | total_tokens | +575.228889 | +506.951778 | +646.565111 | positive |
| C - TOP4_1 | input_tokens | +318.141111 | +279.216889 | +358.051556 | positive |
| C - TOP4_1 | output_tokens | +257.087778 | +226.897333 | +288.778667 | positive |
| C - TOP4_1 | reader_calls | +0.347778 | +0.306889 | +0.390000 | positive |
| C - TOP4_1 | policy_s | +2.157652 | +1.904686 | +2.424115 | positive |
| C - TOP6_1 | f1 | +0.056011 | +0.044385 | +0.067958 | positive |
| C - TOP6_1 | em | +0.048444 | +0.036444 | +0.060667 | positive |
| C - TOP6_1 | coverage | +0.069111 | +0.057556 | +0.081111 | positive |
| C - TOP6_1 | wrong_zero_f1 | +0.010889 | +0.003556 | +0.018222 | positive |
| C - TOP6_1 | utility_c0.5 | +0.038111 | +0.023000 | +0.053333 | positive |
| C - TOP6_1 | utility_c1 | +0.027778 | +0.008667 | +0.046889 | positive |
| C - TOP6_1 | utility_c2 | +0.007111 | -0.021111 | +0.035111 | includes 0 |
| C - TOP6_1 | total_tokens | +243.196889 | +174.907333 | +314.110222 | positive |
| C - TOP6_1 | input_tokens | +21.021111 | -17.883778 | +60.746889 | includes 0 |
| C - TOP6_1 | output_tokens | +222.175778 | +191.286000 | +254.352667 | positive |
| C - TOP6_1 | reader_calls | +0.347778 | +0.306889 | +0.390000 | positive |
| C - TOP6_1 | policy_s | +1.837654 | +1.579157 | +2.106842 | positive |
| C - TOP8_1 | f1 | +0.043358 | +0.032172 | +0.054746 | positive |
| C - TOP8_1 | em | +0.035333 | +0.023778 | +0.047111 | positive |
| C - TOP8_1 | coverage | +0.053778 | +0.043111 | +0.064667 | positive |
| C - TOP8_1 | wrong_zero_f1 | +0.007778 | -0.000222 | +0.016000 | includes 0 |
| C - TOP8_1 | utility_c0.5 | +0.026111 | +0.011222 | +0.041222 | positive |
| C - TOP8_1 | utility_c1 | +0.016889 | -0.002000 | +0.036000 | includes 0 |
| C - TOP8_1 | utility_c2 | -0.001556 | -0.029333 | +0.026222 | includes 0 |
| C - TOP8_1 | total_tokens | -79.274000 | -148.416667 | -7.762667 | negative |
| C - TOP8_1 | input_tokens | -278.866889 | -318.572222 | -238.440222 | negative |
| C - TOP8_1 | output_tokens | +199.592889 | +168.784222 | +231.719111 | positive |
| C - TOP8_1 | reader_calls | +0.347778 | +0.306889 | +0.390000 | positive |
| C - TOP8_1 | policy_s | +1.588480 | +1.331365 | +1.857193 | positive |
| C - U1 | f1 | +0.028769 | +0.019648 | +0.038338 | positive |
| C - U1 | em | +0.018889 | +0.008889 | +0.029111 | positive |
| C - U1 | coverage | +0.045333 | +0.037111 | +0.054000 | positive |
| C - U1 | wrong_zero_f1 | +0.013111 | +0.005556 | +0.020667 | positive |
| C - U1 | utility_c0.5 | +0.005667 | -0.007889 | +0.019444 | includes 0 |
| C - U1 | utility_c1 | -0.007556 | -0.025111 | +0.010222 | includes 0 |
| C - U1 | utility_c2 | -0.034000 | -0.060444 | -0.007333 | negative |
| C - U1 | total_tokens | +283.553778 | +214.998222 | +354.725111 | positive |
| C - U1 | input_tokens | +60.217778 | +21.327556 | +100.095778 | positive |
| C - U1 | output_tokens | +223.336000 | +192.310222 | +255.345778 | positive |
| C - U1 | reader_calls | +0.347778 | +0.306889 | +0.390000 | positive |
| C - U1 | policy_s | +1.655081 | +1.395205 | +1.924159 | positive |
| C - U2 | f1 | +0.012837 | +0.004884 | +0.021081 | positive |
| C - U2 | em | +0.005333 | -0.003778 | +0.014667 | includes 0 |
| C - U2 | coverage | +0.021111 | +0.015111 | +0.027333 | positive |
| C - U2 | wrong_zero_f1 | +0.006222 | -0.001111 | +0.013333 | includes 0 |
| C - U2 | utility_c0.5 | -0.002556 | -0.015444 | +0.010556 | includes 0 |
| C - U2 | utility_c1 | -0.010444 | -0.027556 | +0.006667 | includes 0 |
| C - U2 | utility_c2 | -0.026222 | -0.051778 | -0.000444 | negative |
| C - U2 | total_tokens | +98.673778 | +46.580222 | +150.938222 | positive |
| C - U2 | input_tokens | -44.289778 | -73.525111 | -15.111333 | negative |
| C - U2 | output_tokens | +142.963556 | +119.171778 | +167.242222 | positive |
| C - U2 | reader_calls | +0.247333 | +0.215778 | +0.279556 | positive |
| C - U2 | policy_s | +0.982231 | +0.783504 | +1.185725 | positive |
| U1 - TOP4_1 | f1 | +0.038222 | +0.025873 | +0.050907 | positive |
| U1 - TOP4_1 | em | +0.035778 | +0.023111 | +0.048667 | positive |
| U1 - TOP4_1 | coverage | +0.040889 | +0.028444 | +0.054000 | positive |
| U1 - TOP4_1 | wrong_zero_f1 | +0.000444 | -0.006444 | +0.007333 | includes 0 |
| U1 - TOP4_1 | utility_c0.5 | +0.033222 | +0.017778 | +0.048667 | positive |
| U1 - TOP4_1 | utility_c1 | +0.030667 | +0.011556 | +0.049778 | positive |
| U1 - TOP4_1 | utility_c2 | +0.025556 | -0.002444 | +0.053333 | includes 0 |
| U1 - TOP4_1 | total_tokens | +291.675111 | +284.496000 | +298.813111 | positive |
| U1 - TOP4_1 | input_tokens | +257.923333 | +253.093333 | +262.773333 | positive |
| U1 - TOP4_1 | output_tokens | +33.751778 | +28.508000 | +38.976444 | positive |
| U1 - TOP4_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP4_1 | policy_s | +0.502571 | +0.459724 | +0.544741 | positive |
| U1 - TOP6_1 | f1 | +0.027243 | +0.016967 | +0.037860 | positive |
| U1 - TOP6_1 | em | +0.029556 | +0.019111 | +0.040000 | positive |
| U1 - TOP6_1 | coverage | +0.023778 | +0.013556 | +0.034222 | positive |
| U1 - TOP6_1 | wrong_zero_f1 | -0.002222 | -0.009111 | +0.004444 | includes 0 |
| U1 - TOP6_1 | utility_c0.5 | +0.032444 | +0.019444 | +0.045889 | positive |
| U1 - TOP6_1 | utility_c1 | +0.035333 | +0.018667 | +0.052444 | positive |
| U1 - TOP6_1 | utility_c2 | +0.041111 | +0.016222 | +0.066444 | positive |
| U1 - TOP6_1 | total_tokens | -40.356889 | -47.494667 | -33.236444 | negative |
| U1 - TOP6_1 | input_tokens | -39.196667 | -44.344000 | -34.046667 | negative |
| U1 - TOP6_1 | output_tokens | -1.160222 | -6.105556 | +3.670222 | includes 0 |
| U1 - TOP6_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP6_1 | policy_s | +0.182574 | +0.142109 | +0.222303 | positive |
| U1 - TOP8_1 | f1 | +0.014589 | +0.004353 | +0.024994 | positive |
| U1 - TOP8_1 | em | +0.016444 | +0.005778 | +0.027333 | positive |
| U1 - TOP8_1 | coverage | +0.008444 | -0.001111 | +0.018222 | includes 0 |
| U1 - TOP8_1 | wrong_zero_f1 | -0.005333 | -0.013111 | +0.002444 | includes 0 |
| U1 - TOP8_1 | utility_c0.5 | +0.020444 | +0.006556 | +0.034556 | positive |
| U1 - TOP8_1 | utility_c1 | +0.024444 | +0.006667 | +0.042444 | positive |
| U1 - TOP8_1 | utility_c2 | +0.032444 | +0.006222 | +0.058667 | positive |
| U1 - TOP8_1 | total_tokens | -362.827778 | -372.055111 | -353.575556 | negative |
| U1 - TOP8_1 | input_tokens | -339.084667 | -346.707333 | -331.593333 | negative |
| U1 - TOP8_1 | output_tokens | -23.743111 | -29.115333 | -18.381778 | negative |
| U1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP8_1 | policy_s | -0.066601 | -0.110833 | -0.022527 | negative |
| U2 - TOP4 | f1 | +0.038248 | +0.026228 | +0.050545 | positive |
| U2 - TOP4 | em | +0.036000 | +0.023556 | +0.048444 | positive |
| U2 - TOP4 | coverage | +0.040000 | +0.028444 | +0.052000 | positive |
| U2 - TOP4 | wrong_zero_f1 | -0.000889 | -0.008222 | +0.006667 | includes 0 |
| U2 - TOP4 | utility_c0.5 | +0.034000 | +0.018444 | +0.049444 | positive |
| U2 - TOP4 | utility_c1 | +0.032000 | +0.012222 | +0.051556 | positive |
| U2 - TOP4 | utility_c2 | +0.028000 | -0.001111 | +0.056667 | includes 0 |
| U2 - TOP4 | total_tokens | +266.410222 | +244.247778 | +288.120667 | positive |
| U2 - TOP4 | input_tokens | +253.578000 | +240.816667 | +266.201333 | positive |
| U2 - TOP4 | output_tokens | +12.832222 | +1.730222 | +23.884000 | positive |
| U2 - TOP4 | reader_calls | -0.039556 | -0.052444 | -0.027111 | negative |
| U2 - TOP4 | policy_s | +0.337116 | +0.245740 | +0.428237 | positive |
| U2 - TOP6 | f1 | +0.024970 | +0.015107 | +0.035172 | positive |
| U2 - TOP6 | em | +0.028222 | +0.018222 | +0.038444 | positive |
| U2 - TOP6 | coverage | +0.024889 | +0.015778 | +0.034667 | positive |
| U2 - TOP6 | wrong_zero_f1 | +0.000889 | -0.006000 | +0.007778 | includes 0 |
| U2 - TOP6 | utility_c0.5 | +0.029889 | +0.017111 | +0.043000 | positive |
| U2 - TOP6 | utility_c1 | +0.031556 | +0.015333 | +0.048222 | positive |
| U2 - TOP6 | utility_c2 | +0.034889 | +0.010667 | +0.059556 | positive |
| U2 - TOP6 | total_tokens | -87.894667 | -108.017333 | -68.050000 | negative |
| U2 - TOP6 | input_tokens | -68.347778 | -80.310222 | -56.424667 | negative |
| U2 - TOP6 | output_tokens | -19.546889 | -29.255778 | -9.934889 | negative |
| U2 - TOP6 | reader_calls | -0.023556 | -0.033778 | -0.013556 | negative |
| U2 - TOP6 | policy_s | +0.029036 | -0.051610 | +0.108759 | includes 0 |
| U2 - TOP8 | f1 | +0.006745 | -0.002811 | +0.016581 | includes 0 |
| U2 - TOP8 | em | +0.009556 | -0.000889 | +0.019778 | includes 0 |
| U2 - TOP8 | coverage | +0.001556 | -0.006667 | +0.009778 | includes 0 |
| U2 - TOP8 | wrong_zero_f1 | -0.003556 | -0.011111 | +0.004000 | includes 0 |
| U2 - TOP8 | utility_c0.5 | +0.013556 | -0.000111 | +0.027222 | includes 0 |
| U2 - TOP8 | utility_c1 | +0.017556 | +0.000000 | +0.035333 | positive |
| U2 - TOP8 | utility_c2 | +0.025556 | -0.000444 | +0.052000 | includes 0 |
| U2 - TOP8 | total_tokens | -415.669778 | -438.579556 | -392.728222 | negative |
| U2 - TOP8 | input_tokens | -384.229778 | -399.829111 | -368.661333 | negative |
| U2 - TOP8 | output_tokens | -31.440000 | -41.284667 | -21.717333 | negative |
| U2 - TOP8 | reader_calls | -0.006444 | -0.016222 | +0.003111 | includes 0 |
| U2 - TOP8 | policy_s | -0.140906 | -0.222864 | -0.059916 | negative |

### E.dataset_2wiki

| Contrast | Metric | Δ | 95% low | 95% high | Sign |
|---|---|---|---|---|---|
| C - TOP4 | f1 | +0.230488 | +0.210087 | +0.251238 | positive |
| C - TOP4 | em | +0.220000 | +0.199778 | +0.240667 | positive |
| C - TOP4 | coverage | +0.252889 | +0.231556 | +0.274444 | positive |
| C - TOP4 | wrong_zero_f1 | +0.015556 | +0.010444 | +0.021333 | positive |
| C - TOP4 | utility_c0.5 | +0.203556 | +0.182667 | +0.224778 | positive |
| C - TOP4 | utility_c1 | +0.187111 | +0.164667 | +0.209556 | positive |
| C - TOP4 | utility_c2 | +0.154222 | +0.127333 | +0.181111 | positive |
| C - TOP4 | total_tokens | +947.657556 | +886.733111 | +1010.522222 | positive |
| C - TOP4 | input_tokens | +555.954222 | +518.439778 | +594.910444 | positive |
| C - TOP4 | output_tokens | +391.703333 | +367.284444 | +416.666000 | positive |
| C - TOP4 | reader_calls | +0.585111 | +0.548222 | +0.622667 | positive |
| C - TOP4 | policy_s | +3.329240 | +3.122406 | +3.541279 | positive |
| C - TOP6 | f1 | +0.121065 | +0.104207 | +0.138101 | positive |
| C - TOP6 | em | +0.116444 | +0.099556 | +0.133556 | positive |
| C - TOP6 | coverage | +0.132222 | +0.115111 | +0.149556 | positive |
| C - TOP6 | wrong_zero_f1 | +0.009333 | +0.002889 | +0.016000 | positive |
| C - TOP6 | utility_c0.5 | +0.108556 | +0.090333 | +0.126889 | positive |
| C - TOP6 | utility_c1 | +0.100667 | +0.080222 | +0.121111 | positive |
| C - TOP6 | utility_c2 | +0.084889 | +0.058444 | +0.111111 | positive |
| C - TOP6 | total_tokens | +807.827556 | +741.100222 | +875.917333 | positive |
| C - TOP6 | input_tokens | +389.633333 | +350.334222 | +429.632000 | positive |
| C - TOP6 | output_tokens | +418.194222 | +388.968222 | +448.237778 | positive |
| C - TOP6 | reader_calls | +0.694444 | +0.650222 | +0.740222 | positive |
| C - TOP6 | policy_s | +3.522198 | +3.276213 | +3.774360 | positive |
| C - TOP8 | f1 | +0.033389 | +0.020843 | +0.046060 | positive |
| C - TOP8 | em | +0.030444 | +0.017778 | +0.043333 | positive |
| C - TOP8 | coverage | +0.041778 | +0.028889 | +0.054889 | positive |
| C - TOP8 | wrong_zero_f1 | +0.007333 | +0.001111 | +0.013778 | positive |
| C - TOP8 | utility_c0.5 | +0.024778 | +0.010444 | +0.039222 | positive |
| C - TOP8 | utility_c1 | +0.019111 | +0.002222 | +0.036000 | positive |
| C - TOP8 | utility_c2 | +0.007778 | -0.015111 | +0.030667 | includes 0 |
| C - TOP8 | total_tokens | +743.816444 | +672.705333 | +815.242000 | positive |
| C - TOP8 | input_tokens | +288.773778 | +247.542667 | +330.693556 | positive |
| C - TOP8 | output_tokens | +455.042667 | +423.186000 | +486.463111 | positive |
| C - TOP8 | reader_calls | +0.780000 | +0.731556 | +0.829111 | positive |
| C - TOP8 | policy_s | +3.786425 | +3.519293 | +4.049696 | positive |
| C - TOP4_1 | f1 | +0.242649 | +0.221968 | +0.263675 | positive |
| C - TOP4_1 | em | +0.230000 | +0.209778 | +0.250667 | positive |
| C - TOP4_1 | coverage | +0.269556 | +0.248000 | +0.291333 | positive |
| C - TOP4_1 | wrong_zero_f1 | +0.019111 | +0.013556 | +0.025333 | positive |
| C - TOP4_1 | utility_c0.5 | +0.210222 | +0.189111 | +0.231778 | positive |
| C - TOP4_1 | utility_c1 | +0.190444 | +0.167556 | +0.213333 | positive |
| C - TOP4_1 | utility_c2 | +0.150889 | +0.122889 | +0.178444 | positive |
| C - TOP4_1 | total_tokens | +1534.430889 | +1441.970667 | +1629.794667 | positive |
| C - TOP4_1 | input_tokens | +884.201111 | +828.135556 | +941.750889 | positive |
| C - TOP4_1 | output_tokens | +650.229778 | +611.842000 | +689.298000 | positive |
| C - TOP4_1 | reader_calls | +1.003333 | +0.944222 | +1.063111 | positive |
| C - TOP4_1 | policy_s | +5.480554 | +5.156563 | +5.810929 | positive |
| C - TOP6_1 | f1 | +0.137380 | +0.120263 | +0.154685 | positive |
| C - TOP6_1 | em | +0.129556 | +0.112444 | +0.146667 | positive |
| C - TOP6_1 | coverage | +0.155778 | +0.138000 | +0.173778 | positive |
| C - TOP6_1 | wrong_zero_f1 | +0.014000 | +0.007556 | +0.020889 | positive |
| C - TOP6_1 | utility_c0.5 | +0.116444 | +0.098111 | +0.134778 | positive |
| C - TOP6_1 | utility_c1 | +0.103333 | +0.082667 | +0.123778 | positive |
| C - TOP6_1 | utility_c2 | +0.077111 | +0.050444 | +0.103556 | positive |
| C - TOP6_1 | total_tokens | +1324.087778 | +1233.460222 | +1416.970000 | positive |
| C - TOP6_1 | input_tokens | +701.012444 | +645.895333 | +757.426444 | positive |
| C - TOP6_1 | output_tokens | +623.075333 | +584.902889 | +661.594000 | positive |
| C - TOP6_1 | reader_calls | +1.003333 | +0.944222 | +1.063111 | positive |
| C - TOP6_1 | policy_s | +5.243264 | +4.920676 | +5.568649 | positive |
| C - TOP8_1 | f1 | +0.053473 | +0.040223 | +0.066975 | positive |
| C - TOP8_1 | em | +0.048222 | +0.035111 | +0.062000 | positive |
| C - TOP8_1 | coverage | +0.069556 | +0.055778 | +0.083778 | positive |
| C - TOP8_1 | wrong_zero_f1 | +0.013333 | +0.007111 | +0.020000 | positive |
| C - TOP8_1 | utility_c0.5 | +0.037556 | +0.022889 | +0.052778 | positive |
| C - TOP8_1 | utility_c1 | +0.026889 | +0.009778 | +0.044444 | positive |
| C - TOP8_1 | utility_c2 | +0.005556 | -0.018000 | +0.029111 | includes 0 |
| C - TOP8_1 | total_tokens | +1165.300000 | +1075.361333 | +1256.854444 | positive |
| C - TOP8_1 | input_tokens | +557.017778 | +502.420444 | +612.258667 | positive |
| C - TOP8_1 | output_tokens | +608.282222 | +570.420444 | +646.578222 | positive |
| C - TOP8_1 | reader_calls | +1.003333 | +0.944222 | +1.063111 | positive |
| C - TOP8_1 | policy_s | +5.085219 | +4.767803 | +5.407202 | positive |
| C - U1 | f1 | +0.021368 | +0.013609 | +0.029309 | positive |
| C - U1 | em | +0.017778 | +0.009778 | +0.026000 | positive |
| C - U1 | coverage | +0.036444 | +0.028667 | +0.044667 | positive |
| C - U1 | wrong_zero_f1 | +0.012000 | +0.006444 | +0.017778 | positive |
| C - U1 | utility_c0.5 | +0.008444 | -0.001667 | +0.018556 | includes 0 |
| C - U1 | utility_c1 | -0.000889 | -0.013778 | +0.011778 | includes 0 |
| C - U1 | utility_c2 | -0.019556 | -0.039111 | -0.000667 | negative |
| C - U1 | total_tokens | +1351.822222 | +1262.231111 | +1444.074667 | positive |
| C - U1 | input_tokens | +734.126444 | +679.736667 | +789.720889 | positive |
| C - U1 | output_tokens | +617.695778 | +580.506000 | +656.040889 | positive |
| C - U1 | reader_calls | +1.003333 | +0.944222 | +1.063111 | positive |
| C - U1 | policy_s | +5.029743 | +4.715617 | +5.352817 | positive |
| C - U2 | f1 | +0.003572 | -0.002454 | +0.009494 | includes 0 |
| C - U2 | em | +0.003333 | -0.003333 | +0.010000 | includes 0 |
| C - U2 | coverage | +0.012222 | +0.006889 | +0.017778 | positive |
| C - U2 | wrong_zero_f1 | +0.007778 | +0.002889 | +0.013111 | positive |
| C - U2 | utility_c0.5 | -0.001111 | -0.010333 | +0.007889 | includes 0 |
| C - U2 | utility_c1 | -0.005556 | -0.017556 | +0.006222 | includes 0 |
| C - U2 | utility_c2 | -0.014444 | -0.032667 | +0.003556 | includes 0 |
| C - U2 | total_tokens | +1029.399778 | +956.577111 | +1102.298667 | positive |
| C - U2 | input_tokens | +538.328444 | +495.874889 | +581.474222 | positive |
| C - U2 | output_tokens | +491.071333 | +459.355111 | +522.791778 | positive |
| C - U2 | reader_calls | +0.810889 | +0.761556 | +0.860000 | positive |
| C - U2 | policy_s | +3.962961 | +3.695328 | +4.230921 | positive |
| U1 - TOP4_1 | f1 | +0.221281 | +0.199613 | +0.243440 | positive |
| U1 - TOP4_1 | em | +0.212222 | +0.190667 | +0.234444 | positive |
| U1 - TOP4_1 | coverage | +0.233111 | +0.210444 | +0.255556 | positive |
| U1 - TOP4_1 | wrong_zero_f1 | +0.007111 | +0.000889 | +0.013556 | positive |
| U1 - TOP4_1 | utility_c0.5 | +0.201778 | +0.179000 | +0.224778 | positive |
| U1 - TOP4_1 | utility_c1 | +0.191333 | +0.166667 | +0.216222 | positive |
| U1 - TOP4_1 | utility_c2 | +0.170444 | +0.140000 | +0.200889 | positive |
| U1 - TOP4_1 | total_tokens | +182.608667 | +173.924000 | +191.594889 | positive |
| U1 - TOP4_1 | input_tokens | +150.074667 | +144.760667 | +155.567333 | positive |
| U1 - TOP4_1 | output_tokens | +32.534000 | +26.913778 | +38.302000 | positive |
| U1 - TOP4_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP4_1 | policy_s | +0.450811 | +0.404931 | +0.497968 | positive |
| U1 - TOP6_1 | f1 | +0.116012 | +0.098972 | +0.133341 | positive |
| U1 - TOP6_1 | em | +0.111778 | +0.094889 | +0.128889 | positive |
| U1 - TOP6_1 | coverage | +0.119333 | +0.101778 | +0.136889 | positive |
| U1 - TOP6_1 | wrong_zero_f1 | +0.002000 | -0.003111 | +0.007333 | includes 0 |
| U1 - TOP6_1 | utility_c0.5 | +0.108000 | +0.090111 | +0.125889 | positive |
| U1 - TOP6_1 | utility_c1 | +0.104222 | +0.084889 | +0.123333 | positive |
| U1 - TOP6_1 | utility_c2 | +0.096667 | +0.073111 | +0.119778 | positive |
| U1 - TOP6_1 | total_tokens | -27.734444 | -35.211556 | -20.072444 | negative |
| U1 - TOP6_1 | input_tokens | -33.114000 | -38.348667 | -27.860667 | negative |
| U1 - TOP6_1 | output_tokens | +5.379556 | +0.411556 | +10.396889 | positive |
| U1 - TOP6_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP6_1 | policy_s | +0.213521 | +0.173096 | +0.254431 | positive |
| U1 - TOP8_1 | f1 | +0.032104 | +0.019119 | +0.045339 | positive |
| U1 - TOP8_1 | em | +0.030444 | +0.017556 | +0.043778 | positive |
| U1 - TOP8_1 | coverage | +0.033111 | +0.019778 | +0.046889 | positive |
| U1 - TOP8_1 | wrong_zero_f1 | +0.001333 | -0.003333 | +0.006222 | includes 0 |
| U1 - TOP8_1 | utility_c0.5 | +0.029111 | +0.015111 | +0.043444 | positive |
| U1 - TOP8_1 | utility_c1 | +0.027778 | +0.012000 | +0.043778 | positive |
| U1 - TOP8_1 | utility_c2 | +0.025111 | +0.004444 | +0.045778 | positive |
| U1 - TOP8_1 | total_tokens | -186.522222 | -195.376667 | -177.613333 | negative |
| U1 - TOP8_1 | input_tokens | -177.108667 | -184.035333 | -170.344667 | negative |
| U1 - TOP8_1 | output_tokens | -9.413556 | -14.680889 | -4.151556 | negative |
| U1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP8_1 | policy_s | +0.055476 | +0.011683 | +0.099210 | positive |
| U2 - TOP4 | f1 | +0.226916 | +0.205589 | +0.248747 | positive |
| U2 - TOP4 | em | +0.216667 | +0.195333 | +0.238667 | positive |
| U2 - TOP4 | coverage | +0.240667 | +0.218444 | +0.262667 | positive |
| U2 - TOP4 | wrong_zero_f1 | +0.007778 | +0.001333 | +0.014444 | positive |
| U2 - TOP4 | utility_c0.5 | +0.204667 | +0.182000 | +0.227667 | positive |
| U2 - TOP4 | utility_c1 | +0.192667 | +0.167778 | +0.217778 | positive |
| U2 - TOP4 | utility_c2 | +0.168667 | +0.137556 | +0.200000 | positive |
| U2 - TOP4 | total_tokens | -81.742222 | -114.856444 | -48.978222 | negative |
| U2 - TOP4 | input_tokens | +17.625778 | -1.236889 | +36.304444 | includes 0 |
| U2 - TOP4 | output_tokens | -99.368000 | -115.269111 | -83.528444 | negative |
| U2 - TOP4 | reader_calls | -0.225778 | -0.248444 | -0.203111 | negative |
| U2 - TOP4 | policy_s | -0.633721 | -0.765270 | -0.502508 | negative |
| U2 - TOP6 | f1 | +0.117492 | +0.100488 | +0.134867 | positive |
| U2 - TOP6 | em | +0.113111 | +0.096000 | +0.130444 | positive |
| U2 - TOP6 | coverage | +0.120000 | +0.102444 | +0.137778 | positive |
| U2 - TOP6 | wrong_zero_f1 | +0.001556 | -0.004222 | +0.007556 | includes 0 |
| U2 - TOP6 | utility_c0.5 | +0.109667 | +0.091556 | +0.128000 | positive |
| U2 - TOP6 | utility_c1 | +0.106222 | +0.086444 | +0.126222 | positive |
| U2 - TOP6 | utility_c2 | +0.099333 | +0.074667 | +0.123778 | positive |
| U2 - TOP6 | total_tokens | -221.572222 | -251.571778 | -192.061333 | negative |
| U2 - TOP6 | input_tokens | -148.695111 | -167.065556 | -130.757556 | negative |
| U2 - TOP6 | output_tokens | -72.877111 | -86.175333 | -59.903778 | negative |
| U2 - TOP6 | reader_calls | -0.116444 | -0.134222 | -0.098889 | negative |
| U2 - TOP6 | policy_s | -0.440763 | -0.551299 | -0.332569 | negative |
| U2 - TOP8 | f1 | +0.029817 | +0.017398 | +0.042696 | positive |
| U2 - TOP8 | em | +0.027111 | +0.014667 | +0.040000 | positive |
| U2 - TOP8 | coverage | +0.029556 | +0.016444 | +0.042889 | positive |
| U2 - TOP8 | wrong_zero_f1 | -0.000444 | -0.005778 | +0.004889 | includes 0 |
| U2 - TOP8 | utility_c0.5 | +0.025889 | +0.012000 | +0.040000 | positive |
| U2 - TOP8 | utility_c1 | +0.024667 | +0.008667 | +0.040889 | positive |
| U2 - TOP8 | utility_c2 | +0.022222 | +0.000444 | +0.043778 | positive |
| U2 - TOP8 | total_tokens | -285.583333 | -312.468000 | -259.661111 | negative |
| U2 - TOP8 | input_tokens | -249.554667 | -267.372222 | -232.228444 | negative |
| U2 - TOP8 | output_tokens | -36.028667 | -47.235111 | -25.095556 | negative |
| U2 - TOP8 | reader_calls | -0.030889 | -0.044444 | -0.017778 | negative |
| U2 - TOP8 | policy_s | -0.176536 | -0.270083 | -0.084634 | negative |

### E.dataset_musique

| Contrast | Metric | Δ | 95% low | 95% high | Sign |
|---|---|---|---|---|---|
| C - TOP4 | f1 | +0.098455 | +0.085668 | +0.111580 | positive |
| C - TOP4 | em | +0.085778 | +0.073556 | +0.098444 | positive |
| C - TOP4 | coverage | +0.140000 | +0.124889 | +0.155333 | positive |
| C - TOP4 | wrong_zero_f1 | +0.029333 | +0.022889 | +0.036222 | positive |
| C - TOP4 | utility_c0.5 | +0.058667 | +0.045333 | +0.072556 | positive |
| C - TOP4 | utility_c1 | +0.031556 | +0.015556 | +0.047556 | positive |
| C - TOP4 | utility_c2 | -0.022667 | -0.045778 | +0.000222 | includes 0 |
| C - TOP4 | total_tokens | +1875.656667 | +1791.184444 | +1958.481556 | positive |
| C - TOP4 | input_tokens | +1079.566000 | +1029.615111 | +1129.146000 | positive |
| C - TOP4 | output_tokens | +796.090667 | +759.811778 | +831.793556 | positive |
| C - TOP4 | reader_calls | +1.034889 | +0.989778 | +1.079556 | positive |
| C - TOP4 | policy_s | +6.854366 | +6.543949 | +7.160174 | positive |
| C - TOP6 | f1 | +0.050917 | +0.036033 | +0.065809 | positive |
| C - TOP6 | em | +0.045556 | +0.030889 | +0.060222 | positive |
| C - TOP6 | coverage | +0.079556 | +0.062444 | +0.096667 | positive |
| C - TOP6 | wrong_zero_f1 | +0.018667 | +0.008444 | +0.028889 | positive |
| C - TOP6 | utility_c0.5 | +0.028556 | +0.011111 | +0.045889 | positive |
| C - TOP6 | utility_c1 | +0.011556 | -0.010444 | +0.033111 | includes 0 |
| C - TOP6 | utility_c2 | -0.022444 | -0.055778 | +0.009778 | includes 0 |
| C - TOP6 | total_tokens | +1423.257556 | +1336.835778 | +1507.762222 | positive |
| C - TOP6 | input_tokens | +667.501111 | +617.974222 | +716.578444 | positive |
| C - TOP6 | output_tokens | +755.756444 | +715.823556 | +795.166222 | positive |
| C - TOP6 | reader_calls | +1.087111 | +1.037556 | +1.135778 | positive |
| C - TOP6 | policy_s | +6.430626 | +6.093926 | +6.763912 | positive |
| C - TOP8 | f1 | +0.025234 | +0.010082 | +0.039982 | positive |
| C - TOP8 | em | +0.019556 | +0.004444 | +0.034444 | positive |
| C - TOP8 | coverage | +0.041333 | +0.024222 | +0.058444 | positive |
| C - TOP8 | wrong_zero_f1 | +0.007778 | -0.002444 | +0.018000 | includes 0 |
| C - TOP8 | utility_c0.5 | +0.008667 | -0.009111 | +0.026444 | includes 0 |
| C - TOP8 | utility_c1 | -0.002222 | -0.024444 | +0.020000 | includes 0 |
| C - TOP8 | utility_c2 | -0.024000 | -0.057333 | +0.008889 | includes 0 |
| C - TOP8 | total_tokens | +1012.515778 | +926.543111 | +1097.458222 | positive |
| C - TOP8 | input_tokens | +279.727556 | +230.372000 | +328.930000 | positive |
| C - TOP8 | output_tokens | +732.788222 | +692.938444 | +772.068000 | positive |
| C - TOP8 | reader_calls | +1.119778 | +1.068667 | +1.170444 | positive |
| C - TOP8 | policy_s | +6.132504 | +5.796759 | +6.463977 | positive |
| C - TOP4_1 | f1 | +0.128203 | +0.113892 | +0.142595 | positive |
| C - TOP4_1 | em | +0.109556 | +0.095778 | +0.123556 | positive |
| C - TOP4_1 | coverage | +0.185778 | +0.168889 | +0.202667 | positive |
| C - TOP4_1 | wrong_zero_f1 | +0.041556 | +0.033778 | +0.049778 | positive |
| C - TOP4_1 | utility_c0.5 | +0.071444 | +0.056222 | +0.086889 | positive |
| C - TOP4_1 | utility_c1 | +0.033333 | +0.015111 | +0.051778 | positive |
| C - TOP4_1 | utility_c2 | -0.042889 | -0.069778 | -0.016667 | negative |
| C - TOP4_1 | total_tokens | +2797.086667 | +2678.508000 | +2912.524444 | positive |
| C - TOP4_1 | input_tokens | +1569.757778 | +1501.506222 | +1637.563556 | positive |
| C - TOP4_1 | output_tokens | +1227.328889 | +1175.181111 | +1278.053333 | positive |
| C - TOP4_1 | reader_calls | +1.636222 | +1.570000 | +1.701556 | positive |
| C - TOP4_1 | policy_s | +10.429727 | +9.988740 | +10.859086 | positive |
| C - TOP6_1 | f1 | +0.084611 | +0.069146 | +0.100471 | positive |
| C - TOP6_1 | em | +0.074222 | +0.059111 | +0.089778 | positive |
| C - TOP6_1 | coverage | +0.132000 | +0.114667 | +0.149556 | positive |
| C - TOP6_1 | wrong_zero_f1 | +0.033111 | +0.023333 | +0.043111 | positive |
| C - TOP6_1 | utility_c0.5 | +0.045333 | +0.027222 | +0.063333 | positive |
| C - TOP6_1 | utility_c1 | +0.016444 | -0.006222 | +0.038667 | includes 0 |
| C - TOP6_1 | utility_c2 | -0.041333 | -0.074889 | -0.008222 | negative |
| C - TOP6_1 | total_tokens | +2458.709333 | +2341.172889 | +2573.834667 | positive |
| C - TOP6_1 | input_tokens | +1277.563778 | +1209.113111 | +1345.063556 | positive |
| C - TOP6_1 | output_tokens | +1181.145556 | +1129.227778 | +1232.357111 | positive |
| C - TOP6_1 | reader_calls | +1.636222 | +1.570000 | +1.701556 | positive |
| C - TOP6_1 | policy_s | +9.998203 | +9.559443 | +10.430181 | positive |
| C - TOP8_1 | f1 | +0.064064 | +0.047925 | +0.079999 | positive |
| C - TOP8_1 | em | +0.054444 | +0.038444 | +0.070222 | positive |
| C - TOP8_1 | coverage | +0.102222 | +0.084222 | +0.120000 | positive |
| C - TOP8_1 | wrong_zero_f1 | +0.025111 | +0.015111 | +0.035111 | positive |
| C - TOP8_1 | utility_c0.5 | +0.030556 | +0.012000 | +0.048889 | positive |
| C - TOP8_1 | utility_c1 | +0.006667 | -0.016667 | +0.029556 | includes 0 |
| C - TOP8_1 | utility_c2 | -0.041111 | -0.075333 | -0.007333 | negative |
| C - TOP8_1 | total_tokens | +2149.956667 | +2033.210000 | +2264.039778 | positive |
| C - TOP8_1 | input_tokens | +996.530444 | +928.370000 | +1063.269333 | positive |
| C - TOP8_1 | output_tokens | +1153.426222 | +1101.702000 | +1204.460222 | positive |
| C - TOP8_1 | reader_calls | +1.636222 | +1.570000 | +1.701556 | positive |
| C - TOP8_1 | policy_s | +9.701359 | +9.264271 | +10.132965 | positive |
| C - U1 | f1 | +0.063880 | +0.052723 | +0.075410 | positive |
| C - U1 | em | +0.055778 | +0.044444 | +0.067333 | positive |
| C - U1 | coverage | +0.103111 | +0.089778 | +0.116444 | positive |
| C - U1 | wrong_zero_f1 | +0.028444 | +0.019333 | +0.037778 | positive |
| C - U1 | utility_c0.5 | +0.032111 | +0.017889 | +0.046556 | positive |
| C - U1 | utility_c1 | +0.008444 | -0.010444 | +0.027111 | includes 0 |
| C - U1 | utility_c2 | -0.038889 | -0.068000 | -0.010222 | negative |
| C - U1 | total_tokens | +2497.238222 | +2380.753333 | +2610.477333 | positive |
| C - U1 | input_tokens | +1321.699111 | +1254.011111 | +1388.191556 | positive |
| C - U1 | output_tokens | +1175.539111 | +1123.934889 | +1226.076000 | positive |
| C - U1 | reader_calls | +1.636222 | +1.570000 | +1.701556 | positive |
| C - U1 | policy_s | +9.598103 | +9.160887 | +10.025272 | positive |
| C - U2 | f1 | +0.026186 | +0.016425 | +0.036042 | positive |
| C - U2 | em | +0.024667 | +0.014889 | +0.034667 | positive |
| C - U2 | coverage | +0.046222 | +0.034889 | +0.057556 | positive |
| C - U2 | wrong_zero_f1 | +0.014889 | +0.006222 | +0.023778 | positive |
| C - U2 | utility_c0.5 | +0.013889 | +0.000667 | +0.027000 | positive |
| C - U2 | utility_c1 | +0.003111 | -0.014667 | +0.020667 | includes 0 |
| C - U2 | utility_c2 | -0.018444 | -0.046222 | +0.009111 | includes 0 |
| C - U2 | total_tokens | +1529.401111 | +1444.952667 | +1612.722444 | positive |
| C - U2 | input_tokens | +761.344667 | +713.509111 | +808.292444 | positive |
| C - U2 | output_tokens | +768.056444 | +729.408222 | +806.362000 | positive |
| C - U2 | reader_calls | +1.114222 | +1.064667 | +1.163111 | positive |
| C - U2 | policy_s | +6.168542 | +5.841039 | +6.493975 | positive |
| U1 - TOP4_1 | f1 | +0.064323 | +0.049119 | +0.079506 | positive |
| U1 - TOP4_1 | em | +0.053778 | +0.039111 | +0.068667 | positive |
| U1 - TOP4_1 | coverage | +0.082667 | +0.064889 | +0.100444 | positive |
| U1 - TOP4_1 | wrong_zero_f1 | +0.013111 | +0.003778 | +0.022444 | positive |
| U1 - TOP4_1 | utility_c0.5 | +0.039333 | +0.022556 | +0.056111 | positive |
| U1 - TOP4_1 | utility_c1 | +0.024889 | +0.004222 | +0.045111 | positive |
| U1 - TOP4_1 | utility_c2 | -0.004000 | -0.034444 | +0.026000 | includes 0 |
| U1 - TOP4_1 | total_tokens | +299.848444 | +289.987778 | +309.697778 | positive |
| U1 - TOP4_1 | input_tokens | +248.058667 | +242.339333 | +253.893333 | positive |
| U1 - TOP4_1 | output_tokens | +51.789778 | +44.242222 | +59.415333 | positive |
| U1 - TOP4_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP4_1 | policy_s | +0.831624 | +0.770183 | +0.893594 | positive |
| U1 - TOP6_1 | f1 | +0.020731 | +0.006061 | +0.035512 | positive |
| U1 - TOP6_1 | em | +0.018444 | +0.004222 | +0.032889 | positive |
| U1 - TOP6_1 | coverage | +0.028889 | +0.012000 | +0.045778 | positive |
| U1 - TOP6_1 | wrong_zero_f1 | +0.004667 | -0.004444 | +0.013778 | includes 0 |
| U1 - TOP6_1 | utility_c0.5 | +0.013222 | -0.003556 | +0.029667 | includes 0 |
| U1 - TOP6_1 | utility_c1 | +0.008000 | -0.012444 | +0.028000 | includes 0 |
| U1 - TOP6_1 | utility_c2 | -0.002444 | -0.033111 | +0.027778 | includes 0 |
| U1 - TOP6_1 | total_tokens | -38.528889 | -48.498000 | -28.746444 | negative |
| U1 - TOP6_1 | input_tokens | -44.135333 | -50.484667 | -37.776667 | negative |
| U1 - TOP6_1 | output_tokens | +5.606444 | -1.866667 | +13.040667 | includes 0 |
| U1 - TOP6_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP6_1 | policy_s | +0.400100 | +0.339520 | +0.460137 | positive |
| U1 - TOP8_1 | f1 | +0.000184 | -0.015237 | +0.015414 | includes 0 |
| U1 - TOP8_1 | em | -0.001333 | -0.016222 | +0.013333 | includes 0 |
| U1 - TOP8_1 | coverage | -0.000889 | -0.018444 | +0.016222 | includes 0 |
| U1 - TOP8_1 | wrong_zero_f1 | -0.003333 | -0.012667 | +0.005778 | includes 0 |
| U1 - TOP8_1 | utility_c0.5 | -0.001556 | -0.019111 | +0.015667 | includes 0 |
| U1 - TOP8_1 | utility_c1 | -0.001778 | -0.023111 | +0.019333 | includes 0 |
| U1 - TOP8_1 | utility_c2 | -0.002222 | -0.033333 | +0.028889 | includes 0 |
| U1 - TOP8_1 | total_tokens | -347.281556 | -358.653556 | -336.018000 | negative |
| U1 - TOP8_1 | input_tokens | -325.168667 | -333.794667 | -316.743333 | negative |
| U1 - TOP8_1 | output_tokens | -22.112889 | -29.680667 | -14.332889 | negative |
| U1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| U1 - TOP8_1 | policy_s | +0.103256 | +0.041526 | +0.166399 | positive |
| U2 - TOP4 | f1 | +0.072269 | +0.057150 | +0.087626 | positive |
| U2 - TOP4 | em | +0.061111 | +0.046444 | +0.076000 | positive |
| U2 - TOP4 | coverage | +0.093778 | +0.076000 | +0.111556 | positive |
| U2 - TOP4 | wrong_zero_f1 | +0.014444 | +0.004667 | +0.024444 | positive |
| U2 - TOP4 | utility_c0.5 | +0.044778 | +0.027667 | +0.062111 | positive |
| U2 - TOP4 | utility_c1 | +0.028444 | +0.007333 | +0.049778 | positive |
| U2 - TOP4 | utility_c2 | -0.004222 | -0.036667 | +0.028000 | includes 0 |
| U2 - TOP4 | total_tokens | +346.255556 | +312.487778 | +380.048444 | positive |
| U2 - TOP4 | input_tokens | +318.221333 | +298.471778 | +338.086667 | positive |
| U2 - TOP4 | output_tokens | +28.034222 | +11.147333 | +45.030222 | positive |
| U2 - TOP4 | reader_calls | -0.079333 | -0.096889 | -0.061333 | negative |
| U2 - TOP4 | policy_s | +0.685824 | +0.545296 | +0.826852 | positive |
| U2 - TOP6 | f1 | +0.024731 | +0.009544 | +0.039990 | positive |
| U2 - TOP6 | em | +0.020889 | +0.006000 | +0.035778 | positive |
| U2 - TOP6 | coverage | +0.033333 | +0.015778 | +0.050889 | positive |
| U2 - TOP6 | wrong_zero_f1 | +0.003778 | -0.006444 | +0.013778 | includes 0 |
| U2 - TOP6 | utility_c0.5 | +0.014667 | -0.002778 | +0.032111 | includes 0 |
| U2 - TOP6 | utility_c1 | +0.008444 | -0.013556 | +0.030222 | includes 0 |
| U2 - TOP6 | utility_c2 | -0.004000 | -0.037111 | +0.028667 | includes 0 |
| U2 - TOP6 | total_tokens | -106.143556 | -140.522444 | -71.892222 | negative |
| U2 - TOP6 | input_tokens | -93.843556 | -115.069333 | -72.768444 | negative |
| U2 - TOP6 | output_tokens | -12.300000 | -28.683333 | +4.632444 | includes 0 |
| U2 - TOP6 | reader_calls | -0.027111 | -0.044222 | -0.010000 | negative |
| U2 - TOP6 | policy_s | +0.262084 | +0.127189 | +0.403147 | positive |
| U2 - TOP8 | f1 | -0.000952 | -0.016477 | +0.014103 | includes 0 |
| U2 - TOP8 | em | -0.005111 | -0.020222 | +0.009556 | includes 0 |
| U2 - TOP8 | coverage | -0.004889 | -0.022667 | +0.012444 | includes 0 |
| U2 - TOP8 | wrong_zero_f1 | -0.007111 | -0.017556 | +0.003111 | includes 0 |
| U2 - TOP8 | utility_c0.5 | -0.005222 | -0.023111 | +0.012444 | includes 0 |
| U2 - TOP8 | utility_c1 | -0.005333 | -0.027778 | +0.017111 | includes 0 |
| U2 - TOP8 | utility_c2 | -0.005556 | -0.039333 | +0.028222 | includes 0 |
| U2 - TOP8 | total_tokens | -516.885333 | -556.724889 | -476.460222 | negative |
| U2 - TOP8 | input_tokens | -481.617111 | -507.999556 | -455.140222 | negative |
| U2 - TOP8 | output_tokens | -35.268222 | -52.811111 | -17.460889 | negative |
| U2 - TOP8 | reader_calls | +0.005556 | -0.011778 | +0.023333 | includes 0 |
| U2 - TOP8 | policy_s | -0.036039 | -0.181898 | +0.112690 | includes 0 |

## Appendix F. Worked example (trace one question-execution in the saved rows)

Cohort 101, execution 1, musique `3hop1__105837_160713_77246`. Source rows: `common_reader_v1/c101_e1/rows.jsonl` and `conditional_vs_always_on_v1/runs/U/c101_e1/rows.jsonl`; requests: the matching `requests.jsonl` (look up each request id).

| Field | Value | How the analysis uses it |
|---|---|---|
| TOP4 answer / reason | `NOT_FOUND` / `model_abstained` | NOT_FOUND, so C repairs |
| TOP4 requests | ['20261021T053555-1349413-65', '20261021T053555-1349413-66'] | 2 requests = first + retry |
| TOP4 tokens (prompt + completion) | 2312 + 2479 | Top-4 tokens; also the first part of C |
| TOP4 policy time (`unit_wall_s.TOP4`) | 20.3045 s | Top-4 policy time |
| Repair added passages | ['musique:3hop1__105837_160713_77246:2', 'musique:3hop1__105837_160713_77246:6'] | LER k = 2 |
| Repair requests | ['20261021T053555-1349413-67', '20261021T053555-1349413-68'] | |
| Repair tokens (prompt + completion) | 2784 + 1905 | added to the TOP4 tokens for C |
| C tokens | 5096 + 4384 = 9480 | `total_tokens` of C |
| C reader calls / reads / retries | 4 / 2 / 2 | |
| C answer (`LER.answer`) | `NOT_FOUND` | scored with variant B |
| C policy time (`unit_wall_s.LER`) | 37.1049 s | contains TOP4 + selection 0.9792 s + repair read |
| Shared: prep / question ranking | 0.001029 s / 0.3245 s (20 CE pairs) | added to every policy for the end-to-end time |
| Top-4_1 | answer NOT_FOUND (2 calls); first request id 20261021T053555-1349413-65 gives its tokens; time = TOP4 time − wall time of 20261021T053555-1349413-66 | |
| U2 answer / calls / tokens | `NOT_FOUND` / 2 / 2784 + 1734 | |
| U1 answer / tokens / time | `NOT_FOUND` / 1368 + 863 / 7.5500 s | |
| U added passages (same as the C repair) | ['musique:3hop1__105837_160713_77246:2', 'musique:3hop1__105837_160713_77246:6'] | selector equality was checked in CAO-v1 |

