## Table CR-1. Accuracy and resources together (variant B)

| Policy | F1 | EM | Abstentions per execution (of 4,500) | Input tokens / question | Output tokens / question | Reader calls / question | Measured time (s) / question | Cross-encoder pairs / question |
|---|---|---|---|---|---|---|---|---|
| Top-4 | 0.5147 | 0.4423 | 1,709.0 | 1,041 | 920 | 1.39 | 7.62 | 0.00 |
| Top-6 | 0.5714 | 0.4928 | 1,414.7 | 1,341 | 935 | 1.33 | 7.80 | 0.00 |
| Top-8 | 0.6153 | 0.5364 | 1,186.7 | 1,609 | 935 | 1.28 | 7.87 | 0.00 |
| LER | 0.6413 | 0.5580 | 1,028.0 | 1,656 | 1,368 | 2.00 | 11.46 | 4.22 |
| **Paired differences** | | | | | | | | |
| LER − Top-6 | F1 +0.0699 [97.5%: +0.0605, +0.0796] (LER higher) | EM +0.0652 [95%: +0.0568, +0.0736] | | +315 [+292, +338] | +432 [+414, +451] | +0.67 [+0.64, +0.69] | +3.65 [+3.50, +3.81] | |
| LER − Top-8 | F1 +0.0261 [97.5%: +0.0175, +0.0345] (LER higher) | EM +0.0216 [95%: +0.0140, +0.0290] | | +47 [+23, +71] | +433 [+414, +452] | +0.71 [+0.69, +0.74] | +3.59 [+3.43, +3.75] | |

Denominators: accuracy over 4,500 questions (each the mean of its three executions; nine equally weighted cohort × dataset strata); resources per question over 13,500 question-executions, LER counting Top-4 once; LER repairs 38.0% of question-executions (11.10 cross-encoder pairs and 0.228 s of selection per repair). Measured time includes Top-4, selection with cross-encoder scoring and the repair read for LER (verified on all 5,127 triggered question-executions). Resource values are identical under the single-answer scoring (A).

## Table CR-2. LER contrasts by population (variant B; F1 unless stated)

| Contrast | Population | Δ | 95% CI | 97.5% CI |
|---|---|---|---|---|
| LER - Top-6 | All 4,500 | +0.0699 | [+0.0616, +0.0784] | [+0.0605, +0.0796] |
| LER - Top-6 | Cohort 1 | +0.0583 | [+0.0447, +0.0720] | [+0.0429, +0.0740] |
| LER - Top-6 | Cohort 2 | +0.0661 | [+0.0517, +0.0808] | [+0.0495, +0.0831] |
| LER - Top-6 | Cohort 3 | +0.0855 | [+0.0703, +0.1008] | [+0.0683, +0.1030] |
| LER - Top-6 | HotpotQA | +0.0378 | [+0.0273, +0.0485] | [+0.0259, +0.0502] |
| LER - Top-6 | 2WikiMultihopQA | +0.1211 | [+0.1042, +0.1381] | [+0.1019, +0.1404] |
| LER - Top-6 | MuSiQue | +0.0509 | [+0.0360, +0.0658] | [+0.0339, +0.0681] |
| LER - Top-6 | Excl. bridge-comparison | +0.0478 | [+0.0403, +0.0553] | [+0.0392, +0.0565] |
| LER - Top-8 | All 4,500 | +0.0261 | [+0.0186, +0.0334] | [+0.0175, +0.0345] |
| LER - Top-8 | Cohort 1 | +0.0217 | [+0.0095, +0.0339] | [+0.0077, +0.0357] |
| LER - Top-8 | Cohort 2 | +0.0143 | [+0.0015, +0.0271] | [-0.0003, +0.0289] |
| LER - Top-8 | Cohort 3 | +0.0422 | [+0.0285, +0.0556] | [+0.0267, +0.0574] |
| LER - Top-8 | HotpotQA | +0.0196 | [+0.0097, +0.0299] | [+0.0082, +0.0312] |
| LER - Top-8 | 2WikiMultihopQA | +0.0334 | [+0.0208, +0.0461] | [+0.0192, +0.0479] |
| LER - Top-8 | MuSiQue | +0.0252 | [+0.0101, +0.0400] | [+0.0077, +0.0421] |
| LER - Top-8 | Excl. bridge-comparison | +0.0225 | [+0.0153, +0.0296] | [+0.0143, +0.0306] |
| LER - Top-4 | All 4,500 | +0.1267 | [+0.1180, +0.1354] | [+0.1167, +0.1366] |
| LER - Top-4 | Cohort 1 | +0.1173 | [+0.1027, +0.1324] | [+0.1006, +0.1345] |
| LER - Top-4 | Cohort 2 | +0.1213 | [+0.1064, +0.1364] | [+0.1045, +0.1388] |
| LER - Top-4 | Cohort 3 | +0.1414 | [+0.1258, +0.1571] | [+0.1236, +0.1592] |
| LER - Top-4 | HotpotQA | +0.0511 | [+0.0415, +0.0611] | [+0.0402, +0.0629] |
| LER - Top-4 | 2WikiMultihopQA | +0.2305 | [+0.2101, +0.2512] | [+0.2071, +0.2542] |
| LER - Top-4 | MuSiQue | +0.0985 | [+0.0857, +0.1116] | [+0.0839, +0.1134] |
| LER - Top-4 | Excl. bridge-comparison | +0.0801 | [+0.0726, +0.0877] | [+0.0716, +0.0888] |
| Top-6 - Top-4 | All 4,500 | +0.0567 | [+0.0487, +0.0648] | [+0.0476, +0.0660] |
| Top-6 - Top-4 | Cohort 1 | +0.0590 | [+0.0454, +0.0729] | [+0.0433, +0.0749] |
| Top-6 - Top-4 | Cohort 2 | +0.0552 | [+0.0415, +0.0693] | [+0.0396, +0.0714] |
| Top-6 - Top-4 | Cohort 3 | +0.0560 | [+0.0416, +0.0704] | [+0.0396, +0.0725] |
| Top-6 - Top-4 | HotpotQA | +0.0133 | [+0.0028, +0.0238] | [+0.0014, +0.0253] |
| Top-6 - Top-4 | 2WikiMultihopQA | +0.1094 | [+0.0927, +0.1263] | [+0.0905, +0.1289] |
| Top-6 - Top-4 | MuSiQue | +0.0475 | [+0.0337, +0.0616] | [+0.0317, +0.0635] |
| Top-6 - Top-4 | Excl. bridge-comparison | +0.0323 | [+0.0252, +0.0397] | [+0.0241, +0.0409] |
| Top-8 - Top-4 | All 4,500 | +0.1006 | [+0.0912, +0.1102] | [+0.0899, +0.1116] |
| Top-8 - Top-4 | Cohort 1 | +0.0956 | [+0.0804, +0.1115] | [+0.0781, +0.1139] |
| Top-8 - Top-4 | Cohort 2 | +0.1070 | [+0.0905, +0.1242] | [+0.0882, +0.1267] |
| Top-8 - Top-4 | Cohort 3 | +0.0992 | [+0.0820, +0.1163] | [+0.0796, +0.1189] |
| Top-8 - Top-4 | HotpotQA | +0.0315 | [+0.0192, +0.0441] | [+0.0175, +0.0459] |
| Top-8 - Top-4 | 2WikiMultihopQA | +0.1971 | [+0.1767, +0.2181] | [+0.1740, +0.2210] |
| Top-8 - Top-4 | MuSiQue | +0.0732 | [+0.0577, +0.0890] | [+0.0557, +0.0915] |
| Top-8 - Top-4 | Excl. bridge-comparison | +0.0576 | [+0.0492, +0.0662] | [+0.0479, +0.0675] |
| Top-8 - Top-6 | All 4,500 | +0.0439 | [+0.0367, +0.0511] | [+0.0356, +0.0522] |
| Top-8 - Top-6 | Cohort 1 | +0.0366 | [+0.0252, +0.0485] | [+0.0236, +0.0503] |
| Top-8 - Top-6 | Cohort 2 | +0.0518 | [+0.0394, +0.0647] | [+0.0376, +0.0666] |
| Top-8 - Top-6 | Cohort 3 | +0.0432 | [+0.0303, +0.0563] | [+0.0286, +0.0583] |
| Top-8 - Top-6 | HotpotQA | +0.0182 | [+0.0090, +0.0276] | [+0.0076, +0.0291] |
| Top-8 - Top-6 | 2WikiMultihopQA | +0.0877 | [+0.0733, +0.1025] | [+0.0712, +0.1048] |
| Top-8 - Top-6 | MuSiQue | +0.0257 | [+0.0132, +0.0385] | [+0.0113, +0.0404] |
| Top-8 - Top-6 | Excl. bridge-comparison | +0.0253 | [+0.0189, +0.0317] | [+0.0180, +0.0326] |

Alternative normaliser (D), aggregate F1: LER - TOP6 +0.0690 97.5% [+0.0596, +0.0786]; LER - TOP8 +0.0254 97.5% [+0.0168, +0.0339]

## Table CR-3. Execution variation (variant B, F1)

| Contrast | Cohort | Executions 1 / 2 / 3 | Within-cohort SD | Positive |
|---|---|---|---|---|
| LER - Top-6 | 101 | +0.0571 / +0.0567 / +0.0610 | 0.0024 | 3 of 3 |
| LER - Top-6 | 102 | +0.0715 / +0.0654 / +0.0613 | 0.0051 | 3 of 3 |
| LER - Top-6 | 103 | +0.0850 / +0.0832 / +0.0882 | 0.0025 | 3 of 3 |
| LER - Top-8 | 101 | +0.0228 / +0.0222 / +0.0200 | 0.0015 | 3 of 3 |
| LER - Top-8 | 102 | +0.0200 / +0.0124 / +0.0105 | 0.0050 | 3 of 3 |
| LER - Top-8 | 103 | +0.0435 / +0.0349 / +0.0484 | 0.0069 | 3 of 3 |

| Policy | Same answer in all three executions (of 4,500) |
|---|---|
| TOP4 | 3,927 |
| TOP6 | 3,852 |
| TOP8 | 3,847 |
| LER | 3,860 |

Two-stage bootstrap (exploratory; executions within cohort, then questions; 5,000 replicates): LER - Top-6 97.5% [+0.0597, +0.0800]; LER - Top-8 97.5% [+0.0166, +0.0354]

## Table CR-4. Answer changes against the same execution's Top-4, summed over nine executions (variant B)

| Policy | abstain -> exact | both abstain | unchanged answer | abstain -> zero-overlap | exact -> abstain | abstain -> partial | changed, same F1 | non-exact -> abstain | non-exact -> exact | changed, F1 up | exact -> non-exact | changed, F1 down |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Top-6 | 909 | 3837 | 7220 | 186 | 204 | 195 | 216 | 203 | 185 | 70 | 208 | 67 |
| Top-8 | 1464 | 3176 | 7242 | 253 | 211 | 234 | 210 | 173 | 206 | 76 | 189 | 66 |
| LER | 1562 | 3084 | 8373 | 226 | — | 255 | — | — | — | — | — | — |

