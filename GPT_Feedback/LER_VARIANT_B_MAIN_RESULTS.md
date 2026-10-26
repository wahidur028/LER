# Main-manuscript results under variant B (post hoc 2WikiMultihopQA alias scoring)

23 October 2026. CPU only. No new inference, and no prediction changed. Server folder:
`RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1_variantB_main/`; file names below are relative to it.
- **Variant B:** the primary (project) normaliser, with each 2WikiMultihopQA reference list extended by the official
  aliases and demonyms (`id_aliases.json`, joined on `answer_id`). HotpotQA and MuSiQue references are unchanged.
- **Variant A:** the manuscript as printed (`LER_manuscript_oct-21_V3.tex`).

The original results, archives and manuscript are unchanged. This folder only supplies replacement values.

## 1. Deliverables

| File | Contents |
|---|---|
| `variant_B_main_values.csv` | All 596 numeric items in the main manuscript, as described below |
| `variant_B_tables.md` | The same values as readable A → B grids, one per table or text line, plus bold/underline mark changes |
| `variant_B_text_claims.csv` | 27 interval, sign and ranking statements in the text, evaluated under A and B with their intervals |
| `mark_changes.csv` | Bold/underline marks that change under B (none) |
| `tab_ablation_B/tab_ablation_B.tex` | **Complete LaTeX replacement for Table `tab:ablation`** |
| `tab_ablation_B/tab_ablation_B_values.csv`, `tab_ablation_B/verification.json` | Cell-by-cell verification of that table |
| `uncovered_contrasts_audit.csv`, `uncovered_contrasts_summary.json` | Erratum audit to r2 (section 6) |
| `build_record.json` | Counts, failures (none) and SHA-256 of every input read |

Each row of `variant_B_main_values.csv` holds:
- the table label or text line, the row and the column;
- the printed (A) value, the unrounded A recomputation, and whether it reproduces the print;
- the unrounded B value and B at print precision;
- whether the value depends on answer references, and its source file and key.

The table covers 15 tables' worth of locations plus the text: abstract, introduction, results, discussion, limitations
and conclusion.

## 2. Validation
- **Mapping check.** Each A value is recomputed from the archived A outputs by the same code that produces B.
  - **498 of 498** printed values that can be recomputed reproduce the manuscript at its printed precision.
  - The mapping from manuscript cell to source is therefore verified for every value.
- **Three printed percentages were computed from rounded table entries:**
  - L1567: 6.96%; the unrounded value is 6.97%.
  - L1570: 7.46%; unrounded 7.45%.
  - L1571: 6.13%; unrounded 6.12%.

  This is a small A-side discrepancy, flagged in the CSV. Each printed value equals the ratio of the rounded entries. The
  B values are computed from unrounded numbers.
- **Scoring-independent values** (tokens, generations, calls, time, admissions, abstention counts, taxonomy, completion
  counts) were recomputed from the same records. A and B are identical for every one.
- **Values not recomputed:** the 15 `tab:setup-data` entries (question counts, token lengths, pool sizes, support
  counts). They are dataset statistics that use no answers, so they cannot change and are carried over. No result value
  is unavailable, and none was reconstructed from rounded numbers.
- **`tab:ablation`** was verified independently, a second time, from the raw per-question repair records (69 of 69
  cells):
  - the answers were rescored with the archived scorer plus the alias lists;
  - the campaign's own bootstraps were re-run (20,000 replicates, seed 20261002);
  - every A cell reproduces the print;
  - all 30 B cells that the harness also wrote are identical;
  - the Title only completion count 532 was re-derived from its recorded selections.

  The builder's 69 `tab:ablation` values equal the verifier's.
- **Marks:** no bold/underline mark changes in any table.
- **Text claims:** all 27 statements hold under A, which validates how they are encoded. Three fail under B (section 4).

## 3. Headline replacements (abstract, introduction, results, conclusion)

| Quantity (lines) | Printed (A) | Variant B |
|---|---|---|
| Mean macro F1, RAG baseline → LER (59, 1141) | 0.5033 → 0.6268 | 0.5114 → 0.6357 |
| Mean F1 gain (1140, 2329) | 0.1235 | 0.1243 |
| Relative F1 gain (59, 123, 1142, 2330) | 24.5% | 24.3% |
| Mean EM, RAG baseline → LER; gain; relative (1142–1143) | 0.4149 → 0.5251; 0.1102; 26.6% | 0.4271 → 0.5384; 0.1113; 26.1% |
| Benchmark-exact among 658 new answers (1148) | 496 | 501 |
| Class A / Class B benchmark-exact (1152) | 83 / 413 | 86 / 415 |
| LER − Append two, F1 [95% CI]; relative F1 / EM (59, 127, 1261–1264, 2333) | 0.0454 [0.0381, 0.0527]; 7.84% / 8.79% | 0.0455 [0.0382, 0.0529]; 7.75% / 8.55% |
| LER − Title only (1269–1270) | 0.0158 [0.0107, 0.0210]; 2.60% | 0.0157 [0.0107, 0.0209]; 2.55% |
| LER − Append four (1272–1273) | 0.0088 [0.0028, 0.0148]; 1.43% | 0.0091 [0.0031, 0.0151]; 1.46% |
| Bridge-comparison share of the gain over Append two (1281) | 56.8% | 56.6% |
| Excluding bridge-comparison: vs Append two / Title only / Append four [CI] (1285–1287) | 0.0222 / 0.0118 / 0.0037 [−0.0018, 0.0093] | 0.0224 / 0.0117 / 0.0041 [−0.0014, 0.0097] |
| Penalty analysis, full / excluded [99.79% CI] (1300–1302) | 0.0362 [0.0140, 0.0576] / −0.0098 [−0.0335, 0.0128] | 0.0389 [0.0158, 0.0616] / −0.0064 [−0.0282, 0.0158] |
| Retention of the whole-pool F1 gain (1684, "about 90%") | 89.9% | 89.8% |
| LER F1 / EM below whole pool (1688) | 2.2% / 2.3% | 2.2% / 2.3% |
| Returned-answer outcomes, LER: exact / partial / zero (`tab:cost`) | 496 (75.4%) / 98 (14.9%) / 64 (9.7%) | 501 (76.1%) / 96 (14.6%) / 61 (9.3%) |
| Returned-answer outcomes, whole pool | 552 (73.9%) / 107 (14.3%) / 88 (11.8%) | 559 (74.8%) / 104 (13.9%) / 84 (11.2%) |
| LER F1 below Search-o1 (2070) | 0.65% | 1.72% |
| LER EM below IRCoT (2073) | 0.66% | 0.65% |
| LER − Search-o1 F1 [CI] (`tab:baselines`) | −0.0040 [−0.0499, 0.0418] | −0.0107 [−0.0573, 0.0359] |
| LER vs k=4 without retry, F1 / EM (1570–1571) | 7.46% / 6.13% | 7.13% / 5.43% |
| Qwen relative gains F1 / EM (2145) | 19.1% / 20.6% | 19.0% / 20.5% |
| Open retrieval relative gains, P = 20 / P = 50 (2146–2147) | 9.2%, 8.7% / 13.9%, 12.7% | 9.1%, 8.6% / 14.1%, 13.3% |

**Unchanged at print precision:**
- the zero-overlap rates 7.8%, 26.6% and 21.6%;
- the 2Wiki gains ≈0.22 and ≈0.21;
- all component-ablation intervals;
- LER − k=2 without retry;
- every token, call, time and generation figure;
- the support-completion counts 343, 532 and 646.

No score level falls: all 164 scoring-dependent score cells rise or stay equal, because the extra references apply to every system.

## 4. Text statements that no longer hold under B

| Lines | Statement | A | B | Replacement wording if B is adopted |
|---|---|---|---|---|
| 1571–1572 | "Both paired $F_1$ intervals exclude zero" (LER − k=2 no retry; LER − k=4 no retry) | +0.0270 [0.0020, 0.0529]; +0.0288 [0.0006, 0.0586] | +0.0270 [0.0020, 0.0529]; +0.0277 [−0.0008, 0.0579] | "The paired $F_1$ interval excludes zero for $k=2$ without retry but includes zero for $k=4$ without retry." |
| 1689–1690 | "Paired 95% intervals favor whole-pool rereading in $F_1$ in each cohort; the cohort-1 EM difference remains uncertain" | cohort-1 EM −0.0093 [−0.0187, +0.0000] | −0.0100 [−0.0193, −0.0007] | "Paired 95% intervals favor whole-pool rereading in both $F_1$ and EM in every cohort." |
| 1702–1704 | "Paired tests support this accuracy advantage in MuSiQue cohorts 2–3; differences on HotpotQA and 2WikiMultihopQA remain uncertain" | 2Wiki cohort 1 −0.0149 [−0.0300, +0.0000] | −0.0170 [−0.0330, −0.0020] | "Paired tests support the whole-pool advantage in MuSiQue cohorts 2–3 and 2WikiMultihopQA cohort 1; the other dataset differences remain uncertain (exploratory, unadjusted)." |

All three change in the direction of whole-pool rereading or the no-retry control, which is unfavourable to LER. The
other 24 statements hold under B, with their intervals listed in `variant_B_text_claims.csv`. These include:
- the main gains excluding zero in every cohort;
- the Bonferroni-supported four-policy advantages;
- the exclusion conclusions;
- the penalty-analysis conclusions;
- all `tab:ablation` statements;
- "ranks second in $F_1$ and EM";
- the adapted-baseline interval pattern;
- the transfer statements;
- the retained-2Wiki LER − Title-only interval including zero.

## 5. Table `tab:ablation` (complete LaTeX in `tab_ablation_B/tab_ablation_B.tex`)
- **Executions:** the original ones. Cohort 1 is the FULL_V2 ranking ablation (`Q_NOLINK`, `LINK_ONLY`, `LER_k2`).
  Cohorts 2–3 are the means of the three confirmation blocks. The four-policy results are not used.
- **Scores:** trigger macro F1 rises by +0.0009 to +0.0037 per cell, and EM by +0.0016 to +0.0042 (unrounded differences).
- **Means ± sample SD:**

  | | Append two | Title only | LER |
  |---|---|---|---|
  | F1 | 0.2693 ± 0.0135 | 0.3686 ± 0.0117 | 0.4169 ± 0.0172 |
  | EM | 0.2233 ± 0.0145 | 0.3157 ± 0.0101 | 0.3539 ± 0.0233 |

- **Paired 95% CIs, LER − Append two:**
  - cohort 1: +0.1396 [0.0974, 0.1828];
  - cohort 2: +0.1467 [0.1088, 0.1855];
  - cohort 3: +0.1566 [0.1163, 0.1971].
- **Paired 95% CIs, LER − Title only:**
  - cohort 1: +0.0357 [−0.0029, 0.0749];
  - cohort 2: +0.0440 [0.0116, 0.0780];
  - cohort 3: +0.0655 [0.0293, 0.1035].
- **Retained unchanged:** generations and the completion counts 343 / 532 / 646.
- **Marks and conclusions:** no mark changes; every statement at L1376–1392 still holds.
- **Caption:** the generated caption adds one sentence on alias scoring. Remove it if not wanted.

## 6. Erratum to r2: contrast coverage
The r2 report's "every result whose sign or zero-exclusion status changes (15 of 791 contrasts)" is incomplete.
- **The cause:** `summarize.py` only compared intervals stored next to a `delta` key or column.
- **The full scan:** `audit_uncovered_contrasts.py` finds 181 further intervals in four files:
  - per-dataset LER − whole pool (9);
  - closure-report matched-selection contrasts (152);
  - execution-stability rows (14);
  - historical AV0 intervals (6).
- **Two of them change:**
  1. **Cohort-1 2WikiMultihopQA LER − whole-pool F1:** −0.0149 [−0.0300, +0.0000] → −0.0170 [−0.0330, −0.0020]. Now
     excludes zero, against LER; it affects manuscript L1702–1704 (section 4).
  2. **Cohort-2 block-1 2Wiki LER − Title only EM:** +0.0020 → 0.0000. The interval includes zero before and after, so
     this is a sign-only change.
- **Corrected count:** 17 of 972 contrasts. The r2 files are pushed and were left as they are. A corrected revision (r3)
  can carry this.

## 7. Reproduce (CPU only; reads the archives; writes only into this folder)
```
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1_variantB_main
PY=/home/jovyan/anaconda3/envs/care/bin/python
$PY -I tab_ablation_B/verify_tab_ablation_B.py   # ~70 s; tab:ablation verification and LaTeX
$PY -I build_variant_B_main.py                   # ~10 s; all values and claims (reads the verifier's CSV)
$PY -I render_tables.py                          # grids and mark changes
$PY -I audit_uncovered_contrasts.py              # erratum audit
```

**Inputs:**
- `alias_sensitivity_v1/outputs/{existing,aliases}/` and `tables_{A,B}/`, all verified intact by r2's `verify_r2.py`;
- `alias_sensitivity_v1/mapping/alias_refs.json`;
- the raw repair records under `FULL_V2/ablations_c101/` and `review_closure_v1/confirm/`;
- the frozen cohort files.

## 8. Not covered
- The supplement.
- The common-reader study (CR-v1), which is still running and is added only after it finishes.
- The complete official 2Wiki evaluation (supporting facts, evidence, joint metrics).
