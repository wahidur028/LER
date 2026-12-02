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

