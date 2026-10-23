# 2WikiMultihopQA alias sensitivity of the completed LER results: report revision r2 (post hoc)

**r2, 23 October 2026.** This revises `alias_sensitivity_v1/LER_2WIKI_ALIAS_SENSITIVITY_REPORT.md` (r1).

**Changes from r1:**
- r1's broad sentence "no primary or adjusted conclusion changes" is replaced by the precise statement in section 0.
  Two of the changed secondary results are at adjusted interval levels, so r1's wording was too broad.
- Variant D is described exactly.
- The r2 verification is recorded.

No number changes from r1. The analysis is CPU-only and post hoc. Original predictions, scores, protocols and the r1
archive are unchanged, as checked in section 2.

## 0. What the sensitivity shows

**Variants:**

| | Normaliser | 2Wiki references |
|---|---|---|
| A | primary (project) | original `answer` only; the reported results |
| B | primary | `answer` + official aliases and demonyms |
| C | alternative (SQuAD/HotpotQA-style) | original `answer` only |
| D | alternative | `answer` + official aliases and demonyms |

- HotpotQA and MuSiQue references are identical across variants.
- **What D is, exactly:** D reproduces the answer EM and F1 of the authors' `2wikimultihop_evaluate_v1.1.py` for
  2WikiMultihopQA. The reference sets and normaliser are the same, and the two agree on all 6,635 non-abstained
  saved predictions. Our abstentions are scored zero.
- **What D is not:** it is not the complete official evaluation. The supporting-fact, evidence and joint metrics are
  not computed, and the official script would score the literal abstention string.

**Unchanged conclusions.** These keep their sign and whether their interval excludes zero, under both A→B and C→D:
- **Main answer recovery:** LER − RAG baseline and LER − whole-pool rereading, end-to-end F1, in each of the three
  cohorts (95% intervals).
- **Four-policy matched selection:**
  - the three aggregate F1 contrasts, LER minus Append two, Append four and Title only (Family A, 98.33%);
  - the nine cohort-specific F1 contrasts (Family B, 99.44%).
- **Bridge-comparison exclusion:** the three aggregate F1 contrasts (98.33%).
- **Confirmation and controls:**
  - block-averaged LER − Append two F1 in cohorts 2 and 3 (97.5%);
  - the cohort-1 conditional top-8 control, LER − Append four F1 (95%).
- **Supplement S17:** all 24 penalty contrasts at 99.7917%, under each of A, B, C and D.
- **External and transfer F1 comparisons** (95%):
  - ours minus THOR, Adaptive-RAG, IRCoT and Search-o1;
  - Qwen second reader;
  - open retrieval at P = 20 and P = 50.

**Secondary results that change.** All are retained in section 3. Two of them are at adjusted levels:
1. The exploratory control-versus-control Append four − Title only aggregate EM, at 98.33%.
2. The cohort-2 block-3 LER − Title only trigger F1, at 97.5%.

The others are unadjusted 95% intervals, or sign changes inside intervals that include zero.

**Numbers that move although no aggregate F1 conclusion changes:**

| Figure | Before | After |
|---|---|---|
| Relative F1 gain over the RAG baseline | 24.5% | 24.3% |
| Relative EM gain over the RAG baseline | 26.6% | 26.1% |
| Relative gain over Append two | 7.84% | 7.75% |
| Whole-pool gain retention | 89.9% | 89.8% |
| Bridge-comparison share of the Append four gain | 70.6% | 68.3% |

- All score levels rise: 2Wiki F1 by about 0.02–0.03, and end-to-end macro F1 by up to about 0.009.
- Also changed: the S17 counts and P2 figures, the 2Wiki question-type rows, and the open-retrieval P = 50 outcome
  counts.

**Unfavourable or neutral changes:**
- Cohort-1 whole-pool EM advantage over LER becomes significant: −0.0093 [−0.0187, +0.0000] → −0.0100 [−0.0193,
  −0.0007].
- The ablation's "LER k = 2 over k = 4 without retry" loses its interval: +0.0288 [+0.0006, +0.0586] → +0.0277
  [−0.0008, +0.0579].
- Ours minus Search-o1 moves from −0.0040 to −0.0107, still not established.
- The S17 excluded-sample LER − Title only at c = 2 turns negative within zero: +0.0004 → −0.0022.

## 1. References and mapping
- **Source:** `Alab-NII/2wikimultihop`, README "Update on December 8, 2020". Dataset `data_ids.zip`, linked from
  Dropbox, which the server cannot reach, so the user supplied the copy. Copy used: SHA-256 `664013d3…`,
  CRC-verified.
  - `dev.json`: 12,576 records, `21b0a6ff…`.
  - `id_aliases.json`: 203,297 entries, `f08ffcb6…`.
  - Evaluator: v1.1, commit `209e761834d1`, `7c09ee2e…`.
  - Licence: Apache-2.0 (see `third_party/`).
- **Join:** exact `_id`, with exact question and answer, for 1,500 of 1,500 frozen 2Wiki questions. There are no
  failures or discrepancies.

| Class | Questions |
|---|---|
| With extra references | 855 (3,037 strings) |
| No extra references: aliases only repeat the answer | 409 |
| No extra references: `answer_id` not in the alias file | 236 |

## 2. Validation

| Check | Result |
|---|---|
| Reproduction gate (r1): archived code paths with existing references | Every archived score value reproduced; non-byte-identical files differ only by ≤1.1 × 10⁻¹⁶ float noise, JSON key order or recorded shadow paths |
| Scorer identity (r1, re-run in r2) | D's 2Wiki EM/F1 equal the evaluator's `update_answer` on 6,635 of 6,635 predictions; 0 synthetic mismatches |
| Harness correction (r1) | `score_v2.py` and `av0_rescore.py` now run in module mode, so the alias patch reaches their scorer classes; both re-verified against the archive before their alias rerun |
| r2: archive integrity | 363 of 363 archive files match their manifest |
| r2: originals | 1,180 of 1,180 original files (results, shared scoring code, frozen question files, all saved predictions) unchanged |
| r2: summaries | All 7 summary tables regenerate byte-identically from the archived outputs |
| r2: reference map | All 3 mapping files rebuild byte-identically from `data_ids.zip` |
| r2: historical AV0 | The two `historical_av0` comparison files, which the r1 manifest does not list, equal their E8 run outputs; the existing-reference file equals the original `AV0/AV0_SCORE_COMPARISON.csv` |
| r2: hashes | Scorer, harness, evaluator, map, dataset-member, specification, summary-table and historical AV0 hashes in `verification/hashes.json` |

## 3. Every result whose sign or zero-exclusion status changes (15 of 791 contrasts)

| Result | Level | Before | After | Direction |
|---|---|---|---|---|
| Main, cohort 1, LER − whole pool EM (both normalisers) | 95% | −0.0093 [−0.0187, +0.0000] | −0.0100 [−0.0193, −0.0007] | against LER |
| Ablation, LER k = 2 − k = 4 no retry, trigger F1 (two mirrored rows) | 95% | +0.0288 [+0.0006, +0.0586] | +0.0277 [−0.0008, +0.0579] | LER advantage lost |
| Four-policy exploratory, Append four − Title only, aggregate F1 | 95% | +0.0070 [+0.0004, +0.0134] | +0.0066 [−0.0000, +0.0131] | control vs control |
| Same, aggregate EM | **98.33%** | +0.0080 [+0.0000, +0.0158] | +0.0073 [−0.0007, +0.0151] | control vs control |
| Same, cohort 2 EM | 95% | +0.0120 [+0.0007, +0.0233] | +0.0113 [+0.0000, +0.0227] | control vs control |
| Confirmation, cohort 2 block 3, LER − Title only, trigger F1 | **97.5%** | +0.0446 [−0.0000, +0.0891] | +0.0449 [+0.0004, +0.0895] | for LER |
| Exclusion, cohort 2, LER − Title only, EM | 95% | +0.0090 [+0.0007, +0.0173] | +0.0081 [−0.0003, +0.0166] | LER advantage lost |
| Exclusion, cohort 3, LER − Append four, alternative F1 | 95% | +0.0099 [−0.0004, +0.0205] | +0.0107 [+0.0004, +0.0214] | for LER |
| Exclusion, 2Wiki only, LER − Title only, EM | 95% | +0.0018 | −0.0008 | sign only, includes 0 |
| S17 excluded, LER − Title only, c = 2 (both normalisers, both levels) | 95% and 99.79% | +0.0004 | −0.0022 | sign only, includes 0 |

## 4. Results tables
The figures are unchanged from r1. See r1, section 3, and `alias_sensitivity_v1/outputs/summary/`:

| File | Contents |
|---|---|
| `main_recovery.csv` | Main recovery per cohort and mean, with relative gains and retention |
| `four_policy_levels.csv` | Four-policy levels |
| `trigger_outcomes.csv` | Exact / partial / zero / abstained, before and after |
| `s17_variants.csv` | All 24 S17 contrasts for A, B, C and D |
| `contrast_changes.csv` | All 791 contrasts, before and after |
| `changed_predictions.csv` | Old and new EM/F1 and category for every changed prediction; predictions are unchanged |

## 5. Recommended manuscript corrections (not applied; the author edits the .tex files)
1. **Metrics:** state the scoring rule. For MuSiQue, EM and F1 each take the maximum over the answer and its aliases.
   HotpotQA and 2WikiMultihopQA are scored against the single answer field.
2. **Sensitivity sentence:** "A post hoc rescoring with the official 2WikiMultihopQA aliases and demonyms leaves the
   main aggregate F1 comparisons and all 24 adjusted error-penalty conclusions unchanged in direction and zero
   exclusion. The relative F1 gain over the RAG baseline is 24.3% (24.5% primary), the gain over Append two is 7.75%
   (7.84%), and LER retains 89.8% (89.9%) of the whole-pool gain. Changed secondary results are listed in the
   supplement."
   - The variant-D numbers should be called "the answer metrics of the official 2WikiMultihopQA script", not "the
     official evaluation".
3. **Ablation table:** mark "k = 4, no retry … excl. 0" as not robust to alias scoring.
4. **LER − whole-pool table:** note that cohort 1 EM becomes significant with aliases.
5. **Search-o1 sentence:** add −0.0107 [−0.0573, +0.0359] with aliases.
6. **S17:** footnote that the 24 adjusted conclusions are unchanged, and that the excluded-sample c = 2 Title-only
   estimate changes sign within zero.

## 6. Remaining
- The common-reader study (CR-v1) is excluded. Apply this sensitivity to its predictions only after all nine
  executions and its frozen primary analysis finish.
- The complete official 2Wiki evaluation (supporting facts, evidence, joint metrics) is out of scope.
- The `data_ids.zip` copy is user-supplied, and the authors publish no checksum.
- Historical supplement tables beyond the 79 historical headline values were not checked table by table.
