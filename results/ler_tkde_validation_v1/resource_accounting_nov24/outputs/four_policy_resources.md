## Per question, E2E over 1,500 questions per cohort (mean ± SD across 3 cohorts)

| Policy | F1 | EM | LLM tokens | LLM calls | CE pairs | Time: LLM + CE (s) |
|---|---|---|---|---|---|---|
| RAG baseline | 0.5114 ± 0.0074 | 0.4271 ± 0.0050 | 1,729 ± 6 | 1.33 ± 0.01 | 13.3 ± 0.0 | 6.77 ± 0.03 |
| Append 2 | 0.5876 ± 0.0067 | 0.4936 ± 0.0067 | 2,708 ± 23 | 1.89 ± 0.01 | 13.3 ± 0.0 | 10.24 ± 0.07 |
| Append 4 | 0.6241 ± 0.0021 | 0.5287 ± 0.0024 | 2,795 ± 26 | 1.86 ± 0.02 | 13.3 ± 0.0 | 10.23 ± 0.09 |
| Title only | 0.6174 ± 0.0062 | 0.5213 ± 0.0058 | 2,654 ± 20 | 1.86 ± 0.01 | 13.3 ± 0.0 | 10.10 ± 0.08 |
| LER | 0.6332 ± 0.0091 | 0.5358 ± 0.0090 | 2,616 ± 28 | 1.84 ± 0.01 | 16.9 ± 0.1 | 10.04 ± 0.11 |
| Whole pool | 0.6499 ± 0.0092 | 0.5513 ± 0.0120 | 3,170 ± 15 | 1.82 ± 0.01 | 13.3 ± 0.0 | 10.52 ± 0.01 |

## Added by repair, and what it bought

| Policy | Added tokens / question (%) | Added calls / question (%) | Added time / question (%) | Tokens / abstention | Calls / abstention | Passages read | New answers | New exact | Tokens / new exact | Calls / new exact | Time / new exact (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Append 2 | +979 (56.6%) | +0.56 (42.3%) | +3.47 s (51.3%) | 3,014 | 1.73 | 6 | 418 (28.6%) | 299 (20.5%) | 14,737 | 8.45 | 52.3 |
| Append 4 | +1,066 (61.7%) | +0.53 (39.6%) | +3.46 s (51.0%) | 3,282 | 1.62 | 8 | 603 (41.2%) | 457 (31.3%) | 10,498 | 5.18 | 34.0 |
| Title only | +925 (53.5%) | +0.53 (40.0%) | +3.32 s (49.1%) | 2,848 | 1.64 | 6 | 553 (37.8%) | 424 (29.0%) | 9,820 | 5.64 | 35.3 |
| LER | +888 (51.3%) | +0.51 (38.7%) | +3.27 s (48.3%) | 2,732 | 1.58 | 6 | 646 (44.2%) | 489 (33.4%) | 8,169 | 4.73 | 30.1 |
| Whole pool | +1,441 (83.4%) | +0.49 (37.1%) | +3.75 s (55.3%) | 4,436 | 1.52 | 15 | 747 (51.1%) | 559 (38.2%) | 11,603 | 3.97 | 30.2 |

Pooled over 4,500 questions (1,462 abstentions). Time = summed LLM request latency + cross-encoder scoring seconds; not wall clock; model loading excluded. Output tokens include hidden reasoning. One fresh execution per cohort.
