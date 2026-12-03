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

<<ALL_IN_ONE>>

### 7.1 Key paired contrasts (from `CONTRASTS_VS_C.csv`, aggregate, 95%; all rows in Appendix E)
Accuracy columns are in points (× 100). The score c = 1 column is on its own scale (exact = +1, wrong = −1).

<<KEY_CONTRASTS>>

The end-to-end time contrast C − P2 is in Table 7 above (`E2E_CONTRASTS.csv`). It is equal to the policy-time contrast
plus the difference of the shared parts. The shared parts are about 0.17 s in both sources (Table 3).

### 7.2 C and P2 by dataset (from `DATASET_LEVELS.csv` and `CONTRASTS_VS_C.csv`)

<<C_P2_BY_DATASET>>

---

## 8. The whole pool: measured values, the earlier estimate and the session check

### 8a. Measured values against the v1 estimate
The v1 handover (section 8a) gave an estimate before WP-v1 ran.
- **Totals:** the measured tokens and calls agree well with the estimate.
- **Time:** the measured policy time is longer than the estimate, partly because of the slower session (section 8c).
- **By dataset:** the fit is less good. It gives too many input tokens for 2Wiki, which has short passages, and too few for HotpotQA.

<<WP_ESTIMATE>>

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

<<DECODE_CHECK>>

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
