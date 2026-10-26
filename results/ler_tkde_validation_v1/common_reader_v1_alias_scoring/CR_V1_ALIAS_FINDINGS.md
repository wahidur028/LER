# CR-v1 under the alias-inclusive scoring: findings for manuscript integration

**Date:** 26 October 2026. CPU only; no model inference was run.
- **Scoring update:** recorded in `SCORING_UPDATE.md` before any rescoring (sha256 `c54cafb7…`).
- **Frozen material:** the CR-v1 protocol, records and analysis are unchanged; 131 of 131 hashes match before and
  after (`frozen_before.sha256` = `frozen_after.sha256`).
- **DCR:** stopped.
- **Variants:**
  - **B:** the primary normaliser with the official 2WikiMultihopQA aliases and demonyms. This is the scoring of the
    revised manuscript.
  - **D:** the alternative normaliser with the same references.
  - **A / C:** the frozen single-answer scoring.

## 1. Validation (`checks/`, all PASS)

| Check | Result |
|---|---|
| Reproduction gate | The frozen analysis rerun with the existing references: 10 of 10 output files byte-identical; `validation.json` differs only in `runtime_s` |
| Alias run | `validation.json` PASS, 31 of 31 gates; 185 changed (EM, F1) records logged, from 95 distinct question–answer pairs |
| Independent rescoring | All 54,000 policy × question × execution answers rescored outside the harness; 0 mismatches against the B and D columns |
| Variant D vs the authors' evaluator | `update_answer()` of `2wikimultihop_evaluate_v1.1.py` on 13,107 non-abstained 2Wiki answers; 0 mismatches |
| Resources unchanged | `resources.csv`, `cache.csv`, `memory.csv` and `displayed_passages.csv` byte-identical under A and B; all 70 resource-contrast rows identical |
| Timing boundary | On all 5,127 triggered question-executions, LER's measured time ≥ Top-4 time + selection time (which contains the cross-encoder time) + repair read time |

**Timing boundary:** the residual is 0.002–0.21 s (median 0.007 s). In the runner, the LER clock starts at Top-4's
first request and stops at the final answer, and `ler_select` runs inside it (`cr_runner.py` L264–288). **Measured
LER policy time therefore already includes selection and cross-encoder scoring.**

## 2. Results (variant B)

| Policy | F1 (A → B) | EM (A → B) | F1, D | Abstentions per execution (of 4,500) |
|---|---|---|---|---|
| Top-4 | 0.5079 → 0.5147 | 0.4319 → 0.4423 | 0.5110 | 1,709.0 |
| Top-6 | 0.5639 → 0.5714 | 0.4816 → 0.4928 | 0.5678 | 1,414.7 |
| Top-8 | 0.6076 → 0.6153 | 0.5247 → 0.5364 | 0.6114 | 1,186.7 |
| LER | 0.6337 → 0.6413 | 0.5467 → 0.5580 | 0.6368 | 1,028.0 |

**Primary contrasts** (aggregate F1, Bonferroni 97.5%):
- LER − Top-6: **+0.0699 [+0.0605, +0.0796]**, so LER is higher. Under A it was +0.0698 [+0.0603, +0.0794].
- LER − Top-8: **+0.0261 [+0.0175, +0.0345]**, so LER is higher. Under A it was +0.0261 [+0.0175, +0.0346].
- Under D: +0.0690 [+0.0596, +0.0786] and +0.0254 [+0.0168, +0.0339].

**Secondary contrasts, aggregate F1 (95%):**
- LER − Top-4: +0.1267 [+0.1180, +0.1354];
- Top-6 − Top-4: +0.0567;
- Top-8 − Top-4: +0.1006;
- Top-8 − Top-6: +0.0439.

**EM:**
- LER − Top-6: +0.0652 [+0.0568, +0.0736];
- LER − Top-8: +0.0216 [+0.0140, +0.0290].

**Populations** (`tables/cr_tables.md`, Table CR-2):
- All 16 LER − Top-6 and LER − Top-8 F1 population contrasts stay positive at 95%.
- LER − Top-8 in cohort 2 is +0.0143 [+0.0015, +0.0271]; its 97.5% interval [−0.0003, +0.0289] includes 0, as it
  did under A.
- With the bridge-comparison exclusion: LER − Top-6 +0.0478 and LER − Top-8 +0.0225, both above 0 at 97.5%.

## 3. What changes, including unfavourable changes
- **Accuracy contrasts:** **none of the 144 changes sign, zero exclusion (95% or 97.5%) or decision.** That covers
  every contrast, metric and population, A→B and C→D. Interval bounds move by at most 0.004 (Top-8 − Top-4 EM on 2WikiMultihopQA), and the primary bounds by at most 0.0002.
- **Per-execution contrasts:** one of 216 changes, and it is unfavourable.
  - Run c101_e2, LER − Top-8 EM, goes from +0.0193 [97.5%: +0.0013, +0.0373] to +0.0180 [+0.0000, +0.0360].
  - Its adjusted lower bound now reaches 0, so it no longer excludes zero.
  - This is secondary EM at the execution level; the 95% interval still excludes 0.
- **Execution variation:**
  - All 18 per-execution F1 deltas stay positive; within-cohort SDs move by ≤0.0003.
  - Two-stage bootstrap, 97.5%: LER − Top-6 [+0.0597, +0.0800]; LER − Top-8 [+0.0166, +0.0354].
  - Answer agreement is unchanged: the answers are identical.
- **Transitions vs Top-4, summed over nine executions:** each policy gains 11–14 exact recoveries. LER's abstention →
  exact goes from 1,549 to 1,562.
  - Top-8 still loses exact Top-4 answers: exact → abstention 211, exact → non-exact 189.
  - Top-6 likewise: 204 and 208.
  - LER preserves every answered Top-4.
- **Unfavourable findings that do not depend on scoring (unchanged):**
  - Per question, LER uses more input tokens than Top-6 (+315) and Top-8 (+47), more output tokens (+432/+433),
    more reader calls (+0.67/+0.71) and more time (+3.65/+3.59 s), plus 4.22 cross-encoder pairs.
  - LER is more accurate but more expensive than uniform Top-6 or Top-8 under a common reader.
  - In cohort 2, two of LER − Top-8's three executions have 95% intervals that include 0.

## 4. Manuscript-ready material (`tables/`)
- **Table CR-1:** accuracy and resources together, with denominators in the caption, plus the paired differences
  with intervals (`cr_tables.tex`: `tab:common-reader`).
- **Table CR-2:** contrasts by population (`tab:common-reader-populations`).
- **Tables CR-3 and CR-4:** execution variation and transitions (markdown, in `cr_tables.md`).
- **Every number traces to a file:** `cr_values.json` holds the values used, and `checks/6*_*.csv` hold A → B for
  every cell.
- **Suggested results sentence:** "Under a common grounded reader (CR-v1; three executions; 4,500 questions),
  conditional \LER{} exceeds uniform Top-6 and Top-8 reading in end-to-end $F_1$ by 0.0699 [0.0605, 0.0796] and
  0.0261 [0.0175, 0.0345] (Bonferroni 97.5\%), but uses more reader input, reader calls and time per question
  (Table~\ref{tab:common-reader})."
- **Keep estimands separate:** these are not the matched-selection contrasts and not the answer-recovery gain.

## 5. Files and hashes
`MANIFEST.sha256` lists every file in this folder.
- **Code:** `code/run_cr_rescoring.py`, `code/compare_cr.py`, `code/build_cr_tables.py`.
- **Outputs:** `outputs/{existing,aliases}/analysis/`, with run logs and the change log.
