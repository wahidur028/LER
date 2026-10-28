# Determinism check (v2 script)

Change: `work/classAB_analysis.py` v2 builds every bootstrap stratum (and every sum) from deterministically sorted question
keys (`triggers = sorted(cls)`, `sorted(R)`, `sorted(bb)`); the v1 script iterated a Python `set`, whose order depends on
`PYTHONHASHSEED`. Weighting, contrasts, replicates (20,000), seed (20261002), shared draw stream per class, index quantiles
and the Bonferroni-6 family are unchanged.

Runs (separate processes, same script sha256 0b98aac1…): `PYTHONHASHSEED=0` (package), `=1` (`work/determinism/seed1/`),
`=7` (`work/determinism/seed7/`). Result: `values.json` and all seven CSV tables are byte-identical across the three runs
(sha256 of `values.json` 49f9c115… in all three); `validation.json` differs only in `run_metadata` (seed, timestamp).

## v2 versus the original package (`classAB_v1_oct26`)

Point estimates, counts, contributions and cross-tabulations are identical. Only the bootstrap interval endpoints moved
(largest change 0.0018); no interval changed its decision at either level.

| Class | Contrast | Metric | v1 95 % | v2 95 % | v1 99.17 % | v2 99.17 % | decision |
|---|---|---|---|---|---|---|---|
| A | LER − Append two | F1 | [−0.0107, 0.0510] | [−0.0108, 0.0508] | [−0.0204, 0.0629] | [−0.0205, 0.0611] | includes 0 (both) |
| A | LER − Append two | EM | [−0.0077, 0.0539] | [−0.0083, 0.0534] | [−0.0182, 0.0646] | [−0.0181, 0.0640] | includes 0 |
| A | LER − Append four | F1 | [−0.0184, 0.0368] | [−0.0178, 0.0366] | [−0.0275, 0.0461] | [−0.0274, 0.0462] | includes 0 |
| A | LER − Append four | EM | [−0.0180, 0.0335] | [−0.0181, 0.0338] | [−0.0272, 0.0429] | [−0.0276, 0.0426] | includes 0 |
| A | LER − Title only | F1 | [−0.0064, 0.0540] | [−0.0063, 0.0537] | [−0.0158, 0.0642] | [−0.0159, 0.0638] | includes 0 |
| A | LER − Title only | EM | [−0.0077, 0.0537] | [−0.0077, 0.0532] | [−0.0171, 0.0646] | [−0.0171, 0.0637] | includes 0 |
| B | LER − Append two | F1 | [0.1765, 0.2583] | [0.1768, 0.2575] | [0.1623, 0.2713] | [0.1631, 0.2723] | excludes 0 (both) |
| B | LER − Append two | EM | [0.1479, 0.2285] | [0.1481, 0.2282] | [0.1343, 0.2415] | [0.1346, 0.2424] | excludes 0 |
| B | LER − Append four | F1 | [0.0020, 0.0751] | [0.0019, 0.0748] | [−0.0117, 0.0877] | [−0.0109, 0.0861] | nominal excl., adjusted incl. |
| B | LER − Append four | EM | [−0.0162, 0.0555] | [−0.0162, 0.0547] | [−0.0285, 0.0671] | [−0.0285, 0.0660] | includes 0 |
| B | LER − Title only | F1 | [0.0492, 0.1321] | [0.0501, 0.1324] | [0.0360, 0.1469] | [0.0354, 0.1468] | excludes 0 (both) |
| B | LER − Title only | EM | [0.0332, 0.1164] | [0.0347, 0.1170] | [0.0194, 0.1314] | [0.0213, 0.1318] | excludes 0 |

The v1 package is preserved unchanged at `classAB_v1_oct26/`; v2 supersedes it for manuscript integration.
