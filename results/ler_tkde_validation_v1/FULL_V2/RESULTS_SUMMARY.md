# Full LER-v2.0 rerun campaign: results summary

Generated 2026-10-07T23:13:33+00:00 by `tkde_validation/full_v2_summary.py` from score files only. Campaign COMPLETE (`FULL_V2/all.done` present).

Conventions:
- Macro scores weight the three datasets equally; the project scorer is primary, and the official scorer is given where noted.
- Intervals are 95% paired stratified bootstrap intervals (20,000 replicates, seed 20261002).
- Δ is always the named difference, bootstrapped in that direction.
- "Trig." means over the trigger subset (backbone abstentions).
- Costs are means per question or per trigger, as labelled, unless stated as totals.
- Latency is summed request time plus cross-encoder time.

## Stage status

**Stages.**

| Stage | Status |
|---|---|
| ksweep_c102 | done |
| e4_ours_bb | done |
| e4_ours_ler | done |
| e4_ircot | done |
| e4_arag | done |
| judge_c101 | done |
| ablations_c101 | done |
| ctx_top2_shipped | done |
| ctx_top4_shipped | done |
| ctx_top6_shipped | done |
| ctx_top8_shipped | done |
| ctx_top10_shipped | done |
| ctx_all_shipped | done |
| ctx_top4_ctx4096 | done |
| ctx_top4_ctx131072 | done |
| ctx_all_cap25 | done |
| ctx_all_cap25_nofilter | done |
| ctx_all_cap25_spans200 | done |
| ctx_all_cap25_simpleprompt | done |
| ctx_all_unconstrained | done |
| ctx_all_cap25_gold_first | done |
| ctx_all_cap25_gold_last | done |
| ctx_all_cap25_random | done |
| ctx_top10_cap25 | done |
| ctx_top4_unconstrained | done |
| ctx_top8_unconstrained | done |
| ctx_top16_unconstrained | done |
| ler_on_top4_shipped | done |
| ler_on_top4_unconstrained | done |
| qwen_c103_bb | done |
| qwen_c103_ler | done |
| prof_top4_shipped | done |
| prof_top16_unconstrained | done |
| prof_all_unconstrained | done |
| prof_ler_repair | done |
| microbench | done |
| e4_search_o1 | done |
| e4_thor | done |


## Main evaluation, three cohorts (AV2/AV3, already final)

Replaces in the draft: tab:main, tab:perdataset, tab:v2-*.

These runs are not part of the rerun queue; they are the corrected main evaluation, repeated here so this file is complete.

**Main.**

| Cohort | Triggers | Backbone F1 | LER F1 | Whole-pool F1 | LER − backbone | 95% CI | LER − whole pool | 95% CI |
|---|---|---|---|---|---|---|---|---|
| 101 | 473 | 0.5098 | 0.6219 | 0.6342 | +0.1121 | [+0.0971, +0.1277] | -0.0123 | [-0.0223, -0.0023] |
| 102 | 496 | 0.4936 | 0.6189 | 0.6364 | +0.1253 | [+0.1099, +0.1413] | -0.0175 | [-0.0274, -0.0076] |
| 103 | 493 | 0.5065 | 0.6394 | 0.6513 | +0.1330 | [+0.1169, +0.1494] | -0.0119 | [-0.0212, -0.0028] |


## Open-domain candidate pools (AV4, fixed tokenizer)

Replaces in the draft: tab:opendomain, tab:e3tax, tab:e3ds.

Same cohort-1 questions as the closed-pool row. Classes are passage-level. ψ = share of triggers whose pool contains every gold passage (A or B); ψ_k2 = share that k=2 can complete. Per-dataset abstentions are counted from the run files (answer is NOT_FOUND); corpus sizes are line counts of the run's union corpus files.

**Closed vs open pools.**

| Setting | Base F1 | LER F1 | Δ | 95% CI | A | B | C | ψ | ψ_k2 | Δ official | official CI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Closed pool, cohort 1 (AV2) | 0.5098 | 0.6219 | +0.1121 | [+0.0971, +0.1277] | 29.4% | 70.6% | 0.0% | 100.0% | 96.4% | +0.1110 | [+0.0961, +0.1267] |
| Open, P=20 | 0.3782 | 0.4129 | +0.0347 | [+0.0262, +0.0439] | 8.4% | 11.7% | 79.9% | 20.1% | 20.1% | +0.0345 | [+0.0260, +0.0437] |
| Open, P=50 | 0.3802 | 0.4331 | +0.0529 | [+0.0423, +0.0639] | 9.6% | 22.8% | 67.6% | 32.4% | 32.4% | +0.0523 | [+0.0418, +0.0634] |

**Open-domain classes.**

| P | Triggers | A | B | C | ψ | ψ_k2 | Corpus passages (H / 2W / Mu) |
|---|---|---|---|---|---|---|---|
| 20 | 711 | 60 | 83 | 568 | 20.1% | 20.1% | 4,933 / 3,341 / 6,897 |
| 50 | 707 | 68 | 161 | 478 | 32.4% | 32.4% | 4,933 / 3,341 / 6,897 |

**Open-domain per dataset.**

| P | Dataset | Backbone F1 | LER F1 | Δ | Abstentions | Pool has all gold |
|---|---|---|---|---|---|---|
| 20 | HotpotQA | 0.6082 | 0.6600 | +0.0518 | 108 → 76 | 83.8% |
| 20 | 2WikiMultihopQA | 0.2995 | 0.3295 | +0.0300 | 298 → 275 | 39.4% |
| 20 | MuSiQue | 0.2270 | 0.2493 | +0.0223 | 305 → 281 | 32.6% |
| 20 | Macro | 0.3782 | 0.4129 | +0.0347 | 711 → 632 | n/a |
| 50 | HotpotQA | 0.6233 | 0.6822 | +0.0589 | 96 → 57 | 90.0% |
| 50 | 2WikiMultihopQA | 0.2927 | 0.3513 | +0.0587 | 302 → 259 | 45.6% |
| 50 | MuSiQue | 0.2246 | 0.2658 | +0.0411 | 309 → 275 | 46.6% |
| 50 | Macro | 0.3802 | 0.4331 | +0.0529 | 707 → 591 | n/a |

**Open-domain repair outcomes.**

| P | Admitted | Exact | Partial | Zero | Zero share | Trig. F1 | P2 kept | Requests | Errors | Overflow risk | Max prompt tok. |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 79 | 41 | 17 | 21 | 26.6% | 0.1089 | 69 | 3,566 | 0 | 0 | 1,686 |
| 50 | 116 | 60 | 31 | 25 | 21.6% | 0.1568 | 98 | 3,513 | 0 | 0 | 1,683 |


## Budget sweep on cohort 2 (ksweep_c102)

Replaces in the draft: tab:ksweep.

k = 2, 3 and 4 interleaved in one execution on cohort 2's abstentions. Δ is arm minus k=2 on trigger F1.

**Budget sweep.**

| k | Triggers | Answ. | Exact | Partial | Zero | Trig. F1 | Zero rate | Tokens/trigger | Trig. Δ vs k=2 | 95% CI | E2E F1 | E2E Δ vs k=2 | 95% CI | E2E − backbone | 95% CI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 496 | 214 | 164 | 37 | 13 | 0.4033 | 0.061 | 2,760 | n/a | n/a | 0.6170 | n/a | n/a | +0.1234 | [+0.1079, +0.1392] |
| 3 | 496 | 233 | 172 | 36 | 25 | 0.4117 | 0.107 | 2,850 | +0.0084 | [-0.0238, +0.0409] | 0.6220 | +0.0051 | [-0.0019, +0.0123] | +0.1285 | [+0.1127, +0.1446] |
| 4 | 496 | 235 | 176 | 37 | 22 | 0.4288 | 0.094 | 2,992 | +0.0254 | [-0.0059, +0.0582] | 0.6253 | +0.0083 | [+0.0006, +0.0162] | +0.1317 | [+0.1158, +0.1480] |

Backbone end-to-end macro F1 on cohort 2: 0.4936.


## Matched comparison with IRCoT and Adaptive-RAG (e4_*)

Replaces in the draft: tab:baselines, tab:e4ds, tab:e4cost.

300 questions, the same closed pools. The baselines retrieve with the same cross-encoder over the same pool, use their historical prompts, and use the same final reader. Ours = cross-encoder top-4 backbone + LER k=2 on its abstentions.

**Matched comparison.**

| System | F1 | EM | Abst. rate | Tok./q | Gen./q | Retr./q | CE/q | Lat./q | F1 official | Ours − this | 95% CI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| IRCoT (pool adaptation) | 0.5943 | 0.5033 | 0.22 | 4,590 | 3.80 | 2.80 | 39.1 | 17.2 s | 0.5901 | +0.0116 | [-0.0177, +0.0410] |
| Adaptive-RAG-style (zero-shot) | 0.5735 | 0.4800 | 0.25 | 3,970 | 3.87 | 2.13 | 30.3 | 16.3 s | 0.5694 | +0.0323 | [+0.0031, +0.0627] |
| Search-o1 (EMNLP 2025; pool adaptation) | 0.6098 | 0.4767 | 0.01 | 7,829 | 5.31 | 2.11 | 29.1 | 8.4 s | 0.5996 | -0.0040 | [-0.0499, +0.0418] |
| THOR (ACL 2026; pool adaptation) | 0.5420 | 0.4533 | 0.01 | 39,957 | 31.02 | 21.06 | 282.1 | 153.7 s | 0.5439 | +0.0639 | [+0.0157, +0.1138] |
| Backbone (ours) | 0.5161 | 0.4200 | 0.30 | 1,618 | 1.29 | 0.00 | 13.3 | 5.8 s | 0.5124 | n/a | n/a |
| Backbone + LER | 0.6058 | 0.5000 | 0.19 | 2,474 | 1.78 | 0.00 | 16.5 | 8.8 s | 0.5989 | n/a | n/a |

**Matched comparison per dataset: F1 (abstention rate).**

| System | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| IRCoT (pool adaptation) | 0.7210 (0.10) | 0.6227 (0.23) | 0.4390 (0.32) |
| Adaptive-RAG-style (zero-shot) | 0.6915 (0.15) | 0.5999 (0.26) | 0.4293 (0.35) |
| Search-o1 (EMNLP 2025; pool adaptation) | 0.7705 (0.00) | 0.6707 (0.01) | 0.3882 (0.03) |
| THOR (ACL 2026; pool adaptation) | 0.6885 (0.00) | 0.6055 (0.01) | 0.3319 (0.02) |
| Backbone (ours) | 0.6910 (0.10) | 0.4699 (0.40) | 0.3875 (0.41) |
| Backbone + LER | 0.7243 (0.06) | 0.6399 (0.23) | 0.4533 (0.29) |

**Matched comparison costs per question.**

| System | Prompt tok. | Compl. tok. | Total tok. | Gen. | Retr. | CE pairs | Latency |
|---|---|---|---|---|---|---|---|
| IRCoT (pool adaptation) | 2,635 | 1,955 | 4,590 | 3.80 | 2.80 | 39.1 | 17.2 s |
| Adaptive-RAG-style (zero-shot) | 2,061 | 1,909 | 3,970 | 3.87 | 2.13 | 30.3 | 16.3 s |
| Search-o1 (EMNLP 2025; pool adaptation) | 7,002 | 827 | 7,829 | 5.31 | 2.11 | 29.1 | 8.4 s |
| THOR (ACL 2026; pool adaptation) | 21,541 | 18,416 | 39,957 | 31.02 | 21.06 | 282.1 | 153.7 s |
| Backbone (ours) | 960 | 658 | 1,618 | 1.29 | 0.00 | 13.3 | 5.8 s |
| Backbone + LER | 1,475 | 999 | 2,474 | 1.78 | 0.00 | 16.5 | 8.8 s |
| repair step alone, per trigger (91 triggers) | 1,699 | 1,124 | 2,823 | 1.64 | 0.00 | 10.5 | 9.7 s |

Ours minus backbone alone on these 300 questions: +0.0897 [+0.0597, +0.1215].

Adaptive-RAG routes: {"B": 107, "C": 184, "A": 9}. Request health: IRCoT {"requests": 1139, "done_reasons": {"stop": 1139}, "errors": 0, "overflow_risk": 0, "max_prompt_tokens": 1814}; Adaptive-RAG {"requests": 1162, "done_reasons": {"stop": 1162}, "errors": 0, "overflow_risk": 0, "max_prompt_tokens": 1814}.


## Independent-model audit of admitted LER answers, cohort 1 (judge_c101)

Replaces in the draft: tab:judgematrix, tab:judgefn.

Qwen3-30B-A3B judge, shown the verbatim evidence block of the reader's own request, never gold.

**Benchmark category × judge 'correct' verdict.**

| Benchmark | judge: yes | judge: no | judge: unclear | Total |
|---|---|---|---|---|
| exact | 145 | 7 | 0 | 152 |
| partial | 23 | 2 | 0 | 25 |
| zero | 9 | 5 | 1 | 15 |
| total | 177 | 14 | 1 | 192 |

Judge correct rate 92.2%; supported rate 92.7%; supported verdicts {"yes": 178, "no": 14}.

**Zero-overlap answers judged correct.**

| Dataset | Question | Answer | Gold | Judge rationale |
|---|---|---|---|---|
| hotpotqa | How many Grammy awards were won by an album named after the Joni Mitchell song from Love Actually? | 2 | two Grammy awards | Evidence [1] states the album won two Grammy awards. |
| hotpotqa | The Jeep Cherokee was originally sold as a variant of a Jeep model produced during what years? | 1974 through 1983 | 1963 to 1991 | Evidence [3] explicitly states the SJ series Cherokee was produced 1974 through 1983. |
| hotpotqa | Luisa Miller is an opera with three acts, whereas Don Quichotte is an opera with how many acts? | 5 | five | Evidence [2] explicitly states Don Quichotte is in five acts. |
| hotpotqa | How many albums did the company who released Tift Merritt's debut album release for Tif Merritt? | 2 | two | Evidence explicitly states two albums for Lost Highway Records. |
| musique | Who is the Chief Judge of the Tebesa Nemine's birthplace? | Rosaline Patricia Irorefe Bozimo | Honorable Justice Abiodun Smith | Evidence [5] states Bozimo was Chief Justice of Delta State, the birthplace. |
| musique | Which interpretation of the work of the writer of The Canon of Medicine was taught more in Islamic schools? | Theological interpretation | al-Razi / Razi | Evidence explicitly states theological interpretation predominated in madrasahs. |
| musique | Where does the body of water by the city where The Minikahda Club empty into the Gulf of Mexico? | Gulf of Mexico | the Mississippi River Delta / Mississippi River Delta | Evidence states the Mississippi River empties into the Gulf of Mexico. |
| musique | Who is the owner of the record label of the performer responsible for the album Just Got Started Lovin' You? | James Conkling | Warner Music Group / Warner Music | Evidence [5] states James Conkling founded Warner Bros. Records. |
| musique | How many counties does the largest state in the region where the fictional Gilead in the Handmaid's Tale takes place have? | 16 | sixteen | Maine has 16 counties as stated in evidence [6]. |

**Exact answers judged incorrect.**

| Dataset | Question | Answer | Judge rationale |
|---|---|---|---|
| musique | What is the oldest college in the state that contains Borough House Plantation? | College of Charles Towne | The college does not contain the plantation. |
| musique | Who was honoured with the highest award a citizen without military experience in India before becoming a president? | A.P.J. Abdul Kalam | Evidence does not confirm no military experience. |
| musique | What label was responsible for the performer of Live Life Loud? | Fair Trade Services | The album was released in 2009, but Fair Trade Services was signed in 2012. |
| musique | What team picked the highest point average holder in NBA history in the NBA draft? | Seattle SuperSonics | Chamberlain holds the record, not Durant. |
| musique | What was the first OS to support the Hyper-V protocol, developed by the company that the letters MS stand for, in the network where The Rachel Maddow Show is found? | Windows 8 | Hyper-V was first supported in Windows Server 2008, not Windows 8. |
| musique | How long had the city where the Yongle Emperor greeted the Karmapa been the capitol city of Yaxing Coach's headquarters location? | about 400 years | Nanjing is not Yaxing Coach's headquarters location. |
| musique | Who runs the school system in the country on the natural boundary between the country that hosted the tournament and the country where A Don is from? | Ministry of Education | Evidence about Myanmar, not China. |


## Ablations on cohort 1 (ablations_c101)

Replaces in the draft: tab:ablation, tab:ablfull, tab:abldeltas, tab:historical-factorial.

17 arms interleaved in one execution on cohort 1's abstentions; per-trigger costs. Rows sorted by trigger F1.

**All arms.**

| Arm | Triggers | Answ. | Exact | Partial | Zero | Trig. F1 | Trig. EM | CE pairs | Gen. | Lat. | Zero rate | P2 kept | E2E F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ORACLE: gold-prioritized k=2 (DIAGNOSTIC, reads gold) | 473 | 238 | 183 | 34 | 21 | 0.4711 | 0.4042 | 0.0 | 1.55 | 9.6 s | 0.088 | 220 | 0.6455 |
| LER_k4: LER, k=4 | 473 | 212 | 169 | 27 | 16 | 0.4453 | 0.3728 | 11.2 | 1.58 | 9.8 s | 0.075 | 197 | 0.6346 |
| LER_k3: LER, k=3 | 473 | 201 | 161 | 26 | 14 | 0.4274 | 0.3606 | 11.2 | 1.59 | 9.8 s | 0.070 | 188 | 0.6282 |
| STAGES12: re-read E0 first, then LER k=2 if still unanswered | 473 | 207 | 150 | 31 | 26 | 0.4180 | 0.3407 | 9.9 | 3.33 | 18.8 s | 0.126 | 181 | 0.6233 |
| LER_k2: LER, k=2 (reference) | 473 | 194 | 150 | 29 | 15 | 0.4147 | 0.3359 | 11.2 | 1.62 | 9.8 s | 0.077 | 176 | 0.6224 |
| NORETRY: LER k=2, reader without retry | 473 | 174 | 143 | 23 | 8 | 0.3877 | 0.3292 | 11.2 | 1.00 | 5.9 s | 0.046 | 164 | 0.6150 |
| LER_k4_noretry: LER, k=4, reader without retry | 473 | 189 | 149 | 25 | 15 | 0.3859 | 0.3165 | 11.2 | 1.00 | 6.1 s | 0.079 | 176 | 0.6204 |
| LINK_ONLY: link first, then pool order; no cross-encoder | 473 | 178 | 136 | 27 | 15 | 0.3779 | 0.3150 | 0.0 | 1.66 | 9.9 s | 0.084 | 165 | 0.6123 |
| Q_LINK: link first, then question-only CE order | 473 | 178 | 142 | 21 | 15 | 0.3745 | 0.3180 | 0.0 | 1.64 | 9.9 s | 0.084 | 157 | 0.6139 |
| COND_NOLINK: conditioned CE order, no link prior | 473 | 162 | 120 | 25 | 17 | 0.3536 | 0.2892 | 11.2 | 1.68 | 10.2 s | 0.105 | 148 | 0.6003 |
| K_ADAPTIVE: LER with k from the historical requirement-counting rule (1..4) | 473 | 151 | 114 | 22 | 15 | 0.3339 | 0.2795 | 11.2 | 1.70 | 10.1 s | 0.099 | 135 | 0.5952 |
| LER_k1: LER, k=1 | 473 | 148 | 110 | 22 | 16 | 0.3186 | 0.2630 | 11.2 | 1.71 | 10.1 s | 0.108 | 128 | 0.5930 |
| LEGACY: LER k=2 read by the prior reader (AnswerAgent) | 473 | 177 | 127 | 29 | 21 | 0.3084 | 0.2604 | 11.2 | 1.66 | 8.6 s | 0.119 | 0 | 0.6062 |
| Q_NOLINK: plain reranker (question-only CE order) | 473 | 131 | 97 | 18 | 16 | 0.2751 | 0.2233 | 0.0 | 1.74 | 10.4 s | 0.122 | 117 | 0.5822 |
| VERIFY: LER k=2 plus a yes/no verification call | 473 | 91 | 69 | 17 | 5 | 0.2197 | 0.1737 | 11.2 | 2.03 | 11.0 s | 0.055 | 85 | 0.5636 |
| RANDOM: seeded random k=2 | 473 | 95 | 60 | 14 | 21 | 0.2062 | 0.1607 | 0.0 | 1.82 | 10.7 s | 0.221 | 80 | 0.5568 |
| STAGE1: re-read E0 only (no evidence added) | 473 | 59 | 32 | 13 | 14 | 0.1299 | 0.0972 | 0.0 | 1.88 | 10.3 s | 0.237 | 53 | 0.5370 |

**LER k=2 minus each arm (trigger F1).**

| Arm | Δ | 95% CI | Interval |
|---|---|---|---|
| STAGE1: re-read E0 only (no evidence added) | +0.2848 | [+0.2374, +0.3320] | excludes 0 |
| RANDOM: seeded random k=2 | +0.2085 | [+0.1605, +0.2576] | excludes 0 |
| VERIFY: LER k=2 plus a yes/no verification call | +0.1950 | [+0.1546, +0.2365] | excludes 0 |
| Q_NOLINK: plain reranker (question-only CE order) | +0.1396 | [+0.0974, +0.1828] | excludes 0 |
| LEGACY: LER k=2 read by the prior reader (AnswerAgent) | +0.1063 | [+0.0657, +0.1477] | excludes 0 |
| LER_k1: LER, k=1 | +0.0961 | [+0.0624, +0.1312] | excludes 0 |
| K_ADAPTIVE: LER with k from the historical requirement-counting rule (1..4) | +0.0808 | [+0.0497, +0.1129] | excludes 0 |
| COND_NOLINK: conditioned CE order, no link prior | +0.0611 | [+0.0311, +0.0918] | excludes 0 |
| Q_LINK: link first, then question-only CE order | +0.0402 | [+0.0086, +0.0741] | excludes 0 |
| LINK_ONLY: link first, then pool order; no cross-encoder | +0.0368 | [-0.0016, +0.0758] | includes 0 |
| LER_k4_noretry: LER, k=4, reader without retry | +0.0288 | [+0.0006, +0.0586] | excludes 0 |
| NORETRY: LER k=2, reader without retry | +0.0270 | [+0.0020, +0.0529] | excludes 0 |
| STAGES12: re-read E0 first, then LER k=2 if still unanswered | -0.0033 | [-0.0294, +0.0226] | includes 0 |
| LER_k3: LER, k=3 | -0.0127 | [-0.0444, +0.0199] | includes 0 |
| LER_k4: LER, k=4 | -0.0306 | [-0.0592, -0.0023] | excludes 0 |
| ORACLE: gold-prioritized k=2 (DIAGNOSTIC, reads gold) | -0.0565 | [-0.0908, -0.0230] | excludes 0 |

**Ranking-signal contrasts (trigger F1).**

| Contrast | Δ | 95% CI | Interval |
|---|---|---|---|
| link alone (Q_LINK - Q_NOLINK) | +0.0994 | [+0.0648, +0.1346] | excludes 0 |
| conditioning alone (COND_NOLINK - Q_NOLINK) | +0.0785 | [+0.0330, +0.1252] | excludes 0 |
| conditioning given link (LER_k2 - Q_LINK) | +0.0402 | [+0.0086, +0.0741] | excludes 0 |
| link given conditioning (LER_k2 - COND_NOLINK) | +0.0611 | [+0.0311, +0.0918] | excludes 0 |
| both (LER_k2 - Q_NOLINK) | +0.1396 | [+0.0974, +0.1828] | excludes 0 |


## Context-ceiling and cost study on the 300-question set (ctx_*, ler_on_*)

Replaces in the draft: tab:e1, tab:window, tab:constraints, tab:position, tab:ksweepclean, tab:aggregate.

"Shipped" = the inherited reader as shipped (document cap 8, sentence filter, 45 candidate spans, span-list prompt). "Unconstrained" = cap 25, no sentence filter, 200 spans, simple prompt. `--select all` keeps the benchmark pool order with no reranker, so the position test's reference row is pool order.

**All uniform runs.**

| Run | Reader input | F1 | EM | Abst. | Prompt tok./q | Tok./q | Gen./q | CE/q | Lat./q | Max prompt tok. | Overflow risk | Non-stop finishes | Errors | F1 official |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| top2_shipped | CE top-2, reader as shipped | 0.4101 | 0.3467 | 0.437 | 675 | 1,286 | 1.43 | 13.3 | 5.3 s | 1,068 | 0 | 0 | 0 | 0.4088 |
| top4_shipped | CE top-4, reader as shipped (the backbone) | 0.5163 | 0.4200 | 0.303 | 960 | 1,618 | 1.29 | 13.3 | 5.7 s | 1,484 | 0 | 0 | 0 | 0.5126 |
| top6_shipped | CE top-6, reader as shipped | 0.5515 | 0.4733 | 0.283 | 1,265 | 1,965 | 1.27 | 13.3 | 6.2 s | 2,174 | 0 | 0 | 0 | 0.5503 |
| top8_shipped | CE top-8, reader as shipped | 0.5845 | 0.5033 | 0.213 | 1,434 | 2,113 | 1.19 | 13.3 | 6.0 s | 2,191 | 0 | 0 | 0 | 0.5827 |
| top10_shipped | CE top-10, reader as shipped (document cap 8) | 0.5845 | 0.5033 | 0.213 | 1,434 | 2,113 | 1.19 | 13.3 | 6.0 s | 2,191 | 0 | 0 | 0 | 0.5827 |
| all_shipped | whole pool, pool order, no CE, reader as shipped (document cap 8) | 0.3602 | 0.2933 | 0.477 | 1,722 | 2,656 | 1.47 | 0.0 | 8.1 s | 2,248 | 1 | 1 | 0 | 0.3567 |
| top4_ctx4096 | CE top-4, as shipped, served window 4,096 | 0.5151 | 0.4233 | 0.293 | 955 | 1,609 | 1.28 | 13.3 | 5.7 s | 1,484 | 0 | 0 | 0 | 0.5116 |
| top4_ctx131072 | CE top-4, as shipped, served window 131,072 | 0.5136 | 0.4267 | 0.297 | 957 | 1,618 | 1.28 | 13.3 | 5.8 s | 1,484 | 0 | 0 | 0 | 0.5101 |
| all_cap25 | whole pool, pool order, document cap 25 | 0.6093 | 0.5133 | 0.203 | 2,146 | 2,910 | 1.18 | 0.0 | 6.8 s | 4,433 | 0 | 0 | 0 | 0.6078 |
| all_cap25_nofilter | whole pool, cap 25, no sentence filter | 0.5995 | 0.5167 | 0.213 | 2,284 | 3,068 | 1.19 | 0.0 | 6.9 s | 4,943 | 0 | 0 | 0 | 0.5977 |
| all_cap25_spans200 | whole pool, cap 25, candidate spans 200 | 0.6094 | 0.4967 | 0.173 | 2,444 | 3,221 | 1.17 | 0.0 | 6.9 s | 5,512 | 0 | 0 | 0 | 0.6085 |
| all_cap25_simpleprompt | whole pool, cap 25, simple prompt (no span list) | 0.6014 | 0.5167 | 0.220 | 2,179 | 2,855 | 1.20 | 0.0 | 6.0 s | 4,785 | 0 | 0 | 0 | 0.6006 |
| all_unconstrained | whole pool, pool order, reader unconstrained | 0.6267 | 0.5400 | 0.180 | 2,529 | 3,224 | 1.18 | 0.0 | 6.3 s | 5,506 | 0 | 0 | 0 | 0.6258 |
| all_cap25_gold_first | whole pool, cap 25, gold passages first (DIAGNOSTIC, reads gold) | 0.6069 | 0.5133 | 0.200 | 2,131 | 2,851 | 1.18 | 0.0 | 6.4 s | 4,433 | 0 | 0 | 0 | 0.6044 |
| all_cap25_gold_last | whole pool, cap 25, gold passages last (DIAGNOSTIC, reads gold) | 0.5994 | 0.5100 | 0.200 | 2,142 | 2,911 | 1.18 | 0.0 | 6.8 s | 4,789 | 0 | 0 | 0 | 0.5993 |
| all_cap25_random | whole pool, cap 25, seeded random order | 0.5986 | 0.5067 | 0.207 | 2,149 | 2,914 | 1.19 | 0.0 | 6.7 s | 4,433 | 0 | 0 | 0 | 0.5967 |
| top10_cap25 | CE top-10, document cap 25 | 0.5827 | 0.5000 | 0.210 | 1,697 | 2,400 | 1.19 | 13.3 | 6.3 s | 2,725 | 0 | 0 | 0 | 0.5824 |
| top4_unconstrained | CE top-4, reader unconstrained (marginal-cost reference) | 0.5115 | 0.4300 | 0.307 | 1,082 | 1,698 | 1.31 | 13.3 | 5.5 s | 3,161 | 0 | 0 | 0 | 0.5096 |
| top8_unconstrained | CE top-8, reader unconstrained | 0.6216 | 0.5333 | 0.203 | 1,760 | 2,406 | 1.22 | 13.3 | 5.8 s | 4,269 | 0 | 0 | 0 | 0.6179 |
| top16_unconstrained | CE top-16, reader unconstrained | 0.6267 | 0.5400 | 0.183 | 2,382 | 3,029 | 1.18 | 13.3 | 6.0 s | 4,949 | 0 | 0 | 0 | 0.6242 |

**LER on the K=4 backbones.**

| Policy | F1 | EM | Abst. | Tok./q | Gen./q | CE/q | Lat./q | Δ vs its backbone | 95% CI | F1 official |
|---|---|---|---|---|---|---|---|---|---|---|
| ler_on_top4_shipped + LER_k2 | 0.6039 | 0.5000 | 0.190 | 2,467 | 1.78 | 16.5 | 8.6 s | +0.0876 | [+0.0581, +0.1191] | 0.5992 |
| ler_on_top4_shipped + LER_k4 | 0.6221 | 0.5200 | 0.177 | 2,517 | 1.76 | 16.5 | 8.6 s | +0.1058 | [+0.0730, +0.1398] | 0.6174 |
| ler_on_top4_unconstrained + LER_k2 | 0.6118 | 0.5233 | 0.190 | 2,560 | 1.81 | 16.6 | 8.3 s | +0.1003 | [+0.0687, +0.1343] | 0.6089 |
| ler_on_top4_unconstrained + LER_k4 | 0.6219 | 0.5333 | 0.173 | 2,630 | 1.79 | 16.6 | 8.4 s | +0.1104 | [+0.0769, +0.1458] | 0.6185 |

**Uniform budget, reader as shipped (tab:e1 view).**

| Configuration | F1 | EM | Abst. | Tok./q | Gen./q | CE/q | Lat./q |
|---|---|---|---|---|---|---|---|
| whole pool, pool order, no CE, reader as shipped (document cap 8) | 0.3602 | 0.2933 | 0.477 | 2,656 | 1.47 | 0.0 | 8.1 s |
| CE top-2, reader as shipped | 0.4101 | 0.3467 | 0.437 | 1,286 | 1.43 | 13.3 | 5.3 s |
| CE top-4, reader as shipped (the backbone) | 0.5163 | 0.4200 | 0.303 | 1,618 | 1.29 | 13.3 | 5.7 s |
| CE top-6, reader as shipped | 0.5515 | 0.4733 | 0.283 | 1,965 | 1.27 | 13.3 | 6.2 s |
| CE top-8, reader as shipped | 0.5845 | 0.5033 | 0.213 | 2,113 | 1.19 | 13.3 | 6.0 s |
| CE top-10, reader as shipped (document cap 8) | 0.5845 | 0.5033 | 0.213 | 2,113 | 1.19 | 13.3 | 6.0 s |
| LER k=2 on the CE top-4 backbone, reader shipped | 0.6039 | 0.5000 | 0.190 | 2,467 | 1.78 | 16.5 | 8.6 s |
| LER k=4 on the CE top-4 backbone, reader shipped | 0.6221 | 0.5200 | 0.177 | 2,517 | 1.76 | 16.5 | 8.6 s |

**Served window at K=4, as shipped (tab:window view).**

| Configuration | F1 | EM | Abst. | Prompt tok./q | Overflow risk | Max prompt tok. |
|---|---|---|---|---|---|---|
| CE top-4, as shipped, served window 4,096 | 0.5151 | 0.4233 | 0.293 | 955 | 0 | 1,484 |
| CE top-4, reader as shipped (the backbone) | 0.5163 | 0.4200 | 0.303 | 960 | 0 | 1,484 |
| CE top-4, as shipped, served window 131,072 | 0.5136 | 0.4267 | 0.297 | 957 | 0 | 1,484 |

**Whole pool, constraints lifted one at a time (tab:constraints view).**

| Configuration | F1 | EM | Abst. | Prompt tok./q |
|---|---|---|---|---|
| whole pool, pool order, no CE, reader as shipped (document cap 8) | 0.3602 | 0.2933 | 0.477 | 1,722 |
| whole pool, pool order, document cap 25 | 0.6093 | 0.5133 | 0.203 | 2,146 |
| whole pool, cap 25, no sentence filter | 0.5995 | 0.5167 | 0.213 | 2,284 |
| whole pool, cap 25, candidate spans 200 | 0.6094 | 0.4967 | 0.173 | 2,444 |
| whole pool, cap 25, simple prompt (no span list) | 0.6014 | 0.5167 | 0.220 | 2,179 |
| whole pool, pool order, reader unconstrained | 0.6267 | 0.5400 | 0.180 | 2,529 |

**Position test, whole pool, cap 25 (tab:position view).**

| Configuration | F1 | EM | Abst. |
|---|---|---|---|
| whole pool, pool order, document cap 25 | 0.6093 | 0.5133 | 0.203 |
| whole pool, cap 25, gold passages first (DIAGNOSTIC, reads gold) | 0.6069 | 0.5133 | 0.200 |
| whole pool, cap 25, gold passages last (DIAGNOSTIC, reads gold) | 0.5994 | 0.5100 | 0.200 |
| whole pool, cap 25, seeded random order | 0.5986 | 0.5067 | 0.207 |

**Reranked K with the reader unconstrained (tab:ksweepclean view).**

| Configuration | F1 | EM | Abst. | Prompt tok./q |
|---|---|---|---|---|
| CE top-4, reader unconstrained (marginal-cost reference) | 0.5115 | 0.4300 | 0.307 | 1,082 |
| CE top-8, reader unconstrained | 0.6216 | 0.5333 | 0.203 | 1,760 |
| CE top-16, reader unconstrained | 0.6267 | 0.5400 | 0.183 | 2,382 |
| whole pool, pool order, reader unconstrained | 0.6267 | 0.5400 | 0.180 | 2,529 |
| CE top-4, reader as shipped (the backbone) | 0.5163 | 0.4200 | 0.303 | 960 |
| CE top-8, reader as shipped | 0.5845 | 0.5033 | 0.213 | 1,434 |
| CE top-10, document cap 25 | 0.5827 | 0.5000 | 0.210 | 1,697 |

**Policy totals on the same 300 questions (tab:aggregate view).** Tok./extra exact = (T − T_ref) / (X − X_ref) against CE top-4 unconstrained (129 exact, 509,547 tokens); n/a when X ≤ X_ref or the question keys differ.

| Policy | F1 | EM | Exact | Tokens | Gen. | CE | Lat. | Tok./exact | Tok./extra exact vs top4_unconstrained |
|---|---|---|---|---|---|---|---|---|---|
| whole pool, pool order, reader unconstrained | 0.6267 | 0.5400 | 162 | 967,262 | 353 | 0 | 1877.7 s | 5,971 | 13,870 |
| CE top-16, reader unconstrained | 0.6267 | 0.5400 | 162 | 908,753 | 355 | 3,999 | 1795.0 s | 5,610 | 12,097 |
| LER k=4 on the CE top-4 backbone, reader shipped | 0.6221 | 0.5200 | 156 | 755,067 | 527 | 4,955 | 2566.9 s | 4,840 | 9,093 |
| LER k=4 on the CE top-4 backbone, reader unconstrained | 0.6219 | 0.5333 | 160 | 788,943 | 538 | 4,981 | 2521.5 s | 4,931 | 9,013 |
| CE top-8, reader unconstrained | 0.6216 | 0.5333 | 160 | 721,938 | 367 | 3,999 | 1753.4 s | 4,512 | 6,851 |
| LER k=2 on the CE top-4 backbone, reader unconstrained | 0.6118 | 0.5233 | 157 | 768,138 | 544 | 4,981 | 2504.1 s | 4,893 | 9,235 |
| whole pool, cap 25, candidate spans 200 | 0.6094 | 0.4967 | 149 | 966,276 | 352 | 0 | 2070.2 s | 6,485 | 22,836 |
| whole pool, pool order, document cap 25 | 0.6093 | 0.5133 | 154 | 872,985 | 354 | 0 | 2026.1 s | 5,669 | 14,538 |
| LER k=2 on the CE top-4 backbone, reader shipped | 0.6039 | 0.5000 | 150 | 740,083 | 534 | 4,955 | 2586.1 s | 4,934 | 10,978 |
| whole pool, cap 25, simple prompt (no span list) | 0.6014 | 0.5167 | 155 | 856,452 | 360 | 0 | 1809.2 s | 5,525 | 13,342 |
| whole pool, cap 25, no sentence filter | 0.5995 | 0.5167 | 155 | 920,480 | 358 | 0 | 2083.1 s | 5,939 | 15,805 |
| whole pool, cap 25, seeded random order | 0.5986 | 0.5067 | 152 | 874,317 | 356 | 0 | 2021.8 s | 5,752 | 15,860 |
| CE top-8, reader as shipped | 0.5845 | 0.5033 | 151 | 633,989 | 358 | 3,999 | 1814.1 s | 4,199 | 5,656 |
| CE top-10, reader as shipped (document cap 8) | 0.5845 | 0.5033 | 151 | 633,989 | 358 | 3,999 | 1814.8 s | 4,199 | 5,656 |
| CE top-10, document cap 25 | 0.5827 | 0.5000 | 150 | 720,098 | 358 | 3,999 | 1897.7 s | 4,801 | 10,026 |
| CE top-6, reader as shipped | 0.5515 | 0.4733 | 142 | 589,640 | 380 | 3,999 | 1854.8 s | 4,152 | 6,161 |
| CE top-4, reader as shipped (the backbone) | 0.5163 | 0.4200 | 126 | 485,414 | 386 | 3,999 | 1721.9 s | 3,852 | n/a |
| CE top-4, as shipped, served window 4,096 | 0.5151 | 0.4233 | 127 | 482,739 | 385 | 3,999 | 1724.5 s | 3,801 | n/a |
| CE top-4, as shipped, served window 131,072 | 0.5136 | 0.4267 | 128 | 485,475 | 385 | 3,999 | 1742.1 s | 3,793 | n/a |
| CE top-4, reader unconstrained (marginal-cost reference) | 0.5115 | 0.4300 | 129 | 509,547 | 393 | 3,999 | 1637.1 s | 3,950 | n/a |
| CE top-2, reader as shipped | 0.4101 | 0.3467 | 104 | 385,719 | 429 | 3,999 | 1584.2 s | 3,709 | n/a |
| whole pool, pool order, no CE, reader as shipped (document cap 8) | 0.3602 | 0.2933 | 88 | 796,887 | 441 | 0 | 2424.7 s | 9,056 | n/a |


## Second reader family on cohort 3 (qwen_c103_*)

Replaces in the draft: tab:qwends.

Qwen3-30B-A3B as both readers, cohort 3 end to end (backbone K=4, then LER k=2 on its abstentions).

**Qwen3-30B-A3B, cohort 3.**

| Dataset | Backbone F1 | LER F1 | Δ | 95% CI | Abstentions | Gemma backbone (AV2) | Gemma LER (AV2) |
|---|---|---|---|---|---|---|---|
| HotpotQA | 0.7094 | 0.7536 | +0.0442 | n/a | 36 → 10 | 0.7028 | 0.7559 |
| 2WikiMultihopQA | 0.5833 | 0.7960 | +0.2127 | n/a | 128 → 17 | 0.4925 | 0.7465 |
| MuSiQue | 0.4349 | 0.5079 | +0.0730 | n/a | 147 → 97 | 0.3242 | 0.4159 |
| Macro | 0.5759 | 0.6858 | +0.1100 | [+0.0952, +0.1250] | 311 → 124 | 0.5065 | 0.6394 |

Qwen trigger level: 311 triggers, 187 admitted (150 exact, 22 partial, 15 zero; zero share 0.080); trigger F1 0.5643; 5,304 tokens per trigger. Official-scorer macro F1: backbone 0.5737, policy 0.6827.


## Resource profile (prof_*)

Replaces in the draft: tab:resources.

profile_resources.py samples every 2 s; 20 questions per dataset per uniform policy, and the LER repair on the top-4 profiling run's abstentions. No dense model is loaded anywhere in the closed-pool pipeline.

**Resources.**

| Policy | Scorer components | Questions / triggers | Peak device GPU MiB | Above baseline MiB | Baseline MiB | Runner RSS GB | Ollama RSS GB | Elapsed | Exit code | Samples |
|---|---|---|---|---|---|---|---|---|---|---|
| top4_shipped | CE top-4, as shipped; cross-encoder only | 60 | 8,579 | 3,246 | 5,333 | 1.45 | 11.19 | 363.0 s | 0 | 137 |
| top16_unconstrained | CE top-16, unconstrained; cross-encoder only | 60 | 8,579 | 3,246 | 5,333 | 1.45 | 11.66 | 388.3 s | 0 | 147 |
| all_unconstrained | whole pool, unconstrained; no scorer model | 60 | 5,333 | 0 | 5,333 | 0.04 | 11.77 | 354.4 s | 0 | 135 |
| ler_repair | LER k=2 repair on the top-4 run's abstentions; cross-encoder only | 22 | 8,683 | 3,350 | 5,333 | 1.44 | 11.55 | 247.1 s | 0 | 94 |


## Prompt-length and context-window micro-benchmark (microbench)

Replaces in the draft: tab:microlen, tab:microctx.

exp_e11_cost_profile.py on the idle GPU with only the pinned Gemma loaded; uniquely generated prompts.

**Prompt length.**

| Prompt tok. | Prefill | Decode | Wall | Device MiB | ms per 1k prompt tok. |
|---|---|---|---|---|---|
| 159 | 0.054 | 0.126 | 0.202 | 5,333 | 340.6 |
| 526 | 0.111 | 0.124 | 0.284 | 5,333 | 210.5 |
| 1,267 | 0.233 | 0.127 | 0.460 | 5,333 | 184.0 |
| 2,489 | 0.411 | 0.128 | 0.676 | 5,333 | 165.0 |
| 4,927 | 0.749 | 0.131 | 1.142 | 5,333 | 152.0 |
| 9,808 | 1.450 | 0.131 | 2.035 | 5,333 | 147.9 |

**Configured context window.**

| num_ctx | Prompt tok. | Prefill | Device MiB | Δ MiB vs smallest |
|---|---|---|---|---|
| 4,096 | 1,204 | 0.229 | 4,695 | 0 |
| 8,192 | 1,203 | 0.219 | 4,897 | 202 |
| 32,768 | 1,210 | 0.219 | 5,329 | 634 |
| 131,072 | 1,194 | 0.210 | 7,559 | 2,864 |

Model gemma4:latest; baseline device memory 5,333 MiB.

Served models at benchmark time: gemma4:latest digest c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb; qwen3:30b digest ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226.


## Serving variation of one configuration (EXPLORATORY, no gold)

The same LER k=2 configuration executed twice on the same cohort (the AV2 run and the FULL_V2 run's within-execution reference), and the AV2 duplicate-prompt probes re-sent within one execution. Counts only; the macro F1 values are copied from the two runs' score files.

**Across executions.**

| Cohort | Triggers | Identical added passages | Identical first prompt | Identical raw output | Final answer differs | Answered → abstained | Abstained → answered | Both answered, differently | E2E F1 first | E2E F1 second |
|---|---|---|---|---|---|---|---|---|---|---|
| cohort102 | 496 | 496 | 496 | 196 | 46 | 22 | 9 | 15 | 0.6189 | 0.6170 |
| cohort101 | 473 | 473 | 473 | 215 | 31 | 10 | 12 | 9 | 0.6219 | 0.6224 |

**Within one execution (duplicate-prompt probes).**

| Cohort | Probe requests | Identical raw output | Probe questions | Same final answer |
|---|---|---|---|---|
| cohort101 | 27 | 17 | 20 | 19 |
| cohort102 | 29 | 19 | 20 | 20 |
| cohort103 | 28 | 15 | 20 | 18 |


## Sources (sha256)

- `reports/ler_tkde_validation_v1/AV2_AV3/cohort101/scores/scores.json` d1939d325453df705c375d8422fa44eeb8f806a22de7e84ae7087f9b18bcd173
- `reports/ler_tkde_validation_v1/AV2_AV3/cohort102/scores/scores.json` 34386e8c4e0d5d72d053838c793735ca359828162adaac33d02ee81143894730
- `reports/ler_tkde_validation_v1/AV2_AV3/cohort103/scores/scores.json` 1c68d099127893db9c51a4d1dcef6ff714e2f5d382ce0d3b5cb28fa729ad8ebe
- `reports/ler_tkde_validation_v1/AV2_AV3/cohort101/scores/scores.json` d1939d325453df705c375d8422fa44eeb8f806a22de7e84ae7087f9b18bcd173
- `reports/ler_tkde_validation_v1/AV4/P20/scores/scores.json` bd6bac7076dffd86cbc7c06738d5eff9f2970f3266995e8200f2e8d559bb7d95
- `reports/ler_tkde_validation_v1/AV4/P20/backbone.jsonl` 2359d97958729cdddac0e4338de196e7eb125a5b8804807e6330fc683b8ec9a8
- `reports/ler_tkde_validation_v1/AV4/P20/repair.jsonl` 566927f2709ce40bcf9a074c2df4b778e426a8e6857594f7845e80a1332290a2
- `reports/ler_tkde_validation_v1/AV4/P50/scores/scores.json` ef6f7558dea63ac606b664421989ca6db724c251e7d22ecc28ef53accf7ff616
- `reports/ler_tkde_validation_v1/AV4/P50/backbone.jsonl` 276553364b9b36736d3bb0585ca862ac7783fdf0f2e7d95686d6f198029423f4
- `reports/ler_tkde_validation_v1/AV4/P50/repair.jsonl` 0e56a096acdf3627c86b2e94e4ee08281c61f551e1b6af501951bb41e27c0b4f
- `reports/ler_tkde_validation_v1/FULL_V2/ksweep_c102/scores_arms.json` 613ce56e6914c6887b710ca8e983b49881deb203250bb461d39b3593df0d1171
- `reports/ler_tkde_validation_v1/FULL_V2/e4/ircot/scores_e4.json` d37fc1b17933ffa4cbd19371bd9a661167024570b5a2322df483ce42d67ef052
- `reports/ler_tkde_validation_v1/FULL_V2/e4/ours_backbone/scores_uniform.json` 65d59e853acdbc2b737a3c181a61258711735babfd000935f498d18cfaf22c29
- `reports/ler_tkde_validation_v1/FULL_V2/e4/ours_ler/scores_arms.json` 262e6a38fbb11efbd1ca1a5c927ca28f6e9a49d33ab489d275a5accf655995f2
- `reports/ler_tkde_validation_v1/FULL_V2/judge/c101/scores_judge.json` fcbaaeae7fb2a184563e25b6e331a06b0ca14b32cdf8672edf201db04f8a27b3
- `reports/ler_tkde_validation_v1/FULL_V2/ablations_c101/scores_arms.json` 862259407221b109a9ab2cedf0405696f5bf143de552a3e98e415a65044f6c1f
- `reports/ler_tkde_validation_v1/AV6/post_queue/four_arm_contrasts_v2.json` 243d20fb85b90b442b5278b40808cc897cc9e7bc84233846910591c17f6a9a97
- `reports/ler_tkde_validation_v1/FULL_V2/context/top2_shipped/scores_uniform.json` f74cee225db1a0efcdbd66fcf97748064067326ab2887e7383b56dbe5c10c352
- `reports/ler_tkde_validation_v1/FULL_V2/context/top4_shipped/scores_uniform.json` 9490ce9442db068ce70be5051d7d89b72116daf44739b538567382d0bbfac92b
- `reports/ler_tkde_validation_v1/FULL_V2/context/top6_shipped/scores_uniform.json` 461bac423fda086c7cef75c28eef3e9a133877175ad61a28c27a18d56532908a
- `reports/ler_tkde_validation_v1/FULL_V2/context/top8_shipped/scores_uniform.json` 2674a51326bc6315ce87fa4bf12f662ab1587d9c79f8d7c325982e310e22038e
- `reports/ler_tkde_validation_v1/FULL_V2/context/top10_shipped/scores_uniform.json` 54d219d98156938f364149f554bbc2350055e6a0f306242d81b3d6a151f8c1cf
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_shipped/scores_uniform.json` 02c67c1a758cfe29bd486934c78eb2da5f78db545c7fa7f570a78bb0c8af5f29
- `reports/ler_tkde_validation_v1/FULL_V2/context/top4_ctx4096/scores_uniform.json` e56e4309537e289c51d0013e912db0d59758c867480294a0d9e24245c7dd084b
- `reports/ler_tkde_validation_v1/FULL_V2/context/top4_ctx131072/scores_uniform.json` 1216cb344de501e9d2d85359433e2e191260c6f5e74784a07afe1bc89b9f927f
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25/scores_uniform.json` d7cd38f627a3246c09f81c6eeaeec64db16ffc75d569f0dce5f51ffe01cecaa3
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_nofilter/scores_uniform.json` c6bbe9743e6c50d96cc42e1890583f8984203836fec8b4198728952fcb90b48e
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_spans200/scores_uniform.json` 51a506d8a9c5c635718173671075816e6d6069de84c9a5b494805f919b887745
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_simpleprompt/scores_uniform.json` 1eaf8f70753143bb0f6d5bb799155485c5b294b6c921d8cbe6864e3af74d77a1
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_unconstrained/scores_uniform.json` 1c9ed8dec257e644d9f7648a9fbd9202692f55f76f174ffc0e362348adaf42fb
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_gold_first/scores_uniform.json` 24ca62ec970ce034994290bf1f9e8b8434b96479e5033f826c92d7e4c4819fdc
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_gold_last/scores_uniform.json` d21c51add3f2578bea9a66d550fb497788ee2b7640ed94edbe2ab3750d98168d
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_random/scores_uniform.json` 2ac30c3d768e6655616a8b8ba9012645b8b634ed69faaa979d2c6fcd6cc7c6f4
- `reports/ler_tkde_validation_v1/FULL_V2/context/top10_cap25/scores_uniform.json` 3e63266addd3349472b7e6bff77746b03042190523398c793a3a6e574dcb4f5e
- `reports/ler_tkde_validation_v1/FULL_V2/context/top4_unconstrained/scores_uniform.json` 40e8bf5ce8485457ad94d712817ff2dd4de34e8168e23b6d030fa945e1759af3
- `reports/ler_tkde_validation_v1/FULL_V2/context/top8_unconstrained/scores_uniform.json` 5e1169f1fe305d581043f4a49b665bb286d45570dad4525977c51c53f290b8de
- `reports/ler_tkde_validation_v1/FULL_V2/context/top16_unconstrained/scores_uniform.json` 3b563365c0fba7645121410bfabadbe97b38d2a741aff776889e8084748ab820
- `reports/ler_tkde_validation_v1/FULL_V2/context/ler_on_top4_shipped/scores_compose_LER_k2.json` 042e8f0e84335c8783a0b96c7f0e859b093ad78006ead3f59a71a2e7005f9522
- `reports/ler_tkde_validation_v1/FULL_V2/context/ler_on_top4_shipped/scores_compose_LER_k4.json` a78491969ea0d33ac1435f64744a22a4ca76243d8fed886bde95f43eadc75911
- `reports/ler_tkde_validation_v1/FULL_V2/context/ler_on_top4_unconstrained/scores_compose_LER_k2.json` 76d3432b46efd9dca5c651e7541ad5b9c5ce3a970a392028eaee99e0f1b619a5
- `reports/ler_tkde_validation_v1/FULL_V2/context/ler_on_top4_unconstrained/scores_compose_LER_k4.json` 2c944bbd3d40db7d9263fe1028d29d225b556f333adb30e15ff50f296cf70dc9
- `reports/ler_tkde_validation_v1/FULL_V2/context/top6_shipped/backbone.jsonl` fc3a0d3a3b0ba7585b46cd81fe854b5c9153681ab5a60e9896beb93e6dd1fd66
- `reports/ler_tkde_validation_v1/FULL_V2/context/top4_unconstrained/backbone.jsonl` 54b1281ccee666bccdc84012b44011e9c3c00575ce757717cb8179b9c9e5b9f4
- `reports/ler_tkde_validation_v1/FULL_V2/context/top8_shipped/backbone.jsonl` 9f10f9e62795839bb905cf00a5df2981a90f5bbd82e4b6026087e508ed706760
- `reports/ler_tkde_validation_v1/FULL_V2/context/top10_shipped/backbone.jsonl` c13240d8dbe84f40ed12c755d1587f8504aa7ba8e096013011c74e41df3ab330
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25/backbone.jsonl` 890dfb3c32731f626b20eab7f077ff07266043d0f6f97c64a1eaa7cf68b2d2bc
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_nofilter/backbone.jsonl` 27a595d44175a3ff2487ca6049183609384d5d74e88c1a0be5578ff755d8460d
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_spans200/backbone.jsonl` 4bd77fd421b5867945de7c4f2e25bf95658db30d86becf319e71897bd6adab45
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_simpleprompt/backbone.jsonl` a826ff34b06acfa67cf4b10a6627d94efb87afb0d42c5219152e9dea6f74dd75
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_unconstrained/backbone.jsonl` e9db680d18720c4fe0bf7dc5925ae4e6935f3111582cf3a3fc928dd862ffdd69
- `reports/ler_tkde_validation_v1/FULL_V2/context/all_cap25_random/backbone.jsonl` 21580d80966d5873759339220e600c4f972c15199b9aeb070e72893710ab8c02
- `reports/ler_tkde_validation_v1/FULL_V2/context/top10_cap25/backbone.jsonl` e9018ce6b3b59254a24785dddc176d33d3f5096b7f2b97dbf4d976d49439f312
- `reports/ler_tkde_validation_v1/FULL_V2/context/top8_unconstrained/backbone.jsonl` 5bfd98441e6f61b4b1086aafd58bffb58cf8a6f2537087ddf1fd881d5d48058e
- `reports/ler_tkde_validation_v1/FULL_V2/context/top16_unconstrained/backbone.jsonl` 478a3225a68774bad70d31506fc42ac1a53ed96f83d359953ebc13768d5eaf0d
- `reports/ler_tkde_validation_v1/FULL_V2/qwen_c103/ler/scores_compose_LER_k2.json` 10324a52fec9dc35b4f0d9823fb3f06caa8f8ae062679b064282e2737470291b
- `reports/ler_tkde_validation_v1/FULL_V2/qwen_c103/ler/scores_arms.json` 5cd26788453b57632e8d9e00e80a6862a3e160b244325b2e4ae6f9b01f12c0aa
- `reports/ler_tkde_validation_v1/AV2_AV3/cohort103/scores/scores.json` 1c68d099127893db9c51a4d1dcef6ff714e2f5d382ce0d3b5cb28fa729ad8ebe
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/top4_shipped/top4_shipped_resources.json` 0a1a3b2cb848b312003618555f29c3f259d0ed6040bd15e8bead8c5dc81b0517
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/runs/top4_shipped/backbone.jsonl` 2346a8844d4905b123ae6ada1c54e060fd62edb431f0474b971f8639d362438d
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/top16_unconstrained/top16_unconstrained_resources.json` a35e3905135546ff61619bc861018d18fc9cfa1829e26554c741a606eae00273
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/runs/top16_unconstrained/backbone.jsonl` e374c0097dc72449798053c68f3d5fdcd8b73a5f037fa9493eff8b5963fc1409
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/all_unconstrained/all_unconstrained_resources.json` d3eaeb8eb2035b77b99cd9059a8eaae379bf7025de4a5e4f29b1d7d6e63044a1
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/runs/all_unconstrained/backbone.jsonl` bdea4b6d320b2a3996a4226a1a6168b9935a2e101514197760f7fb0043f8e266
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/ler_repair/ler_repair_resources.json` 087c09ffb03931a5557db3f6ae52e99da53879bac2c0f137f51cfdd982b37f12
- `reports/ler_tkde_validation_v1/FULL_V2/profiling/runs/ler_repair/repair.jsonl` 2751cbdbff853395779bee5e2e4d1e43e9372041b8e038d4161fae69dab50607
- `reports/ler_tkde_validation_v1/FULL_V2/microbench/e11a_micro_benchmark.json` 5e446fdef7cdec682162320f701237356314ba10b41377f0d0d00fc46234e796
- `reports/ler_tkde_validation_v1/FULL_V2/microbench/ollama_tags.json` 2c50327147f9d3dccc96ceb4f84ce7be85881370c2958ab170e34c93f7d2e771
- `reports/ler_tkde_validation_v1/AV6/post_queue/rerun_variability.json` 4cebd31d328c61e234f1937f19ff6e7318806c113c800a49dfa18ffe814cc6a8
- generator `tkde_validation/full_v2_summary.py` cf082bfe1f75c23bb95d777ab0bb6f6b2036af733b63bf25d40f586f91c4bb2d
- generator `tkde_validation/score_full_v2.py` 467f20a0be664aa7eeff207b19f41065f83a1994b43621579655d88879ac8ad5
