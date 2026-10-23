# 2WikiMultihopQA alias sensitivity of the completed LER results (post hoc)

23 October 2026. This is a post hoc sensitivity analysis on CPU only, with no inference. The specification was
saved and hashed before any new score was computed. Saved predictions, original scores, scripts and frozen
protocols are unchanged: all 1,180 original files have identical hashes before and after. The running common-reader
study (CR-v1) is excluded until it completes, and DCR stays stopped.

## Plain-English answers

**What changed?**
- Recognising the authors' official alternative names for 2WikiMultihopQA answers changes 1,828 score records.
  Each record is one scoring step, question, prediction and scorer. Together they cover 129 distinct answers to
  115 distinct 2Wiki questions.
- Every change raises a score; none lowers one. Frequent cases: "American" now matches a demonym of the answer
  entity, and "Yale University" or "Philip V of Spain" now earn EM 1.
- Score levels rise. The 2Wiki dataset F1 rises by about 0.02–0.03 for every policy, and the end-to-end macro F1 by
  up to about 0.009 (0.002–0.003 in open retrieval).
- Most changed answers are initial answers shared by every policy, so they cancel in paired comparisons. Paired
  gains therefore move by at most about 0.0035, apart from two small exploratory comparisons on 300 questions:

| Comparison | Before | After |
|---|---|---|
| Ours minus Search-o1 | −0.0040 | −0.0107 |
| LER minus uniform top-8, context study | −0.0098 | −0.0059 |

**Which manuscript conclusions remain supported?** All primary conclusions. Every primary or adjusted interval keeps
its sign and its zero-exclusion status:
- LER over the RAG baseline in every cohort.
- Whole-pool rereading more accurate than LER in F1 in every cohort.
- LER over Append two and Title only, in aggregate and in every cohort.
- LER over Append four in aggregate and in cohort 3 only.
- The confirmation on cohorts 2 and 3, and the conditional top-8 control.
- The bridge-comparison exclusion conclusions, and all 24 S17 adjusted conclusions.
- The external-baseline conclusions: THOR and Adaptive-RAG positive; IRCoT and Search-o1 not established.
- The transfer gains: the Qwen second reader and open retrieval.

The headline relative gains change only in the first decimal:

| Figure | Before | After |
|---|---|---|
| Relative F1 gain over the RAG baseline | 24.5% | 24.3% |
| Relative EM gain over the RAG baseline | 26.6% | 26.1% |
| Four-policy relative gain over Append two | 7.84% | 7.75% |
| Whole-pool gain retention | 89.9% | 89.8% |

**Which claims need revision?**
- **No reported number is wrong under the scoring rule actually used,** which is the single 2Wiki answer field.
  But the manuscript must state that rule, and it should report this sensitivity.
- **Ablation claim:** the supplement's "k = 4, no retry +0.0288 [+0.0006, +0.0586], excl. 0" does not survive. With
  aliases the interval is [−0.0008, +0.0579].
- **Whole-pool EM in cohort 1:** this becomes significant, −0.0100 [−0.0193, −0.0007], against LER. This makes the
  existing "whole-pool rereading is more accurate" finding slightly stronger.
- **2Wiki-specific values that would change if quoted under alias scoring:**
  - the 2Wiki dataset rows;
  - the 2Wiki question-type rows;
  - the S17 counts and P2 figures;
  - the bridge-comparison gain share for Append four, 70.6% → 68.3%;
  - open-retrieval P = 50 outcome counts, 60/31/25 → 63/28/25;
  - the historical levels.

  Primary values can stay as they are if the scoring rule is stated, with the alias values given as sensitivity.

**What remains unresolved?**
- CR-v1 is excluded until its nine executions and frozen analysis finish.
- Only the answer task of the official evaluation is reproduced. The supporting-fact, evidence and joint metrics
  are not computed. Abstentions score 0 here, whereas the authors' script would score the literal string.
- The alias file is a user-supplied copy of the Dropbox release, because the server cannot reach Dropbox. The
  authors publish no checksum to verify it against.
- Some historical supplement tables (historical judge, open-retrieval and Qwen details) were checked only through
  the historical headline-value set, not table by table.

## 1. References and mapping
- **Source:**
  - Repository: `https://github.com/Alab-NII/2wikimultihop`. README "Update on December 8, 2020", line 22.
  - Dataset: `data_ids.zip` (Dropbox link in that README). The server could not connect (curl error 28, connection
    timed out after 60 s, three attempts), so the user downloaded it.
  - Copy used: SHA-256 `664013d34f169ed5223aedde0c8f013ac6be9568426966319240f722867c5b2d`, CRC-verified. Members
    are dated 2020-12-08/09:
    - `data_ids/dev.json`: 12,576 records, SHA-256 `21b0a6ff…`;
    - `data_ids/id_aliases.json`: 203,297 entries, SHA-256 `f08ffcb6…`.
  - Evaluator: `2wikimultihop_evaluate_v1.1.py`, commit `209e761834d1` (2020-12-08), SHA-256 `7c09ee2e…`.
- **Join:** exact `_id` join of all 1,500 frozen 2Wiki questions; the E1 and E4 subsets are inside them. Status
  **PASS**:
  - 1,500 of 1,500 have identical question text and identical original answer.
  - There are no join failures, duplicates, discrepancies, or missing `answer_id` values.
- **Coverage:**

| Class | Questions |
|---|---|
| Matched, with extra references | 855 (3,037 strings; 247 use demonyms) |
| Matched, no extra references: aliases only repeat the answer | 409 |
| Matched, no extra references: `answer_id` not in the alias file | 236 |

- **Reference rule:** {original `answer`} plus every alias and demonym of its `answer_id`, exactly as the evaluator
  builds `gold_answers`. HotpotQA and MuSiQue are unchanged.

## 2. Validation
1. **Reproduction gate (A and C), PASS.** The archived code paths were rerun with the existing references. They
   reproduce every archived score value:
   - 41 of 45 main steps, plus every historical output, byte for byte;
   - S17 variant A: 18 of 18 files;
   - exclusion variant A: 6 of 7 files; the seventh differs only in `script_sha256`.

   The other four steps differ only by float summation noise (at most 1.1 × 10⁻¹⁶), JSON key order, or recorded
   shadow paths. Details are in `REPRODUCTION_NOTE.md`.
2. **Scorer identity, PASS.** Variant D's 2Wiki EM and F1 equal the evaluator's `update_answer` on the same
   reference sets. That held for all 6,635 non-abstained saved 2Wiki predictions, with both the existing and the
   alias references, and for 10 synthetic multi-reference cases. So D is the authors' **answer metric**, with
   abstentions scored 0. The full official evaluation is not claimed.
3. **Harness defect, found and corrected before interpretation.** In the first alias run, two steps did not apply
   the aliases: main recovery (`score_v2.py`) and the historical headline values (`av0_rescore.py`). Each ran as a
   script and defined its own unpatched class. The change log exposed it: those steps had zero changes, while the
   same answers changed elsewhere.

   Both now run in module mode. Rerun with the existing references, they reproduced the archive byte for byte, and
   then they were rerun with the aliases. Every reported number comes from the corrected run.
4. **Integrity:** all 1,180 original files, including every prediction file, have identical hashes before and
   after.

## 3. Results (A = primary scorer, existing references; B = primary + aliases; C/D = alternative scorer)
**Main answer recovery, mean over cohorts 101–103:**

| | A | B | C | D |
|---|---|---|---|---|
| RAG baseline F1 / LER F1 / whole pool F1 | 0.5033 / 0.6268 / 0.6406 | 0.5114 / 0.6357 / 0.6499 | 0.4995 / 0.6219 / 0.6356 | 0.5078 / 0.6311 / 0.6451 |
| LER gain F1 (relative) | +0.1235 (24.53%) | +0.1243 (24.30%) | +0.1224 (24.51%) | +0.1233 (24.27%) |
| LER gain EM (relative) | +0.1102 (26.57%) | +0.1113 (26.07%) | +0.1102 (26.60%) | +0.1113 (26.09%) |
| Whole-pool gain retention | 89.88% | 89.77% | 89.94% | 89.79% |

**Per cohort, primary scorer (A → B):**
- LER − RAG baseline: 0.1121 → 0.1124, 0.1253 → 0.1257, 0.1330 → 0.1348. All intervals stay far above 0.
- LER − whole pool, F1: −0.0123 → −0.0130, −0.0175 → −0.0179, −0.0119 → −0.0116. All stay significantly negative.
- LER − whole pool, EM: in cohort 1, −0.0093 [−0.0187, +0.0000] → −0.0100 [−0.0193, −0.0007], **now significant**.
  Cohorts 2 and 3 were already significant.
- 2Wiki F1, mean over cohorts:

| Policy | Before | After |
|---|---|---|
| RAG baseline | 0.4850 | 0.5094 |
| LER | 0.7074 | 0.7342 |
| Whole pool | 0.7176 | 0.7453 |

  The 2Wiki gain moves from +0.2224 to +0.2248.
- New-answer outcomes, exact/partial/zero, shift by 1–3 per arm and cohort. For example, LER in cohort 103 goes from
  177/38/24 to 180/37/22.

**Four-policy selection (adjusted 98.33% intervals, A → B):**

| Contrast | Before | After |
|---|---|---|
| LER − Append two | +0.0454 [+0.0363, +0.0544], 7.84% | +0.0455 [+0.0365, +0.0545], 7.75% |
| LER − Append four | +0.0088 [+0.0015, +0.0162], 1.43% | +0.0091 [+0.0018, +0.0165], 1.46% |
| LER − Title only | +0.0158 [+0.0096, +0.0222], 2.60% | +0.0157 [+0.0095, +0.0221], 2.55% |

- EM relative gain over Append two: 8.79% → 8.55%.
- None of the nine cohort-specific 99.44% intervals changes status. LER − Append four still includes zero in
  cohorts 1 and 2.
- Mean F1: every policy rises by about 0.009. LER goes from 0.6243 to 0.6332, and Append two from 0.5789 to 0.5876.
- Repair outcomes, exact/partial/zero, summed over cohorts:

| Policy | Before | After |
|---|---|---|
| LER | 485/99/62 | 489/98/59 |
| Append two | 295/72/51 | 299/71/48 |
| Append four | 453/83/67 | 457/80/66 |
| Title only | 417/90/46 | 424/85/44 |

**Bridge-comparison exclusion, F1 (A → B):**

| Contrast | Before | After |
|---|---|---|
| LER − Append two | +0.0222 [+0.0159, +0.0286] | +0.0224 [+0.0161, +0.0288] |
| LER − Append four | +0.0037 [−0.0018, +0.0093] | +0.0041 [−0.0014, +0.0097] |
| LER − Title only | +0.0118 [+0.0069, +0.0167] | +0.0117 [+0.0068, +0.0167] |

Every 98.33% conclusion is unchanged. The excluded questions' share of the original gain:

| Contrast | Before | After |
|---|---|---|
| LER − Append two | 56.8% | 56.6% |
| LER − Append four | 70.6% | 68.3% |
| LER − Title only | 26.7% | 26.8% |

**S17:**
- All 24 adjusted (99.79%) conclusions are identical under A, B, C and D.
- The full-sample contrasts against Append two and Append four are unchanged. Against the baseline they rise (c = 2:
  +0.0362 → +0.0389), and against Title only they fall (c = 2: +0.0040 → +0.0020).
- After exclusion, LER − Title only at c = 2 changes sign within an interval that includes zero: +0.0004 → −0.0022.
- Counts under B:
  - baseline exact / non-exact: 1,867/1,171 → 1,922/1,116;
  - LER new exact: 485 → 489;
  - LER exact/answered: 63.84% → 65.45%;
  - P2 drops 39 exact and 15 non-exact (before: 37/17);
  - LER new-answer exact rate: 485/646 (75.08%) → 489/646 (75.70%) under P1, and 448/592 (75.68%) → 450/592
    (76.01%) under P2;
  - LER F1 0.6243 → 0.6149 becomes 0.6332 → 0.6236.
- The full coverage and P2 tables for all policies and variants are in `summary/s17_variants.csv` and
  `outputs/tables_*/s17_results/`.

**Question types, main recovery:** 2Wiki compositional F1 rises the most:

| Policy | Before | After |
|---|---|---|
| RAG baseline | 0.4128 | 0.4660 |
| LER | 0.5239 | 0.5804 |
| Whole pool | 0.5249 | 0.5831 |

Inference and comparison questions rise slightly; bridge-comparison questions are unchanged. Exact counts in the
question-type table shift by 2–4, for example LER compositional 57 → 60.

**External baselines on 300 questions (95% intervals):**

| Comparison | Before | After |
|---|---|---|
| Ours − THOR | +0.0639 [+0.0157, +0.1138] | +0.0612 [+0.0130, +0.1110] |
| Ours − Adaptive-RAG | +0.0323 | +0.0323 |
| Ours − IRCoT | +0.0116 | +0.0114 (not significant) |
| Ours − Search-o1 | −0.0040 [−0.0499, +0.0418] | −0.0107 [−0.0573, +0.0359] (not significant) |

**Transfer and controls:**

| Result | Before | After |
|---|---|---|
| Qwen second reader | +0.1100 | +0.1112 |
| Open retrieval, P = 20 | +0.0347 | +0.0347 |
| Open retrieval, P = 50 | +0.0529 | +0.0538; new answers 60/31/25 → 63/28/25 |
| Conditional top-8 control | +0.0145 | +0.0145 |
| Confirmation, cohort 2 | +0.0482 | +0.0482 |
| Confirmation, cohort 3 | +0.0527 | +0.0528 |
| Context study, LER − uniform top-8 | −0.0098 | −0.0059 (not significant) |
| Context study, 2Wiki-only | +0.0063 | +0.0180 (not significant) |

- In the judge tables, one cohort-1 admission moves from partial to exact.

**Historical (LER-v1) results:**
- The 79 historical headline values: 65 change.
  - Gains move by at most 0.0010; for example, main gains move from +0.1036, +0.1228 and +0.1262 by under 0.001.
  - Levels move by at most 0.0103 macro and 0.031 on 2Wiki.
- The historical four-arm contrasts are unchanged.

## 4. Every change in a contrast's zero-exclusion status or sign (15 of 791 contrasts)

| Result | Interval | Before | After | Direction |
|---|---|---|---|---|
| Main, cohort 1, LER − whole pool EM (both scorers) | 95% | −0.0093 [−0.0187, +0.0000] | −0.0100 [−0.0193, −0.0007] | against LER (now significant) |
| Ablation, LER k = 2 − k = 4 no retry, trigger F1 (reported twice, as LER − arm and arm − LER) | 95% | +0.0288 [+0.0006, +0.0586] | +0.0277 [−0.0008, +0.0579] | LER advantage lost |
| Four-policy, exploratory: Append four − Title only, aggregate F1 | 95% | +0.0070 [+0.0004, +0.0134] | +0.0066 [−0.0000, +0.0131] | control-versus-control |
| Same contrast, aggregate EM | 98.33% | +0.0080 [+0.0000, +0.0158] | +0.0073 [−0.0007, +0.0151] | control-versus-control |
| Same contrast, cohort 2 EM | 95% | +0.0120 [+0.0007, +0.0233] | +0.0113 [+0.0000, +0.0227] | control-versus-control |
| Confirmation, cohort 2 block 3, LER − Title only, trigger F1 | 97.5% | +0.0446 [−0.0000, +0.0891] | +0.0449 [+0.0004, +0.0895] | for LER |
| Exclusion, cohort 2, LER − Title only, EM | 95% | +0.0090 [+0.0007, +0.0173] | +0.0081 [−0.0003, +0.0166] | LER advantage lost |
| Exclusion, cohort 3, LER − Append four, alternative-scorer F1 | 95% | +0.0099 [−0.0004, +0.0205] | +0.0107 [+0.0004, +0.0214] | for LER |
| Exclusion, 2Wiki only, LER − Title only, EM | 95% | +0.0018 | −0.0008 | sign only; includes 0 |
| S17, excluded, LER − Title only, c = 2 (both scorers, both levels) | 95% and 99.79% | +0.0004 | −0.0022 | sign only; includes 0 |

None of these is a primary or adjusted LER contrast in the main text.

## 5. Recommended manuscript corrections (not applied)
1. **Metrics** (main text and supplement): state the scoring rule. For MuSiQue, EM and F1 each take the maximum over
   the answer and its aliases. HotpotQA and 2WikiMultihopQA are scored against the single answer field.
2. **New sensitivity sentence** (supplement, with one line in the main text): "A post hoc rescoring with the
   official 2WikiMultihopQA aliases and demonyms (answer task of `2wikimultihop_evaluate_v1.1`; 855 of 1,500 2Wiki
   questions gain alternative names) raises scores but changes no primary or adjusted conclusion. The relative
   F1 gain over the RAG baseline is 24.3% (24.5% primary), the gain over Append two is 7.75% (7.84%), and LER retains
   89.8% (89.9%) of the whole-pool gain."
3. **Supplement ablation table:** the "k = 4, no retry … excl. 0" entry needs the note "not robust to 2Wiki alias
   scoring (95% interval [−0.0008, +0.0579])". Main-text wording claiming that LER beats both no-retry variants
   should stay descriptive for k = 4.
4. **Supplement, LER − whole-pool table:** note that cohort 1 EM becomes −0.0100 [−0.0193, −0.0007] with aliases.
   Whole-pool rereading is then more accurate on EM in all three cohorts.
5. **Search-o1 sentence:** add that with aliases the difference is −0.0107 [−0.0573, +0.0359], so it is still not
   established.
6. **S17:** a footnote saying that all 24 adjusted conclusions are unchanged with aliases, and that the
   excluded-sample c = 2 Title-only estimate changes sign within zero, from +0.0004 to −0.0022.

## 6. Files
- **Server:** `RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1/`:
  - `SPEC.md` and `SPEC.sha256`;
  - `mapping/` (`reference_mapping.csv`, `alias_refs.json`, `join_report.json`);
  - `code/`, which holds every script and `derived/EDITS.md`;
  - `outputs/existing`, `outputs/aliases` and `outputs/tables_A`–`tables_D`;
  - `outputs/summary/`: `contrast_changes.csv` (all 791 contrasts), `main_recovery.csv`, `four_policy_levels.csv`,
    `trigger_outcomes.csv`, `s17_variants.csv`, `changed_predictions.csv` (old and new EM/F1 and category moves),
    `summary.json`;
  - `outputs/REPRODUCTION_NOTE.md`, `reproduction_check.json` and `validation_evaluator_*.json`;
  - `originals_before.sha256`, `originals_after.sha256` and `outputs_manifest.sha256`.
- **GPT_Feedback:** this report and `LER_2WIKI_ALIAS_SENSITIVITY_package.zip`. The package holds the
  specification, mapping, code, validation, summary tables, historical comparison tables and hashes.
