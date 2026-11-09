# Additional-experiment campaign: handover

> **Revision r2.** This copy corrects metadata and documentation only. No estimate, interval, prediction, population or resource
> value changed. See `ERRATA.md`. The original package and r1 are preserved; `ORIGINAL_PROVENANCE.sha256` and `history_r1/` record them.

**Outcome.** All three studies finished as frozen: 18 of 18 steps, 41,277 model requests, no failed step or retry.
LER beat the ICR-Q adaptation. Evidence conditioning kept a benefit without titles, but a smaller one. LER was **not** shown
to be more accurate than Iter-RetGen: T=2 has the higher point estimate, and after correction the difference is uncertain.

The run took 68.5 h, from 2026-10-28 11:42 to 2026-10-31 08:11 UTC.

## 1. Primary results (variant B, macro F1, m = 5)

Bonferroni intervals are at 99 %.

| Contrast | n | Difference | 95 % CI | Bonferroni CI | Reading |
|---|---:|---:|---|---|---|
| LER − ICR-Q | 4,500 | +0.0516 | [+0.0448, +0.0586] | [+0.0427, +0.0609] | Supported |
| d_removed (T_COND − T_QONLY) | 4,500 | +0.0312 | [+0.0243, +0.0381] | [+0.0222, +0.0402] | Supported |
| change (d_removed − d_full) | 4,500 | −0.0153 | [−0.0220, −0.0087] | [−0.0241, −0.0067] | Title removal shrinks the benefit |
| LER − Iter-RetGen T=2 | 300 | −0.0466 | [−0.0889, −0.0045] | [−0.1029, +0.0080] | Uncertain after correction; point estimate favors T=2 |
| LER − Iter-RetGen T=3 | 300 | −0.0164 | [−0.0562, +0.0235] | [−0.0701, +0.0358] | Uncertain |

The variant D sensitivity analysis agrees on every conclusion: +0.0510, +0.0307, −0.0152, −0.0528 (Bonferroni [−0.1088, +0.0017]) and −0.0212.
A p value of 0 in the CSVs means that none of the 20,000 replicates crossed zero.

## 2. Arms and costs

**Studies 1 and 2.** 1,462 abstentions, 3 executions. Costs are per abstention. Repair time includes selection.

| Arm | F1 | EM | Support complete | Answered | Selection s | Repair s | Tokens | Calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LER | 0.6355 | 0.5388 | 72.0 % | 44.2 % | 0.22 | 9.74 | 2,727 | 1.58 |
| Append two | 0.5891 | 0.4950 | 51.2 % | 29.6 % | 0.00 (replayed) | 10.33 | 3,020 | 1.73 |
| ICR-Q | 0.5839 | 0.4904 | 51.0 % | 27.3 % | 0.34 | 10.75 | 3,089 | 1.74 |
| Conditioned, no titles | 0.6167 | 0.5214 | 63.4 % | 38.3 % | 0.21 | 10.11 | 2,798 | 1.64 |
| Question only, no titles | 0.5855 | 0.4916 | 50.3 % | 28.4 % | 0.13 | 10.47 | 3,025 | 1.74 |

* These are incremental repair costs, because initial answers were reused. They are not end-to-end latency.
* Per original question, LER repair costs 3.17 s.
* ICR-Q has no ranking generation, but it still does work: two attention forward passes over 2,635 tokens per abstention on a
  separate model of about 16 GB. ICR tokens are counted by the Hugging Face tokenizer and reader tokens by Ollama, so they are
  not the same unit.
* LER has the lowest reader cost, consistent with fewer calls per abstention (1.58 against about 1.73). No energy claim follows.

**Study 3.** 300 questions, 3 executions. Costs are per question, cumulative at each endpoint, and include cross-encoder time.

| System | F1 | EM | Answered | Answered, F1 = 0 | Support complete | Tokens | Calls | Time s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LER pipeline | 0.6262 | 0.5333 | 82.3 % | 13.7 % | 86.3 % | 2,435 | 1.77 | 8.53 |
| Iter-RetGen T=1 | 0.5822 | 0.4767 | 100 % | 30.3 % | 79.3 % | 3,428 | 1.00 | 4.81 |
| Iter-RetGen T=2 | 0.6728 | 0.5767 | 100 % | 23.0 % | 87.0 % | 6,752 | 2.00 | 9.42 |
| Iter-RetGen T=3 | 0.6426 | 0.5433 | 100 % | 24.3 % | 87.7 % | 10,091 | 3.00 | 14.15 |

Paired differences (LER − T=2, descriptive 95 % CI): time −0.89 s [−1.62, −0.16]; calls −0.23 [−0.37, −0.10]; prompt tokens
−4,254 [−4,396, −4,111]; output tokens −63 [−148, +24]. T=1 uses fewer calls and less time than LER but more tokens, and is less
accurate as a point estimate (LER − T=1 = +0.0440, 95 % CI [−0.0004, +0.0886]). Each Iter-RetGen call carries its 7–10 k characters of
demonstrations. The fresh LER pipeline had 89 abstentions in every execution (12 HotpotQA, 40 2Wiki, 37 MuSiQue).

## 3. Unfavorable findings

1. **LER is not shown to be better than a simple iterative method.** Iter-RetGen T=2 has the highest F1 in Study 3, and its
   0.6728 is above every adapted baseline in `tab:baselines`, though those rows are a separate run. The gap is largest on
   MuSiQue (−0.0998, nominal [−0.1974, −0.0046], n = 100; secondary).
2. **LER depends on titles.** About one third (0.0153 of 0.0465) of its advantage over question-only selection disappears
   without titles and the link prior. The two cannot be separated here.
3. **The gain is concentrated.** Class B supplies 96.9 % of LER − ICR-Q. Excluding the 329 bridge-comparison questions cuts
   LER − ICR-Q to +0.0289 and d_removed to +0.0135. Both remain above zero after correction.
4. **Class A stays uncertain.** All three Class-A F1 intervals include zero under the six-contrast Bonferroni family. The three
   Class-A EM intervals also include zero, but they are descriptive: same tail quantiles, no EM family.
5. **Study 3 executions add no replication.** All three gave identical answers on 300/300 questions, for LER and Iter-RetGen,
   so the between-execution SD of 0 only shows that responses repeat within this session and schedule. An archived LER run
   (2026-10-04; same model digest, identical E0, same selections on the 86 shared abstentions) gave different final answers on
   31 of 300 questions and F1 0.6104, against 0.6262 now. The cause is not established, and equivalence of the archived and fresh
   runners is **unverified** (`analysis/secondary/s5_runner_comparison.json`). Using the archived value would widen the T=2 gap
   to −0.0624. The primary analysis keeps the fresh runs, as frozen.

**Iter-RetGen T=3 falling below T=2 is not explained by missing markers, empty responses or the fallback.** All 900 responses at
each endpoint have the answer marker, no fallback or empty answer occurred (audit: `analysis/secondary/irg_response_audit.json`),
and at most 4 % of cross-encoder pairs were truncated. The drop comes mainly from MuSiQue (−0.0907, nominal). The cause was not
investigated further.

## 4. Replication and execution variation

* LER − Append two is +0.0465 [+0.0396, +0.0533], matching the archived +0.0455 [+0.0382, +0.0529].
* Studies 1/2 execution-level spread is small: LER − ICR-Q +0.0518 / +0.0532 / +0.0499; d_removed +0.0322 / +0.0310 / +0.0304;
  change −0.0159 / −0.0162 / −0.0138. Three executions are repeated realizations, not independent test sets.
* 87–90 % of Study 1/2 repair answers were identical across executions.

## 5. Validation

* `analysis/secondary/validation.json`: 27 of 27 checks passed. They cover keys and row counts, E0 preserved, budget, candidates
  inside the pool, request ledgers, Study 3 prefixes, class-contribution identities, and independent EM/F1 recomputation from saved
  answers with separate code.
* `score_addexp.py --validate` reproduces archived cohort-101 backbone and LER F1 (differences only in the last floating-point digit).
* PYTHONHASHSEED 0, 1 and 7 give byte-identical `results.json` and `PRIMARY_CONTRASTS.csv`.
* All frozen hashes are unchanged: PROTOCOL.md, 37 code files, 41 inputs, and the 16 initial files including both manuscripts.
* Tables compile against the manuscript preamble in a temporary directory, with no overfull boxes.
* r2 audit of the raw Iter-RetGen responses: 2,700 of 2,700 have the marker, and every saved answer reparses exactly.
* No interim accuracy was computed. The author chose to wait when offered an early look at cohort 101.

## 6. Deviations and limitations

* **Class-A/B and bridge analyses.** The brief specified them, but `PROTOCOL.md` did not restate them. The six-contrast class
  family was enumerated after the primary results were visible, so treat it as secondary. The method otherwise follows
  `classAB_v2_oct26`. The bridge analysis follows the earlier question-type exclusion in `review_closure_v1`, and for Study 3 uses the benchmark
  `type` field.
* **Post-run code.** `analysis/code/` was written after the run and is not in the frozen hashes. It only reads saved outputs.
* **Not logged in the main run:** model load times and GPU memory peaks. Smoke measured 26.9 GB; costs are warm-service. Output
  counts are Ollama `eval_count` and include any reasoning text.
* **`ENVIRONMENT.txt`** has an empty package list because of a tool error at the freeze. Versions are in
  `analysis/ENVIRONMENT_packages_care.txt`; the frozen file was left as it was.
* **ICR-Q** is an adaptation on Gemma 4 E4B bf16, by the author's decision, verified against the source on Mistral. It does not
  measure ICR on its original models.
* **One abstention has no candidates,** so no arm can add a passage there and ICR-Q runs no forward pass.
* **Scope.** The questions were examined in earlier project work, so this is a prospectively specified experiment on existing
  cohorts, not unseen evaluation. It says nothing about priority of known components, optimality, semantic safety, full-Wikipedia
  behavior or enterprise documents.
* **Raw data.** Raw `*.jsonl` files stay on the server, with hashes in `analysis/RUN_FILE_HASHES.sha256`. Per-question predictions
  and resources are in `analysis/secondary/per_question_study*.csv`. Upstream datasets and model weights are external.

## 7. DCR

DCR did not run during the campaign. The DCR session restarted test3 at 2026-10-31 08:11:43 UTC, 17 seconds after the LER driver
finished, so there was no GPU overlap. See `DCR_PAUSE_RECORD.md`.

## 8. Next steps for the author

1. Decide how to present Study 3 (`MANUSCRIPT_INTEGRATION.md` entry 5). It retains the unfavorable result.
2. Review `RESULT_TO_CLAIM.csv` before using any statement.
3. Reproduce with this revision's `analysis/reproduce.sh` (CPU only, about 15 minutes). It needs this server's raw run files.

Nothing was committed, pushed or published, and neither manuscript was edited.
