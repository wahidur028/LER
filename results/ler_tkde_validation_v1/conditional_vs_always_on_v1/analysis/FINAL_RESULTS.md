# CAO-v1 part 1: conditional LER versus always-on LER selection (final results)

Protocol: `PROTOCOL_U.md` (frozen, sha 77571e9d…). Analysis: `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/analyze_cao_u.py`.
Run: 2026-11-25 02:23Z to 2026-11-26 08:12Z, 9 executions, one invocation each, no interruption.

## 1. Policies
| Policy | What the reader gets |
|---|---|
| **C** (conditional LER, as published; CR-v1 `LER` unit) | Top-4 first. Only if that answer is `NOT_FOUND` (38.0%): Top-4 + 2 LER passages. Both reads with the retry. |
| **U2** (always-on, with retry) | Top-4 + 2 LER passages for every question, one read with the retry. |
| **U1** (always-on, no retry) | The first request of U2 only. |

All three use the same 4,500 questions (cohorts 101/102/103 × 3 datasets × 500), 3 executions each, the same
selector and the same reader prompt. Scores use the alias-inclusive project scorer (variant B); abstention = 0.
Each question's 3 executions are averaged; aggregates are the mean of the 9 cohort–dataset strata.

## 2. Levels (4,500 questions, 3-execution means)
| Policy | F1 | EM | Coverage | Exact / non-exact / abstain (per execution) | Tokens per question | Calls | Policy s | Tokens per exact answer |
|---|---|---|---|---|---|---|---|---|
| C | **0.6413** | **0.5580** | 0.7716 | 2,511 / 961 / 1,028 | 3,024 | 2.00 | 11.46 | 5,419 |
| U2 | 0.6271 | 0.5469 | 0.7450 | 2,461 / 892 / 1,147 | 2,138 | 1.27 | 7.75 | 3,909 |
| U1 | 0.6033 | 0.5272 | 0.7099 | 2,372 / 822 / 1,305 | **1,646** | 1.00 | **6.03** | **3,123** |

By dataset (F1): HotpotQA C 0.762 / U2 0.749 / U1 0.733; 2Wiki 0.748 / 0.745 / 0.727; MuSiQue 0.414 / 0.388 / 0.350.

## 3. Paired contrasts (20,000-replicate stratified question bootstrap, seed 20261002)
| Contrast | ΔF1 [95%] | ΔEM [95%] | ΔCoverage [95%] |
|---|---|---|---|
| **C − U2 (primary)** | **+0.0142 [+0.0095, +0.0189]** | +0.0111 [+0.0061, +0.0162] | +0.0265 [+0.0219, +0.0312] |
| C − U1 | +0.0380 [+0.0325, +0.0436] | +0.0308 [+0.0251, +0.0367] | +0.0616 [+0.0557, +0.0676] |
| U2 − U1 (retry effect) | +0.0238 [+0.0206, +0.0271] | +0.0197 [+0.0167, +0.0229] | +0.0351 [+0.0312, +0.0392] |

C − U2 by cohort (ΔF1): 101 +0.0082 [−0.0000, +0.0165]; 102 +0.0124 [+0.0047, +0.0201]; 103 +0.0220 [+0.0137, +0.0302].
By dataset: HotpotQA +0.0128 [+0.0049, +0.0211]; 2Wiki +0.0036 [−0.0025, +0.0095] (includes 0); MuSiQue +0.0262 [+0.0164, +0.0360].

## 4. Resources (pre-specified C − U2, per question)
| Quantity | C − U2 | 95% | 97.5% (Bonferroni) |
|---|---|---|---|
| Reader tokens | +886 (+41%) | [+845, +926] | [+839, +932] |
| Policy time (s) | +3.70 | [+3.55, +3.86] | [+3.53, +3.88] |
| Policy time, page-overlap questions removed (91) | +3.72 | | [+3.54, +3.90] |

C reads twice on 38% of questions (Top-4, then repair), so it uses more tokens and time than one 6-passage read.
Cross-encoder pairs per question: C 4.2 (repair only), U 9.3 (every question).

## 5. Where the accuracy difference comes from (C vs U2, 13,500 question-executions, grouped by C's Top-4 outcome)
| C's Top-4 outcome | Question-executions | What happens |
|---|---|---|
| Exact | 5,971 | C keeps it. U2 (6 passages) loses 353: 188 non-exact, 165 abstentions. |
| Non-exact | 2,402 | C keeps it. U2 changes 208 to exact and 192 to abstention. |
| Abstention | 5,127 | Same evidence and prompt for C and U2. Exact: C 1,562, U2 1,557 (run-to-run variation, balanced). |

The gap is on the questions that Top-4 already answers. On the repaired questions the two policies are equal within
run-to-run variation, which also limits the session-difference concern (October C vs November U).

Correction (post hoc diagnostic, `MECHANISM_DIAGNOSTIC.json`; see the handover §7): the 353 / 208 counts above
mostly reflect run-to-run variation, because they are grouped by C's own Top-4 outcome. A fresh re-read of the same
Top-4 prompt loses about as much as U2 does: fresh Top-4 − U2 = +0.0007 [−0.0032, +0.0045] on the answered runs.
The added passages therefore do not measurably harm answered questions. C wins because it keeps answers already
given and adds a second, different read only after an abstention.

## 6. Error penalty u_c = (1 + c)·exact − c·admitted (Bonferroni 98.33%)
| Contrast | c = 0.5 | c = 1 | c = 2 |
|---|---|---|---|
| C − U2 | +0.0034 [−0.0049, +0.0120] | −0.0043 [−0.0154, +0.0070] | **−0.0197 [−0.0368, −0.0024]** |
| C − U1 | +0.0154 [+0.0064, +0.0245] | +0.0000 [−0.0116, +0.0116] | −0.0308 [−0.0484, −0.0133] |
| U2 − U1 | +0.0120 [+0.0080, +0.0162] | +0.0043 [−0.0006, +0.0093] | −0.0111 [−0.0185, −0.0039] |

When wrong answers cost twice as much as a correct answer earns, always-on is better, because it abstains more and gives fewer non-exact answers.

## 7. Retry (U2)
3,667 of 13,500 first reads (27.2%) returned `NOT_FOUND` and were retried. 474 retries gave an admitted answer.
The retry adds 492 tokens and 1.72 s per question and +0.0238 F1.

## 8. Validation (30 / 30 checks pass; `validation.json`)
- **Run integrity:** 9 × 1,500 rows. The question sets are equal to the CR-v1 question sets. No discarded, failed or truncated requests. Row tokens reconcile with the request log.
- **Frozen versions:** the protocol and runner hashes are equal to the frozen hashes.
- **Selector equivalence:** on all 5,127 CR-v1 repair triggers, U and C have the same augmented query, ranking, link flags, added passages, reader evidence and prompt length. Max score difference: 0.0. Added passages are identical in all 3 U executions for all 4,500 questions.
- **Scorer:** the analysis reproduces the published alias-scored C F1 0.641347 and EM 0.558000 exactly.
- **Small pools:** 2 HotpotQA questions have a 2-passage pool, so nothing is added.

## 9. Limits
- C's generations come from the October 2026 CR-v1 sessions; U's are from November. The model digest, Ollama version and code path are the same.
- The page server ran during the run (7 jobs, 02:27–04:59Z on 2026-11-25, all in c101_e1). The 91 questions near them change time by < 0.02 s and do not change the conclusions.
- Exact match is a lexical proxy.
