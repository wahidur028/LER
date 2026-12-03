# Handover: cost analysis v2 — the whole pool for every question (WP-v1) against the nine policies of cost analysis v1

**Date:** 2026-12-03.
**Prepared by:** Claude Code (Opus 5.5), for the author of LER.
**Audience:** a person or agent who must check this analysis without access to the conversation.
**Study folder (server):** `RECOVER/reports/ler_tkde_validation_v1/cost_analysis_v2/`.
**Code folder (server):** `RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2/`.
**Raw WP-v1 runs (server):** `RECOVER/reports/ler_tkde_validation_v1/whole_pool_v1/` (protocol, rows, requests, logs).
**Package:** `LER/GPT_Feedback/LER_COST_ANALYSIS_V2_WHOLE_POOL_2026-12-03.zip`. It contains:
- this report;
- all outputs and all code;
- the per-question export (11 policies);
- the complete raw WP-v1 run folder;
- `MANIFEST.sha256`.

**Status:**
- This analysis is CPU only and uses saved data. No model ran for it.
- The WP-v1 reader runs (GPU) are the data source. They ran from 2026-11-30 to 2026-12-02 under the frozen protocol
  `whole_pool_v1/PROTOCOL_P.md` (sha256 `6f4c9152…`). The protocol was written and hashed before the scored runs.
- No manuscript file was changed.
- Every number in sections 7–8 and in Appendices A–H comes from a generated file. Section 0 repeats numbers from those
  files.
- `RESULTS.md` is a hand-written summary of the same analysis. **If any number in `RESULTS.md` or in section 0 differs
  from a CSV file, the CSV file is correct.**

---

## 0. Key findings (read this first)
1. **Primary result: no difference in accuracy between C and the whole pool is shown.**
   - The protocol pre-specified ΔF1 = F1(C) − F1(P2) as the primary contrast.
   - ΔF1 = −0.23 F1 points, 95% interval [−0.90, +0.44].
   - P2 (whole pool, with the standard retry) gets F1 64.37%. C (the conditional LER of the paper) gets 64.13%.
   - The interval includes 0. This is not an equivalence claim.
2. **C uses fewer tokens, but C is slower.** These are the pre-specified resource contrasts, C − P2, for each question:
   - total tokens: −335 [−377, −294]. C uses 10% fewer tokens (3,024 against 3,359);
   - end-to-end time: +2.67 s [+2.51, +2.83]. C is 30% slower (11.63 s against 8.95 s).
   - **Why:** C reads 749 fewer input tokens, but it writes 414 more output tokens. C also makes 0.75 more reader calls (2.00 against 1.25).
     Output tokens take about 8 ms each on the GPU, and input tokens are read much faster.
3. **The result depends on the dataset.** C − P2 F1, in points:
   - HotpotQA: +1.38 [+0.41, +2.37]. C is more accurate.
   - 2Wiki: +0.16 [−0.77, +1.07]. No difference is shown.
   - MuSiQue: −2.24 [−3.75, −0.73]. P2 is more accurate. The MuSiQue pools have 20 passages; the other pools have 10.
4. **The whole pool is more accurate than the fixed passage budgets.**
   - P2 − U2 = +1.65 F1 points [+0.99, +2.31], with 1,221 more tokens [+1,194, +1,247].
   - P2 − Top-8 = +2.84 [+2.15, +3.53].
   - P1 − U1 = +1.16 [+0.50, +1.81], and P1 − Top-8_1 = +2.72 [+2.03, +3.43].
   - The retry adds 2.87 points to the whole pool (P2 − P1, [+2.54, +3.22]).
5. **But the whole pool also gives more wrong answers.**
   - Wrong answers (answered, F1 = 0): P2 7.73%, U2 6.84%. P2 − U2 = +0.88 points [+0.42, +1.34].
   - **With the error-penalty score c = 1:** C − P2 = −0.002 [−0.013, +0.009], and P2 − U2 = −0.002 [−0.013, +0.008]. No difference is shown.
   - **With c = 2:** U2 is better than P2 (P2 − U2 = −0.018 [−0.034, −0.002]).
6. **Time tail.** The median end-to-end time is 7.3 s for P2 and 6.7 s for C. But p90 is 16.4 s for P2 and 24.6 s for C, and p99 is 23.2 s against 34.6 s.
7. **Measured resource use of P (new in WP-v1; not used in any contrast).**
   - GPU: mean use 82.8%, mean power 232 W, energy 2.08 kJ for each question.
   - Memory: whole-GPU peak 11.0–11.4 GB.
   - These are whole-device values. They include the idle policy-inference page and the GPU idle power.
8. **Session check.** At the same prompt length, the WP-v1 reader decoded 0.52–0.56 ms slower for each output token than CR-v1.
   - Thus, the P1 and P2 times are slightly too long, and the C − P2 time difference is a lower bound.
   - Tokens and accuracy do not depend on the session.

---

## 1. Purpose and requests (author)
1. **2026-11-30:** "run the whole-pool policy for every question, then we can compare again".
   - Cost analysis v1 had no data for this policy, only an estimate (v1 handover, section 8a).
   - WP-v1 was designed, frozen (`PROTOCOL_P.md`) and run.
   - On 2026-11-30 09:04Z the author stopped the run, to give the GPU to the graph and ontology baselines (GO-v1).
   - The run was resumed on 2026-12-01 16:02Z and completed on 2026-12-02 19:12Z.
2. **2026-12-03:** "how about the whole pool results". The pre-specified analysis (`PROTOCOL_P.md` section 8) was run.
3. **2026-12-03:** "like previous made a handover.md file with all results and data in a zip file". This report and the
   ZIP are the answer.

---

## 2. Data lineage

### 2.1 Source runs (all on the same 4,500 questions)
| Source | Policies used here | Runs | Dates (UTC) | Protocol (SHA-256) | Reader calls in each run (9 runs) |
|---|---|---|---|---|---|
| CR-v1, `common_reader_v1/c10{1,2,3}_e{1,2,3}/` | Top-4, Top-6, Top-8, C (`LER` unit), and the "_1" policies (from `requests.jsonl`) | 9 | 2026-10-21 05:35 to 2026-10-25 12:06 | `PROTOCOL.md` 6df4ceb3… | 6,862–6,972 |
| CAO-v1, `conditional_vs_always_on_v1/runs/U/c10{1,2,3}_e{1,2,3}/` | U1, U2 | 9 | 2026-11-25 02:23 to 2026-11-26 08:12 | `PROTOCOL_U.md` 77571e9d… | 1,882–1,926 |
| **WP-v1**, `whole_pool_v1/runs/P/c10{1,2,3}_e{1,2,3}/` | **P1, P2** | 9 | 2026-11-30 02:32 to 2026-12-02 19:12 (stopped 2026-11-30 09:04 to 2026-12-01 16:02) | `PROTOCOL_P.md` 6f4c9152… | 1,860–1,903 |

**Questions:**
- Cohorts 101, 102 and 103.
- Each cohort has 500 questions from each of HotpotQA, 2WikiMultihopQA and MuSiQue.
- The files are `reports/recover_untouched_test_v1/cohorts/seed10x/{dataset}_test500_seed10x.jsonl`.
- All three sources use the same question set in each cohort and execution (validation checks 2 and 3 of step 1).

**Frozen inputs:**
- The pools and the question-only ranking are frozen inputs from `AV2_AV3/cohort10x/backbone.jsonl`.
- E0 is the first 4 passages of that ranking.
- **Pool sizes:** HotpotQA mean 9.95 passages, 2Wiki 10.00, MuSiQue 19.99. A few pools are smaller; in cohort 101 the counts are 2 (2 pools), 5 (2), 6 (1), 10 (995), 19 (2) and 20 (498).

### 2.2 Fixed configuration (from the run manifests; the same in all three sources)
**Reader:**
- `gemma4:latest`, 8.0B, Q4_K_M, digest `c6eb396d…`.
- Ollama 0.34.2, with `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_KEEP_ALIVE=-1`. CAO-v1 and WP-v1 used the same Ollama server
  process (pid 2997, started 2026-11-24 05:45 UTC). Its environment was read again on 2026-12-03, because the WP-v1
  manifests do not record it.
- Options: `num_ctx` 32,768, temperature 0, top_k 1, top_p 1.0, seed 42.

**Reader contract:**
- `GroundedReader`, admission policy P1 (`READER_CONTRACT.md`, sha 913d82f6…). This "P1" is the name of the admission
  policy. It is not the WP-v1 policy P1.
- There is one retry, with a re-read instruction, only when the cleaned first answer is NOT_FOUND.
- A rejected answer becomes NOT_FOUND, with no retry.
- Passages longer than 1,800 characters are cut in the prompt. This applies to all policies, including P1 and P2.

**Cross-encoder:** `models/hf/bge-reranker-v2-m3-complete` on CUDA, for the shared question ranking (all sources) and
the LER selection (C, U1, U2 only).

**WP-v1 specific (`PROTOCOL_P.md` sections 2–3):**
- P reads every pool passage, in the recorded question-only ranking order. There is no limit on the number of passages (`max_docs` = 10⁶).
- There is no LER selection and no cross-encoder call inside the policy clock.
- The order of questions inside an execution is shuffled with `random.Random("WP-v1:P:<cohort>:<execution>")`.
- A resource sampler (`resource_sampler.py`) recorded GPU use, GPU memory, power, CPU use and RAM every 2 s.

**Hardware:** 1 × NVIDIA A100-SXM4-40GB; Intel Xeon Gold 6330 (112 threads). The GPU model is the same in all sources.

### 2.3 WP-v1 run record
- **Integrity:** 9 of 9 executions are COMPLETE, with 1,500 rows each.
  - There are 0 request errors, 0 context-overflow flags and 0 cut-off outputs (all `done_reason` = stop).
  - There are 0 saved requests without a row, so the stop left no orphan requests.
- **Infrastructure events** (`whole_pool_v1/logs/INFRA_EVENTS.md`):
  - First launch failed at once (exit 2, wrong path of the hash file). The driver was fixed, and the protocol was not changed.
  - Stop on 2026-11-30 09:04Z by the author. At the stop, c101_e1 was complete and c102_e1 had 1,280 of 1,500 rows.
  - Resume on 2026-12-01 16:02Z with the same protocol, model digest and Ollama version. The runner skips saved rows.
  - The resume overwrote the console log `logs/p_c102_e1.log` of the first segment. The rows, requests and resource files are not affected, and the analysis does not use the console log.
- **Each execution has its own fingerprint.** It hashes the configuration, which includes the cohort and the execution.
  The model digest, the Ollama version and the code hashes are the same in all 9 manifests (step 1, check 5).
- **Policy-inference page (port 7860):** it stayed on (standing rule of the author). Its log stayed at 2,064 bytes from
  2026-11-25, which is before WP-v1, to the export. Thus, no page job overlapped any WP-v1 question.

---

## 3. Policies (exact definitions)
| Policy | Definition | Retry | Source of each value |
|---|---|---|---|
| **TOP4 / TOP6 / TOP8** | One read of the first 4 / 6 / 8 passages of the question ranking. If the pool is smaller, the whole pool is read. | Yes | CR-v1 `steps.TOPk`: answer, `cost`, `displayed_passages`, `prompt_eval_s`, `eval_s`; policy time `unit_wall_s.TOPk` |
| **TOP4_1 / TOP6_1 / TOP8_1** | The first request of TOPk only. The answer is the TOPk answer if TOPk made 1 call; otherwise NOT_FOUND. | No | Tokens and Ollama durations from the first request id in `requests.jsonl`. Time = `unit_wall_s.TOPk` − `wall_s` of the retry request (a reconstruction) |
| **U1** | Always-on: E0 + 2 LER passages (6) for every question, in one read; first request only. The answer is U2's answer if U2 made 1 call; otherwise NOT_FOUND. | No | CAO-v1 row `U1` (tokens, calls, `policy_time_s`) and the first request in `requests.jsonl` |
| **U2** | The same 6 passages as U1, with the standard retry. | Yes | CAO-v1 row `U2` and `steps.U` |
| **P2 (new)** | **Whole pool:** one read of every pool passage, in the question-only ranking order, with the standard retry. | Yes | WP-v1 row `P2` (answer, tokens, calls, `policy_time_s` = `unit_wall_s.P`) and `steps.P` (`cost`, `displayed_passages`, `prompt_eval_s`, `eval_s`) |
| **P1 (new)** | The first request of P2 only. The answer is P2's answer if P2 made 1 call; otherwise NOT_FOUND. The same rule as U1. | No | WP-v1 row `P1`. Tokens and Ollama durations from the first request. Time = the P2 time when no retry was made; otherwise the `wall_s` of the first request (the U1 rule, `PROTOCOL_P.md` section 2) |
| **C** | Conditional LER: TOP4 read first. Only if the TOP4 final answer is NOT_FOUND, LER adds 2 passages, and the reader reads E0 + 2 with its own retry. Otherwise C = TOP4. | Yes, in each read | CR-v1 `LER.answer`; cost = `steps.TOP4.cost` + `steps.LER_REPAIR.cost` when triggered; time `unit_wall_s.LER` |

**Two reconstruction rules for the "no retry" time.** Top-k_1 uses "step time − retry wall time". U1 and P1 use "first-request
wall time". The difference is the small overhead outside the requests (about 0.1 s or less). Each rule is the rule of
its source study, and both were kept unchanged.

---

## 4. Metric definitions
The definitions are the same as in cost analysis v1. They are repeated here in short form, so that this report stands alone.

### 4.1 Unit and aggregation
- **Unit:** one question-execution (policy p, cohort c, execution e, question q). There are 13,500 for each policy.
- **Value for each question:** the mean over the 3 executions.
- **Aggregate:** the mean over the 9 groups (cohort × dataset) of the group means. This is equal to the mean over the 4,500 questions.
- The percentiles, the maximum, the GPU share and the decode speed use all 13,500 question-executions of a policy.

### 4.2 Accuracy
| Name | Definition |
|---|---|
| `em`, `f1` | Project scorer, variant B: the maximum `exact_match` / `token_f1` of `cessa_phase1/evaluation/metrics_answer.py` over the references (gold answer + `answer_aliases`; for 2Wiki also `alias_sensitivity_v1/mapping/alias_refs.json`). NOT_FOUND = 0 |
| `coverage` (answered) | 1 if the answer is not NOT_FOUND |
| `wrong_zero_f1` | Answered and F1 = 0 |
| `abstain` | 1 − coverage |
| `utility_c` | (1 + c)·em − c·coverage = exact − c·(answered but not exact), for c = 0.5, 1, 2 |

### 4.3 Tokens and calls
| Name | Definition |
|---|---|
| `input_tokens`, `output_tokens` | Ollama `prompt_eval_count` and `eval_count`, summed over the requests of the policy. Output tokens include the hidden reasoning of the model |
| `reader_calls`, `reads`, `retries` | Requests; distinct passage sets read (C: 2 if triggered; all others 1); `retries` = calls − reads |
| `ce_pairs` | Cross-encoder pairs of the LER selection (0 for Top-k, P1 and P2). The shared question ranking adds `qrank_ce_pairs` (mean 13.314) to every policy |
| `passages_final` | Passages shown in the final read (P1, P2: the pool size) |
| `tokens_per_exact` | `total_tokens` / `em` |

### 4.4 Time, GPU and CPU side (seconds for each question)
| Name | Definition |
|---|---|
| `policy_s` | The policy clock of the source run (section 3) |
| `prep_s`, `qrank_s` | Shared question preparation and question-only ranking. They are outside every policy clock. Each source run records its own values |
| `e2e_s` | `prep_s` + `qrank_s` + `policy_s` = time from the query to the final answer. The retrieval that builds the pool and model loading are not included |
| `reader_prompt_s`, `reader_gen_s` | Ollama `prompt_eval_duration` and `eval_duration`, summed over the requests |
| `gpu_s` | `qrank_ce_s` + `selection_ce_s` + `reader_prompt_s` + `reader_gen_s` |
| `other_s` (CPU side) | `e2e_s` − `gpu_s` |
| `gpu_share` | Σ`gpu_s` / Σ`e2e_s`. **It is not the GPU use in percent** |
| `decode_ms_per_output_token` | 1,000 × Σ`reader_gen_s` / Σ`output_tokens` (not given for U1) |

### 4.5 Resource sampler values (P only; `WP_RESOURCES.csv`, `ALL_IN_ONE.md` Table 6)
| Name | Definition |
|---|---|
| `gpu_util_pct_mean`, `gpu_power_w_mean` | Mean of the 2-s `nvidia-smi` samples of the whole device during the execution |
| `energy_kwh` | Σ power × Δt over the samples. Δt is the time to the next sample, cut at 10 s. Thus, the stop gap in c102_e1 is not counted |
| `energy_kj_per_question` | `energy_kwh` × 3,600 / 1,500 |
| `gpu_mem_used_gb_peak`, `runner_rss_gb_peak`, `ollama_rss_gb_peak` | Maximum sample (1 GB = 1,024 MiB) |
| `runner_cpu_pct_mean`, `ollama_cpu_pct_mean`, `system_cpu_pct_mean` | Mean process CPU % (100% = one thread; the Ollama value adds its threads) and whole-system CPU % (of 112 threads) |

### 4.6 Paired contrasts
- **Contrast:** Δ = first policy − second policy, for each question (3-execution means).
- **Bootstrap:** stratified by the 9 cohort × dataset groups. 20,000 replicates; `random.Random(20261002)`, one
  `randrange(n)` for each draw, with the groups in the order (101, hotpotqa), (101, 2wiki), (101, musique), (102, …), (103, …).
  This is the CR-v1 and CAO-v1 draw stream.
- **Same draws for all columns.** The draws depend only on the group sizes. Thus, the v1 contrasts are reproduced exactly (step 1, check 14), and the C − P2 time contrasts in `E2E_CONTRASTS.csv` use the same resamples as the step 1 contrasts (step 2, check 4).
- **Interval:** the 95% interval uses the `quant` rule of `common_reader_v1/analyze_common_reader.py`. Its sign is "positive", "negative" or "includes 0".
- **Populations:** the aggregate (9 groups) and each dataset (3 groups).
- **Contrasts (`CONTRASTS_VS_C.csv`, 21 pairs × 12 metrics × 4 populations = 1,008 rows):**
  - the 14 v1 pairs: C − each of the 8 other v1 policies; U1 − Top-k_1; U2 − Top-k;
  - **primary (new):** C − P2;
  - **secondary (new, descriptive):** C − P1, P2 − U2, P2 − Top-8, P1 − U1, P1 − Top-8_1, P2 − P1.
- **Pre-specified time contrast (`E2E_CONTRASTS.csv`, 16 rows):** C − P2 for `e2e_s`, `gpu_s`, `other_s` and `policy_s`.
- **Multiplicity:** there is one primary contrast. No adjustment is made for the others. They are descriptive.

---

## 5. Computation (scripts, order and commands)
Run all commands from `RECOVER/` with `/home/jovyan/anaconda3/envs/care/bin/python -I`.

| Step | Script (code folder) | Reads | Writes (study folder) | Runtime |
|---|---|---|---|---|
| 1 | `analyze_costs.py` | CR-v1, U and WP-v1 rows and requests; WP-v1 status files and manifests; gold files; alias refs; published level files and `cost_analysis_v1/` outputs (for checks) | `LEVELS.csv`, `DATASET_LEVELS.csv`, `EFFICIENCY_VS_TOP4.csv`, `CONTRASTS_VS_C.csv`, `WHOLE_POOL_ESTIMATE.json`, `validation.json` | about 2 min |
| 2 | `analyze_compute.py` | The same rows and requests; `LEVELS.csv`; resource-sampler files; page-log offsets; `memory.csv`; `ollama_settings.json`; `cost_analysis_v1/COMPUTE_LEVELS.csv` | `COMPUTE_LEVELS.csv`, `COMPUTE_MEMORY.json`, `E2E_CONTRASTS.csv`, `WP_RESOURCES.csv`, `ALL_IN_ONE.md`, `ALL_IN_ONE.csv`, `validation_compute.json` | about 1 min |
| 3 | `session_decode_check.py` | CR-v1 and WP-v1 `requests.jsonl` | `DECODE_SESSION_CHECK.csv` | about 1 min |
| 4 | `export_per_question.py` | The step 1–2 inputs | `export/per_question.csv` (148,500 rows), `export/references.jsonl` (4,500), `export/run_facts.json`, `export/wp_resources/` (9 files), `export/wp_ui_log_offsets.txt`, `export/INPUT_HASHES.sha256` (98 input files) | about 2 min |
| 5 | `recompute_from_export.py --root reports/ler_tkde_validation_v1/cost_analysis_v2` | The export and the step 1–3 outputs **only** (numpy; no project code) | `recompute_report.json` | about 2.5 min |
| 6 | `build_handover.py` | `HANDOVER_MAIN.md`, `ALL_IN_ONE.md`, the CSV/JSON outputs, one row file each of CR-v1, U and WP-v1 (Appendices F–G) | `HANDOVER.md` | < 10 s |

**Deterministic outputs.** All CSV files, `ALL_IN_ONE.*`, `COMPUTE_MEMORY.json`, `WHOLE_POOL_ESTIMATE.json`, the export
files and `HANDOVER.md` are deterministic. A rerun gives the same bytes. The `validation*.json` and
`recompute_report.json` files contain a runtime field, so their bytes change.

**The v2 scripts are the v1 scripts with additions.** Run `diff` between `cost_analysis_v1/` and `cost_analysis_v2/` in
the code folder to see every change. `session_decode_check.py` is new.

---

## 6. Validation done

### 6.1 Server checks, step 1 (`validation.json`: 14 of 14 pass)
1. 9 × 1,500 CR-v1 rows and 9 × 1,500 U rows.
2. The same question set in each cohort and execution (CR-v1, U).
3. 9 × 1,500 WP-v1 rows, with the same question set as CR-v1 in each cohort and execution.
4. WP-v1: the 9 status files say COMPLETE, 1,500 rows and no gold use.
5. WP-v1: the protocol file hash and the protocol hash in all 9 manifests are `6f4c9152…`. There is one model digest, one Ollama version and one set of code hashes in all 9 manifests.
6. WP-v1: every saved request belongs to a row (0 discarded requests).
7. The same question set in all 3 executions.
8. The Top-k "_1" first-request records agree with the step records (0 differences).
9. The Top-k "_1" times are positive.
10. **WP-v1 P1 and P2 records agree (0 differences in 7 rules):**
    - P2 tokens and calls = the step cost;
    - P2 time = `unit_wall_s.P`;
    - P1 tokens = the first request;
    - the P1 answer rule;
    - P1 time = the P2 time when no retry was made, otherwise the first-request wall time;
    - exactly 2 requests, the second of kind "retry", when retried;
    - P reads every pool passage.
11. The P1 times are positive.
12. Reproduction of the published F1, EM, tokens and time of CR-v1 and CAO-v1 to 1e-6 (as in v1).
13. **`cost_analysis_v1/LEVELS.csv` is reproduced exactly** for the 9 v1 policies (every column, relative tolerance 1e-12).
14. **`cost_analysis_v1/CONTRASTS_VS_C.csv` is reproduced exactly:** all 672 rows (delta, interval and sign).

### 6.2 Server checks, step 2 (`validation_compute.json`: 10 of 10 pass)
1. 13,500 question-executions for each policy.
2. The policy time equals `LEVELS.csv` for every policy.
3. GPU time ≤ end-to-end time on every question-execution.
4. Same draw stream: the C − P2 policy-time interval of `E2E_CONTRASTS.csv` equals the step 1 interval.
5. Time sensitivity: the page log did not grow during WP-v1. Thus, 0 questions are flagged, and the sensitivity analysis equals the main analysis.
6. Resource sampler: 9 files. There is no gap longer than 10 s, except the stop in c102_e1.
7. One cross-encoder resident size in CR-v1 and U (2,174.07 MB).
8. The question-ranking pairs are the same in the CR-v1 and U rows of every question-execution.
9. The question-ranking pairs are the same in the CR-v1 and WP-v1 rows of every question-execution.
10. **`cost_analysis_v1/COMPUTE_LEVELS.csv` is reproduced exactly** for the 9 v1 policies.

### 6.3 Standalone recompute (`recompute_report.json`: 101 of 101 pass with 20,000 replicates)
1. **Export completeness:** 148,500 rows and 4,500 reference sets. Every policy × execution × question is present.
2. **Independent rescoring:** a verbatim copy of the project scorer rescores all 148,500 answers. There are 0 differences in EM, F1, answered and `wrong_zero_f1`.
3. **Internal consistency:**
   - retries = calls − reads; 1 ≤ reads ≤ 2; calls ≤ 2 × reads; GPU time ≤ end-to-end time;
   - U1, Top-k_1 and P1 follow the first-request rule;
   - P1 and P2 show the same passages, and P2 has no cross-encoder or selection time;
   - C = Top-4 when C made one read.
4. **Recomputation from the export alone, compared with the delivered files to 1e-9:**
   - every column of `LEVELS.csv` (11 policies), `DATASET_LEVELS.csv` (33 rows), `EFFICIENCY_VS_TOP4.csv` (10);
   - `COMPUTE_LEVELS.csv` (11), `COMPUTE_MEMORY.json` (including the WP-v1 values), `ALL_IN_ONE.csv` (11);
   - `WP_RESOURCES.csv` (9 executions, from the raw sampler files);
   - the time sensitivity check (page-log offsets).
5. **All 1,008 contrast rows and all 16 time-contrast rows:** delta, 95% interval and sign are recomputed with the same draw stream. All are equal to the delivered values.

### 6.4 Other checks
- **The v1 export is a subset of the v2 export.** The 121,500 rows of the 9 v1 policies in `export/per_question.csv`
  are the same as `cost_analysis_v1/export/per_question.csv` (sorted sha256 `82ec32d8…` for both). `references.jsonl` is byte-identical.
- **WP-v1 checks before the scored runs** (`whole_pool_v1/checks/prompt_check_c101_e1/prompt_check_summary.json`, `smoke/`):
  - for all 1,500 questions of c101_e1, the TOP8 evidence, the TOP8 prompt and the question signature of the WP-v1 code are equal to CR-v1;
  - every whole-pool prompt contains every pool title;
  - the whole-pool prompts have a median of 6,592 and a maximum of 20,540 characters;
  - a smoke run with the 6 largest prompts passed, and the resume test passed.
- **Earlier checks that this analysis uses but did not repeat:** the CR-v1 alias rescoring (54,000 answers, 0 mismatches); the CAO-v1 checks (30/30, including the selector equality on 5,127 triggers).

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
| P1 (whole pool, no retry) | 13.31 | 61.5% | 53.7% | 73.2% | 6.8% | 2,418 | 0.342 | 0.147 |
| P2 (whole pool) | 13.31 | 64.4% | 56.0% | 77.4% | 7.7% | 2,520 | 0.346 | 0.133 |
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
| P1 (whole pool, no retry) | 1,831 | 741 | 2,572 | 1.00 | 0.00 | 0.0% | 13.3 | 4,788 |
| P2 (whole pool) | 2,405 | 953 | 3,359 | 1.25 | 0.25 | 0.0% | 13.3 | 5,998 |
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
| P1 (whole pool, no retry) | 0.001 | 0.17 | 0.00 (0.00) | 0.32 | 6.41 | 0.10 | **6.99** | 6.7 | 9.6 | 12.9 | 21.8 |
| P2 (whole pool) | 0.001 | 0.17 | 0.00 (0.00) | 0.42 | 8.24 | 0.12 | **8.95** | 7.3 | 16.4 | 23.2 | 37.6 |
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
| P1 (whole pool, no retry) | 6.90 | 98.6% | 0.10 | 12.8 | 13.0 | 515 |
| P2 (whole pool) | 8.83 | 98.6% | 0.12 | 15.8 | 16.0 | 402 |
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
| Whole-GPU memory in use, peak (WP-v1 sampler) | 11.0–11.4 GB | P1, P2 (one process pair) |
| Runner process RAM (CPU), peak | 1.6–2.8 GB | WP-v1 runs |
| Ollama process RAM (CPU), peak | 11.9–15.0 GB | WP-v1 runs |

### Table 6. Measured GPU and CPU use of the whole-pool runs (P only; WP-v1 resource sampler, every 2 s)

| Execution | Sampled hours | Mean GPU use | Mean GPU power | Energy | Energy for each question | Mean CPU use: runner / Ollama / whole system |
|---|---|---|---|---|---|---|
| c101_e1 | 3.47 | 87.5% | 235 W | 0.82 kWh | 1.96 kJ | 3.2% / 2,816.2% / 34.7% |
| c101_e2 | 3.87 | 79.3% | 228 W | 0.88 kWh | 2.12 kJ | 2.7% / 2,783.3% / 63.2% |
| c101_e3 | 3.55 | 86.3% | 234 W | 0.83 kWh | 2.00 kJ | 3.1% / 2,817.4% / 42.8% |
| c102_e1 | 3.61 | 85.9% | 235 W | 0.85 kWh | 2.03 kJ | 3.3% / 2,804.7% / 38.9% |
| c102_e2 | 3.74 | 85.3% | 232 W | 0.87 kWh | 2.08 kJ | 2.9% / 2,811.6% / 46.2% |
| c102_e3 | 4.19 | 75.3% | 228 W | 0.96 kWh | 2.30 kJ | 2.5% / 2,656.6% / 73.4% |
| c103_e1 | 3.80 | 80.4% | 230 W | 0.87 kWh | 2.10 kJ | 2.8% / 2,789.8% / 59.5% |
| c103_e2 | 3.51 | 87.8% | 234 W | 0.82 kWh | 1.97 kJ | 3.2% / 2,824.3% / 36.6% |
| c103_e3 | 3.95 | 77.1% | 231 W | 0.91 kWh | 2.19 kJ | 2.7% / 2,772.9% / 67.3% |
| **Mean of 9** | 3.74 | **82.8%** | **232 W** | 0.87 kWh | **2.08 kJ** | 2.9% / 2,786.3% / 51.4% |

### Table 7. Pre-specified time contrast C − P2 (seconds for each question; paired stratified bootstrap, 20,000 replicates, 95%)

| Population | End to end | GPU time | CPU-side time | Policy time |
|---|---|---|---|---|
| aggregate | +2.67 [+2.51, +2.83] | +2.65 [+2.49, +2.80] | +0.02 [+0.02, +0.02] | +2.67 [+2.51, +2.83] |
| hotpotqa | +0.19 [-0.01, +0.39] | +0.19 [-0.00, +0.40] | -0.00 [-0.01, -0.00] | +0.19 [-0.01, +0.40] |
| 2wiki | +3.41 [+3.14, +3.68] | +3.37 [+3.10, +3.64] | +0.04 [+0.03, +0.04] | +3.41 [+3.14, +3.68] |
| musique | +4.41 [+4.08, +4.75] | +4.38 [+4.05, +4.71] | +0.03 [+0.03, +0.04] | +4.41 [+4.08, +4.75] |

### Notes and limits
- **GPU time** is the sum of the cross-encoder time and the reader prompt-reading and generation times that Ollama reports. **CPU-side time** is the end-to-end time minus the GPU time: Python code, HTTP calls, answer parsing, admission and waits.
- **GPU share** is the part of the end-to-end time in which the GPU works for this question. It is not the GPU use in percent. The runs sent one request at a time (OLLAMA_NUM_PARALLEL = 1) and used less than 10 GB of the 40 GB GPU, so the questions-for-each-hour values are for one request at a time.
- **Memory units:** 1 GB = 1,024 MB. The reader size is the Ollama `size_vram` value; the other GPU values are the nvidia-smi and torch values that the runs recorded.
- **CPU use in percent, GPU use in percent, power and energy** are recorded only for the WP-v1 runs (Table 6). They are whole-device values, so they include the idle policy-inference page and the resident cross-encoder; the energy includes the idle power of the GPU. The earlier policies have no such record, so Table 6 is not used in any contrast.
- **Not included in the end-to-end time:** the retrieval that builds the passage pool (the pools are fixed inputs of these closed-pool studies) and model loading (models stay loaded).
- **Memory for each policy:** the four CR-v1 policies ran in one process pair, so the whole-GPU peak cannot be divided by policy. The only memory that changes by policy is the extra cross-encoder memory for the LER selection (C and U). The reader uses the same 32,768-token context for all policies.
- **Top-k, no retry:** the time is the step time minus the wall time of the retry request (a reconstruction). U1 and P1 time is the CAO-v1 reconstruction: the read time when no retry was made, otherwise the wall time of the first request.
- **Runs:** CR-v1 in October, CAO-v1 in November and WP-v1 from 2026-11-30 to 2026-12-02. The GPU model, the reader digest and the configuration are the same. The decode speed is 8.0 ms for each output token for CR-v1 and CAO-v1, and 8.65 ms for WP-v1 (longer prompts; see `RESULTS.md`). A slower decode makes the P1 and P2 times longer, so the C − P2 time contrast is not in favour of P2 for this reason.
- **Whole pool for every question (P1, P2):** WP-v1, `whole_pool_v1/PROTOCOL_P.md`. P reads every passage of the closed pool (10–20 passages) in the question-only ranking order, with the same 1,800-character cut as all policies.
- **Time sensitivity:** the policy-inference page did no job during WP-v1 (its log did not grow), so no question is removed and the sensitivity analysis equals the main analysis.

### 7.1 Key paired contrasts (from `CONTRASTS_VS_C.csv`, aggregate, 95%; all rows in Appendix E)
Accuracy columns are in points (× 100). The score c = 1 column is on its own scale (exact = +1, wrong = −1).

| Contrast | ΔF1 (points) | ΔEM (points) | ΔAnswered (points) | ΔScore c=1 | ΔTokens | ΔPolicy time (s) |
|---|---|---|---|---|---|---|
| C − P2 | -0.23 [-0.90, +0.44] | -0.19 [-0.88, +0.50] | -0.20 [-0.89, +0.51] | -0.002 [-0.013, +0.009] | -335 [-377, -294] | +2.67 [+2.51, +2.83] |
| C − P1 | +2.64 [+1.92, +3.36] | +2.07 [+1.36, +2.80] | +3.92 [+3.14, +4.70] | +0.002 [-0.009, +0.013] | +451 [+398, +505] | +4.63 [+4.44, +4.83] |
| P2 − U2 | +1.65 [+0.99, +2.31] | +1.30 [+0.64, +1.98] | +2.85 [+2.15, +3.55] | -0.002 [-0.013, +0.008] | +1,221 [+1,194, +1,247] | +1.03 [+0.96, +1.10] |
| P2 − Top-8 | +2.84 [+2.15, +3.53] | +2.36 [+1.65, +3.04] | +3.73 [+2.97, +4.47] | +0.010 [-0.001, +0.020] | +814 [+789, +840] | +0.91 [+0.84, +0.98] |
| P1 − U1 | +1.16 [+0.50, +1.81] | +1.01 [+0.34, +1.67] | +2.24 [+1.53, +2.96] | -0.002 [-0.012, +0.008] | +926 [+917, +935] | +0.79 [+0.76, +0.83] |
| P1 − Top-8_1 | +2.72 [+2.03, +3.43] | +2.53 [+1.82, +3.24] | +3.60 [+2.82, +4.38] | +0.015 [+0.004, +0.025] | +627 [+620, +635] | +0.82 [+0.79, +0.86] |
| P2 − P1 | +2.87 [+2.54, +3.22] | +2.27 [+1.96, +2.58] | +4.12 [+3.70, +4.54] | +0.004 [-0.000, +0.008] | +786 [+752, +820] | +1.96 [+1.88, +2.05] |
| C − U2 | +1.42 [+0.95, +1.89] | +1.11 [+0.61, +1.62] | +2.65 [+2.19, +3.12] | -0.004 [-0.013, +0.005] | +886 [+845, +926] | +3.70 [+3.55, +3.86] |
| C − Top-8 | +2.61 [+1.86, +3.34] | +2.16 [+1.40, +2.90] | +3.53 [+2.74, +4.29] | +0.008 [-0.003, +0.019] | +480 [+439, +521] | +3.59 [+3.43, +3.75] |
| C − U1 | +3.80 [+3.25, +4.36] | +3.08 [+2.51, +3.67] | +6.16 [+5.57, +6.76] | +0.000 [-0.010, +0.010] | +1,378 [+1,324, +1,432] | +5.43 [+5.23, +5.63] |

The end-to-end time contrast C − P2 is in Table 7 above (`E2E_CONTRASTS.csv`). It is equal to the policy-time contrast
plus the difference of the shared parts. The shared parts are about 0.17 s in both sources (Table 3).

### 7.2 C and P2 by dataset (from `DATASET_LEVELS.csv` and `CONTRASTS_VS_C.csv`)

| Dataset | F1: C / P2 | C − P2 F1 (points) | Tokens: C / P2 | C − P2 tokens | Policy time: C / P2 (s) | C − P2 policy time (s) | Passages in final read: C / P2 |
|---|---|---|---|---|---|---|---|
| hotpotqa | 76.18% / 74.80% | +1.38 [+0.41, +2.37] | 1,950 / 2,578 | -628 [-681, -575] | 7.61 / 7.42 | +0.19 [-0.01, +0.40] | 4.27 / 9.95 |
| 2wiki | 74.81% / 74.65% | +0.16 [-0.77, +1.07] | 2,846 / 2,178 | +668 [+595, +742] | 10.38 / 6.97 | +3.41 [+3.14, +3.68] | 4.84 / 10.00 |
| musique | 41.41% / 43.65% | -2.24 [-3.75, -0.73] | 4,275 / 5,320 | -1,044 [-1,135, -956] | 16.37 / 11.96 | +4.41 [+4.08, +4.75] | 5.17 / 19.99 |

---

## 8. The whole pool: measured values, the earlier estimate and the session check

### 8a. Measured values against the v1 estimate
The v1 handover (section 8a) gave an estimate before WP-v1 ran.
- **Totals:** the measured tokens and calls agree well with the estimate.
- **Time:** the measured policy time is longer than the estimate, partly because of the slower session (section 8c).
- **By dataset:** the fit is less good. It gives too many input tokens for 2Wiki, which has short passages, and too few for HotpotQA.

The v1 estimate used a linear fit of input tokens for each reader call: 244.99 + 124.66 × passages.

| Dataset | Passages read (pool size) | v1 fit: input tokens of one call | Measured: input tokens of the first P2 request |
|---|---|---|---|
| hotpotqa | 9.95 | 1,486 | 1,602 |
| 2wiki | 10.00 | 1,492 | 1,163 |
| musique | 19.99 | 2,737 | 2,728 |

| Value for each question | v1 estimate (assumptions) | Measured P2 (WP-v1) |
|---|---|---|
| Total tokens | about 3,300 | 3,359 |
| Reader calls | about 1.25 | 1.249 |
| Output tokens | about 935 | 953 |
| Policy time | 8.0–8.5 s | 8.78 s |

**Correction to the v1 handover, section 8a.** The v1 text said that the estimate is "a lower limit, because a
whole-pool read does not cut passages at 1,800 characters". WP-v1 uses the same 1,800-character cut as all policies
(`PROTOCOL_P.md` section 3), so that remark does not apply. In 9.9% of the P question-executions, at least one passage was cut.

### 8b. Whole pool as the repair after NOT_FOUND — a different frame (unchanged from v1)
**Source:** `AV2_AV3/REPORT_THREE_COHORTS.md`, sha 37a565f5…, section 2 table and section 3. This frame uses the earlier
AV2/AV3 pipeline and the project scorer before the alias update, so its numbers are not directly comparable.
- LER − whole-pool repair, F1: cohort 101 −0.0123 [−0.0223, −0.0023]; 102 −0.0175 [−0.0274, −0.0076]; 103 −0.0119 [−0.0212, −0.0028].
- On the 1,462 triggers, LER uses 2,723 total tokens and the whole-pool repair uses 4,436 for each trigger.

That frame and WP-v1 show the same direction: reading the whole pool is at least as accurate as the LER selection
of 2 passages, but it costs more input tokens.

### 8c. Session check: decode speed (`DECODE_SESSION_CHECK.csv`; `PROTOCOL_P.md` section 9)

| Prompt tokens of the request | CR-v1: ms for each output token (requests) | WP-v1: ms for each output token (requests) | WP-v1 − CR-v1 (ms) |
|---|---|---|---|
| 0-600 | 7.958 (5,358) | 8.480 (90) | 0.523 |
| 600-900 | 8.003 (21,245) | 8.538 (1,208) | 0.534 |
| 900-1200 | 8.048 (20,043) | 8.599 (2,187) | 0.551 |
| 1200-1500 | 8.076 (10,785) | 8.604 (2,863) | 0.528 |
| 1500-1800 | 8.093 (3,665) | 8.625 (2,392) | 0.532 |
| 1800-2200 | 8.112 (962) | 8.647 (2,244) | 0.535 |
| 2200-2800 | 8.131 (104) | 8.685 (3,039) | 0.555 |
| 2800-4000 | 8.167 (10) | 8.717 (2,651) | 0.550 |
| 4000-max | — (0) | 8.694 (182) | — |

| WP-v1 execution | ms for each output token (all requests) |
|---|---|
| c101_e1 | 8.092 |
| c101_e2 | 9.017 |
| c101_e3 | 8.232 |
| c102_e1 | 8.232 |
| c102_e2 | 8.372 |
| c102_e3 | 9.544 |
| c103_e1 | 8.906 |
| c103_e2 | 8.113 |
| c103_e3 | 9.306 |

**Interpretation:**
- At every prompt length, WP-v1 is 0.52–0.56 ms slower for each output token than CR-v1. Thus, the cause is the session, not the longer prompts.
- The speed changed by execution. In the slow executions, the whole-system CPU use was higher, from other work on the shared server (Table 6).
- **Effect on the results:** the P1 and P2 times are slightly too long. If P2 had decoded at the CR-v1 speed, its generation time would be about 6% shorter. The C − P2 time difference is thus a lower bound.
- Tokens and accuracy do not depend on the decode speed.

---

## 9. Limits and required disclosures
1. **Three session periods:** CR-v1 in October, CAO-v1 in November and WP-v1 from 2026-11-30 to 2026-12-02. The reader digest, Ollama version and configuration are the same. The WP-v1 decode is slower (section 8c). Time contrasts between sources include session differences. Token and accuracy contrasts do not.
2. **Reconstructed times:** the Top-k_1, U1 and P1 times are reconstructions (section 3).
3. **C without a retry cannot be made from the saved data.** The repair ran only after the TOP4 retry.
4. **Resource sampler values are for P only.** They are whole-device values. They include the idle policy-inference page, the resident cross-encoder and the GPU idle power (about 113 W at the start, at 0% use). The earlier policies have no such record, so these values are not used in any contrast.
5. **Not included in the end-to-end time:** the retrieval that builds the closed pool (fixed inputs) and model loading (warm models).
6. **Closed pools:** the whole pool is the closed pool of the benchmark, mostly 10 (HotpotQA, 2Wiki) or 20 (MuSiQue) passages. With open retrieval, "the whole pool" has no fixed size. The result does not show what happens with larger pools.
7. **On HotpotQA and 2Wiki, P2 is the same as Top-10.** Only on MuSiQue does P2 read more than 10 passages.
8. **Multiplicity:** one primary contrast. There is no adjustment over the other 1,007 contrast rows.
9. **Scope:** one reader model; three datasets.

---

## 10. How to validate this report

### 10.1 With the ZIP only (no server; Python 3.8+ and numpy)
```bash
unzip LER_COST_ANALYSIS_V2_WHOLE_POOL_2026-12-03.zip && cd LER_COST_ANALYSIS_V2_WHOLE_POOL_2026-12-03
LC_ALL=C sha256sum -c MANIFEST.sha256             # every packaged file (expect: all OK)
python3 code/recompute_from_export.py --root .    # expect {"all_pass": true, "n_checks": 101, "n_failed": 0, "replicates": 20000}
python3 code/recompute_from_export.py --root . --reps 200 --out /tmp/quick.json   # quick test: deltas only
```
The script reads only `export/` and `outputs/`. It writes `recompute_report.json`, which lists each check and any difference.

**Raw WP-v1 data in the ZIP (`whole_pool_v1/`).** These files let a reviewer trace any P1 or P2 value to the saved reader
requests. For example, use Appendix G, or check that `P2.prompt_tokens` = Σ `prompt_eval_count` over `steps.P.cost.request_ids`.
The raw CR-v1 and CAO-v1 runs are not in this ZIP. Their values are in `export/per_question.csv`, and the raw runs are in
the earlier CR-v1 and CAO-v1 packages and on the server.

### 10.2 On the server (full chain from the raw runs)
```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
LC_ALL=C sha256sum -c reports/ler_tkde_validation_v1/cost_analysis_v2/export/INPUT_HASHES.sha256   # 98 input files unchanged
P=/home/jovyan/anaconda3/envs/care/bin/python; C=RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2
$P -I $C/analyze_costs.py && $P -I $C/analyze_compute.py && $P -I $C/session_decode_check.py && $P -I $C/export_per_question.py
$P -I $C/recompute_from_export.py --root reports/ler_tkde_validation_v1/cost_analysis_v2
$P -I $C/build_handover.py
LC_ALL=C sha256sum -c reports/ler_tkde_validation_v1/cost_analysis_v2/MANIFEST.sha256   # server paths
```
After a rerun, all files except `validation.json`, `validation_compute.json` and `recompute_report.json` must be byte-identical.

### 10.3 Spot checks for a reviewer
1. **Appendix G** traces one WP-v1 question-execution (a retry that gave the answer) through the saved row and requests.
2. **Retry rate of P2:** in `per_question.csv`, the share of P2 rows with `reader_calls` = 2 is 24.9%. In 5.2% of all P2 rows, the retry gave an answer (`recovered_by_retry` in the raw rows).
3. **P1 answers:** a P1 answer is NOT_FOUND on every row where P2 made 2 calls.
4. **Pool size:** `passages_final` of P1 and P2 equals the pool size, mean 9.95 / 10.00 / 19.99 by dataset.
5. **Primary contrast by hand:** take the 3-execution mean F1 of C and P2 for each question, then the mean of the 9 group means of the difference. The result is −0.0023.

---

## 11. Files
**Study folder `cost_analysis_v2/`:**
- `HANDOVER.md` (this file, generated) and `HANDOVER_MAIN.md` (its hand-written part);
- `RESULTS.md` (hand-written summary; the CSV files are correct where they differ);
- `ALL_IN_ONE.md` / `.csv`;
- `LEVELS.csv`, `DATASET_LEVELS.csv`, `EFFICIENCY_VS_TOP4.csv`, `CONTRASTS_VS_C.csv`, `COMPUTE_LEVELS.csv`;
- `E2E_CONTRASTS.csv`, `WP_RESOURCES.csv`, `DECODE_SESSION_CHECK.csv` (new in v2);
- `COMPUTE_MEMORY.json`, `WHOLE_POOL_ESTIMATE.json`;
- `validation.json`, `validation_compute.json`, `recompute_report.json`;
- `export/` (`per_question.csv`, `references.jsonl`, `run_facts.json`, `wp_resources/`, `wp_ui_log_offsets.txt`, `INPUT_HASHES.sha256`);
- `run.log`, `run_compute.log`, `recompute_run.log`, `MANIFEST.sha256`.

**Code folder:** `analyze_costs.py`, `analyze_compute.py`, `session_decode_check.py`, `export_per_question.py`,
`recompute_from_export.py`, `build_handover.py`.

**ZIP layout:**
- `HANDOVER.md`, `MANIFEST.sha256`;
- `outputs/` (all study-folder outputs except `export/`);
- `export/`;
- `code/` (the 6 analysis scripts) and `code/whole_pool_v1/` (the WP-v1 runner `pool_runner.py`, `resource_sampler.py` and the driver `run_p.sh`);
- `whole_pool_v1/` (the raw WP-v1 study folder: `PROTOCOL_P.md` and its hash file, `runs/P/c10x_ey/` with `rows.jsonl`, `requests.jsonl`, `status.txt` and `run_manifest.json`, `logs/`, `checks/` and `smoke/`).

**External reports quoted (not read by the scripts):** `AV2_AV3/REPORT_THREE_COHORTS.md` (sha 37a565f5…); `READER_CONTRACT.md` (sha 913d82f6…).

---

## 12. Open items and errata
1. **Manuscript wording (decision for the author).**
   - On these closed pools, C is not shown to be more accurate than a simple read of the whole pool, and C is slower.
   - C's advantages are fewer passages read (4.76 against 13.31), fewer input tokens and 10% fewer total tokens.
   - A claim that the conditional LER is more accurate than reading more passages is not supported.
   - A claim about efficiency (fewer passages and tokens for the same accuracy) is supported, but the time is longer.
   - No manuscript text was drafted.
2. **GitHub:** these results are not pushed. The LER repository is public, so a push needs the approval of the author.
3. **Errata in the v1 handover (`LER_COST_ANALYSIS_V1_HANDOVER.md`):**
   - Section 4.6 and limit 7 say "504 rows". The correct number is 672 (14 pairs × 12 metrics × 4 populations). The v1 recompute report already says 672.
   - Section 8a: see the correction in section 8a above.
   - All v1 numbers are reproduced exactly in v2. The errata change no value.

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
| P1 | 0.6150 | 0.5373 | 0.7324 | 0.5373 | 0.1951 | 0.0683 | 0.2676 | 0.4397 | 0.3421 |
| P2 | 0.6437 | 0.5599 | 0.7736 | 0.5599 | 0.2136 | 0.0773 | 0.2264 | 0.4531 | 0.3463 |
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
| P1 | 0.1470 | 2,572.4 | 1,831.0 | 741.4 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 13.31 |
| P2 | 0.1327 | 3,358.5 | 2,405.2 | 953.4 | 1.2486 | 0.2486 | 1.0000 | 0.0000 | 13.31 |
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
| P1 | 6.8222 | 2,417.7 | 307.3 | 1,204.3 | 0.7336 | 0.0000 | 4,788.0 | 12.70 | 1.8613 |
| P2 | 8.7833 | 2,519.7 | 347.7 | 1,019.0 | 0.7238 | 0.0000 | 5,998.2 | 15.69 | 2.2299 |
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
| P1 | 0.0052 | [0.6193, 0.6093, 0.6163] | 2,391 | 6.5653 | 3,877 | 9.3662 | 4,921 | 12.72 | 21.51 |
| P2 | 0.0017 | [0.6434, 0.6421, 0.6454] | 2,577 | 7.1329 | 6,802 | 16.14 | 9,559.0 | 22.88 | 37.30 |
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
| P1 | 8.6420 | 527.7 |
| P2 | 8.6465 | 409.9 |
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
| P1 | hotpotqa | 0.7282 | 0.6000 | 0.8840 | 0.0807 | 2,331.0 | 1.0000 | 6.6698 | 9.9527 |
| P1 | 2wiki | 0.7253 | 0.6702 | 0.8022 | 0.0424 | 1,804.1 | 1.0000 | 5.8098 | 10.00 |
| P1 | musique | 0.3913 | 0.3416 | 0.5109 | 0.0818 | 3,582.0 | 1.0000 | 7.9870 | 19.99 |
| P2 | hotpotqa | 0.7480 | 0.6136 | 0.9116 | 0.0860 | 2,577.9 | 1.0951 | 7.4211 | 9.9527 |
| P2 | 2wiki | 0.7465 | 0.6884 | 0.8280 | 0.0451 | 2,177.9 | 1.1820 | 6.9697 | 10.00 |
| P2 | musique | 0.4365 | 0.3778 | 0.5811 | 0.1007 | 5,319.8 | 1.4687 | 11.96 | 19.99 |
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
| P1 | 427.3 | 10.03 | 611.3 | -0.7992 | 6,437.5 | -8.4155 | 60.96 |
| P2 | 529.3 | 12.90 | 1,397.5 | 1.1619 | 11,880.4 | 9.8776 | 108.3 |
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
| P1 | 0.0006 | 0.1701 | 0.0000 | 0.0000 | 0.3188 | 6.4070 | 6.8222 | 6.9930 | 6.8959 | 0.0971 |
| P2 | 0.0006 | 0.1701 | 0.0000 | 0.0000 | 0.4156 | 8.2434 | 8.7833 | 8.9541 | 8.8291 | 0.1250 |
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
| P1 | 0.9861 | 6.7347 | 9.5880 | 12.95 | 21.76 | 514.8 | 12.84 | 13.02 |
| P2 | 0.9860 | 7.3001 | 16.35 | 23.16 | 37.55 | 402.1 | 15.77 | 15.99 |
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
 "qrank_ce_pairs_mean": 13.314,
 "wp_ce_resident_mb": [
  2174.06787109375
 ],
 "wp_qrank_ce_extra_mb_mean": 99.43587528935186,
 "wp_qrank_ce_extra_mb_max": 178.8037109375,
 "wp_resources_mean_of_9": {
  "sampled_h": 3.7441689415551997,
  "gpu_util_pct_mean": 82.75593877026495,
  "gpu_power_w_mean": 232.10134598527708,
  "energy_kwh": 0.8685422211524778,
  "energy_kj_per_question": 2.0845013307659475,
  "gpu_mem_used_gb_peak": 11.14626736111111,
  "runner_cpu_pct_mean": 2.947219115583978,
  "runner_rss_gb_peak": 1.7323676215277777,
  "ollama_cpu_pct_mean": 2786.324737639783,
  "ollama_rss_gb_peak": 14.210329861111111,
  "system_cpu_pct_mean": 51.3909475912258,
  "p2_reader_gen_s_per_question": 8.243414484867337
 },
 "wp_resources_range_of_9": {
  "sampled_h": [
   3.47402527001169,
   4.190814661648538
  ],
  "gpu_util_pct_mean": [
   75.266530334015,
   87.76382563435263
  ],
  "gpu_power_w_mean": [
   228.339672801636,
   235.4366474938373
  ],
  "energy_kwh": [
   0.8180839244164249,
   0.9569357342220134
  ],
  "energy_kj_per_question": [
   1.9634014185994195,
   2.2966457621328322
  ],
  "gpu_mem_used_gb_peak": [
   10.98828125,
   11.38671875
  ],
  "runner_cpu_pct_mean": [
   2.495446489434219,
   3.331710401517547
  ],
  "runner_rss_gb_peak": [
   1.5525390625,
   2.80048828125
  ],
  "ollama_cpu_pct_mean": [
   2656.6063122017717,
   2824.272446324008
  ],
  "ollama_rss_gb_peak": [
   11.8990234375,
   15.0474609375
  ],
  "system_cpu_pct_mean": [
   34.72864420706656,
   73.36229038854806
  ],
  "p2_reader_gen_s_per_question": [
   7.604834014642673,
   9.282074587307996
  ]
 }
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
| C - P2 | f1 | -0.002316 | -0.009021 | +0.004419 | includes 0 |
| C - P2 | em | -0.001926 | -0.008815 | +0.004963 | includes 0 |
| C - P2 | coverage | -0.002000 | -0.008889 | +0.005111 | includes 0 |
| C - P2 | wrong_zero_f1 | +0.000815 | -0.004148 | +0.005778 | includes 0 |
| C - P2 | utility_c0.5 | -0.001889 | -0.010519 | +0.006741 | includes 0 |
| C - P2 | utility_c1 | -0.001852 | -0.012889 | +0.009111 | includes 0 |
| C - P2 | utility_c2 | -0.001778 | -0.018148 | +0.014519 | includes 0 |
| C - P2 | total_tokens | -334.683556 | -376.755704 | -293.537259 | negative |
| C - P2 | input_tokens | -749.121333 | -776.072444 | -722.975852 | negative |
| C - P2 | output_tokens | +414.437778 | +395.512815 | +433.205926 | positive |
| C - P2 | reader_calls | +0.747185 | +0.720667 | +0.773852 | positive |
| C - P2 | policy_s | +2.672416 | +2.514694 | +2.828295 | positive |
| C - P1 | f1 | +0.026393 | +0.019232 | +0.033579 | positive |
| C - P1 | em | +0.020741 | +0.013630 | +0.028000 | positive |
| C - P1 | coverage | +0.039185 | +0.031407 | +0.046963 | positive |
| C - P1 | wrong_zero_f1 | +0.009778 | +0.004963 | +0.014667 | positive |
| C - P1 | utility_c0.5 | +0.011519 | +0.002778 | +0.020259 | positive |
| C - P1 | utility_c1 | +0.002296 | -0.008667 | +0.013333 | includes 0 |
| C - P1 | utility_c2 | -0.016148 | -0.032667 | +0.000222 | includes 0 |
| C - P1 | total_tokens | +451.477556 | +398.062296 | +505.326667 | positive |
| C - P1 | input_tokens | -174.958222 | -206.765111 | -142.885778 | negative |
| C - P1 | output_tokens | +626.435778 | +603.051037 | +649.979259 | positive |
| C - P1 | reader_calls | +0.995778 | +0.963333 | +1.028593 | positive |
| C - P1 | policy_s | +4.633474 | +4.436533 | +4.831274 | positive |
| P2 - U2 | f1 | +0.016515 | +0.009925 | +0.023137 | positive |
| P2 - U2 | em | +0.013037 | +0.006370 | +0.019778 | positive |
| P2 - U2 | coverage | +0.028519 | +0.021481 | +0.035481 | positive |
| P2 - U2 | wrong_zero_f1 | +0.008815 | +0.004222 | +0.013407 | positive |
| P2 - U2 | utility_c0.5 | +0.005296 | -0.003000 | +0.013741 | includes 0 |
| P2 - U2 | utility_c1 | -0.002444 | -0.012889 | +0.008222 | includes 0 |
| P2 - U2 | utility_c2 | -0.017926 | -0.033704 | -0.001926 | negative |
| P2 - U2 | total_tokens | +1220.508444 | +1194.251926 | +1247.172148 | positive |
| P2 - U2 | input_tokens | +1167.582444 | +1146.322370 | +1189.443926 | positive |
| P2 - U2 | output_tokens | +52.926000 | +45.105704 | +60.817778 | positive |
| P2 - U2 | reader_calls | -0.023037 | -0.030222 | -0.015852 | negative |
| P2 - U2 | policy_s | +1.032162 | +0.962796 | +1.101587 | positive |
| P2 - TOP8 | f1 | +0.028385 | +0.021536 | +0.035273 | positive |
| P2 - TOP8 | em | +0.023556 | +0.016519 | +0.030444 | positive |
| P2 - TOP8 | coverage | +0.037259 | +0.029704 | +0.044667 | positive |
| P2 - TOP8 | wrong_zero_f1 | +0.005111 | +0.000667 | +0.009556 | positive |
| P2 - TOP8 | utility_c0.5 | +0.016704 | +0.008333 | +0.025148 | positive |
| P2 - TOP8 | utility_c1 | +0.009852 | -0.000519 | +0.020444 | includes 0 |
| P2 - TOP8 | utility_c2 | -0.003852 | -0.019111 | +0.011852 | includes 0 |
| P2 - TOP8 | total_tokens | +814.462296 | +788.730444 | +840.423259 | positive |
| P2 - TOP8 | input_tokens | +795.781926 | +775.802444 | +815.926815 | positive |
| P2 - TOP8 | output_tokens | +18.680370 | +10.694519 | +26.666222 | positive |
| P2 - TOP8 | reader_calls | -0.033630 | -0.041333 | -0.025852 | negative |
| P2 - TOP8 | policy_s | +0.914335 | +0.843821 | +0.984722 | positive |
| P1 - U1 | f1 | +0.011612 | +0.005014 | +0.018134 | positive |
| P1 - U1 | em | +0.010074 | +0.003407 | +0.016667 | positive |
| P1 - U1 | coverage | +0.022444 | +0.015259 | +0.029630 | positive |
| P1 - U1 | wrong_zero_f1 | +0.008074 | +0.003778 | +0.012444 | positive |
| P1 - U1 | utility_c0.5 | +0.003889 | -0.004222 | +0.012037 | includes 0 |
| P1 - U1 | utility_c1 | -0.002296 | -0.012444 | +0.008074 | includes 0 |
| P1 - U1 | utility_c2 | -0.014667 | -0.029704 | +0.000667 | includes 0 |
| P1 - U1 | total_tokens | +926.060519 | +916.899259 | +935.261259 | positive |
| P1 - U1 | input_tokens | +880.306000 | +871.978222 | +888.631333 | positive |
| P1 - U1 | output_tokens | +45.754519 | +41.797111 | +49.667407 | positive |
| P1 - U1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - U1 | policy_s | +0.794168 | +0.760099 | +0.827674 | positive |
| P1 - TOP8_1 | f1 | +0.027238 | +0.020275 | +0.034253 | positive |
| P1 - TOP8_1 | em | +0.025259 | +0.018222 | +0.032370 | positive |
| P1 - TOP8_1 | coverage | +0.036000 | +0.028222 | +0.043778 | positive |
| P1 - TOP8_1 | wrong_zero_f1 | +0.005630 | +0.001407 | +0.009852 | positive |
| P1 - TOP8_1 | utility_c0.5 | +0.019889 | +0.011593 | +0.028296 | positive |
| P1 - TOP8_1 | utility_c1 | +0.014519 | +0.004148 | +0.024889 | positive |
| P1 - TOP8_1 | utility_c2 | +0.003778 | -0.011481 | +0.019037 | includes 0 |
| P1 - TOP8_1 | total_tokens | +627.183333 | +619.578370 | +634.755704 | positive |
| P1 - TOP8_1 | input_tokens | +599.852000 | +593.248222 | +606.448444 | positive |
| P1 - TOP8_1 | output_tokens | +27.331333 | +23.670815 | +31.016000 | positive |
| P1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - TOP8_1 | policy_s | +0.824879 | +0.793680 | +0.856394 | positive |
| P2 - P1 | f1 | +0.028709 | +0.025354 | +0.032168 | positive |
| P2 - P1 | em | +0.022667 | +0.019556 | +0.025778 | positive |
| P2 - P1 | coverage | +0.041185 | +0.037037 | +0.045407 | positive |
| P2 - P1 | wrong_zero_f1 | +0.008963 | +0.007111 | +0.010889 | positive |
| P2 - P1 | utility_c0.5 | +0.013407 | +0.010000 | +0.016815 | positive |
| P2 - P1 | utility_c1 | +0.004148 | -0.000074 | +0.008296 | includes 0 |
| P2 - P1 | utility_c2 | -0.014370 | -0.020963 | -0.008000 | negative |
| P2 - P1 | total_tokens | +786.161111 | +751.846074 | +820.425704 | positive |
| P2 - P1 | input_tokens | +574.163111 | +548.732667 | +599.677185 | positive |
| P2 - P1 | output_tokens | +211.998000 | +202.667185 | +221.391037 | positive |
| P2 - P1 | reader_calls | +0.248593 | +0.237778 | +0.259481 | positive |
| P2 - P1 | policy_s | +1.961058 | +1.875303 | +2.047742 | positive |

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
| C - P2 | f1 | +0.013846 | +0.004088 | +0.023750 | positive |
| C - P2 | em | +0.013778 | +0.003111 | +0.024667 | positive |
| C - P2 | coverage | +0.011111 | +0.002889 | +0.019556 | positive |
| C - P2 | wrong_zero_f1 | -0.001333 | -0.009333 | +0.006667 | includes 0 |
| C - P2 | utility_c0.5 | +0.015111 | +0.000556 | +0.029889 | positive |
| C - P2 | utility_c1 | +0.016444 | -0.002444 | +0.035778 | includes 0 |
| C - P2 | utility_c2 | +0.019111 | -0.009111 | +0.047778 | includes 0 |
| C - P2 | total_tokens | -627.766667 | -680.940222 | -575.144222 | negative |
| C - P2 | input_tokens | -732.650667 | -764.210889 | -701.202222 | negative |
| C - P2 | output_tokens | +104.884000 | +80.549556 | +129.530222 | positive |
| C - P2 | reader_calls | +0.252667 | +0.219333 | +0.286444 | positive |
| C - P2 | policy_s | +0.191897 | -0.009114 | +0.395639 | includes 0 |
| C - P1 | f1 | +0.033605 | +0.022815 | +0.044686 | positive |
| C - P1 | em | +0.027333 | +0.016000 | +0.038889 | positive |
| C - P1 | coverage | +0.038667 | +0.028667 | +0.048667 | positive |
| C - P1 | wrong_zero_f1 | +0.004000 | -0.004000 | +0.012000 | includes 0 |
| C - P1 | utility_c0.5 | +0.021667 | +0.006778 | +0.036667 | positive |
| C - P1 | utility_c1 | +0.016000 | -0.003333 | +0.035333 | includes 0 |
| C - P1 | utility_c2 | +0.004667 | -0.024000 | +0.033111 | includes 0 |
| C - P1 | total_tokens | -380.909111 | -450.072889 | -309.149333 | negative |
| C - P1 | input_tokens | -568.808222 | -609.175333 | -527.819556 | negative |
| C - P1 | output_tokens | +187.899111 | +157.154667 | +220.128222 | positive |
| C - P1 | reader_calls | +0.347778 | +0.306889 | +0.390000 | positive |
| C - P1 | policy_s | +0.943220 | +0.685584 | +1.211946 | positive |
| P2 - U2 | f1 | -0.001008 | -0.010545 | +0.008480 | includes 0 |
| P2 - U2 | em | -0.008444 | -0.019111 | +0.002000 | includes 0 |
| P2 - U2 | coverage | +0.010000 | +0.002000 | +0.018000 | positive |
| P2 - U2 | wrong_zero_f1 | +0.007556 | -0.000000 | +0.015556 | includes 0 |
| P2 - U2 | utility_c0.5 | -0.017667 | -0.032111 | -0.003778 | negative |
| P2 - U2 | utility_c1 | -0.026889 | -0.045556 | -0.008889 | negative |
| P2 - U2 | utility_c2 | -0.045333 | -0.073111 | -0.018444 | negative |
| P2 - U2 | total_tokens | +726.440444 | +700.033778 | +753.592222 | positive |
| P2 - U2 | input_tokens | +688.360889 | +668.753556 | +708.947556 | positive |
| P2 - U2 | output_tokens | +38.079556 | +27.928444 | +48.296667 | positive |
| P2 - U2 | reader_calls | -0.005333 | -0.014667 | +0.004222 | includes 0 |
| P2 - U2 | policy_s | +0.790335 | +0.701261 | +0.880715 | positive |
| P2 - TOP8 | f1 | +0.005737 | -0.002813 | +0.014435 | includes 0 |
| P2 - TOP8 | em | +0.001111 | -0.008667 | +0.010889 | includes 0 |
| P2 - TOP8 | coverage | +0.011556 | +0.003778 | +0.019556 | positive |
| P2 - TOP8 | wrong_zero_f1 | +0.004000 | -0.002444 | +0.010444 | includes 0 |
| P2 - TOP8 | utility_c0.5 | -0.004111 | -0.017222 | +0.009111 | includes 0 |
| P2 - TOP8 | utility_c1 | -0.009333 | -0.026444 | +0.007778 | includes 0 |
| P2 - TOP8 | utility_c2 | -0.019778 | -0.045556 | +0.006000 | includes 0 |
| P2 - TOP8 | total_tokens | +310.770667 | +287.849333 | +333.815778 | positive |
| P2 - TOP8 | input_tokens | +304.131111 | +288.796000 | +319.631333 | positive |
| P2 - TOP8 | output_tokens | +6.639556 | -3.002222 | +16.177333 | includes 0 |
| P2 - TOP8 | reader_calls | -0.011778 | -0.020444 | -0.003111 | negative |
| P2 - TOP8 | policy_s | +0.649428 | +0.565978 | +0.732519 | positive |
| P1 - U1 | f1 | -0.004837 | -0.015088 | +0.005178 | includes 0 |
| P1 - U1 | em | -0.008444 | -0.019333 | +0.002444 | includes 0 |
| P1 - U1 | coverage | +0.006667 | -0.003111 | +0.016444 | includes 0 |
| P1 - U1 | wrong_zero_f1 | +0.009111 | +0.001556 | +0.017111 | positive |
| P1 - U1 | utility_c0.5 | -0.016000 | -0.030444 | -0.001778 | negative |
| P1 - U1 | utility_c1 | -0.023556 | -0.042444 | -0.005333 | negative |
| P1 - U1 | utility_c2 | -0.038667 | -0.066667 | -0.011778 | negative |
| P1 - U1 | total_tokens | +664.462889 | +652.765778 | +676.473111 | positive |
| P1 - U1 | input_tokens | +629.026000 | +618.372667 | +639.843333 | positive |
| P1 - U1 | output_tokens | +35.436889 | +29.737556 | +41.114222 | positive |
| P1 - U1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - U1 | policy_s | +0.711861 | +0.662730 | +0.760600 | positive |
| P1 - TOP8_1 | f1 | +0.009752 | +0.000531 | +0.019167 | positive |
| P1 - TOP8_1 | em | +0.008000 | -0.002000 | +0.018222 | includes 0 |
| P1 - TOP8_1 | coverage | +0.015111 | +0.006000 | +0.024444 | positive |
| P1 - TOP8_1 | wrong_zero_f1 | +0.003778 | -0.002667 | +0.010222 | includes 0 |
| P1 - TOP8_1 | utility_c0.5 | +0.004444 | -0.008667 | +0.017667 | includes 0 |
| P1 - TOP8_1 | utility_c1 | +0.000889 | -0.016000 | +0.018000 | includes 0 |
| P1 - TOP8_1 | utility_c2 | -0.006222 | -0.031556 | +0.019333 | includes 0 |
| P1 - TOP8_1 | total_tokens | +301.635111 | +293.620222 | +309.765333 | positive |
| P1 - TOP8_1 | input_tokens | +289.941333 | +283.586667 | +296.462667 | positive |
| P1 - TOP8_1 | output_tokens | +11.693778 | +6.777333 | +16.751778 | positive |
| P1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - TOP8_1 | policy_s | +0.645260 | +0.603278 | +0.688194 | positive |
| P2 - P1 | f1 | +0.019759 | +0.014957 | +0.024999 | positive |
| P2 - P1 | em | +0.013556 | +0.009556 | +0.018000 | positive |
| P2 - P1 | coverage | +0.027556 | +0.021556 | +0.033778 | positive |
| P2 - P1 | wrong_zero_f1 | +0.005333 | +0.002889 | +0.008000 | positive |
| P2 - P1 | utility_c0.5 | +0.006556 | +0.001889 | +0.011444 | positive |
| P2 - P1 | utility_c1 | -0.000444 | -0.006667 | +0.005556 | includes 0 |
| P2 - P1 | utility_c2 | -0.014444 | -0.024667 | -0.004889 | negative |
| P2 - P1 | total_tokens | +246.857556 | +211.773333 | +283.716000 | positive |
| P2 - P1 | input_tokens | +163.842444 | +140.283333 | +188.630000 | positive |
| P2 - P1 | output_tokens | +83.015111 | +71.155778 | +95.444222 | positive |
| P2 - P1 | reader_calls | +0.095111 | +0.082000 | +0.109111 | positive |
| P2 - P1 | policy_s | +0.751323 | +0.644156 | +0.864218 | positive |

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
| C - P2 | f1 | +0.001610 | -0.007709 | +0.010737 | includes 0 |
| C - P2 | em | -0.002000 | -0.011556 | +0.007333 | includes 0 |
| C - P2 | coverage | +0.006889 | -0.002000 | +0.015778 | includes 0 |
| C - P2 | wrong_zero_f1 | +0.004667 | -0.001111 | +0.010667 | includes 0 |
| C - P2 | utility_c0.5 | -0.006444 | -0.018111 | +0.005222 | includes 0 |
| C - P2 | utility_c1 | -0.010889 | -0.025333 | +0.003556 | includes 0 |
| C - P2 | utility_c2 | -0.019778 | -0.040889 | +0.000889 | includes 0 |
| C - P2 | total_tokens | +668.109778 | +594.689111 | +741.654667 | positive |
| C - P2 | input_tokens | +195.651778 | +152.651333 | +238.721111 | positive |
| C - P2 | output_tokens | +472.458000 | +439.993778 | +504.893556 | positive |
| C - P2 | reader_calls | +0.821333 | +0.771111 | +0.872222 | positive |
| C - P2 | policy_s | +3.411226 | +3.139551 | +3.681801 | positive |
| C - P1 | f1 | +0.022778 | +0.012087 | +0.033390 | positive |
| C - P1 | em | +0.016222 | +0.005778 | +0.026667 | positive |
| C - P1 | coverage | +0.032667 | +0.022000 | +0.043333 | positive |
| C - P1 | wrong_zero_f1 | +0.007333 | +0.001556 | +0.013333 | positive |
| C - P1 | utility_c0.5 | +0.008000 | -0.004333 | +0.020556 | includes 0 |
| C - P1 | utility_c1 | -0.000222 | -0.015111 | +0.014889 | includes 0 |
| C - P1 | utility_c2 | -0.016667 | -0.038222 | +0.004667 | includes 0 |
| C - P1 | total_tokens | +1041.912444 | +951.442000 | +1133.242667 | positive |
| C - P1 | input_tokens | +441.381111 | +387.041333 | +496.336444 | positive |
| C - P1 | output_tokens | +600.531333 | +563.049333 | +638.440000 | positive |
| C - P1 | reader_calls | +1.003333 | +0.944222 | +1.063111 | positive |
| C - P1 | policy_s | +4.571183 | +4.256016 | +4.890287 | positive |
| P2 - U2 | f1 | +0.001962 | -0.006837 | +0.010950 | includes 0 |
| P2 - U2 | em | +0.005333 | -0.003778 | +0.014444 | includes 0 |
| P2 - U2 | coverage | +0.005333 | -0.003333 | +0.014000 | includes 0 |
| P2 - U2 | wrong_zero_f1 | +0.003111 | -0.002000 | +0.008222 | includes 0 |
| P2 - U2 | utility_c0.5 | +0.005333 | -0.005444 | +0.016111 | includes 0 |
| P2 - U2 | utility_c1 | +0.005333 | -0.007778 | +0.018444 | includes 0 |
| P2 - U2 | utility_c2 | +0.005333 | -0.013111 | +0.023556 | includes 0 |
| P2 - U2 | total_tokens | +361.290000 | +337.557556 | +385.260667 | positive |
| P2 - U2 | input_tokens | +342.676667 | +325.775111 | +359.882444 | positive |
| P2 - U2 | output_tokens | +18.613333 | +8.912444 | +28.260667 | positive |
| P2 - U2 | reader_calls | -0.010444 | -0.020667 | -0.000667 | negative |
| P2 - U2 | policy_s | +0.551735 | +0.466996 | +0.636549 | positive |
| P2 - TOP8 | f1 | +0.031779 | +0.020330 | +0.043817 | positive |
| P2 - TOP8 | em | +0.032444 | +0.020667 | +0.044444 | positive |
| P2 - TOP8 | coverage | +0.034889 | +0.022444 | +0.047556 | positive |
| P2 - TOP8 | wrong_zero_f1 | +0.002667 | -0.003111 | +0.008222 | includes 0 |
| P2 - TOP8 | utility_c0.5 | +0.031222 | +0.018000 | +0.044778 | positive |
| P2 - TOP8 | utility_c1 | +0.030000 | +0.014444 | +0.045778 | positive |
| P2 - TOP8 | utility_c2 | +0.027556 | +0.006222 | +0.049111 | positive |
| P2 - TOP8 | total_tokens | +75.706667 | +49.565111 | +101.526222 | positive |
| P2 - TOP8 | input_tokens | +93.122000 | +76.435333 | +109.605333 | positive |
| P2 - TOP8 | output_tokens | -17.415333 | -28.195111 | -6.635333 | negative |
| P2 - TOP8 | reader_calls | -0.041333 | -0.054222 | -0.028667 | negative |
| P2 - TOP8 | policy_s | +0.375199 | +0.282238 | +0.468448 | positive |
| P1 - U1 | f1 | -0.001410 | -0.011082 | +0.008346 | includes 0 |
| P1 - U1 | em | +0.001556 | -0.008222 | +0.011111 | includes 0 |
| P1 - U1 | coverage | +0.003778 | -0.006222 | +0.013778 | includes 0 |
| P1 - U1 | wrong_zero_f1 | +0.004667 | -0.000667 | +0.010000 | includes 0 |
| P1 - U1 | utility_c0.5 | +0.000444 | -0.010889 | +0.011556 | includes 0 |
| P1 - U1 | utility_c1 | -0.000667 | -0.014222 | +0.012667 | includes 0 |
| P1 - U1 | utility_c2 | -0.002889 | -0.022000 | +0.015778 | includes 0 |
| P1 - U1 | total_tokens | +309.909778 | +299.894889 | +320.064444 | positive |
| P1 - U1 | input_tokens | +292.745333 | +284.524000 | +301.150667 | positive |
| P1 - U1 | output_tokens | +17.164444 | +11.672889 | +22.656222 | positive |
| P1 - U1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - U1 | policy_s | +0.458561 | +0.411491 | +0.506020 | positive |
| P1 - TOP8_1 | f1 | +0.030695 | +0.018927 | +0.042826 | positive |
| P1 - TOP8_1 | em | +0.032000 | +0.020222 | +0.044222 | positive |
| P1 - TOP8_1 | coverage | +0.036889 | +0.024222 | +0.050000 | positive |
| P1 - TOP8_1 | wrong_zero_f1 | +0.006000 | +0.000667 | +0.011556 | positive |
| P1 - TOP8_1 | utility_c0.5 | +0.029556 | +0.016444 | +0.043000 | positive |
| P1 - TOP8_1 | utility_c1 | +0.027111 | +0.012000 | +0.042667 | positive |
| P1 - TOP8_1 | utility_c2 | +0.022222 | +0.001333 | +0.043333 | positive |
| P1 - TOP8_1 | total_tokens | +123.387556 | +116.516222 | +130.455333 | positive |
| P1 - TOP8_1 | input_tokens | +115.636667 | +111.259333 | +120.055333 | positive |
| P1 - TOP8_1 | output_tokens | +7.750889 | +2.787111 | +12.727556 | positive |
| P1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - TOP8_1 | policy_s | +0.514037 | +0.471980 | +0.556389 | positive |
| P2 - P1 | f1 | +0.021168 | +0.016090 | +0.026645 | positive |
| P2 - P1 | em | +0.018222 | +0.013333 | +0.023556 | positive |
| P2 - P1 | coverage | +0.025778 | +0.020000 | +0.032000 | positive |
| P2 - P1 | wrong_zero_f1 | +0.002667 | +0.001111 | +0.004444 | positive |
| P2 - P1 | utility_c0.5 | +0.014444 | +0.009333 | +0.019778 | positive |
| P2 - P1 | utility_c1 | +0.010667 | +0.004889 | +0.016667 | positive |
| P2 - P1 | utility_c2 | +0.003111 | -0.005111 | +0.011111 | includes 0 |
| P2 - P1 | total_tokens | +373.802667 | +335.533778 | +412.992000 | positive |
| P2 - P1 | input_tokens | +245.729333 | +220.230667 | +271.856000 | positive |
| P2 - P1 | output_tokens | +128.073333 | +115.039556 | +141.421333 | positive |
| P2 - P1 | reader_calls | +0.182000 | +0.163778 | +0.200667 | positive |
| P2 - P1 | policy_s | +1.159957 | +1.042209 | +1.280605 | positive |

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
| C - P2 | f1 | -0.022404 | -0.037486 | -0.007320 | negative |
| C - P2 | em | -0.017556 | -0.032444 | -0.002667 | negative |
| C - P2 | coverage | -0.024000 | -0.041556 | -0.006667 | negative |
| C - P2 | wrong_zero_f1 | -0.000889 | -0.012000 | +0.010000 | includes 0 |
| C - P2 | utility_c0.5 | -0.014333 | -0.032333 | +0.003556 | includes 0 |
| C - P2 | utility_c1 | -0.011111 | -0.034000 | +0.011333 | includes 0 |
| C - P2 | utility_c2 | -0.004667 | -0.039111 | +0.029556 | includes 0 |
| C - P2 | total_tokens | -1044.393778 | -1135.437556 | -956.283556 | negative |
| C - P2 | input_tokens | -1710.365111 | -1771.514667 | -1650.670222 | negative |
| C - P2 | output_tokens | +665.971333 | +625.422667 | +706.118889 | positive |
| C - P2 | reader_calls | +1.167556 | +1.114000 | +1.220000 | positive |
| C - P2 | policy_s | +4.414126 | +4.076604 | +4.749975 | positive |
| C - P1 | f1 | +0.022797 | +0.007550 | +0.038278 | positive |
| C - P1 | em | +0.018667 | +0.003778 | +0.033556 | positive |
| C - P1 | coverage | +0.046222 | +0.028222 | +0.064444 | positive |
| C - P1 | wrong_zero_f1 | +0.018000 | +0.007333 | +0.028667 | positive |
| C - P1 | utility_c0.5 | +0.004889 | -0.013000 | +0.022667 | includes 0 |
| C - P1 | utility_c1 | -0.008889 | -0.031556 | +0.013556 | includes 0 |
| C - P1 | utility_c2 | -0.036444 | -0.070667 | -0.002444 | negative |
| C - P1 | total_tokens | +693.429333 | +578.306222 | +806.507333 | positive |
| C - P1 | input_tokens | -397.447556 | -466.038444 | -329.784667 | negative |
| C - P1 | output_tokens | +1090.876889 | +1039.699778 | +1141.181556 | positive |
| C - P1 | reader_calls | +1.636222 | +1.570000 | +1.701556 | positive |
| C - P1 | policy_s | +8.386019 | +7.953699 | +8.810756 | positive |
| P2 - U2 | f1 | +0.048590 | +0.033688 | +0.063782 | positive |
| P2 - U2 | em | +0.042222 | +0.027556 | +0.057333 | positive |
| P2 - U2 | coverage | +0.070222 | +0.052889 | +0.087778 | positive |
| P2 - U2 | wrong_zero_f1 | +0.015778 | +0.005778 | +0.026000 | positive |
| P2 - U2 | utility_c0.5 | +0.028222 | +0.010111 | +0.046667 | positive |
| P2 - U2 | utility_c1 | +0.014222 | -0.008667 | +0.037556 | includes 0 |
| P2 - U2 | utility_c2 | -0.013778 | -0.048889 | +0.021333 | includes 0 |
| P2 - U2 | total_tokens | +2573.794889 | +2502.877333 | +2644.370444 | positive |
| P2 - U2 | input_tokens | +2471.709778 | +2412.701333 | +2530.983111 | positive |
| P2 - U2 | output_tokens | +102.085111 | +83.177778 | +120.510444 | positive |
| P2 - U2 | reader_calls | -0.053333 | -0.070000 | -0.036667 | negative |
| P2 - U2 | policy_s | +1.754417 | +1.585394 | +1.921370 | positive |
| P2 - TOP8 | f1 | +0.047638 | +0.033338 | +0.061826 | positive |
| P2 - TOP8 | em | +0.037111 | +0.022889 | +0.051333 | positive |
| P2 - TOP8 | coverage | +0.065333 | +0.048667 | +0.082000 | positive |
| P2 - TOP8 | wrong_zero_f1 | +0.008667 | -0.001778 | +0.019111 | includes 0 |
| P2 - TOP8 | utility_c0.5 | +0.023000 | +0.005667 | +0.040111 | positive |
| P2 - TOP8 | utility_c1 | +0.008889 | -0.012889 | +0.030667 | includes 0 |
| P2 - TOP8 | utility_c2 | -0.019333 | -0.052444 | +0.013556 | includes 0 |
| P2 - TOP8 | total_tokens | +2056.909556 | +1989.232444 | +2126.111778 | positive |
| P2 - TOP8 | input_tokens | +1990.092667 | +1935.224667 | +2046.223111 | positive |
| P2 - TOP8 | output_tokens | +66.816889 | +47.982889 | +85.671333 | positive |
| P2 - TOP8 | reader_calls | -0.047778 | -0.065111 | -0.030444 | negative |
| P2 - TOP8 | policy_s | +1.718378 | +1.550685 | +1.886349 | positive |
| P1 - U1 | f1 | +0.041083 | +0.027137 | +0.055283 | positive |
| P1 - U1 | em | +0.037111 | +0.023333 | +0.051111 | positive |
| P1 - U1 | coverage | +0.056889 | +0.040444 | +0.073778 | positive |
| P1 - U1 | wrong_zero_f1 | +0.010444 | +0.001556 | +0.019556 | positive |
| P1 - U1 | utility_c0.5 | +0.027222 | +0.010667 | +0.044000 | positive |
| P1 - U1 | utility_c1 | +0.017333 | -0.003778 | +0.038444 | includes 0 |
| P1 - U1 | utility_c2 | -0.002444 | -0.034444 | +0.029778 | includes 0 |
| P1 - U1 | total_tokens | +1803.808889 | +1781.151333 | +1826.747556 | positive |
| P1 - U1 | input_tokens | +1719.146667 | +1698.404000 | +1740.114000 | positive |
| P1 - U1 | output_tokens | +84.662222 | +76.005111 | +93.370667 | positive |
| P1 - U1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - U1 | policy_s | +1.212084 | +1.137751 | +1.287075 | positive |
| P1 - TOP8_1 | f1 | +0.041267 | +0.026564 | +0.055798 | positive |
| P1 - TOP8_1 | em | +0.035778 | +0.021556 | +0.050000 | positive |
| P1 - TOP8_1 | coverage | +0.056000 | +0.038889 | +0.072667 | positive |
| P1 - TOP8_1 | wrong_zero_f1 | +0.007111 | -0.002444 | +0.016667 | includes 0 |
| P1 - TOP8_1 | utility_c0.5 | +0.025667 | +0.009000 | +0.042333 | positive |
| P1 - TOP8_1 | utility_c1 | +0.015556 | -0.005333 | +0.036444 | includes 0 |
| P1 - TOP8_1 | utility_c2 | -0.004667 | -0.035778 | +0.026222 | includes 0 |
| P1 - TOP8_1 | total_tokens | +1456.527333 | +1436.354222 | +1476.971556 | positive |
| P1 - TOP8_1 | input_tokens | +1393.978000 | +1375.914000 | +1412.380667 | positive |
| P1 - TOP8_1 | output_tokens | +62.549333 | +54.249111 | +71.020889 | positive |
| P1 - TOP8_1 | reader_calls | +0.000000 | +0.000000 | +0.000000 | includes 0 |
| P1 - TOP8_1 | policy_s | +1.315340 | +1.243571 | +1.388476 | positive |
| P2 - P1 | f1 | +0.045201 | +0.038244 | +0.052358 | positive |
| P2 - P1 | em | +0.036222 | +0.029778 | +0.042889 | positive |
| P2 - P1 | coverage | +0.070222 | +0.061333 | +0.079333 | positive |
| P2 - P1 | wrong_zero_f1 | +0.018889 | +0.014222 | +0.023778 | positive |
| P2 - P1 | utility_c0.5 | +0.019222 | +0.011889 | +0.026778 | positive |
| P2 - P1 | utility_c1 | +0.002222 | -0.007333 | +0.011556 | includes 0 |
| P2 - P1 | utility_c2 | -0.031778 | -0.047111 | -0.017111 | negative |
| P2 - P1 | total_tokens | +1737.823111 | +1648.939778 | +1826.438889 | positive |
| P2 - P1 | input_tokens | +1312.917556 | +1244.893333 | +1380.665333 | positive |
| P2 - P1 | output_tokens | +424.905556 | +402.727111 | +446.711556 | positive |
| P2 - P1 | reader_calls | +0.468667 | +0.445556 | +0.492000 | positive |
| P2 - P1 | policy_s | +3.971894 | +3.766220 | +4.175142 | positive |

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

## Appendix G. Worked example for P1 and P2 (trace one WP-v1 question-execution)

Cohort 101, execution 1, musique `2hop__149983_108549` (shuffled position 122). Source: `whole_pool_v1/runs/P/c101_e1/rows.jsonl` and `requests.jsonl` of the same folder (both are in the ZIP under `whole_pool_v1/`).

| Field | Value | How the analysis uses it |
|---|---|---|
| Pool size / passages shown (`shared.pool_size`, `steps.P.displayed_passages`) | 20 / 20 | P reads every pool passage, in the question-only ranking order |
| Passages cut at 1,800 characters (`steps.P.any_clipped`) | False | |
| Prompt characters (`steps.P.prompt_chars`) | 6,474 | |
| Requests (`steps.P.cost.request_ids`) | ['20261130T023223-263382-152', '20261130T023223-263382-153'] | first + retry |
| First request: answer line / tokens / wall time | `Answer: NOT_FOUND` / 1520 + 664 / 5.6634 s | P1 = this request only |
| Retry request (retry): tokens / wall time | 1568 + 641 / 5.5208 s | added for P2 |
| P1 answer / tokens / time | `NOT_FOUND` / 1520 + 664 / 5.6634 s | P2 retried, so P1 = NOT_FOUND; time = first-request wall time |
| P2 answer / calls / tokens | `Alfred Gough and Miles Millar` / 2 / 3088 + 1305 | the retry gave the answer (`recovered_by_retry`) |
| P2 time (`P2.policy_time_s` = `unit_wall_s.P`) | 11.1872 s | P2 policy time |
| Ollama durations: prompt reading / generation (`steps.P`) | 0.5492 s / 10.4736 s | GPU time of P2 (plus the shared ranking) |
| Shared: prep / question ranking | 0.000641 s / 0.1511 s (20 CE pairs) | added for the end-to-end time |

## Appendix H. Machine-generated WP-v1 tables (`E2E_CONTRASTS.csv`, `WP_RESOURCES.csv`, `DECODE_SESSION_CHECK.csv`)

### H. `E2E_CONTRASTS.csv`

| population | contrast | metric | delta | ci95_lo | ci95_hi | sign |
|---|---|---|---|---|---|---|
| aggregate | C - P2 | e2e_s | 2.6713 | 2.5137 | 2.8272 | positive |
| aggregate | C - P2 | gpu_s | 2.6495 | 2.4936 | 2.8034 | positive |
| aggregate | C - P2 | other_s | 0.0218 | 0.0196 | 0.0240 | positive |
| aggregate | C - P2 | policy_s | 2.6724 | 2.5147 | 2.8283 | positive |
| dataset_hotpotqa | C - P2 | e2e_s | 0.1912 | -0.0098 | 0.3949 | includes 0 |
| dataset_hotpotqa | C - P2 | gpu_s | 0.1949 | -0.0039 | 0.3961 | includes 0 |
| dataset_hotpotqa | C - P2 | other_s | -0.0037 | -0.0063 | -0.0011 | negative |
| dataset_hotpotqa | C - P2 | policy_s | 0.1919 | -0.0091 | 0.3956 | includes 0 |
| dataset_2wiki | C - P2 | e2e_s | 3.4099 | 3.1383 | 3.6807 | positive |
| dataset_2wiki | C - P2 | gpu_s | 3.3730 | 3.1046 | 3.6401 | positive |
| dataset_2wiki | C - P2 | other_s | 0.0369 | 0.0326 | 0.0411 | positive |
| dataset_2wiki | C - P2 | policy_s | 3.4112 | 3.1396 | 3.6818 | positive |
| dataset_musique | C - P2 | e2e_s | 4.4129 | 4.0754 | 4.7488 | positive |
| dataset_musique | C - P2 | gpu_s | 4.3806 | 4.0468 | 4.7131 | positive |
| dataset_musique | C - P2 | other_s | 0.0323 | 0.0278 | 0.0367 | positive |
| dataset_musique | C - P2 | policy_s | 4.4141 | 4.0766 | 4.7500 | positive |

### H. `WP_RESOURCES.csv`

| execution | samples | sampled_h | max_gap_s | gpu_util_pct_mean | gpu_power_w_mean | energy_kwh | energy_kj_per_question | gpu_mem_used_gb_peak | runner_cpu_pct_mean | runner_rss_gb_peak | ollama_cpu_pct_mean | ollama_rss_gb_peak | system_cpu_pct_mean | p2_reader_gen_s_per_question |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c101_e1 | 6,085 | 3.4740 | 6.2482 | 87.48 | 235.4 | 0.8181 | 1.9634 | 10.99 | 3.2402 | 1.5525 | 2,816.2 | 11.90 | 34.73 | 7.6048 |
| c101_e2 | 6,792 | 3.8728 | 6.5409 | 79.30 | 228.4 | 0.8846 | 2.1230 | 10.99 | 2.7263 | 2.8005 | 2,783.3 | 14.38 | 63.22 | 8.5603 |
| c101_e3 | 6,222 | 3.5503 | 6.0134 | 86.33 | 234.4 | 0.8323 | 1.9975 | 11.12 | 3.1365 | 1.5531 | 2,817.4 | 14.21 | 42.79 | 7.8026 |
| c102_e1 | 6,326 | 3.6141 | 111,515.7 | 85.92 | 234.6 | 0.8479 | 2.0349 | 11.39 | 3.3317 | 1.5561 | 2,804.7 | 15.05 | 38.92 | 7.8939 |
| c102_e2 | 6,554 | 3.7365 | 6.4039 | 85.26 | 232.3 | 0.8681 | 2.0834 | 11.07 | 2.9394 | 1.7073 | 2,811.6 | 14.31 | 46.20 | 8.2365 |
| c102_e3 | 7,335 | 4.1908 | 6.8329 | 75.27 | 228.3 | 0.9569 | 2.2966 | 11.20 | 2.4954 | 1.5567 | 2,656.6 | 14.16 | 73.36 | 9.2821 |
| c103_e1 | 6,667 | 3.8026 | 5.3191 | 80.38 | 230.0 | 0.8747 | 2.0993 | 11.29 | 2.7630 | 1.5595 | 2,789.8 | 14.47 | 59.45 | 8.3924 |
| c103_e2 | 6,148 | 3.5058 | 7.0334 | 87.76 | 234.2 | 0.8211 | 1.9708 | 11.02 | 3.2069 | 1.5694 | 2,824.3 | 14.36 | 36.57 | 7.6931 |
| c103_e3 | 6,925 | 3.9505 | 5.7736 | 77.11 | 231.2 | 0.9132 | 2.1916 | 11.25 | 2.6855 | 1.7361 | 2,772.9 | 15.04 | 67.28 | 8.7250 |

### H. `DECODE_SESSION_CHECK.csv`

| scope | label | cr_v1_ms_per_output_token | cr_v1_requests | cr_v1_output_tokens | wp_v1_ms_per_output_token | wp_v1_requests | wp_v1_output_tokens | wp_minus_cr_ms |
|---|---|---|---|---|---|---|---|---|
| prompt_tokens_bin | 0-600 | 7.9576 | 5,358 | 3,170,720 | 8.4802 | 90.00 | 47,216 | 0.5226 |
| prompt_tokens_bin | 600-900 | 8.0035 | 21,245 | 14,190,455 | 8.5375 | 1,208 | 724,539 | 0.5341 |
| prompt_tokens_bin | 900-1200 | 8.0481 | 20,043 | 14,442,443 | 8.5986 | 2,187 | 1,437,304 | 0.5505 |
| prompt_tokens_bin | 1200-1500 | 8.0764 | 10,785 | 8,192,523 | 8.6045 | 2,863 | 2,002,931 | 0.5281 |
| prompt_tokens_bin | 1500-1800 | 8.0931 | 3,665 | 2,848,359 | 8.6248 | 2,392 | 1,772,947 | 0.5316 |
| prompt_tokens_bin | 1800-2200 | 8.1117 | 962 | 779,880 | 8.6466 | 2,244 | 1,723,961 | 0.5348 |
| prompt_tokens_bin | 2200-2800 | 8.1306 | 104 | 78,492 | 8.6855 | 3,039 | 2,557,137 | 0.5549 |
| prompt_tokens_bin | 2800-4000 | 8.1666 | 10.00 | 8,449 | 8.7167 | 2,651 | 2,435,517 | 0.5501 |
| prompt_tokens_bin | 4000-max | — | 0.0000 | 0.0000 | 8.6935 | 182 | 169,061 | — |
| wp_v1_execution | c101_e1 | — | — | — | 8.0921 | 1,860 | 1,409,682 | — |
| wp_v1_execution | c101_e2 | — | — | — | 9.0174 | 1,867 | 1,423,971 | — |
| wp_v1_execution | c101_e3 | — | — | — | 8.2321 | 1,864 | 1,421,749 | — |
| wp_v1_execution | c102_e1 | — | — | — | 8.2322 | 1,872 | 1,438,357 | — |
| wp_v1_execution | c102_e2 | — | — | — | 8.3716 | 1,903 | 1,475,795 | — |
| wp_v1_execution | c102_e3 | — | — | — | 9.5437 | 1,891 | 1,458,885 | — |
| wp_v1_execution | c103_e1 | — | — | — | 8.9063 | 1,861 | 1,413,450 | — |
| wp_v1_execution | c103_e2 | — | — | — | 8.1132 | 1,872 | 1,422,326 | — |
| wp_v1_execution | c103_e3 | — | — | — | 9.3056 | 1,866 | 1,406,398 | — |

