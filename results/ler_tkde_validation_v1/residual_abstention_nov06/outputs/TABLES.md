# Residual abstentions: tables

Population: 804 of the 1,462 initial abstentions that LER leaves unanswered (AV2_AV3 cohorts 101-103,
LER_MATCHED arm). Each question has one primary stage, the first point of failure in pipeline order.

## Table 1. Primary failure stage

| Stage | HotpotQA | 2Wiki | MuSiQue | Total | % of 804 | Class A | Class B | Whole-pool answered | Never answered (any saved execution) |
|---|---|---|---|---|---|---|---|---|---|
| Support absent: more than two passages missing | 0 | 0 | 58 | 58 | 7.2 | 0 | 58 | 13 | 40 |
| Support absent: selection miss (at most two missing) | 10 | 23 | 296 | 329 | 40.9 | 0 | 329 | 103 | 175 |
| Support selected but beyond the 1,800-character display | 0 | 16 | 1 | 17 | 2.1 | 11 | 6 | 1 | 13 |
| Support visible: reader wrote NOT_FOUND on both attempts | 58 | 150 | 164 | 372 | 46.3 | 233 | 139 | 31 | 251 |
| Support visible: answer failed the P1 lexical check | 2 | 3 | 5 | 10 | 1.2 | 3 | 7 | 4 | 3 |
| Support visible: output had no answer line | 3 | 8 | 7 | 18 | 2.2 | 16 | 2 | 1 | 13 |
| **Total** | 73 | 200 | 531 | 804 | 100.0 | 263 | 541 | 153 | 495 |

'Never answered' = no answer in the whole-pool arm, any of the four four-policy arms, or any of the 12 CR-v1
unit executions (TOP4, TOP6, TOP8, LER x 3 executions). These executions differ in policy and, for CR-v1, in
the initial reader; the column is a descriptive union, not a matched comparison.

## Table 2. By cohort

| Stage | Cohort 1 | Cohort 2 | Cohort 3 |
|---|---|---|---|
| Support absent: more than two passages missing | 17 | 17 | 24 |
| Support absent: selection miss (at most two missing) | 122 | 109 | 98 |
| Support selected but beyond the 1,800-character display | 8 | 5 | 4 |
| Support visible: reader wrote NOT_FOUND on both attempts | 122 | 128 | 122 |
| Support visible: answer failed the P1 lexical check | 4 | 5 | 1 |
| Support visible: output had no answer line | 8 | 5 | 5 |
| Total | 281 | 269 | 254 |

## Table 3. Unanswered by question type

| Dataset / type | Initial abstentions | Unanswered | Budget | Selection | Clip | Abstained | Rejected | Malformed |
|---|---|---|---|---|---|---|---|---|
| 2wiki/bridge_comparison | 234 | 15 | 0 | 10 | 0 | 5 | 0 | 0 |
| 2wiki/comparison | 4 | 3 | 0 | 0 | 0 | 3 | 0 | 0 |
| 2wiki/compositional | 223 | 139 | 0 | 6 | 14 | 114 | 3 | 2 |
| 2wiki/inference | 95 | 43 | 0 | 7 | 2 | 28 | 0 | 6 |
| hotpotqa/bridge | 171 | 62 | 0 | 10 | 0 | 49 | 1 | 2 |
| hotpotqa/comparison | 18 | 11 | 0 | 0 | 0 | 9 | 1 | 1 |
| musique/2hop | 296 | 214 | 0 | 110 | 0 | 95 | 3 | 6 |
| musique/3hop | 242 | 174 | 3 | 107 | 1 | 61 | 1 | 1 |
| musique/4hop | 179 | 143 | 55 | 79 | 0 | 8 | 1 | 0 |

## Table 4. Selection misses (329) and budget cases (58)

* Missing from E0: {'1': 197, '2': 132} (selection); {'3': 56, '4': 2} (budget).
* Missed gold passages: 389 = gold groups still absent AFTER repair in the 329 selection-miss cases (one per group; no missed group has more than one member passage); unlinked (title absent from E0 text) 372, linked 17.
* LER rank of each missed gold passage (389 passages; ranks 1-2 are the selected slots): rank 3 in 68, ranks 4-6 in 126, rank 7 or lower in 195.
* Per case (329), rank of the best-ranked missed passage: rank 3 in 68, ranks 4-6 in 112, rank 7 or lower in 149.
* Slot occupants: 137 cases where an unlinked gold passage lost a slot to a linked non-gold passage; 175 where an unlinked non-gold passage scored higher; 17 where the gold passage was linked but outranked.
* LER completion depth (passages from the LER ranking needed to complete support), selection misses: {'3': 51, '4': 37, '5': 31, '6': 34, '>6': 176}.
* Budget cases, completion depth: {'3': 5, '4': 4, '5': 1, '6': 2, '>6': 46}.
* Other rules at k = 2 (from logged scores): question-only order would complete 53 of 329 selection misses; conditioned score without the link prior 34. These rules would also lose cases LER completes.
* Whole-pool rereading shows full support for 326 of 329 selection misses and 58 of 58 budget cases, and answers 103 and 13.

## Table 5. Reader-stage detail (400 with all supporting text visible)

* Gold answer string present in the rendered prompt: 400 of 400 unanswered (and 631 of 631 answered).
* Class A share: 252 of 400 unanswered versus 141 of 631 answered (visible support).
* Rejected answers: {'n': 10, 'exact': 1, 'partial_f1_ge_0.5': 5, 'f1_zero': 4}.
* Attempt patterns, all 804: {'not_found|not_found': 744, 'not_found|no_answer_line': 45, 'answer': 9, 'no_answer_line': 4, 'not_found|answer': 2}; every request finished with done_reason stop; context-overflow flags 0.
* Malformed attempts: {'unanswered_with_any_no_answer_line_attempt': 49, 'of_which_retry': 45}.
* Exploratory quote heuristic (gold sentence token recall >= 0.7 in the reader's Support quote), reader_abstained: {'some_quoted': 169, 'all_quoted': 35, 'none_quoted': 168}.
* Exploratory chain explicitness (every gold passage title named in the question or another gold passage), visible support:
  * HotpotQA: answered 51/114, unanswered 24/63.
  * 2Wiki: answered 301/353, unanswered 146/161.
  * MuSiQue: answered 40/164, unanswered 19/176.

## Table 6. Execution variability

* A separate execution of the same LER policy on the same 1,462 triggers (four-policy LER_k2, 2026-10-19) answered 41 of the 804 and left 53 of the 658 answered questions unanswered.
