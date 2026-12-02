# Cost analysis v1: end-to-end accuracy and cost of the passage policies (2026-11-30)

**Script:** `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v1/analyze_costs.py`. It uses only the CPU and
saved data, and it runs no model.
**Output files:**
- `LEVELS.csv`;
- `DATASET_LEVELS.csv`;
- `CONTRASTS_VS_C.csv` (all contrasts, aggregate and for each dataset);
- `EFFICIENCY_VS_TOP4.csv`;
- `WHOLE_POOL_ESTIMATE.json`;
- `validation.json` (6 of 6 checks pass).

## 1. Data and method
- **Questions:** the same 4,500 questions for all policies: cohorts 101, 102 and 103, with 500 questions from each
  dataset. Each policy has 3 runs (executions) for each question.
- **Reader:** the same reader for all policies: `GroundedReader`, gemma4, temperature 0, with P1 admission. The reader
  makes one retry only when the first answer is NOT_FOUND.
- **Sources:**
  - Top-4, Top-6, Top-8 and C come from CR-v1 (October 2026).
  - U1 and U2 come from CAO-v1 (November 2026).
  - The "_1" policies come from the CR-v1 request log. Each one is the first request only, with no retry (the U1 rule).
- **Scoring:** variant B (project F1 and EM, with the 2Wiki alias references). An abstention gets 0.
- **Aggregation:** for each question, the mean of the 3 runs. The aggregate is the mean of the 9 cohort–dataset
  groups.
- **Intervals:** a paired, stratified bootstrap over questions, with 20,000 replicates and seed 20261002.
- **Checks:** the script gives the published F1, EM, tokens and time again for all six published policies, to
  1e-6. The first-request records agree with the step records, with 0 differences.
- **Hardware:** the decode speed is 8.00–8.06 ms for each output token in all runs. Thus the October and November
  times are comparable.
- **Time:** time is the policy time for each question.
  - C and U include the LER selection.
  - No policy includes the shared question ranking (13.3 cross-encoder pairs and 0.17 s for each question).

## 2. Policies
| Policy | What the reader gets | Retry |
|---|---|---|
| Top-4 / Top-6 / Top-8 | The first 4 / 6 / 8 passages of the question ranking, in one read | Yes |
| Top-4_1 / Top-6_1 / Top-8_1 | The same passages; first request only | No |
| U1 | The first 4 passages + 2 LER passages (6 in total) for every question, in one read; first request only | No |
| U2 | The same 6 passages as U1 | Yes |
| C (conditional LER) | First, the Top-4 read. Only if that answer is NOT_FOUND (38.0% of runs), a second read of the first 4 passages + 2 LER passages | Yes, in each read |
| All (whole pool, every question) | **Not run with this reader** (see section 8) | — |

## 3. Accuracy and cost for each question (4,500 questions × 3 runs)
| Policy | Passages in the final read | F1 | EM | Answered | Wrong (answered, F1 = 0) | Tokens | Input | Output | Reader calls | Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| Top-4 | 4.0 | 51.5% | 44.2% | 62.0% | 6.1% | 1,961 | 1,041 | 920 | 1.39 | 7.62 |
| Top-6 | 6.0 | 57.1% | 49.3% | 68.6% | 6.6% | 2,277 | 1,341 | 935 | 1.33 | 7.80 |
| Top-8 | 8.0 | 61.5% | 53.6% | 73.6% | 7.2% | 2,544 | 1,609 | 935 | 1.28 | 7.87 |
| Top-4_1 | 4.0 | 49.5% | 42.7% | 59.1% | 5.3% | 1,388 | 732 | 656 | 1.00 | 5.43 |
| Top-6_1 | 6.0 | 54.9% | 47.4% | 65.3% | 5.9% | 1,682 | 990 | 692 | 1.00 | 5.76 |
| Top-8_1 | 8.0 | 58.8% | 51.2% | 69.6% | 6.3% | 1,945 | 1,231 | 714 | 1.00 | 6.00 |
| U1 | 6.0 | 60.3% | 52.7% | 71.0% | 6.0% | 1,646 | 951 | 696 | 1.00 | 6.03 |
| U2 | 6.0 | 62.7% | 54.7% | 74.5% | 6.8% | 2,138 | 1,238 | 900 | 1.27 | 7.75 |
| **C** | 4 or 6 (mean 4.76) | **64.1%** | **55.8%** | **77.2%** | 7.8% | 3,024 | 1,656 | 1,368 | 2.00 | 11.46 |

**Variation between runs:** the F1 standard deviation over the 3 runs is 0.1–0.4 points for each policy.

## 4. Efficiency
| Policy | Exact answers in each run (of 4,500) | Tokens for each exact answer | Seconds for each exact answer | Reader calls for each exact answer | Questions for each hour |
|---|---|---|---|---|---|
| Top-4 | 1,990 | 4,434 | 17.2 | 3.13 | 472 |
| Top-6 | 2,218 | 4,620 | 15.8 | 2.69 | 461 |
| Top-8 | 2,414 | 4,743 | 14.7 | 2.39 | 458 |
| Top-4_1 | 1,920 | 3,254 | 12.7 | 2.34 | 663 |
| Top-6_1 | 2,133 | 3,549 | 12.2 | 2.11 | 625 |
| Top-8_1 | 2,304 | 3,799 | 11.7 | 1.95 | 600 |
| U1 | 2,372 | **3,123** | **11.4** | **1.90** | 597 |
| U2 | 2,461 | 3,909 | 14.2 | 2.33 | 464 |
| C | **2,511** | 5,419 | 20.5 | 3.58 | 314 |

**Extra cost for each extra exact answer, compared with Top-4:**

| Policy | Extra exact answers | Extra tokens for each question | Extra tokens for each extra exact answer | Extra seconds for each extra exact answer |
|---|---|---|---|---|
| Top-6 | +227 | +316 | 6,245 | 3.6 |
| Top-8 | +423 | +583 | 6,197 | 2.6 |
| U2 | +471 | +177 | **1,692** | **1.2** |
| C | **+521** | +1,063 | 9,186 | 33.1 |
| U1 | +382 | −315 | U1 costs less than Top-4 | U1 costs less than Top-4 |

## 5. Paired contrasts (95% intervals)
**C compared with each other policy:**

| Contrast | ΔF1 (points) | ΔTokens for each question | ΔTime for each question (s) |
|---|---|---|---|
| C − Top-4 | +12.7 [+11.8, +13.5] | +1,063 [+1,025, +1,101] | +3.83 [+3.70, +3.97] |
| C − Top-6 | +7.0 [+6.2, +7.8] | +747 [+707, +788] | +3.65 [+3.50, +3.81] |
| C − Top-8 | +2.6 [+1.9, +3.3] | +480 [+439, +521] | +3.59 [+3.43, +3.75] |
| C − Top-8_1 | +5.4 [+4.6, +6.2] | +1,079 [+1,025, +1,133] | +5.46 [+5.26, +5.66] |
| C − U1 | +3.8 [+3.3, +4.4] | +1,378 [+1,324, +1,432] | +5.43 [+5.23, +5.63] |
| C − U2 | +1.4 [+0.95, +1.9] | +886 [+845, +926] | +3.70 [+3.55, +3.86] |

**The same number of passages (effect of the LER selection):**

| Contrast | ΔF1 (points) | ΔTokens for each question | ΔTime (s) |
|---|---|---|---|
| U2 − Top-6 (6 passages, with retry) | +5.6 [+4.7, +6.4] | −139 [−155, −122] | −0.05 [−0.11, +0.01] |
| U1 − Top-6_1 (6 passages, no retry) | +5.5 [+4.6, +6.3] | −36 [−40, −31] | +0.27 [+0.24, +0.29] |
| U2 − Top-8 (6 passages against 8, with retry) | +1.2 [+0.45, +1.9] | −406 [−424, −388] | −0.12 [−0.18, −0.05] |
| U1 − Top-8_1 (6 passages against 8, no retry) | +1.6 [+0.8, +2.3] | −299 [−305, −293] | +0.03 [+0.00, +0.06] |

At the same number of passages, the 2 LER passages give 5.5 F1 points more than passages 5 and 6 of the ranking. They
also use slightly fewer tokens. Six LER-selected passages are better than 8 passages of the ranking, and they use 300–400
fewer tokens.

## 6. Time and token tails (for each run of each question)
| Policy | Time p50 / p90 / p99 / max (s) | Tokens p50 / p90 / p99 |
|---|---|---|
| Top-4 | 6.3 / 12.9 / 17.8 / 23.8 | 1,589 / 3,258 / 4,124 |
| Top-6 | 6.4 / 13.6 / 19.2 / 26.9 | 1,845 / 3,898 / 4,983 |
| Top-8 | 6.4 / 14.0 / 19.6 / 27.8 | 2,110 / 4,452 / 5,766 |
| Top-4_1 | 5.2 / 7.4 / 10.1 / 13.6 | 1,360 / 1,772 / 2,176 |
| Top-6_1 | 5.5 / 7.8 / 10.7 / 16.0 | 1,659 / 2,137 / 2,627 |
| Top-8_1 | 5.8 / 8.1 / 10.9 / 16.9 | 1,932 / 2,491 / 3,028 |
| U1 | 5.8 / 8.1 / 10.9 / 16.6 | 1,622 / 2,092 / 2,569 |
| U2 | 6.4 / 13.7 / 19.1 / 28.6 | 1,744 / 3,767 / 4,842 |
| C | 6.5 / **24.3** / **34.3** / **48.4** | 1,626 / **6,598** / **8,649** |

The median of C is almost the same as that of the other policies. But C has the longest tail, because 38% of its runs
use two reads, each of which can also have a retry (up to 4 reader calls).

## 7. Error penalty (score = exact answers − c × answers that are not exact; c = the cost of one such answer)
| Policy | c = 0.5 | c = 1 | c = 2 |
|---|---|---|---|
| Top-4 / Top-6 / Top-8 | 0.353 / 0.396 / 0.436 | 0.264 / 0.300 / 0.336 | 0.086 / 0.107 / 0.137 |
| Top-4_1 / Top-6_1 / Top-8_1 | 0.344 / 0.385 / 0.420 | 0.262 / 0.295 / 0.328 | 0.098 / 0.117 / 0.143 |
| U1 | 0.436 | 0.344 | **0.162** |
| U2 | 0.448 | **0.349** | 0.151 |
| C | **0.451** | 0.344 | 0.131 |

- C − U2: c = 1, −0.4 [−1.3, +0.5]; c = 2, **−2.0 [−3.4, −0.6]**.
- C − U1: c = 1, 0.0 [−1.0, +1.0]; c = 2, **−3.1 [−4.5, −1.6]**.

If a wrong answer costs as much as a correct answer gains (c = 1), C, U1 and U2 are equal. If a wrong answer costs
two times more (c = 2), U1 is the best, because it answers less often and gives fewer answers that are not exact.

## 8. "All passages" (whole pool)
**8a. A whole-pool read for every question: NOT RUN with this reader.** The estimate below comes from a linear fit of
the CR-v1 data.

**Pool size and input tokens:**
- Pool size: HotpotQA 9.95, 2Wiki 10.0, MuSiQue 20.0 passages (mean 13.3).
- Input tokens for each reader call ≈ 245 + 125 × passages. That gives HotpotQA ≈ 1,490, 2Wiki ≈ 1,490 and
  MuSiQue ≈ 2,740 (mean ≈ 1,900).
- This value is a lower limit, because a whole-pool read does not cut long passages at 1,800 characters.

**Estimated cost for each question:**
- About 1.25 reader calls, about 3,300 tokens and about 8.0–8.5 s.
- Thus it can use more tokens than C (3,024), but less time (C: 11.5 s), because it makes only one read.

**Accuracy and run time:**
- Its accuracy is unknown.
- A run takes about 10 GPU hours for each execution, or about 31 hours for 3 executions.
- It needs a new protocol and your approval.

**8b. A related condition that was run: the whole pool as the repair after NOT_FOUND** (AV2/AV3,
`AV2_AV3/REPORT_THREE_COHORTS.md`).
- This frame is different: it uses the earlier reader setup and the scorer before the alias update.
- In that frame, the whole-pool repair is **more accurate than LER** on all 3 cohorts:
  - cohort 101: −1.23 F1 points;
  - cohort 102: −1.75 F1 points;
  - cohort 103: −1.19 F1 points.
  - Every 95% interval excludes 0, and the mean is −1.39 points.
- LER uses 49% of the prompt tokens and 61% of the total tokens of the whole-pool repair on the triggered questions
  (2,723 against 4,436 tokens for each trigger).
- LER also uses about 8% less request time.
- For each question, the cost is LER 2,616 against whole pool 3,170 tokens, and 10.0 s against 10.5 s
  (`resource_accounting_nov24/outputs/four_policy_resources.md`).

## 9. By dataset
| Policy | HotpotQA F1 / tokens / s | 2Wiki F1 / tokens / s | MuSiQue F1 / tokens / s |
|---|---|---|---|
| Top-4 | 71.1% / 1,585 / 6.3 | 51.8% / 1,898 / 7.1 | 31.6% / 2,400 / 9.5 |
| Top-6 | 72.4% / 1,939 / 6.6 | 62.7% / 2,038 / 6.9 | 36.3% / 2,852 / 9.9 |
| Top-8 | 74.2% / 2,267 / 6.8 | 71.5% / 2,102 / 6.6 | 38.9% / 3,263 / 10.2 |
| Top-4_1 | 69.5% / 1,375 / 5.5 | 50.5% / 1,312 / 4.9 | 28.6% / 1,478 / 5.9 |
| Top-6_1 | 70.6% / 1,707 / 5.8 | 61.1% / 1,522 / 5.1 | 32.9% / 1,817 / 6.4 |
| Top-8_1 | 71.8% / 2,029 / 6.0 | 69.5% / 1,681 / 5.3 | 35.0% / 2,125 / 6.7 |
| U1 | 73.3% / 1,667 / 6.0 | 72.7% / 1,494 / 5.4 | 35.0% / 1,778 / 6.8 |
| U2 | 74.9% / 1,851 / 6.6 | 74.5% / 1,817 / 6.4 | 38.8% / 2,746 / 10.2 |
| C | 76.2% / 1,950 / 7.6 | 74.8% / 2,846 / 10.4 | 41.4% / 4,275 / 16.4 |

**Contrasts for each dataset (ΔF1 points [95%], ΔTokens):**
- C − U2:
  - HotpotQA +1.3 [+0.5, +2.1], +99 tokens;
  - 2Wiki +0.4 [−0.3, +1.0] (the interval includes 0), +1,029 tokens;
  - MuSiQue +2.6 [+1.6, +3.6], +1,529 tokens.
- C − Top-8:
  - HotpotQA +2.0 [+1.0, +3.0], **−317 tokens** (C uses fewer tokens);
  - 2Wiki +3.3 [+2.1, +4.6], +744 tokens;
  - MuSiQue +2.5 [+1.0, +4.0], +1,013 tokens.
- U2 − Top-6: HotpotQA +2.5, 2Wiki +11.8, MuSiQue +2.5. All intervals exclude 0.

## 10. Limits
- Top-k_1 time is the step time minus the wall time of the retry request. It is a reconstruction.
- C without a retry cannot be made from the saved data. The repair ran only after the Top-4 retry, so the data does
  not show what the repair would do after a NOT_FOUND on the first request.
- The time is the policy time on one GPU with one model (gemma4 by Ollama). It is not a money cost. The shared
  question ranking is not included.
- C, Top-k and Top-k_1 come from CR-v1 sessions in October. U1 and U2 come from November sessions. The decode speed is
  the same (8.0 ms for each output token).
- Section 8b uses a different frame. Do not compare its numbers directly with sections 3–7.
