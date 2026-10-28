# T2. Initial abstentions by class — development cohorts (retrospective, passage-aware where titles are unique)

Aggregation rule: each cohort row is one backbone execution per question; class percentages use that cohort's initial abstentions as the denominator. 'ALL question-executions' counts a question once per cohort it belongs to (repeats counted; 3,000 question-executions). 'UNIQUE' counts each dataset-qualified id once, keeping the record chosen by the fixed record-selection priority seed42 > live300 > seed43 > seed44. This is a selection rule, not chronological order: seeds 43 and 44 reuse cached June 2026 backbone answers, which predate the seed-42 reference answers of 2026-09-07. Under this rule 896 questions abstain; 900 distinct questions abstain in at least one recorded execution (the 4 extra are MuSiQue questions that abstain only in a lower-priority record). No question changes class between executions (12 change abstention status). C = 0 by construction: every development pool is the question's own benchmark context, which contains all annotated support. 'unclassified' = a gold passage's title occurs more than once in the pool and appears among the four selected titles, so passage identity is undetermined (all cases are MuSiQue). 'title-level f/p/n' replicates the 2026-09-22 rule (set of selected titles vs set of gold titles: full / partial / none) on the backbone's actual selection; the historical 'none' bucket is a sub-case of B.

| Cohort | Dataset | Questions | Initial abstentions (% of questions) | A | B | C | Unclassified | A % | B % | C % | Uncl. % | title-level full / partial / none |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| live300 | hotpotqa | 100 | 12 (12.0) | 6 | 6 | 0 | 0 | 50.0 | 50.0 | 0.0 | 0.0 | 6 / 6 / 0 |
| live300 | 2wiki | 100 | 34 (34.0) | 10 | 24 | 0 | 0 | 29.4 | 70.6 | 0.0 | 0.0 | 10 / 24 / 0 |
| live300 | musique | 100 | 48 (48.0) | 13 | 34 | 0 | 1 | 27.1 | 70.8 | 0.0 | 2.1 | 14 / 34 / 0 |
| live300 | all | 300 | 94 (31.3) | 29 | 64 | 0 | 1 | 30.9 | 68.1 | 0.0 | 1.1 | 30 / 64 / 0 |
| dev300_seed42 | hotpotqa | 300 | 33 (11.0) | 21 | 12 | 0 | 0 | 63.6 | 36.4 | 0.0 | 0.0 | 21 / 12 / 0 |
| dev300_seed42 | 2wiki | 300 | 114 (38.0) | 33 | 81 | 0 | 0 | 28.9 | 71.1 | 0.0 | 0.0 | 33 / 80 / 1 |
| dev300_seed42 | musique | 300 | 155 (51.7) | 17 | 109 | 0 | 29 | 11.0 | 70.3 | 0.0 | 18.7 | 46 / 107 / 2 |
| dev300_seed42 | all | 900 | 302 (33.6) | 71 | 202 | 0 | 29 | 23.5 | 66.9 | 0.0 | 9.6 | 100 / 199 / 3 |
| dev300_seed43 | hotpotqa | 300 | 32 (10.7) | 24 | 8 | 0 | 0 | 75.0 | 25.0 | 0.0 | 0.0 | 24 / 8 / 0 |
| dev300_seed43 | 2wiki | 300 | 114 (38.0) | 34 | 80 | 0 | 0 | 29.8 | 70.2 | 0.0 | 0.0 | 34 / 80 / 0 |
| dev300_seed43 | musique | 300 | 134 (44.7) | 25 | 91 | 0 | 18 | 18.7 | 67.9 | 0.0 | 13.4 | 43 / 89 / 2 |
| dev300_seed43 | all | 900 | 280 (31.1) | 83 | 179 | 0 | 18 | 29.6 | 63.9 | 0.0 | 6.4 | 101 / 177 / 2 |
| dev300_seed44 | hotpotqa | 300 | 38 (12.7) | 28 | 10 | 0 | 0 | 73.7 | 26.3 | 0.0 | 0.0 | 28 / 10 / 0 |
| dev300_seed44 | 2wiki | 300 | 114 (38.0) | 35 | 79 | 0 | 0 | 30.7 | 69.3 | 0.0 | 0.0 | 35 / 79 / 0 |
| dev300_seed44 | musique | 300 | 154 (51.3) | 24 | 107 | 0 | 23 | 15.6 | 69.5 | 0.0 | 14.9 | 47 / 105 / 2 |
| dev300_seed44 | all | 900 | 306 (34.0) | 87 | 196 | 0 | 23 | 28.4 | 64.1 | 0.0 | 7.5 | 110 / 194 / 2 |
| ALL question-executions (repeats counted) | hotpotqa | 1000 | 115 (11.5) | 79 | 36 | 0 | 0 | 68.7 | 31.3 | 0.0 | 0.0 | 79 / 36 / 0 |
| ALL question-executions (repeats counted) | 2wiki | 1000 | 376 (37.6) | 112 | 264 | 0 | 0 | 29.8 | 70.2 | 0.0 | 0.0 | 112 / 263 / 1 |
| ALL question-executions (repeats counted) | musique | 1000 | 491 (49.1) | 79 | 341 | 0 | 71 | 16.1 | 69.5 | 0.0 | 14.5 | 150 / 335 / 6 |
| ALL question-executions (repeats counted) | all | 3000 | 982 (32.7) | 270 | 641 | 0 | 71 | 27.5 | 65.3 | 0.0 | 7.2 | 341 / 634 / 7 |
| UNIQUE questions (fixed record-selection priority seed42 > live300 > seed43 > seed44) | hotpotqa | 945 | 111 (11.7) | 77 | 34 | 0 | 0 | 69.4 | 30.6 | 0.0 | 0.0 | 77 / 34 / 0 |
| UNIQUE questions (fixed record-selection priority seed42 > live300 > seed43 > seed44) | 2wiki | 972 | 367 (37.8) | 108 | 259 | 0 | 0 | 29.4 | 70.6 | 0.0 | 0.0 | 108 / 258 / 1 |
| UNIQUE questions (fixed record-selection priority seed42 > live300 > seed43 > seed44) | musique | 858 | 418 (48.7) | 67 | 292 | 0 | 59 | 16.0 | 69.9 | 0.0 | 14.1 | 126 / 286 / 6 |
| UNIQUE questions (fixed record-selection priority seed42 > live300 > seed43 > seed44) | all | 2775 | 896 (32.3) | 252 | 585 | 0 | 59 | 28.1 | 65.3 | 0.0 | 6.6 | 311 / 578 / 7 |

Recorded development values for comparison (title level, as computed in September): live94 full 30 / partial 64 (`diagnostics/failure_location.output.txt`, 2026-09-22) — reproduced; hist302 full 84 / partial 200 / none 14 (diagnostic) or 18 (`hist302_grounded_scores.txt`) — these were computed on incumbents rebuilt from normalised ids that dropped titles on 80 of 302 triggers; on the backbone's actual selection the title-level buckets are 100 / 199 / 3.

Source paths: per-question rows `per_question_rows.csv` (columns include cohort membership, class, reason, title-level bucket, selected and gold titles); inputs and their sha256 in `validation.json`.