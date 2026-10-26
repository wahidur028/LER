# 2WikiMultihopQA alias sensitivity: report revision r3 (correction of the r2 contrast count)

**r3, 26 October 2026.** This revises `alias_sensitivity_v1_r2/REPORT_r2.md` (r2). r1 and r2 are kept unchanged as
the record.

**The correction:** r2, section 3, states that 15 of 791 contrasts change sign or zero exclusion. The complete count is
**17 of 972**.
- r2's comparison (`alias_sensitivity_v1/code/summarize.py`) only collected intervals stored next to a `delta` key or
  column.
- A full scan (`alias_sensitivity_v1_variantB_main/audit_uncovered_contrasts.py`) finds 181 further intervals, of which
  two change.

No score, interval or precise statement of r2 changes otherwise. The analysis remains post hoc and CPU only.

## Scoring variants used throughout

| Variant | Normaliser | 2Wiki references | Role |
|---|---|---|---|
| A | primary | answer only | original frozen scoring |
| B | primary | answer + official aliases and demonyms | **manuscript scoring** (adopted in the revised manuscript, 26 October 2026) |
| C | alternative (SQuAD/HotpotQA-style) | answer only | original frozen scoring, alternative normaliser |
| D | alternative | answer + official aliases and demonyms | alternative-normalisation sensitivity |

D reproduces the 2Wiki answer metrics of the authors' `2wikimultihop_evaluate_v1.1.py`, with our abstentions scored 0.
It is not the complete official evaluation.

## The 17 contrasts whose sign or zero exclusion changes

| # | Source | Contrast | Interval | Before | After | Direction |
|---|---|---|---|---|---|---|
| 1–2 | Main recovery, cohort 1 | LER − whole pool, EM (A→B and C→D) | 95% | −0.0093 [−0.0187, +0.0000] | −0.0100 [−0.0193, −0.0007] | against LER |
| 3–4 | Ablation, cohort 1 | LER k=2 − k=4 without retry, trigger F1 (two mirrored rows) | 95% | +0.0288 [+0.0006, +0.0586] | +0.0277 [−0.0008, +0.0579] | LER advantage lost |
| 5 | Four-policy, exploratory | Append four − Title only, aggregate F1 | 95% | +0.0070 [+0.0004, +0.0134] | +0.0066 [−0.0000, +0.0131] | control vs control |
| 6 | Same | aggregate EM | 98.33% | +0.0080 [+0.0000, +0.0158] | +0.0073 [−0.0007, +0.0151] | control vs control |
| 7 | Same | cohort-2 EM | 95% | +0.0120 [+0.0007, +0.0233] | +0.0113 [+0.0000, +0.0227] | control vs control |
| 8 | Confirmation, cohort 2, block 3 | LER − Title only, trigger F1 | 97.5% | +0.0446 [−0.0000, +0.0891] | +0.0449 [+0.0004, +0.0895] | for LER |
| 9 | Bridge-comparison exclusion, cohort 2 | LER − Title only, EM | 95% | +0.0090 [+0.0007, +0.0173] | +0.0081 [−0.0003, +0.0166] | LER advantage lost |
| 10 | Exclusion, cohort 3 | LER − Append four, alternative F1 (C→D) | 95% | +0.0099 [−0.0004, +0.0205] | +0.0107 [+0.0004, +0.0214] | for LER |
| 11 | Exclusion, 2Wiki only | LER − Title only, EM | 95% | +0.0018 | −0.0008 | sign only, includes 0 |
| 12–15 | S17, excluded sample | LER − Title only, c = 2 (A→B and C→D; 95% and 99.79%) | both | +0.0004 | −0.0022 | sign only, includes 0 |
| **16** | **Main recovery, per dataset (new in r3)** | **cohort-1 2WikiMultihopQA, LER − whole pool, F1** | 95% | −0.0149 [−0.0300, 0.0000] | −0.0170 [−0.0330, −0.0020] | **against LER** |
| **17** | **Closure report (new in r3)** | **cohort-2 confirmation block 1, 2Wiki, LER − Title only, EM** | 95% | +0.0020 [−0.0140, +0.0180] | +0.0000 [−0.0160, +0.0160] | sign only, includes 0 |

**Effect on the manuscript:**
- Contrast 16 falsifies the statement that the HotpotQA and 2WikiMultihopQA whole-pool differences remain uncertain.
  In the supplement, the "upper endpoint exactly 0.0000" sentence must change.
- Contrasts 1–2 and 3–4 affect the reader-control and whole-pool sentences.
- Replacement wording is in `alias_sensitivity_v1_variantB_main/VARIANT_B_MAIN_RESULTS.md` and
  `alias_sensitivity_v1_variantB_supplement/supp_text_and_status_changes.csv`.
- r2's precise statement is unchanged and still holds: the main aggregate F1 comparisons and all 24 adjusted S17
  conclusions keep sign and zero exclusion.

## The common-reader study (CR-v1), completed since r2
CR-v1 was rescored under B and D as a recorded post-freeze scoring update
(`common_reader_v1_alias_scoring/SCORING_UPDATE.md`). It is a separate study and is not counted in the 17 of 972.
- **Accuracy contrasts:** none of the 144 changes sign, zero exclusion or decision.
- **Per-execution contrasts:** one of 216 changes. Run c101_e2, LER − Top-8 EM, now has a 97.5% lower bound of
  exactly 0.

## Files
- **Audit:** `audit_uncovered_contrasts.py`, `uncovered_contrasts_audit.csv` (the 181 intervals, before and after) and
  `uncovered_contrasts_summary.json`, all in `alias_sensitivity_v1_variantB_main/`.
- **Contrasts compared in r2:** the 791 are in `alias_sensitivity_v1/outputs/summary/contrast_changes.csv`.
