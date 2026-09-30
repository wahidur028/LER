# Untouched test campaign: manuscript tables

Generated from `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/recover_untouched_test_v1`. Gold opened only at scoring time. Macro = equal dataset weight. Confidence intervals are paired stratified question bootstraps, 20,000 replicates.


## T1 — End-to-end conditional question answering

| seed | n | backbone F1 | cascade F1 | Δ macro F1 [95% CI] | backbone EM | cascade EM | triggers | unanswered after | normal answers changed |
|---|---|---|---|---|---|---|---|---|---|
| seed101 | 1500 | 0.5068 | 0.6104 | +0.1036 [0.0888, 0.1187] | 0.4160 | 0.5087 | 483 | 299 | 0 |
| seed102 | 1500 | 0.4836 | 0.6063 | +0.1228 [0.1071, 0.1390] | 0.4020 | 0.5133 | 529 | 313 | 0 |
| seed103 | 1500 | 0.4999 | 0.6261 | +0.1262 [0.1108, 0.1421] | 0.4133 | 0.5267 | 505 | 283 | 0 |

### Per dataset

| seed | dataset | backbone F1 | cascade F1 | Δ |
|---|---|---|---|---|
| seed101 | HotpotQA | 0.6932 | 0.7552 | +0.0620 |
| seed101 | 2WikiMultihopQA | 0.5007 | 0.6772 | +0.1766 |
| seed101 | MuSiQue | 0.3265 | 0.3987 | +0.0722 |
| seed102 | HotpotQA | 0.6698 | 0.7290 | +0.0592 |
| seed102 | 2WikiMultihopQA | 0.4656 | 0.6950 | +0.2294 |
| seed102 | MuSiQue | 0.3153 | 0.3951 | +0.0798 |
| seed103 | HotpotQA | 0.7001 | 0.7426 | +0.0425 |
| seed103 | 2WikiMultihopQA | 0.4997 | 0.7568 | +0.2571 |
| seed103 | MuSiQue | 0.2999 | 0.3790 | +0.0791 |

## T2 — Cost

| seed | bb retrieval/q | bb gen/q | bb latency s/q | trigger rate | CE pairs/trigger | gen/trigger | latency s/trigger | expected extra s/q |
|---|---|---|---|---|---|---|---|---|
| seed101 | 2.00 | 1.33 | 6.25 | 0.322 | 10.7 | 1.65 | 10.2 | 3.28 |
| seed102 | 2.00 | 1.35 | 6.36 | 0.353 | 10.2 | 1.61 | 10.0 | 3.54 |
| seed103 | 2.00 | 1.34 | 6.19 | 0.337 | 10.7 | 1.59 | 9.8 | 3.31 |

The recovery branch issues **zero retrieval calls**. Expected extra cost per question is the trigger rate times the per-trigger cost.


## T3 — Ablations on the trigger population

| configuration | n | answered | exact | partial | zero-F1 | trigger F1 | trigger EM | CE pairs | gen calls | latency s | error rate of admitted answers |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rank_oracle | 483 | 222 | 168 | 26 | 28 | 0.4428 | 0.3808 | 0.0 | 1.57 | 9.7 | 0.126 |
| k4 | 483 | 208 | 157 | 28 | 23 | 0.4315 | 0.3595 | 10.7 | 1.60 | 10.3 | 0.111 |
| k3 | 483 | 203 | 154 | 25 | 24 | 0.4219 | 0.3535 | 10.7 | 1.61 | 10.1 | 0.118 |
| MAIN (stage2, k=2, ce_evidence_link) | 483 | 184 | 139 | 25 | 20 | 0.3937 | 0.3242 | 10.7 | 1.65 | 10.2 | 0.109 |
| rank_ce_question_link | 483 | 183 | 139 | 26 | 18 | 0.3889 | 0.3201 | 10.7 | 1.64 | 10.2 | 0.098 |
| stages_1and2 | 483 | 193 | 140 | 26 | 27 | 0.3879 | 0.3221 | 9.6 | 3.39 | 19.5 | 0.140 |
| k4_noretry | 483 | 186 | 144 | 21 | 21 | 0.3762 | 0.3176 | 10.7 | 1.00 | 6.5 | 0.113 |
| reader_noretry | 483 | 167 | 134 | 21 | 12 | 0.3712 | 0.3136 | 10.7 | 1.00 | 6.2 | 0.072 |
| rank_ce_evidence_nolink | 483 | 160 | 122 | 21 | 17 | 0.3560 | 0.2957 | 10.7 | 1.69 | 10.3 | 0.106 |
| rank_link_only | 483 | 168 | 125 | 22 | 21 | 0.3308 | 0.2733 | 0.0 | 1.69 | 10.1 | 0.125 |
| k1 | 483 | 150 | 106 | 25 | 19 | 0.3236 | 0.2609 | 10.7 | 1.71 | 10.3 | 0.127 |
| reader_legacy | 483 | 176 | 129 | 27 | 20 | 0.3208 | 0.2807 | 10.7 | 1.67 | 8.9 | 0.114 |
| rank_ce_question | 483 | 135 | 90 | 24 | 21 | 0.2683 | 0.2087 | 10.7 | 1.74 | 10.7 | 0.156 |
| reader_verify | 483 | 83 | 62 | 14 | 7 | 0.2080 | 0.1665 | 10.7 | 2.02 | 11.5 | 0.084 |
| rank_random | 483 | 85 | 59 | 11 | 15 | 0.1885 | 0.1590 | 0.0 | 1.83 | 10.8 | 0.176 |
| stage1_only | 483 | 53 | 28 | 9 | 16 | 0.1177 | 0.0878 | 0.0 | 1.88 | 10.2 | 0.302 |

### Paired deltas against `MAIN (stage2, k=2, ce_evidence_link)`

| contrast | Δ trigger macro F1 | 95% CI | verdict |
|---|---|---|---|
| MAIN (stage2, k=2, ce_evidence_link) − k1 | +0.0700 | [+0.0282, +0.1126] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − k3 | -0.0282 | [-0.0635, +0.0066] | n.s. |
| MAIN (stage2, k=2, ce_evidence_link) − k4 | -0.0378 | [-0.0701, -0.0063] | WORSE |
| MAIN (stage2, k=2, ce_evidence_link) − k4_noretry | +0.0175 | [-0.0205, +0.0563] | n.s. |
| MAIN (stage2, k=2, ce_evidence_link) − rank_ce_evidence_nolink | +0.0377 | [+0.0128, +0.0628] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − rank_ce_question | +0.1254 | [+0.0781, +0.1729] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − rank_ce_question_link | +0.0048 | [-0.0367, +0.0469] | n.s. |
| MAIN (stage2, k=2, ce_evidence_link) − rank_link_only | +0.0629 | [+0.0170, +0.1096] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − rank_oracle | -0.0491 | [-0.0917, -0.0076] | WORSE |
| MAIN (stage2, k=2, ce_evidence_link) − rank_random | +0.2052 | [+0.1603, +0.2512] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − reader_legacy | +0.0729 | [+0.0315, +0.1144] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − reader_noretry | +0.0225 | [-0.0047, +0.0507] | n.s. |
| MAIN (stage2, k=2, ce_evidence_link) − reader_verify | +0.1857 | [+0.1441, +0.2284] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − stage1_only | +0.2760 | [+0.2322, +0.3213] | significant |
| MAIN (stage2, k=2, ce_evidence_link) − stages_1and2 | +0.0058 | [-0.0208, +0.0331] | n.s. |

## T4 — Where the abstentions come from (seed101)

| bucket | count | share |
|---|---|---|
| A · reader failure, all gold already in the prompt | 168 | 34.8% |
| B · one or more gold documents missing | 309 | 64.0% |
| C · no gold document retrieved | 6 | 1.2% |

## T5 — Evidence coverage, before and after recovery (seed101)

| gold coverage | incumbent evidence | after recovery |
|---|---|---|
| full | 168 | 355 |
| partial | 309 | 126 |
| none | 6 | 2 |

**Monotonicity check — triggers whose coverage got worse: 0 (must be 0; evidence is only ever added).**


## T6 — Quality of the recovered answers (seed101)

| outcome | count | share of admitted |
|---|---|---|
| exact | 139 | 75.5% |
| kept NOT_FOUND | 299 | - |
| partial | 25 | 13.6% |
| zero-F1 (wrong) | 20 | 10.9% |

## T7 — By question type (seed101)

| dataset / type | n | abstained | abstention rate | recovered | exact |
|---|---|---|---|---|---|
| 2wiki/bridge_comparison | 105 | 73 | 69.5% | 65 | 65 |
| 2wiki/comparison | 118 | 0 | 0.0% | 0 | 0 |
| 2wiki/compositional | 219 | 69 | 31.5% | 21 | 15 |
| 2wiki/inference | 58 | 24 | 41.4% | 7 | 5 |
| hotpotqa/bridge | 408 | 56 | 13.7% | 39 | 19 |
| hotpotqa/comparison | 92 | 5 | 5.4% | 3 | 1 |
| musique/2hop | 252 | 113 | 44.8% | 23 | 19 |
| musique/3hop | 171 | 90 | 52.6% | 15 | 9 |
| musique/4hop | 77 | 53 | 68.8% | 11 | 6 |
