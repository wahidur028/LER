# Supplement-wide alias-inclusive (variant B) replacements

**Target:** `LER_supplementary_oct-26.tex` (26 October 2026). Line numbers refer to this file; its sha256 is in
`supp_export_record.json`.

**Variants:**
- **B:** the primary normaliser with the official 2WikiMultihopQA aliases and demonyms.
- **D:** the same references with the alternative normaliser. It applies where a cell is an alternative-scorer value.
- **A:** the single-answer scoring still printed in most of the supplement.

CPU only; nothing was edited in the supplement.

## 1. Result

| Status | Numbers | Meaning |
|---|---|---|
| **Replace** (`supp_replacements.csv`) | **967** | Printed value = A, and B differs at the printed precision. The replacement is B at that precision and sign style |
| Already B (`supp_already_B.csv`) | 40 | Already replaced in the Oct-26 file: 36 in `tab:v2-overall`, 2 in `tab:v2-class-outcomes`, 2 in `tab:ranking-three-cohort`. Confirmed equal to B |
| Unchanged | 1,444 | A = B at the printed precision. This includes all HotpotQA and MuSiQue cells, and contrasts whose arms change equally |
| Scoring-independent | 974 | Tokens, calls, time, memory, abstention, admission and selection counts, taxonomy shares |
| Design constants | 121 | Sample sizes, seeds, confidence levels, configuration values |
| Small integers not scored | 435 | Row or column labels (cohort numbers, k, K, c) and similar |
| **Historical, keep original scoring** (`supp_historical_retained.csv`) | **1,662** in 65 locations | See section 3 |
| Unresolved | **0** | |

- **Replacements by location:** the 967 replacements span 56 tables and text passages. They include every passage-faithful
  results table that depends on answer scoring:
  - the v2 datasets, contrasts, admissions, class-outcome, filter, cost-total and marginal tables;
  - the whole-pool per-dataset table;
  - the ranking and ablation tables, factorial-by-dataset, question types, budget sweep, adapted baselines, Qwen, open
    retrieval and the judge matrix;
  - all four-policy tables, question-type sensitivity, the uniform-context tables, the conditional-expansion tables,
    the aggregate cost table, and all S17 penalty tables;
  - the corresponding text.
- **Partial conversion:** only `tab:v2-overall` is already converted, so the Oct-26 supplement currently mixes A and B.

## 2. Validation
- **Every replacement has its A side checked:** the stored A value, rounded to the printed precision, reproduces the
  number printed in the supplement. The B value comes from the same field of the alias-rescored output.
  - The A outputs are the archived alias-sensitivity reproduction (`alias_sensitivity_v1/outputs/existing`, verified
    byte-for-byte against the originals).
  - The B outputs are `alias_sensitivity_v1/outputs/aliases`.
- **Basis of the 967:**
  - **306 explicit** (`supp_overrides.py`): sums, ratios, ranges and differences in text, plus per-cell mappings for
    tables where several records share an A value. Of 431 explicit mappings, all were applied and none failed its A
    check.
  - **521 unique:** every stored field with the printed A value has the same B, so the choice of field cannot matter.
  - **140 structural:** the selected field agrees with its row's record and its column's field. A 15-item sample was
    reviewed and was correct.
- **Manual review:**
  - Every weakly supported or selection-dependent match (116) was reviewed.
  - Coincidental matches were overruled: Bonferroni levels, completion counts, request counts and resource percentages
    are fixed as constants or scoring-independent.
  - Tables with tied A values (context study, four-policy contrast families) were remapped cell by cell.
- **Consistency:** the ranking-table replacements for cohorts 2–3 use the values verified from raw records for `tab:ablation`, whose 69 cells were all checked.
  The whole-pool, admission and class totals agree with the verified main-text values (`../alias_sensitivity_v1_variantB_main/`).

## 3. Historical audit figures: keep their original scoring
Historical figures document executions as they were recorded and scored. They are **not** replaced:
- tables whose label contains `-hist`;
- every `Historical …` subsection or subsubsection;
- the historical development-phase section.

That is 1,662 numbers in 65 locations, listed in `supp_historical_retained.csv`. An alias rescoring of the 79
historical headline values exists (`alias_sensitivity_v1`, E8) for reference only.

## 4. Status words and text that change (`supp_text_and_status_changes.csv`)
1. **L737, `tab:v2-contrasts` (unfavourable to LER):** cohort-1 L − W project EM goes from −0.0093 [−0.0187, +0.0000]
   to −0.0100 [−0.0193, −0.0007]. Whole-pool rereading's EM advantage is now supported in every cohort.
2. **L763 and L769–772 (unfavourable):** cohort-1 2WikiMultihopQA L − W F1 goes from −0.0149 [−0.0300, 0.0000] to
   −0.0170 [−0.0330, −0.0020]. The sentence "cohort~1 2WikiMultihopQA has upper endpoint exactly 0.0000" must change;
   wording is in the CSV.
3. **L1310, `tab:abldeltas` (unfavourable):** "k = 4, no retry … excl. 0" becomes +0.0277 [−0.0008, +0.0579]
   **incl. 0**.
4. **L3188–3189:** among the K=8 commitment changes, "four other answers gain F1" becomes three, and "one other loses
   F1" becomes two.
5. **L5028, `tab:penalty-excluded`:** LER − Title only at c = 2 changes sign within an interval that includes zero. No
   decision changes.

All other interval statements keep their status. These include the retained-2Wiki and paired top-8 "all three
intervals include zero" statements and the four-policy adjusted-interval statements.
- The paired uniform top-8 contrast becomes −0.0059 [−0.0392, +0.0270] and still includes zero.
- Text that still quotes the main paper's earlier 7.84% (L2733, L2741) is replaced by 7.75% in the replacement list.

## 5. Files

| File | Contents |
|---|---|
| `supp_replacements.csv` | line, location, printed A, replacement B, unrounded A/B, basis, source field, line text |
| `supp_values.csv` | All 5,643 printed numbers with their status |
| `supp_summary_by_location.csv` | Status counts per location |
| `supp_index.py`, `supp_classify.py`, `supp_overrides.py`, `supp_export.py` | Audit code; rerun with `python supp_classify.py && python supp_export.py` (about 30 s) |
| `supp_export_record.json` | Counts and sha256 of every file here |
