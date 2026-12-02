# Handover: CAO-v1, conditional versus always-on LER selection (4,500 questions × 3 executions)

**Prepared:** 27 November 2026, by Claude on the server, for the GPT agent.

**Task.** The author's specification "LER Final Validation: Conditional versus Always-On Evidence-Conditioned
Selection", part 1. Always-on LER was run on the same 4,500 test questions as the published conditional LER
(policy C). Both were run without and with the reader retry, and compared head to head.

**Status.** Complete and verified:
- 13,500 question-executions, with no interruption.
- 30/30 analysis checks pass.
- The scorer reproduces the published conditional-LER F1 (0.641347) exactly.

No manuscript file was edited. Nothing was committed or pushed. Raw `*.jsonl` records stay on the server.

**Path shorthand.**
- `R` = `RECOVER/reports/ler_tkde_validation_v1`.
- `S` = `R/conditional_vs_always_on_v1`, the study folder.
- `K` = `RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1`, the code folder.

---

## 0. Key findings (read this first)
1. **Conditional LER is more accurate than always-on LER.**
   - F1: C 0.6413, U2 0.6271, U1 0.6033.
   - Primary contrast: ΔF1(C − U2) = +0.0142 [+0.0095, +0.0189], 95% paired bootstrap.
   - C − U2 is positive in all 9 executions, all 3 cohorts and all 3 datasets. On 2Wiki it is small and its interval includes 0.
2. **Always-on is cheaper and faster.**
   - C uses 886 more reader tokens per question (+41%: 3,024 vs 2,138), 0.72 more reader calls and 3.70 s more policy time than U2.
   - The reason is that C reads twice on the 38% of questions where Top-4 abstains.
3. **The retry matters for always-on.** U2 − U1 = +0.0238 F1, for +492 tokens and +1.72 s per question.
4. **Where the gap is:**
   - On the questions that Top-4 answers (8,373 of 13,500 runs), the gap is +0.0147.
   - On C's repaired questions (5,127 runs), the gap is −0.0005. There C and U2 have the same passages and prompt.
5. **Why C wins (post hoc diagnostic):** the two added passages do **not** measurably harm the answered questions. A fresh re-read of the *same* Top-4 prompt loses as much as U2 does: fresh Top-4 − U2 = +0.0007 [−0.0032, +0.0045]. C's advantage comes from its two-stage structure:
   - it keeps an answer the reader has already committed to;
   - it gives a second, different read only when the first read abstains.

   Always-on makes one read (plus a retry) per question.
6. **With a strong error penalty, always-on is better.** At c = 2, C − U2 = −0.0197 [−0.0368, −0.0024]. Always-on gives fewer non-exact answers (892 vs 961 per execution).

> **Correction to an earlier statement in the chat.** I first explained the gap as "the 2 extra passages confuse the
> reader and broke 353 correct Top-4 answers". The diagnostic in section 7 does not support that.
> - Grouping by C's own Top-4 outcome selects on run-to-run noise.
> - A plain re-read of the same Top-4 prompt changes 4.9% of exact answers; U2 changes 5.9%.
> - 154 of the 188 changed wrong answers occur only in the Top-4 passages, not in the added ones.
>
> Use the section 7 explanation, not the earlier one.

---

## 1. Author decisions that shape the study (chronological, 25 November 2026)
1. **Definition of always-on:** take the top 4 passages. Build the LER augmented query (question + "Already known:" + "title: first 220 characters" of each Top-4 passage). Use the LER title priority (linked titles first, then cross-encoder score). Send 4 + 2 = 6 passages to the reader. The reader gets the **plain question**; the augmented query is used only for selection.
2. **Two conditions:** without the retry (U1) and with the retry (U2).
3. **Same population:** the same 4,500 questions (cohorts 1, 2, 3), so that C and U compare head to head.
4. **First attempt replaced:** a U1-only run started at 02:01Z. At 02:19Z the author asked for both conditions. The U1-only run was stopped at 170/1,500 of c101_e1, before any scoring. It is kept in `S/runs/_stopped_U1_only_20261125/` and excluded from all analysis.
5. **Page server:** keep the policy-inference web page server (port 7860) running during the run. It was used 7 times (section 4).

The part-2 option, a fresh interleaved C run in the same sessions, was not requested and was not run.

## 2. Policies (exact)
| Policy | Steps | Source |
|---|---|---|
| **C**, conditional LER (published) | (1) Top-4 read with the retry. (2) Only if the final Top-4 answer is `NOT_FOUND` (38.0% of runs): LER selection, then a read of the 6 passages with the retry. Final answer = Top-4 answer, or the repair answer. | CR-v1 `LER` unit: `R/common_reader_v1/c10{1,2,3}_e{1,2,3}/rows.jsonl` (October 2026 sessions) |
| **U2**, always-on with retry | For every question: LER selection on E0 = Top-4, then **one** read of the 6 passages. One retry only when the cleaned first answer is `NOT_FOUND`; an admission rejection is not retried. | `S/runs/U/c10x_ey/rows.jsonl`, field `U2` |
| **U1**, always-on without retry | The first request of the same U2 execution. Answer = U2's answer if no retry was made, else `NOT_FOUND`. Cost = the first request. | Same rows, field `U1` |

- **U1 is exact, not estimated.** The retry is sent only after a first-request `NOT_FOUND`, so without the retry that `NOT_FOUND` stands.
- **U1 time when a retry was made (3,667 runs)** is reconstructed: selection time plus the first request's wall time. Records carry `policy_time_reconstructed: true`.
- **Shared code:** C's repair and U run the same selector (`v2_common.ler_select`, m = 4, k = 2, 220-character digests, bge-reranker-v2-m3, batch 16) and the same reader (`GroundedReader`, READER_CONTRACT P1, `allow_retry=True`).

**Process flow**
```
C:  question → Top-4 read (+retry) ─ answered? ─ yes → keep answer
                                            └ no  → LER select (+2) → 6-passage read (+retry) → answer / NOT_FOUND
U2: question → LER select (+2) → 6-passage read (+retry) → answer / NOT_FOUND
U1: question → LER select (+2) → 6-passage read (first request only) → answer / NOT_FOUND
```

## 3. Fixed configuration (inherited from CR-v1; verified)
| Item | Value |
|---|---|
| Questions | 4,500 = cohorts 101/102/103 × HotpotQA/2Wiki/MuSiQue × 500 (`reports/recover_untouched_test_v1/cohorts/seed{c}/`) |
| Pools and ranking | AV2_AV3 backbone rows (`R/AV2_AV3/cohort{c}/backbone.jsonl`); hashes checked |
| Reader | gemma4:latest, digest c6eb396d…cf982eb (8.0B, Q4_K_M); temperature 0, top-p 1, top-k 1, seed 42, num_ctx 32,768; thinking at the server default |
| Reader view | `[i] <title>` + the first 1,800 characters per passage |
| Serving | Ollama 0.34.2, NUM_PARALLEL = 1, KEEP_ALIVE = −1, A100-SXM4-40GB |
| Executions | 3 per question, frozen order c101-e1, c102-e1, c103-e1, c101-e2, …, c103-e3; question order shuffled per execution (`random.Random("CAO-v1:U:<cohort>:<execution>")`) |
| Protocol | `S/PROTOCOL_U.md`, frozen before inference (sha256 77571e9d2687ed4e…); `S/PROTOCOL_U.sha256` also covers `K/aon_runner.py` (c48556a5…) and `S/run_u.sh` (665be2ae…) |

## 4. Execution record
| Item | Value |
|---|---|
| Launch / end | 2026-11-25 02:23:16Z / 2026-11-26 08:12:09Z (29 h 49 min) |
| Invocations | 9, one per execution; no resume was needed |
| Question-executions | 13,500 (9 × 1,500) |
| Reader requests | 17,167 = 13,500 first reads + 3,667 retries (27.2%) |
| Speed | about 3.37 h per 1,500 questions (8.1 s per question, retries included) |
| Infrastructure events | none after launch (`S/logs/INFRA_EVENTS.md`) |
| Discarded, failed or truncated requests | 0 |
| Page-server jobs | 7, on 2026-11-25 between 02:27 and 04:59Z, all inside c101_e1 (17–90 s each) |

**Page-server overlap:**
- **Method:** each question's start and end time is reconstructed from the invocation wall time. The reconstruction matches the measured wall within 0.2%.
- **Flagged:** 91 questions lie within ±30 s of a page job.
- **Effect:** removing them changes C − U2 policy time from +3.705 s to +3.717 s.
- **What it touches:** the page server affects timing only, never answers or tokens.

## 5. Validation (all pass; `S/analysis/validation.json`)
**Run integrity:**
- All 9 executions are STATUS=COMPLETE with 1,500 unique questions each.
- Each question set equals the CR-v1 question set of the same cohort and execution.
- Positions run 0–1,499.

**Versions and configuration:**
- One Ollama version; the frozen model digest; identical code hashes across executions.
- The runner hash equals the frozen hash, which equals the current file.
- The protocol hash equals the frozen hash, which equals the current file.
- Identical fixed configuration; the backbone hashes equal the frozen AV2/AV3 rows; no gold was used at run time.

**Record consistency:**
- E0 = the recorded first 4 of the question-only ranking.
- Evidence = E0 + added; added ≤ 2, outside E0, and equal to min(2, max(0, pool − 4)). 2 HotpotQA questions have a 2-passage pool, so nothing is added.
- U2 fields equal the step record. U1 tokens equal the first request. U1 answer = U2 answer, or `NOT_FOUND` when a retry was made.

**Request log:**
- Every referenced request exists and is referenced once.
- No request has an error; every done_reason is `stop`; none has a context-overflow risk.
- Row tokens reconcile with the request log, and READER_CALLS in each status file equals the referenced requests.

**Selector equivalence:**
- Scope: all 5,127 CR-v1 repair triggers, across 9 executions.
- U and C have the same augmented query, LER ranking order and link flags, added passages and link flags, reader evidence and prompt length.
- Maximum cross-encoder score difference: 0.0.
- U's added passages are identical in all 3 executions for all 4,500 questions.
- A pre-run check (`S/checks/selector_c101_e1/`) also matched the first reader prompt SHA-256 on 556/556 c101-e1 triggers.

**Scorer:**
- Project EM/F1 with variant-B references; 2Wiki references are extended from `R/alias_sensitivity_v1/mapping/alias_refs.json`.
- C's recomputed F1 0.641347 and EM 0.558000 equal the published alias-scored CR-v1 LER unit (`R/common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_levels.csv`) to 1e-12.

## 6. Results (pre-specified, PROTOCOL_U section 9)
Statistics:
- Each question's 3 executions are averaged.
- Aggregates are the mean of the 9 cohort × dataset strata, with equal dataset weights.
- The paired stratified question bootstrap uses 20,000 replicates and seed 20261002 (the CR-v1 draw stream).

### 6.1 Levels
| Policy | F1 | EM | Coverage | Exact / non-exact / abstain per execution | Zero-overlap admitted | Tokens / question | Calls | CE pairs | Policy s | Tokens / exact answer |
|---|---|---|---|---|---|---|---|---|---|---|
| C | **0.6413** | **0.5580** | **0.7716** | 2,511 / 961 / 1,028 | 351 | 3,024 (1,656 in + 1,368 out) | 2.00 | 4.2 | 11.46 | 5,419 |
| U2 | 0.6271 | 0.5469 | 0.7450 | 2,461 / 892 / 1,147 | 308 | 2,138 (1,238 + 900) | 1.27 | 9.3 | 7.75 | 3,909 |
| U1 | 0.6033 | 0.5272 | 0.7099 | 2,372 / 822 / 1,305 | 271 | **1,646** (951 + 696) | 1.00 | 9.3 | **6.03** | **3,123** |

- **Output tokens include the model's hidden reasoning (thinking).** Thinking is about 95% of reader time and about 700 output tokens per call, so cost follows the number of calls, not the number of passages.
- **C's TOP4 trigger rate is 38.0%.**

### 6.2 Paired accuracy contrasts (aggregate, 95%)
| Contrast | ΔF1 | ΔEM | ΔCoverage |
|---|---|---|---|
| **C − U2 (primary)** | **+0.0142 [+0.0095, +0.0189]** | +0.0111 [+0.0061, +0.0162] | +0.0265 [+0.0219, +0.0312] |
| C − U1 | +0.0380 [+0.0325, +0.0436] | +0.0308 [+0.0251, +0.0367] | +0.0616 [+0.0557, +0.0676] |
| U2 − U1 (retry effect) | +0.0238 [+0.0206, +0.0271] | +0.0197 [+0.0167, +0.0229] | +0.0351 [+0.0312, +0.0392] |

### 6.3 F1 by dataset and cohort
| Scope | C | U2 | U1 | C − U2 [95%] |
|---|---|---|---|---|
| HotpotQA | 0.7618 | 0.7490 | 0.7330 | +0.0128 [+0.0049, +0.0211] |
| 2Wiki | 0.7481 | 0.7446 | 0.7268 | +0.0036 [−0.0025, +0.0095] (includes 0) |
| MuSiQue | 0.4141 | 0.3879 | 0.3502 | +0.0262 [+0.0164, +0.0360] |
| Cohort 101 | | | | +0.0082 [−0.0000, +0.0165] (lower bound −0.00002) |
| Cohort 102 | | | | +0.0124 [+0.0047, +0.0201] |
| Cohort 103 | | | | +0.0220 [+0.0137, +0.0302] |

- **Per execution:** C − U2 ranges from +0.0043 (c101_e3) to +0.0244 (c103_e1) and is positive in 9/9 executions.
- **Retry effect:** U2 − U1 is positive in every dataset, cohort and execution.
- **Full tables:** Appendix A1–A5.

### 6.4 Resources (pre-specified C − U2; 95% and Bonferroni 97.5%)
| Quantity per question | C − U2 | 95% | 97.5% |
|---|---|---|---|
| Reader tokens | +885.8 | [+845.2, +926.4] | [+838.8, +931.9] |
| Input / output tokens | +418.5 / +467.4 | | |
| Reader calls | +0.724 | [+0.699, +0.750] | |
| Cross-encoder pairs | −5.10 | | |
| Policy time (s) | +3.705 | [+3.551, +3.860] | [+3.527, +3.881] |
| Policy time, 91 page-overlap questions removed | +3.717 | [+3.559, +3.874] | [+3.536, +3.899] |

- **Time boundary:** C's clock runs from Top-4's first request to the final answer; U's clock runs from selection to the answer.
- **Excluded from both clocks:** shared preparation and the question-only ranking.
- **Cross-encoder pairs:** U pays for scoring on every question (9.3 pairs), C only on repairs (4.2). Scoring is small next to generation (about 0.1–0.2 s).

### 6.5 Error penalty, u_c = (1 + c)·exact − c·admitted (abstention 0); Bonferroni 98.33%
| Contrast | c = 0.5 | c = 1 | c = 2 |
|---|---|---|---|
| C − U2 | +0.0034 [−0.0049, +0.0120] | −0.0043 [−0.0154, +0.0070] | **−0.0197 [−0.0368, −0.0024]** |
| C − U1 | +0.0154 [+0.0064, +0.0245] | +0.0000 [−0.0116, +0.0116] | −0.0308 [−0.0484, −0.0133] |
| U2 − U1 | +0.0120 [+0.0080, +0.0162] | +0.0043 [−0.0006, +0.0093] | −0.0111 [−0.0185, −0.0039] |

Levels at c = 0.5 / 1 / 2: C 0.4512 / 0.3444 / 0.1309; U2 0.4478 / 0.3487 / 0.1506; U1 0.4358 / 0.3444 / 0.1617.

- **Low penalty:** C's higher coverage wins.
- **Penalty c = 2:** abstaining more, as U1 and U2 do, wins.

The penalty definition is the same as the supplement's exploratory error-penalty section.

### 6.6 Retry in U2
- **Retries:** 3,667 of 13,500 first reads (27.2%) returned `NOT_FOUND` and were retried.
- **Admitted retry answers:** 474, of which 266 are exact.
- **Other U1 abstentions:** 249 were admission rejections. They were not retried and stay abstentions.
- **Cost of the retry:** +492 tokens, +0.27 calls and +1.72 s per question; it adds +0.0238 F1.

### 6.7 Answer transitions, C vs U2, grouped by C's Top-4 outcome (13,500 question-executions)
| C's Top-4 outcome | Runs | C final = | U2 exact | U2 non-exact | U2 abstain |
|---|---|---|---|---|---|
| exact | 5,971 | exact (kept) | 5,618 | 188 | 165 |
| non-exact | 2,402 | non-exact (kept) | 208 | 2,002 | 192 |
| abstention, then C exact | 1,562 | | 1,425 | 43 | 94 |
| abstention, then C non-exact | 481 | | 49 | 331 | 101 |
| abstention, then C abstain | 3,084 | | 83 | 111 | 2,890 |

Read section 7 before interpreting the first two rows. The full C vs U1 and U2 vs U1 tables are in Appendix A9.

## 7. Why conditional wins and always-on is cheaper (post hoc diagnostic)
This section is exploratory. It was specified after the results were known. Script: `K/mechanism_diag.py`; output: `S/analysis/MECHANISM_DIAGNOSTIC.json`.

### 7.1 Where the difference is
C − U2 splits exactly into three blocks by C's Top-4 outcome. Each value is the block's contribution to the aggregate F1 difference.

| Block | Runs | Contribution to ΔF1 | Contribution to ΔEM |
|---|---|---|---|
| Top-4 exact | 5,971 | +0.0216 | +0.0261 |
| Top-4 non-exact | 2,402 | −0.0069 | −0.0154 |
| Top-4 abstention (C repaired) | 5,127 | −0.0005 | +0.0004 |
| **Total** | 13,500 | **+0.0142** | **+0.0111** |

- **Repaired block:** C's repair read and U2's read have **identical** passages and prompts. Their difference is about 0: exact answers 1,562 vs 1,557.
- **What that rules out:** the October (C) versus November (U) session difference does not make one policy systematically better.
- **What remains:** the whole gap is on the questions that Top-4 answers.

### 7.2 Grouping by C's own Top-4 outcome exaggerates "broken" and "fixed" answers
The model is stochastic across executions, even at temperature 0. Selecting runs where C's Top-4 read happened to be exact will show losses on any later read (regression to the mean). Baselines for an identical prompt read again:

| Re-read of an identical prompt | P(not exact \| was exact) | P(exact \| was non-exact) | P(exact \| was abstention) |
|---|---|---|---|
| B1: CR-v1 Top-4, execution e vs e+1 (October) | 4.9% | 5.7% | 3.0% |
| B2: U2, execution e vs e+1 (November) | 4.6% | 6.5% | 4.9% |
| B3: C repair vs U2 on C's Top-4 abstentions (October vs November) | 8.8% | 10.2% | 2.7% |
| **U2 vs C on the Top-4-exact / non-exact blocks** | **5.9%** | **8.7%** | |

- **Most of the 353 "broken" answers are noise.** U2's 5.9% loss on Top-4-exact runs is mostly what any re-read loses (4.6–4.9%).
- **The extra passages rarely supply the wrong answer.** For the 188 runs that changed from exact to non-exact:
  - U2's answer string occurs only in the Top-4 passages in 154 runs, only in an added passage in 12, in both in 20, and in neither in 2;
  - the Top-4 passages already held every supporting passage in 164 runs.

### 7.3 Direct test: is a 6-passage read worse than a fresh 4-passage read?
Runs where Top-4 answered (8,373); C keeps that answer.

| Comparison (contribution to aggregate ΔF1) | Δ | 95% (paired stratified bootstrap, 20,000) |
|---|---|---|
| C − U2 | +0.0147 | [+0.0107, +0.0185] |
| C − fresh re-read of the same Top-4 prompt (CR-v1 next execution) | +0.0140 | (EM +0.0113) |
| **fresh Top-4 − U2** | **+0.0007** | **[−0.0032, +0.0045]** |

- **No measurable harm from the added passages:** on these questions, a 6-passage LER read performs like re-reading the 4 passages.
- **Any new read loses something:** U2 abstains on 357 of these runs, a fresh Top-4 read on 321.
- **C avoids that loss:** it keeps the answer that the first read has already given.

### 7.4 Reasoning: the mechanism
1. **Why C is more accurate.** C uses its first read twice over:
   - if the first read answers, C keeps that answer;
   - if it abstains, C makes a second, different read (Top-4 + 2 LER passages).

   U makes one read per question, with only a same-evidence retry. On questions where the reader is uncertain, two different attempts beat one.

   A simple model shows the same thing. Treat two reads as exchangeable, with P(answer) = p and accuracy-when-answering = a. Then "first read, fall back to a second read on abstention" exceeds one read by p(1 − p)a.

   This agrees with:
   - the size of the retry effect (U2 − U1 = +0.024), which is also a second attempt;
   - the repaired block being equal (§7.1);
   - the answered block matching a fresh re-read (§7.3).
2. **Why always-on is cheaper and faster.** Generation dominates cost. Each call produces about 700 output tokens (mostly thinking) at about 124 tokens/s. Two extra passages add only about 250 input tokens per call.
   - C makes 2.00 calls per question: a Top-4 read with its retries, plus a repair read with its retries on 38% of questions.
   - U2 makes 1.27 calls: one read, plus a retry on 27%.
   - A 6-passage first read abstains less often than a 4-passage one, so U also needs fewer retries: U2's first read abstains on 27% of runs, CR-v1 Top-4 on about 39% (1.39 calls per question).
3. **Trade-off.** C buys +0.0142 F1 for +886 tokens and +3.7 s per question, about 0.72 extra calls.
   - **Marginal cost:** about 79,700 extra tokens per extra exact answer (886 × 4,500 / 50). C has +50 exact answers per execution.
   - **Abstention vs error:** always-on gives fewer non-exact answers and more abstentions, so it wins under a strong error penalty (c = 2).
4. **What the result does not show.** It does not show that the LER selection is worse when applied always-on, or that extra passages hurt. The selection is identical in both policies (§5). The difference lies in the **policy structure** (gate + second read) and in **cost**.

### 7.5 Context: CR-v1 fixed-depth policies (exploratory; different sessions; not pre-specified)
| Policy | F1 | Tokens / question | Calls |
|---|---|---|---|
| CR-v1 TOP4 | 0.5147 | 1,961 | 1.39 |
| CR-v1 TOP6 (question-ranked 6) | 0.5714 | 2,277 | 1.33 |
| CR-v1 TOP8 | 0.6153 | 2,544 | 1.28 |
| **U2 (LER-selected 6, always-on)** | **0.6271** | **2,138** | 1.27 |
| U1 | 0.6033 | 1,646 | 1.00 |
| C (conditional LER) | 0.6413 | 3,024 | 2.00 |

- **U2 vs TOP6 and TOP8:** U2 uses fewer tokens than TOP6 and has higher F1 than TOP8. This suggests that LER selection of the extra passages is itself useful at a fixed depth.
- **Caveat:** U2 is from November sessions and CR-v1 from October, and this comparison was not pre-specified. Report it, if at all, as descriptive context, not as a tested claim.

## 8. Claims
**Supported (pre-specified, 95% intervals):**
- Conditional LER has higher F1, EM and coverage than always-on LER, with and without the retry, on the same 4,500 questions. The difference holds in every execution and cohort; on 2Wiki it is not established.
- Always-on LER uses fewer reader tokens (−886 per question vs U2), fewer calls and less time.
- The reader retry improves always-on LER (+0.0238 F1).
- With a strong error penalty (c = 2), always-on has the higher utility.

**Supported as exploratory (post hoc):**
- The gap lies on the questions Top-4 already answers.
- The added passages do not measurably harm those questions.
- The mechanism is the conditional structure (keep the first answer, fall back to a second read), not the passage count.

**Not supported; do not write:**
- "Extra passages confuse the reader" or "always-on breaks 353 correct answers".
- "Always-on LER is worse at selecting evidence." The selection is identical.
- Any claim that C dominates on cost.

## 9. Limits and required disclosures
- **Sessions:** C's generations come from the October 2026 CR-v1 serving sessions; U's from new November sessions. Model digest, Ollama version, code path, selector and prompt are the same. §7.1 shows no net session effect on identical prompts (−0.0005 F1), but individual answers do vary between sessions.
- **Run-to-run variation:** about 5–9% of exact answers change when an identical prompt is re-read (§7.2). Three executions are averaged for this reason.
- **Page server:** it ran concurrently (author decision). 7 jobs, all in c101_e1; timing only; sensitivity reported.
- **U1 time:** reconstructed for 3,667 retried runs. U1 tokens and answers are exact.
- **Exact match:** a lexical proxy. Non-exact answers may be valid paraphrases.
- **Post hoc analyses:** §7 and §7.5 were specified after the results were known.

## 10. Files
| What | Where |
|---|---|
| Protocol (frozen) and change record | `S/PROTOCOL_U.md`, `S/PROTOCOL_U.sha256`; superseded `S/PROTOCOL_U1.md` |
| Runner, driver | `K/aon_runner.py`, `S/run_u.sh` |
| Raw records (server only) | `S/runs/U/c10{1,2,3}_e{1,2,3}/{rows,requests}.jsonl`, `run_manifest.json`, `status.txt` |
| Run logs | `S/logs/` (`driver_u.log`, `u_c*_e*.log`, `INFRA_EVENTS.md`, `ollama_settings.json`, `analysis_run.log`) |
| Pre-run checks | `S/checks/selector_c101_e1/`, `S/smoke/run_U_e0/` (unscored) |
| Analysis code | `K/analyze_cao_u.py` (pre-specified analysis), `K/mechanism_diag.py` (post hoc §7), `K/build_handover_tables.py` (Appendix A) |
| Analysis outputs | `S/analysis/`: `FINAL_RESULTS.md`, `PAIRED_CONTRASTS.csv`, `RESOURCE_COMPARISON.csv`, `DATASET_RESULTS.csv`, `ERROR_PENALTY_RESULTS.csv`, `ANSWER_TRANSITIONS.csv`, `PER_EXECUTION_DELTAS.csv`, `validation.json`, `MECHANISM_DIAGNOSTIC.json`, `HANDOVER_TABLES.md`, `MANIFEST.sha256` |
| Policy C records | `R/common_reader_v1/c10{1,2,3}_e{1,2,3}/rows.jsonl`; published alias scoring `R/common_reader_v1_alias_scoring/` |

**Reproduce** (from `RECOVER/`; about 2 minutes each):
```
/home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/analyze_cao_u.py
/home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/mechanism_diag.py
/home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/build_handover_tables.py
```

**Spec deliverables:**
- FINAL_RESULTS, PAIRED_CONTRASTS, RESOURCE_COMPARISON, ANSWER_TRANSITIONS, DATASET_RESULTS and ERROR_PENALTY_RESULTS exist as files.
- The selector-equivalence, validation and reproducibility reports are in `validation.json` and in §4, §5 and §10 of this handover.
- The LaTeX table and the F1-versus-tokens figure are **not yet made**.

## 11. Notes for manuscript integration (no manuscript text drafted)
- **Placement:** this is a new validation of the published method. It does not change any existing number. C's values are the published CR-v1 alias-scored LER unit.
- **Suggested table:** C, U2 and U1 with F1, EM, coverage, tokens, calls and time per question. Add the three paired contrasts with 95% intervals, and the C − U2 resource contrasts at 97.5%.
- **Caption facts:**
  - 4,500 questions × 3 executions, with per-question means;
  - dataset macro over the 9 strata;
  - the variant-B alias scorer;
  - output tokens include hidden reasoning;
  - C comes from the October sessions.
- **Wording for the mechanism:**
  - Use "the conditional policy keeps answers the reader has already produced and adds a second, differently evidenced read only after an abstention".
  - Do not attribute the gap to distraction by the added passages.
- **Disclosures:** see §9 (sessions, page server, reconstructed U1 time, post hoc §7).
- **Positioning:**
  - Conditional repair is the accuracy-oriented choice.
  - Always-on is the lower-cost choice. It is also preferable when wrong answers are heavily penalised.

## 12. Open items
- The LaTeX table and the F1-vs-tokens figure, on request.
- Part 2 of the spec (a fresh, interleaved C run) would remove the session caveat. It needs its own protocol and about 30+ GPU hours.
- Optional: concrete examples of answer changes for the professor.

---
## Appendix A. Machine-generated tables (from `analysis/*.csv`)

### A1. Accuracy levels by scope (3-execution means; macro over strata)

| Scope | Policy | F1 | EM | Coverage | Exact | Non-exact | Zero-overlap | Abstain |
|---|---|---|---|---|---|---|---|---|
| aggregate | C | 0.6413 | 0.5580 | 0.7716 | 2511.0 | 961.0 | 351.3 | 1028.0 |
| aggregate | U1 | 0.6033 | 0.5272 | 0.7099 | 2372.3 | 822.3 | 271.0 | 1305.3 |
| aggregate | U2 | 0.6271 | 0.5469 | 0.7450 | 2461.0 | 891.7 | 308.0 | 1147.3 |
| cohort_101 | C | 0.6334 | 0.5498 | 0.7684 | 824.7 | 328.0 | 125.3 | 347.3 |
| cohort_101 | U1 | 0.6049 | 0.5278 | 0.7087 | 791.7 | 271.3 | 83.7 | 437.0 |
| cohort_101 | U2 | 0.6252 | 0.5444 | 0.7407 | 816.7 | 294.3 | 97.3 | 389.0 |
| cohort_102 | C | 0.6266 | 0.5442 | 0.7598 | 816.3 | 323.3 | 120.0 | 360.3 |
| cohort_102 | U1 | 0.5900 | 0.5167 | 0.7011 | 775.0 | 276.7 | 100.3 | 448.3 |
| cohort_102 | U2 | 0.6141 | 0.5367 | 0.7380 | 805.0 | 302.0 | 113.7 | 393.0 |
| cohort_103 | C | 0.6641 | 0.5800 | 0.7864 | 870.0 | 309.7 | 106.0 | 320.3 |
| cohort_103 | U1 | 0.6152 | 0.5371 | 0.7200 | 805.7 | 274.3 | 87.0 | 420.0 |
| cohort_103 | U2 | 0.6421 | 0.5596 | 0.7564 | 839.3 | 295.3 | 97.0 | 365.3 |
| dataset_hotpotqa | C | 0.7618 | 0.6273 | 0.9227 | 941.0 | 443.0 | 127.0 | 116.0 |
| dataset_hotpotqa | U1 | 0.7330 | 0.6084 | 0.8773 | 912.7 | 403.3 | 107.3 | 184.0 |
| dataset_hotpotqa | U2 | 0.7490 | 0.6220 | 0.9016 | 933.0 | 419.3 | 117.7 | 147.7 |
| dataset_2wiki | C | 0.7481 | 0.6864 | 0.8349 | 1029.7 | 222.7 | 74.7 | 247.7 |
| dataset_2wiki | U1 | 0.7268 | 0.6687 | 0.7984 | 1003.0 | 194.7 | 56.7 | 302.3 |
| dataset_2wiki | U2 | 0.7446 | 0.6831 | 0.8227 | 1024.7 | 209.3 | 63.0 | 266.0 |
| dataset_musique | C | 0.4141 | 0.3602 | 0.5571 | 540.3 | 295.3 | 149.7 | 664.3 |
| dataset_musique | U1 | 0.3502 | 0.3044 | 0.4540 | 456.7 | 224.3 | 107.0 | 819.0 |
| dataset_musique | U2 | 0.3879 | 0.3356 | 0.5109 | 503.3 | 263.0 | 127.3 | 733.7 |

### A2. Resources per question by scope

| Scope | Policy | Input tok | Output tok | Total tok | Calls | CE pairs | Policy s |
|---|---|---|---|---|---|---|---|
| aggregate | C | 1656 | 1368 | 3024 | 1.996 | 4.22 | 11.46 |
| aggregate | U1 | 951 | 696 | 1646 | 1.000 | 9.32 | 6.03 |
| aggregate | U2 | 1238 | 900 | 2138 | 1.272 | 9.32 | 7.75 |
| cohort_101 | C | 1641 | 1353 | 2994 | 1.980 | 4.17 | 11.34 |
| cohort_101 | U1 | 948 | 696 | 1644 | 1.000 | 9.31 | 6.06 |
| cohort_101 | U2 | 1233 | 898 | 2131 | 1.270 | 9.31 | 7.76 |
| cohort_102 | C | 1683 | 1401 | 3084 | 2.023 | 4.23 | 11.73 |
| cohort_102 | U1 | 950 | 701 | 1651 | 1.000 | 9.31 | 6.06 |
| cohort_102 | U2 | 1249 | 917 | 2166 | 1.283 | 9.31 | 7.87 |
| cohort_103 | C | 1644 | 1349 | 2993 | 1.984 | 4.25 | 11.30 |
| cohort_103 | U1 | 954 | 690 | 1644 | 1.000 | 9.32 | 5.97 |
| cohort_103 | U2 | 1231 | 887 | 2118 | 1.262 | 9.32 | 7.62 |
| dataset_hotpotqa | C | 1033 | 917 | 1950 | 1.348 | 0.82 | 7.61 |
| dataset_hotpotqa | U1 | 973 | 693 | 1667 | 1.000 | 5.96 | 5.96 |
| dataset_hotpotqa | U2 | 1078 | 774 | 1851 | 1.100 | 5.96 | 6.63 |
| dataset_2wiki | C | 1604 | 1242 | 2846 | 2.003 | 2.51 | 10.38 |
| dataset_2wiki | U1 | 870 | 624 | 1494 | 1.000 | 6.00 | 5.35 |
| dataset_2wiki | U2 | 1066 | 751 | 1817 | 1.192 | 6.00 | 6.42 |
| dataset_musique | C | 2331 | 1945 | 4275 | 2.636 | 9.32 | 16.37 |
| dataset_musique | U1 | 1009 | 769 | 1778 | 1.000 | 15.99 | 6.77 |
| dataset_musique | U2 | 1569 | 1177 | 2746 | 1.522 | 15.99 | 10.20 |

### A3. Per execution (cohort_execution): F1 and total tokens

| Execution | C F1 | U2 F1 | U1 F1 | C tok | U2 tok | U1 tok |
|---|---|---|---|---|---|---|
| c101_e1 | 0.6343 | 0.6215 | 0.6049 | 3001 | 2136 | 1645 |
| c101_e2 | 0.6345 | 0.6271 | 0.6065 | 3004 | 2129 | 1644 |
| c101_e3 | 0.6312 | 0.6269 | 0.6032 | 2978 | 2128 | 1644 |
| c102_e1 | 0.6320 | 0.6150 | 0.5898 | 3082 | 2164 | 1651 |
| c102_e2 | 0.6253 | 0.6141 | 0.5880 | 3080 | 2170 | 1651 |
| c102_e3 | 0.6224 | 0.6133 | 0.5921 | 3091 | 2163 | 1651 |
| c103_e1 | 0.6635 | 0.6391 | 0.6105 | 2996 | 2128 | 1644 |
| c103_e2 | 0.6596 | 0.6379 | 0.6101 | 2987 | 2120 | 1642 |
| c103_e3 | 0.6693 | 0.6495 | 0.6250 | 2995 | 2104 | 1645 |

### A4. Per-execution observed ΔF1 (execution e of C paired with execution e of U)

| Execution | C − U2 | C − U1 | U2 − U1 |
|---|---|---|---|
| c101_e1 | +0.0128 | +0.0295 | +0.0167 |
| c101_e2 | +0.0074 | +0.0280 | +0.0205 |
| c101_e3 | +0.0043 | +0.0280 | +0.0238 |
| c102_e1 | +0.0171 | +0.0423 | +0.0252 |
| c102_e2 | +0.0111 | +0.0373 | +0.0261 |
| c102_e3 | +0.0091 | +0.0303 | +0.0212 |
| c103_e1 | +0.0244 | +0.0529 | +0.0285 |
| c103_e2 | +0.0217 | +0.0495 | +0.0278 |
| c103_e3 | +0.0199 | +0.0443 | +0.0245 |

### A5. Accuracy contrasts, all populations (95% paired stratified bootstrap)

| Population | Contrast | Metric | Δ | 95% CI | Status |
|---|---|---|---|---|---|
| aggregate | C - U2 | f1 | +0.0142 | [+0.0095, +0.0189] | positive |
| aggregate | C - U2 | em | +0.0111 | [+0.0061, +0.0162] | positive |
| aggregate | C - U2 | coverage | +0.0265 | [+0.0219, +0.0312] | positive |
| aggregate | C - U1 | f1 | +0.0380 | [+0.0325, +0.0436] | positive |
| aggregate | C - U1 | em | +0.0308 | [+0.0251, +0.0367] | positive |
| aggregate | C - U1 | coverage | +0.0616 | [+0.0557, +0.0676] | positive |
| aggregate | U2 - U1 | f1 | +0.0238 | [+0.0206, +0.0271] | positive |
| aggregate | U2 - U1 | em | +0.0197 | [+0.0167, +0.0229] | positive |
| aggregate | U2 - U1 | coverage | +0.0351 | [+0.0312, +0.0392] | positive |
| cohort_101 | C - U2 | f1 | +0.0082 | [-0.0000, +0.0165] | includes 0 |
| cohort_101 | C - U2 | em | +0.0053 | [-0.0033, +0.0140] | includes 0 |
| cohort_101 | C - U2 | coverage | +0.0278 | [+0.0196, +0.0362] | positive |
| cohort_101 | C - U1 | f1 | +0.0285 | [+0.0193, +0.0378] | positive |
| cohort_101 | C - U1 | em | +0.0220 | [+0.0124, +0.0318] | positive |
| cohort_101 | C - U1 | coverage | +0.0598 | [+0.0498, +0.0698] | positive |
| cohort_101 | U2 - U1 | f1 | +0.0203 | [+0.0153, +0.0257] | positive |
| cohort_101 | U2 - U1 | em | +0.0167 | [+0.0122, +0.0216] | positive |
| cohort_101 | U2 - U1 | coverage | +0.0320 | [+0.0258, +0.0389] | positive |
| cohort_102 | C - U2 | f1 | +0.0124 | [+0.0047, +0.0201] | positive |
| cohort_102 | C - U2 | em | +0.0076 | [-0.0011, +0.0162] | includes 0 |
| cohort_102 | C - U2 | coverage | +0.0218 | [+0.0140, +0.0298] | positive |
| cohort_102 | C - U1 | f1 | +0.0366 | [+0.0274, +0.0459] | positive |
| cohort_102 | C - U1 | em | +0.0276 | [+0.0178, +0.0376] | positive |
| cohort_102 | C - U1 | coverage | +0.0587 | [+0.0487, +0.0689] | positive |
| cohort_102 | U2 - U1 | f1 | +0.0242 | [+0.0184, +0.0304] | positive |
| cohort_102 | U2 - U1 | em | +0.0200 | [+0.0144, +0.0260] | positive |
| cohort_102 | U2 - U1 | coverage | +0.0369 | [+0.0298, +0.0444] | positive |
| cohort_103 | C - U2 | f1 | +0.0220 | [+0.0137, +0.0302] | positive |
| cohort_103 | C - U2 | em | +0.0204 | [+0.0116, +0.0293] | positive |
| cohort_103 | C - U2 | coverage | +0.0300 | [+0.0222, +0.0378] | positive |
| cohort_103 | C - U1 | f1 | +0.0489 | [+0.0389, +0.0591] | positive |
| cohort_103 | C - U1 | em | +0.0429 | [+0.0327, +0.0533] | positive |
| cohort_103 | C - U1 | coverage | +0.0664 | [+0.0560, +0.0771] | positive |
| cohort_103 | U2 - U1 | f1 | +0.0269 | [+0.0213, +0.0330] | positive |
| cohort_103 | U2 - U1 | em | +0.0224 | [+0.0171, +0.0282] | positive |
| cohort_103 | U2 - U1 | coverage | +0.0364 | [+0.0298, +0.0436] | positive |
| dataset_hotpotqa | C - U2 | f1 | +0.0128 | [+0.0049, +0.0211] | positive |
| dataset_hotpotqa | C - U2 | em | +0.0053 | [-0.0038, +0.0147] | includes 0 |
| dataset_hotpotqa | C - U2 | coverage | +0.0211 | [+0.0151, +0.0273] | positive |
| dataset_hotpotqa | C - U1 | f1 | +0.0288 | [+0.0196, +0.0383] | positive |
| dataset_hotpotqa | C - U1 | em | +0.0189 | [+0.0089, +0.0291] | positive |
| dataset_hotpotqa | C - U1 | coverage | +0.0453 | [+0.0371, +0.0540] | positive |
| dataset_hotpotqa | U2 - U1 | f1 | +0.0159 | [+0.0114, +0.0209] | positive |
| dataset_hotpotqa | U2 - U1 | em | +0.0136 | [+0.0093, +0.0182] | positive |
| dataset_hotpotqa | U2 - U1 | coverage | +0.0242 | [+0.0184, +0.0304] | positive |
| dataset_2wiki | C - U2 | f1 | +0.0036 | [-0.0025, +0.0095] | includes 0 |
| dataset_2wiki | C - U2 | em | +0.0033 | [-0.0033, +0.0100] | includes 0 |
| dataset_2wiki | C - U2 | coverage | +0.0122 | [+0.0069, +0.0178] | positive |
| dataset_2wiki | C - U1 | f1 | +0.0214 | [+0.0136, +0.0293] | positive |
| dataset_2wiki | C - U1 | em | +0.0178 | [+0.0098, +0.0260] | positive |
| dataset_2wiki | C - U1 | coverage | +0.0364 | [+0.0287, +0.0447] | positive |
| dataset_2wiki | U2 - U1 | f1 | +0.0178 | [+0.0131, +0.0229] | positive |
| dataset_2wiki | U2 - U1 | em | +0.0144 | [+0.0100, +0.0193] | positive |
| dataset_2wiki | U2 - U1 | coverage | +0.0242 | [+0.0187, +0.0302] | positive |
| dataset_musique | C - U2 | f1 | +0.0262 | [+0.0164, +0.0360] | positive |
| dataset_musique | C - U2 | em | +0.0247 | [+0.0149, +0.0347] | positive |
| dataset_musique | C - U2 | coverage | +0.0462 | [+0.0349, +0.0576] | positive |
| dataset_musique | C - U1 | f1 | +0.0639 | [+0.0527, +0.0754] | positive |
| dataset_musique | C - U1 | em | +0.0558 | [+0.0444, +0.0673] | positive |
| dataset_musique | C - U1 | coverage | +0.1031 | [+0.0898, +0.1164] | positive |
| dataset_musique | U2 - U1 | f1 | +0.0377 | [+0.0309, +0.0449] | positive |
| dataset_musique | U2 - U1 | em | +0.0311 | [+0.0247, +0.0378] | positive |
| dataset_musique | U2 - U1 | coverage | +0.0569 | [+0.0484, +0.0658] | positive |

### A6. Resource contrasts (aggregate)

| Contrast | Metric | Scope | Δ | 95% CI | 97.5% CI |
|---|---|---|---|---|---|
| C - U2 | total_tokens | resource | +885.825 | [+845.153, +926.373] | [+838.773, +931.868] |
| C - U2 | input_tokens | resource | +418.461 | [+395.127, +441.625] | [+391.747, +444.903] |
| C - U2 | output_tokens | resource | +467.364 | [+449.123, +485.764] | [+446.290, +488.278] |
| C - U2 | reader_calls | resource | +0.724 | [+0.699, +0.750] | [+0.695, +0.753] |
| C - U2 | ce_pairs | resource | -5.100 | [-5.236, -4.962] | [-5.257, -4.943] |
| C - U2 | policy_s | resource | +3.705 | [+3.551, +3.860] | [+3.527, +3.881] |
| C - U1 | total_tokens | resource | +1377.538 | [+1323.840, +1431.860] | [+1315.532, +1439.715] |
| C - U1 | input_tokens | resource | +705.348 | [+673.739, +736.915] | [+669.441, +741.127] |
| C - U1 | output_tokens | resource | +672.190 | [+648.780, +696.000] | [+645.253, +699.175] |
| C - U1 | reader_calls | resource | +0.996 | [+0.963, +1.029] | [+0.959, +1.033] |
| C - U1 | ce_pairs | resource | -5.100 | [-5.236, -4.962] | [-5.257, -4.943] |
| C - U1 | policy_s | resource | +5.428 | [+5.230, +5.629] | [+5.200, +5.655] |
| U2 - U1 | total_tokens | resource | +491.713 | [+471.501, +512.194] | [+468.519, +515.182] |
| U2 - U1 | input_tokens | resource | +286.887 | [+274.798, +299.149] | [+273.062, +300.810] |
| U2 - U1 | output_tokens | resource | +204.827 | [+196.313, +213.524] | [+195.086, +214.679] |
| U2 - U1 | reader_calls | resource | +0.272 | [+0.261, +0.283] | [+0.259, +0.284] |
| U2 - U1 | ce_pairs | resource | +0.000 | [+0.000, +0.000] | [+0.000, +0.000] |
| U2 - U1 | policy_s | resource | +1.723 | [+1.651, +1.795] | [+1.641, +1.806] |
| C - U2 | policy_s | resource (excluding page-overlap questions) | +3.717 | [+3.559, +3.874] | [+3.536, +3.899] |
| C - U1 | policy_s | resource (excluding page-overlap questions) | +5.438 | [+5.234, +5.639] | [+5.205, +5.670] |
| U2 - U1 | policy_s | resource (excluding page-overlap questions) | +1.721 | [+1.648, +1.793] | [+1.636, +1.804] |

### A7. Error-penalty contrasts, all populations (98.33% Bonferroni)

| Population | Contrast | Penalty | Δ | 98.33% CI | Status |
|---|---|---|---|---|---|
| aggregate | C - U2 | c0.5 | +0.0034 | [-0.0049, +0.0120] | includes 0 |
| aggregate | C - U2 | c1 | -0.0043 | [-0.0154, +0.0070] | includes 0 |
| aggregate | C - U2 | c2 | -0.0197 | [-0.0368, -0.0024] | negative |
| aggregate | C - U1 | c0.5 | +0.0154 | [+0.0064, +0.0245] | positive |
| aggregate | C - U1 | c1 | +0.0000 | [-0.0116, +0.0116] | includes 0 |
| aggregate | C - U1 | c2 | -0.0308 | [-0.0484, -0.0133] | negative |
| aggregate | U2 - U1 | c0.5 | +0.0120 | [+0.0080, +0.0162] | positive |
| aggregate | U2 - U1 | c1 | +0.0043 | [-0.0006, +0.0093] | includes 0 |
| aggregate | U2 - U1 | c2 | -0.0111 | [-0.0185, -0.0039] | negative |
| cohort_101 | C - U2 | c0.5 | -0.0059 | [-0.0204, +0.0087] | includes 0 |
| cohort_101 | C - U2 | c1 | -0.0171 | [-0.0364, +0.0022] | includes 0 |
| cohort_101 | C - U2 | c2 | -0.0396 | [-0.0696, -0.0100] | negative |
| cohort_101 | C - U1 | c0.5 | +0.0031 | [-0.0122, +0.0186] | includes 0 |
| cohort_101 | C - U1 | c1 | -0.0158 | [-0.0358, +0.0042] | includes 0 |
| cohort_101 | C - U1 | c2 | -0.0536 | [-0.0842, -0.0227] | negative |
| cohort_101 | U2 - U1 | c0.5 | +0.0090 | [+0.0030, +0.0156] | positive |
| cohort_101 | U2 - U1 | c1 | +0.0013 | [-0.0064, +0.0093] | includes 0 |
| cohort_101 | U2 - U1 | c2 | -0.0140 | [-0.0264, -0.0022] | negative |
| cohort_102 | C - U2 | c0.5 | +0.0004 | [-0.0142, +0.0151] | includes 0 |
| cohort_102 | C - U2 | c1 | -0.0067 | [-0.0264, +0.0129] | includes 0 |
| cohort_102 | C - U2 | c2 | -0.0209 | [-0.0511, +0.0089] | includes 0 |
| cohort_102 | C - U1 | c0.5 | +0.0120 | [-0.0037, +0.0280] | includes 0 |
| cohort_102 | C - U1 | c1 | -0.0036 | [-0.0242, +0.0171] | includes 0 |
| cohort_102 | C - U1 | c2 | -0.0347 | [-0.0662, -0.0033] | negative |
| cohort_102 | U2 - U1 | c0.5 | +0.0116 | [+0.0042, +0.0192] | positive |
| cohort_102 | U2 - U1 | c1 | +0.0031 | [-0.0060, +0.0122] | includes 0 |
| cohort_102 | U2 - U1 | c2 | -0.0138 | [-0.0276, -0.0007] | negative |
| cohort_103 | C - U2 | c0.5 | +0.0157 | [+0.0009, +0.0306] | positive |
| cohort_103 | C - U2 | c1 | +0.0109 | [-0.0087, +0.0302] | includes 0 |
| cohort_103 | C - U2 | c2 | +0.0013 | [-0.0282, +0.0302] | includes 0 |
| cohort_103 | C - U1 | c0.5 | +0.0311 | [+0.0150, +0.0472] | positive |
| cohort_103 | C - U1 | c1 | +0.0193 | [-0.0011, +0.0398] | includes 0 |
| cohort_103 | C - U1 | c2 | -0.0042 | [-0.0351, +0.0262] | includes 0 |
| cohort_103 | U2 - U1 | c0.5 | +0.0154 | [+0.0083, +0.0231] | positive |
| cohort_103 | U2 - U1 | c1 | +0.0084 | [-0.0002, +0.0173] | includes 0 |
| cohort_103 | U2 - U1 | c2 | -0.0056 | [-0.0182, +0.0069] | includes 0 |
| dataset_hotpotqa | C - U2 | c0.5 | -0.0026 | [-0.0182, +0.0136] | includes 0 |
| dataset_hotpotqa | C - U2 | c1 | -0.0104 | [-0.0313, +0.0107] | includes 0 |
| dataset_hotpotqa | C - U2 | c2 | -0.0262 | [-0.0576, +0.0053] | includes 0 |
| dataset_hotpotqa | C - U1 | c0.5 | +0.0057 | [-0.0107, +0.0227] | includes 0 |
| dataset_hotpotqa | C - U1 | c1 | -0.0076 | [-0.0287, +0.0142] | includes 0 |
| dataset_hotpotqa | C - U1 | c2 | -0.0340 | [-0.0660, -0.0018] | negative |
| dataset_hotpotqa | U2 - U1 | c0.5 | +0.0082 | [+0.0024, +0.0144] | positive |
| dataset_hotpotqa | U2 - U1 | c1 | +0.0029 | [-0.0044, +0.0102] | includes 0 |
| dataset_hotpotqa | U2 - U1 | c2 | -0.0078 | [-0.0196, +0.0029] | includes 0 |
| dataset_2wiki | C - U2 | c0.5 | -0.0011 | [-0.0123, +0.0100] | includes 0 |
| dataset_2wiki | C - U2 | c1 | -0.0056 | [-0.0202, +0.0091] | includes 0 |
| dataset_2wiki | C - U2 | c2 | -0.0144 | [-0.0369, +0.0071] | includes 0 |
| dataset_2wiki | C - U1 | c0.5 | +0.0084 | [-0.0039, +0.0208] | includes 0 |
| dataset_2wiki | C - U1 | c1 | -0.0009 | [-0.0169, +0.0144] | includes 0 |
| dataset_2wiki | C - U1 | c2 | -0.0196 | [-0.0429, +0.0033] | includes 0 |
| dataset_2wiki | U2 - U1 | c0.5 | +0.0096 | [+0.0037, +0.0159] | positive |
| dataset_2wiki | U2 - U1 | c1 | +0.0047 | [-0.0024, +0.0120] | includes 0 |
| dataset_2wiki | U2 - U1 | c2 | -0.0051 | [-0.0158, +0.0047] | includes 0 |
| dataset_musique | C - U2 | c0.5 | +0.0139 | [-0.0022, +0.0299] | includes 0 |
| dataset_musique | C - U2 | c1 | +0.0031 | [-0.0184, +0.0244] | includes 0 |
| dataset_musique | C - U2 | c2 | -0.0184 | [-0.0524, +0.0153] | includes 0 |
| dataset_musique | C - U1 | c0.5 | +0.0321 | [+0.0142, +0.0498] | positive |
| dataset_musique | C - U1 | c1 | +0.0084 | [-0.0149, +0.0311] | includes 0 |
| dataset_musique | C - U1 | c2 | -0.0389 | [-0.0744, -0.0038] | negative |
| dataset_musique | U2 - U1 | c0.5 | +0.0182 | [+0.0097, +0.0274] | positive |
| dataset_musique | U2 - U1 | c1 | +0.0053 | [-0.0053, +0.0162] | includes 0 |
| dataset_musique | U2 - U1 | c2 | -0.0204 | [-0.0369, -0.0047] | negative |

### A8. Error-penalty levels (aggregate)

| Policy | c = 0.5 | c = 1 | c = 2 |
|---|---|---|---|
| C | 0.4512 | 0.3444 | 0.1309 |
| U1 | 0.4358 | 0.3444 | 0.1617 |
| U2 | 0.4478 | 0.3487 | 0.1506 |

### A9. Transitions C vs U2 (rows: C outcome, columns: U2 outcome; 13,500 question-executions), by C's Top-4 outcome

| C Top-4 | C \ U2 | exact | non-exact | abstention |
|---|---|---|---|---|
| exact | exact | 5618 | 188 | 165 |
| exact | non-exact | 0 | 0 | 0 |
| exact | abstention | 0 | 0 | 0 |
| non-exact | exact | 0 | 0 | 0 |
| non-exact | non-exact | 208 | 2002 | 192 |
| non-exact | abstention | 0 | 0 | 0 |
| abstention | exact | 1425 | 43 | 94 |
| abstention | non-exact | 49 | 331 | 101 |
| abstention | abstention | 83 | 111 | 2890 |

### A9. Transitions C vs U1 (rows: C outcome, columns: U1 outcome; 13,500 question-executions), by C's Top-4 outcome

| C Top-4 | C \ U1 | exact | non-exact | abstention |
|---|---|---|---|---|
| exact | exact | 5475 | 169 | 327 |
| exact | non-exact | 0 | 0 | 0 |
| exact | abstention | 0 | 0 | 0 |
| non-exact | exact | 0 | 0 | 0 |
| non-exact | non-exact | 195 | 1918 | 289 |
| non-exact | abstention | 0 | 0 | 0 |
| abstention | exact | 1358 | 30 | 174 |
| abstention | non-exact | 42 | 288 | 151 |
| abstention | abstention | 47 | 62 | 2975 |

### A9. Transitions U2 vs U1 (rows: U2 outcome, columns: U1 outcome; 13,500 question-executions), by C's Top-4 outcome

| C Top-4 | U2 \ U1 | exact | non-exact | abstention |
|---|---|---|---|---|
| exact | exact | 5475 | 0 | 143 |
| exact | non-exact | 0 | 169 | 19 |
| exact | abstention | 0 | 0 | 165 |
| non-exact | exact | 195 | 0 | 13 |
| non-exact | non-exact | 0 | 1918 | 84 |
| non-exact | abstention | 0 | 0 | 192 |
| abstention | exact | 1447 | 0 | 110 |
| abstention | non-exact | 0 | 380 | 105 |
| abstention | abstention | 0 | 0 | 3085 |

