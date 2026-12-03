# Cost analysis v2: the whole pool for every question (WP-v1) against the nine earlier policies

**Date:** 2026-12-03.
**Protocol:** `whole_pool_v1/PROTOCOL_P.md` (sha256 `6f4c9152…`, frozen before the scored runs; section 8 gives this analysis).
**Code:** `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/cost_analysis_v2/analyze_costs.py` and `analyze_compute.py`.
These are the v1 scripts with P1 and P2 added.
**Checks:** 14 of 14 (`validation.json`) and 10 of 10 (`validation_compute.json`) pass.
- The 9 v1 policies reproduce `cost_analysis_v1/` exactly: levels, all 672 v1 contrast rows and the compute levels.
- WP-v1 data: 9 × 1,500 rows, the same questions as CR-v1, 0 request errors, 0 unused requests.
- No run used the gold answers.

All values are the mean of the 9 cohort × dataset strata (500 questions each), with 3 executions for each question.
Intervals are paired stratified bootstrap intervals (20,000 replicates, seed 20261002, the CR-v1 draw stream), two-sided 95%.

## 1. Primary result

**ΔF1 = F1(C) − F1(P2) = −0.23 F1 points, 95% interval [−0.90, +0.44].**

The interval includes 0. Thus, no difference between C and the whole pool is shown. This is not an equivalence claim.

## 2. Main values

| Policy | Passages in final read | F1 | EM | Answered | Wrong (F1 = 0) | Total tokens | Reader calls | End to end (s) |
|---|---|---|---|---|---|---|---|---|
| Top-8 | 7.99 | 61.53% | 53.64% | 73.63% | 7.21% | 2,544 | 1.28 | 8.04 |
| U2 (always-on LER selection) | 5.99 | 62.71% | 54.69% | 74.50% | 6.84% | 2,138 | 1.27 | 7.92 |
| P1 (whole pool, no retry) | 13.31 | 61.50% | 53.73% | 73.24% | 6.83% | 2,572 | 1.00 | 6.99 |
| **P2 (whole pool)** | 13.31 | **64.37%** | 55.99% | 77.36% | 7.73% | 3,359 | 1.25 | **8.95** |
| **C (conditional LER)** | 4.76 | **64.13%** | 55.80% | 77.16% | 7.81% | **3,024** | 2.00 | 11.63 |

`ALL_IN_ONE.md` has all 11 policies, with tokens, time parts, GPU time, memory and the error-penalty scores.

## 3. Pre-specified resource contrasts, C − P2 (for each question)

| Value | C − P2 | 95% interval | Meaning |
|---|---|---|---|
| Total tokens | −335 | [−377, −294] | C uses 10% fewer tokens than P2. |
| End-to-end time | +2.67 s | [+2.51, +2.83] | C is slower than P2 by 30% (11.63 s against 8.95 s). |
| GPU time | +2.65 s | [+2.49, +2.80] | Almost all of the time difference is GPU time. |

C reads fewer input tokens than P2 (1,656 against 2,405), but C writes more output tokens (1,368 against 953).
C makes 2.00 reader calls for each question, and P2 makes 1.25.
Each output token takes about 8 ms of generation, but input tokens are read much faster. Thus, C uses fewer tokens but takes more time.

## 4. Secondary contrasts (descriptive, no adjustment)

| Contrast | ΔF1 (points) | 95% interval |
|---|---|---|
| P2 − U2 | +1.65 | [+0.99, +2.31] |
| P2 − Top-8 | +2.84 | [+2.15, +3.53] |
| P1 − U1 | +1.16 | [+0.50, +1.81] |
| P1 − Top-8, no retry | +2.72 | [+2.03, +3.43] |
| P2 − P1 (effect of the retry) | +2.87 | [+2.54, +3.22] |
| C − P1 | +2.64 | [+1.92, +3.36] |

**Error-penalty score** (c = 1: +1 for an exact answer, −1 for a wrong answer, 0 for NOT_FOUND):
- C − P2: −0.002, interval [−0.013, +0.009].
- P2 − U2: −0.002, interval [−0.013, +0.008].

The whole pool answers more questions, but it also gives more wrong answers. As a result, its advantage over U2 is not
shown when wrong answers get a penalty.

## 5. Results by dataset

| Dataset | Pool size | F1: C / P2 | C − P2 F1 (points) | C − P2 time (s) | Tokens: C / P2 |
|---|---|---|---|---|---|
| HotpotQA | 10 | 76.18% / 74.80% | **+1.38** [+0.41, +2.37] | +0.19 [−0.01, +0.39] | 1,950 / 2,578 |
| 2Wiki | 10 | 74.81% / 74.65% | +0.16 [−0.77, +1.07] | +3.41 [+3.14, +3.68] | 2,846 / 2,178 |
| MuSiQue | 20 | 41.41% / 43.65% | **−2.24** [−3.75, −0.73] | +4.41 [+4.08, +4.75] | 4,275 / 5,320 |

- On HotpotQA, C is more accurate than P2, with the same time.
- On 2Wiki, no difference in accuracy is shown. P2 is faster and uses fewer tokens.
- On MuSiQue (20-passage pools), P2 is more accurate and faster. C uses fewer tokens.
- On HotpotQA and 2Wiki, the pool has 10 passages. Thus, P2 is the same as Top-10 there.

## 6. Resource use of the whole-pool runs (section 7; P only, not used in any contrast)

- **GPU:** mean GPU use 82.8%, mean power 232 W, energy 2.08 kJ for each question.
- **Memory:** whole-GPU memory peak 11.0–11.4 GB.
- **Scope:** these are whole-device values. They include the idle policy-inference page and the GPU idle power (about 113 W).
- See `ALL_IN_ONE.md` Table 6 and `WP_RESOURCES.csv`.

## 7. Limits

- **Third session.** WP-v1 ran from 2026-11-30 to 2026-12-02. CR-v1 ran in October and CAO-v1 in November, with the same reader digest and configuration.
  - At the same prompt length, WP-v1 decoded 0.54 ms slower for each output token (8.54–8.72 ms against 8.00–8.17 ms).
  - The speed changed by execution (8.09–9.54 ms). The slow executions had high CPU load from other work on the shared server.
  - Thus, the P1 and P2 times are slightly too long, and the C − P2 time difference is a lower bound.
  - Tokens and accuracy do not depend on the session.
- **Time sensitivity.** The policy-inference page did no job during WP-v1 (its log stayed at 2,064 bytes). Thus, no question is removed, and the sensitivity analysis equals the main analysis.
- **Closed pool.** The whole pool is the closed pool of 10–20 passages. It is not open retrieval. With open retrieval, "the whole pool" has no fixed size.
- **Passage cut.** The 1,800-character cut applies to all policies. In 9.9% of the P question-executions, at least one passage was cut.
- **Retries.** P2 retried 24.9% of the question-executions, and the retry gave an answer in 5.2%.

## 8. Short interpretation

The whole pool for every question is as accurate as C: no difference is shown. P2 uses 10% more tokens than C, but it is 2.7 s faster for each question.
Thus, on these closed pools, C has no accuracy advantage over a simple read of the whole pool. Its advantages are fewer passages and fewer input tokens.
The result depends on the dataset: C is better on HotpotQA, and P2 is better on MuSiQue, where the pools are larger.

## Files

| File | Content |
|---|---|
| `LEVELS.csv`, `DATASET_LEVELS.csv` | Levels of the 11 policies (aggregate and by dataset). |
| `CONTRASTS_VS_C.csv` | All paired contrasts (v1 pairs + 7 new pairs), aggregate and by dataset. |
| `E2E_CONTRASTS.csv` | C − P2 for end-to-end, GPU, CPU-side and policy time. |
| `COMPUTE_LEVELS.csv`, `COMPUTE_MEMORY.json` | Time parts, GPU time, time tails and memory for the 11 policies. |
| `WP_RESOURCES.csv` | Resource sampler values for each of the 9 WP-v1 executions. |
| `EFFICIENCY_VS_TOP4.csv`, `WHOLE_POOL_ESTIMATE.json` | Efficiency against Top-4; the v1 token estimate with the measured WP-v1 values. |
| `ALL_IN_ONE.md`, `ALL_IN_ONE.csv` | One combined table. |
| `validation.json`, `validation_compute.json`, `run.log`, `run_compute.log` | Checks and run logs. |
