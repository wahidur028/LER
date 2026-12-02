# Repair-reader retry: frequency, cost and contribution (main evaluation, 3 cohorts, variant-B scoring)

| Quantity | Value |
|---|---|
| First-pass reader: questions with a fallback request | 1,589 / 4,500 |
| First-pass reader: answered on the fallback request (exact) | 127 (45) |
| LER repair: abstentions retried | 850 / 1462 (58.1%) |
| Retry returned an answer (before the acceptance check) | 106 |
| Admitted via retry: total / exact / partial | 59 / 34 / 10 |
| LER admitted / exact repairs (all) | 658 / 501 |
| Exact share: retry-admitted vs all LER-admitted | 57.6% vs 76.1% |
| Retry tokens / LER repair tokens | 1,500,980 / 3,981,585 (37.7%) |
| Retry tokens per question (all 4,500) | 334 |
| Retry tokens per retry-recovered exact answer | 44,146 |
| LER repair tokens per exact repair (all) | 7,947 |
| End-to-end F1: published vs without retry | 0.6357 ± 0.0112 vs 0.6270 ± 0.0087 (diff +0.0087) |
| End-to-end EM: published vs without retry | 0.5384 ± 0.0106 vs 0.5309 ± 0.0081 (diff +0.0076) |

The no-retry counterfactual is exact: the retry follows a first-request NOT_FOUND, which stands without it. Tokens = Ollama prompt_eval_count + eval_count (output includes hidden reasoning). One execution per cohort.
