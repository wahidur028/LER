# Classification rules

**Population.** The recovery study: AV2_AV3 cohorts 101, 102 and 103 (cohorts 1–3), `LER_MATCHED` arm in
`AV2_AV3/cohort{c}/repair.jsonl`, with Gemma 4 E4B (Q4_K_M) as the reader.
- 1,462 triggers: questions whose backbone answer is exactly `NOT_FOUND`.
- 658 receive an admitted answer and 804 do not.

**Implementation.** `code/analyze_residual.py` applies the rules. `code/verify_export.py` re-implements them
independently from the raw records and checks the two agree for every trigger.

## Definitions

| Term | Definition (source field or code) |
|---|---|
| E0 | The 4 passages initially selected for the backbone reader (`backbone.jsonl` `e0`). It equals `repair.jsonl` `e0` for all 1,462. |
| Pool | The backbone candidate pool (`backbone.jsonl` `pool`). |
| LER ranking | The logged ordering of pool \ E0 (`LER_MATCHED.ranking`). Sort key: linked first, then conditioned cross-encoder score (descending), then pool index. |
| Additions | The k = 2 passages LER appends (`LER_MATCHED.added`). They are the first two passages of the LER ranking for all 1,462 triggers. |
| Repair context | E0 + additions, in that order (`LER_MATCHED.evidence`), for all 1,462 triggers. |
| Gold group | Defined by `score_v2.GoldV2`. **HotpotQA/2Wiki:** one group per supporting-fact title, containing every context position with that title. **MuSiQue:** one group per `is_supporting` paragraph. A passage set covers a group when it contains any member. In this population no passage belongs to two groups. |
| Supporting texts | HotpotQA/2Wiki: the supporting sentences. MuSiQue: the full supporting paragraphs. |
| Visible | The L3 rule of `score_v2`: every supporting text, after `rnorm`, is a substring of the `rnorm`-normalised concatenation of all logged `LER_MATCHED` prompts (first attempt and retry). This is the supplement's "complete visible support". |
| m0 | The number of gold groups with no member in **E0**. |
| Absent after repair | Gold groups with no member in E0 + additions. |
| Recorded reason | `LER_MATCHED.reason`, written by `GroundedReader.read`: `answered_grounded`, `model_abstained` or `rejected_ungrounded`. |
| Final attempt | The retry if `notes.recovered_by_retry` is true; otherwise the first attempt. Rows with `model_abstained` have NOT_FOUND on both attempts. |
| Attempt kind | Based on the regex `Answer\s*:` applied to the raw output: `not_found`, `answer` or `no_answer_line`. |

The display limit applies only to what the prompt shows. Each passage is displayed as `text[:1800] + "..."`, while P1 admission checks the full passage texts.

## Decision procedure

Each of the 804 unanswered questions receives exactly one stage. The rules are applied in order; the first match wins.

1. If the answer is not `NOT_FOUND`, the question is answered and gets no stage (658).
2. If the support is **not visible**:
   - (a) no gold group is absent after repair → `support_clipped` (17);
   - (b) m0 > k = 2 → `support_absent_budget` (58);
   - (c) otherwise, 1 ≤ m0 ≤ 2 and at least one group is absent after repair → `support_absent_selection` (329).
3. If the support is **visible**:
   - (a) the reason is `model_abstained` → `reader_abstained` (372);
   - (b) the reason is `rejected_ungrounded` and the final attempt has no `Answer:` line → `reader_malformed_output` (18);
   - (c) the reason is `rejected_ungrounded` and the final attempt has a well-formed answer → `reader_answer_rejected` (10).

### Budget infeasibility (relative to E0)

A question is budget-infeasible when m0 > k: more gold groups are absent from the **initially selected passages** than LER
may add.
- No passage belongs to two groups, so each addition can supply at most one group. No selection rule with k = 2 can complete such a question.
- All 58 are MuSiQue: 56 have m0 = 3 and 2 have m0 = 4.
- `support_absent_selection` is the complement among the remaining not-visible cases: completion was feasible (m0 ≤ 2) but did not happen.

### The rules do not conflict (all verified)

- No unanswered question has m0 > k with complete support after repair.
- No visible question has a group absent after repair.
- Every not-visible Class A question is a clip.

### The clip rule

In all 17 clip cases, every supporting text that is not visible lies in a selected passage: inside its full text but outside its first 1,800 characters.
- 16 cases are 2Wiki, with passages of 2,032–6,005 characters.
- 1 case is MuSiQue (1,941 characters).

### Selection-miss subtypes (329)

| Subtype | Rule | n |
|---|---|---|
| Unlinked gold displaced by a linked passage | Every missed group is unlinked, and at least one addition is a linked non-gold passage. | 137 |
| Unlinked gold outscored by an unlinked passage | Every missed group is unlinked, and no addition is a linked non-gold passage. A non-gold unlinked addition therefore ranked higher: a higher conditioned score, or a tie broken by pool index. | 175 |
| Linked gold outranked | At least one missed group is linked. | 17 |
| Slots used by other gold | Both additions are gold. | 0 |

"Linked" is the logged `ranking[].linked` flag of the group's best-ranked member.

## The 389 missed passages

They are counted **after repair**, only in the 329 selection-miss cases, one per gold group.
- **Before and after repair.** The 329 cases lacked 461 groups in E0 (197 cases lacked one group and 132 lacked two). The additions supplied 72, and 389 remained.
- **Per case.** 269 cases miss one passage and 60 miss two.
- **Duplicates.** No missed group has more than one member passage, so no de-duplication was needed. The rank of a group is the LER rank of its best-ranked member.
- **Rank per passage (389).** Rank 3 in 68, ranks 4–6 in 126, rank 7 or lower in 195. Ranks 1–2 are the selected slots.
- **Rank per case (329).** The best-ranked missed passage is rank 3 in 68, ranks 4–6 in 112, and rank 7 or lower in 149.
- **Excluded:** budget cases, clip cases, all visible cases and all answered questions.

## Denominators of 387, 384 and 116

| Count | Definition |
|---|---|
| 387 | 329 selection + 58 budget unanswered questions: support not visible and at least one group absent after repair. It excludes the 17 clip cases and the 400 visible cases. |
| 384 | The questions among the 387 whose `POOL_MATCHED` prompts pass the same L3 rule. In the other 3, supporting text lies beyond the 1,800-character limit. |
| 116 | The questions among the 387 with an admitted `POOL_MATCHED` answer (`answered_grounded`). 115 of them are among the 384, and 72 are benchmark-exact under variant B. |

**What `POOL_MATCHED` is.** It comes from the same repair row as `LER_MATCHED`: same execution, same reader and same admission rule.
- Evidence: E0 + every remaining pool passage, in backbone cross-encoder order.
- Every question has this record.

**By stage:**
- selection: 329 cases, 326 visible, 103 answered, 66 exact;
- budget: 58 cases, 58 visible, 13 answered, 6 exact.

## Reconciliation with the recorded reasons (744 / 60)

| Stage | `model_abstained` | `rejected_ungrounded`, bare "Support:" output | `rejected_ungrounded`, answer fails P1 | Total |
|---|---|---|---|---|
| support_absent_budget | 54 | 4 | 0 | 58 |
| support_absent_selection | 302 | 26 | 1 | 329 |
| support_clipped | 16 | 1 | 0 | 17 |
| reader_abstained | 372 | 0 | 0 | 372 |
| reader_malformed_output | 0 | 18 | 0 | 18 |
| reader_answer_rejected | 0 | 0 | 10 | 10 |
| **Total** | **744** | **49** | **11** | **804** |

**Recorded reasons.**
- `model_abstained` (744) means NOT_FOUND on both attempts, exactly.
- `rejected_ungrounded` (60) has two forms:
  - 49 outputs consisting only of the line "Support:". The parser takes the last line as the answer, and P1 rejects it. Of these, 45 come on the retry and 4 on the first attempt.
  - 11 well-formed answers that fail P1.

**How the stages relate to the reasons.** The three reader stages are a partition of the recorded reasons, restricted to the visible cases. The evidence stages take precedence and absorb 372 `model_abstained` and 32 `rejected_ungrounded`. No category is derived from missing data.

## "No answer in any saved execution" (495)

There are 17 outcome slots per trigger:
- `POOL_MATCHED` (same execution);
- the four-policy arms `LER_k2`, `Q_NOLINK`, `Q_TOP8_CONDITIONAL` and `LINK_ONLY`;
- the CR-v1 units `TOP4`, `TOP6`, `TOP8` and `LER`, in each of 3 executions (12 slots).

**When a slot counts as answered.** Its recorded answer is a non-empty string other than `NOT_FOUND`.

**No missing records.** All 1,462 triggers have a record in all 17 slots, and every answer field is non-empty:
- no missing record;
- no null or empty answer;
- no CR-v1 error flag.

So no missing record is counted as an abstention.

**The CR-v1 `LER` slot.** It carries the CR-v1 `TOP4` answer when that `TOP4` answered (67 slot instances among the 804 × 3). `LER_REPAIR` is absent exactly in those instances and is not used.

**What the count does not mean.** These slots are different policies and executions. The CR-v1 executions also use a different initial reader. The count is descriptive, not a matched comparison.
