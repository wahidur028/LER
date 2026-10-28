# T3_within_class_contrasts_fourpolicy

Within-class paired LER-minus-control differences (four-policy study). delta_macro9 = equal-weighted mean over the nine cohort x dataset strata of the stratum mean per-trigger difference (pre-defined primary weighting); delta_pooled = trigger-weighted mean (sensitivity). Paired question bootstrap within strata over deterministically sorted question keys, random.Random(20261002), 20,000 replicates, one shared draw stream per class, index quantiles. The six F1 rows form one exploratory family (Bonferroni 99.1667%); EM rows are secondary. No empty strata.

| class | contrast | metric | delta_macro9 | ci95 | ci99.1667_bonferroni6 | delta_pooled | n_triggers | LER_level_macro9 | control_level_macro9 |
|---|---|---|---|---|---|---|---|---|---|
| A | LER - Append two | F1 | 0.0198 | [-0.0108, 0.0508] | [-0.0205, 0.0611] | 0.0204 | 406 | 0.2656 | 0.2457 |
| A | LER - Append two | EM | 0.0224 | [-0.0083, 0.0534] | [-0.0181, 0.064] | 0.0222 | 406 | 0.2056 | 0.1832 |
| A | LER - Append four | F1 | 0.0093 | [-0.0178, 0.0366] | [-0.0274, 0.0462] | 0.006 | 406 | 0.2656 | 0.2562 |
| A | LER - Append four | EM | 0.0076 | [-0.0181, 0.0338] | [-0.0276, 0.0426] | 0.0025 | 406 | 0.2056 | 0.198 |
| A | LER - Title only | F1 | 0.0235 | [-0.0063, 0.0537] | [-0.0159, 0.0638] | 0.0242 | 406 | 0.2656 | 0.242 |
| A | LER - Title only | EM | 0.0225 | [-0.0077, 0.0532] | [-0.0171, 0.0637] | 0.0222 | 406 | 0.2056 | 0.1831 |
| B | LER - Append two | F1 | 0.2174 | [0.1768, 0.2575] | [0.1631, 0.2723] | 0.1863 | 1056 | 0.4997 | 0.2822 |
| B | LER - Append two | EM | 0.1879 | [0.1481, 0.2282] | [0.1346, 0.2424] | 0.1714 | 1056 | 0.433 | 0.2451 |
| B | LER - Append four | F1 | 0.0384 | [0.0019, 0.0748] | [-0.0109, 0.0861] | 0.0365 | 1056 | 0.4997 | 0.4612 |
| B | LER - Append four | EM | 0.0193 | [-0.0162, 0.0547] | [-0.0285, 0.066] | 0.0294 | 1056 | 0.433 | 0.4138 |
| B | LER - Title only | F1 | 0.0904 | [0.0501, 0.1324] | [0.0354, 0.1468] | 0.0578 | 1056 | 0.4997 | 0.4093 |
| B | LER - Title only | EM | 0.0748 | [0.0347, 0.117] | [0.0213, 0.1318] | 0.053 | 1056 | 0.433 | 0.3582 |
