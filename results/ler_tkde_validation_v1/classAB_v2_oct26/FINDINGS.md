# Class-A / Class-B analysis of LER — findings (v2, corrected package)

Question: does LER's matched-selection advantage occur within **Class B** (the pool holds every annotated support passage,
but the initial Top-4 selection omits at least one)? Saved outputs only; variant-B scoring (project normaliser + official
2Wiki aliases); no inference, no manuscript edits, no git changes. Package: `classAB_v2_oct26/` (code `work/`, tables
`tables/`, per-question rows `tables/rows_recovery.csv` and `tables/rows_fourpolicy.csv`, `values.json`, `validation.json`,
`INPUT_HASHES.sha256`, `DETERMINISM_CHECK.md`). v2 differs from v1 only in deterministic key ordering (interval endpoints
moved ≤ 0.002, no decision changed), corrected wording, the whole-pool interpretation, and the added per-question rows.

## Short answer

**The Class-B contrasts are supported; the Class-A contrasts are uncertain.** In the fresh four-policy study, LER's F1
advantage over the two controls that isolate the selection rule at the same passage budget is large within Class B and
survives the Bonferroni-6 adjustment: LER − Append two **+0.217** (95 % [0.177, 0.258]; 99.17 % [0.163, 0.272]) and
LER − Title only **+0.090** ([0.050, 0.132]; [0.035, 0.147]). LER − Append four (+0.038, 95 % [0.002, 0.075]) excludes zero
nominally but **not** after adjustment (99.17 % [−0.011, 0.086]); that comparison also changes the passage budget (2 vs 4),
so it is not a pure selection contrast. Within **Class A** (support already in the initial Top-4; 406 triggers) the three
point estimates are small and positive (+0.020, +0.009, +0.024) and all intervals include zero at both levels: the data
neither establish nor rule out a Class-A effect. Class B supplies 96.0 %, 94.1 % and 86.1 % of the three overall
matched-selection gains and 80.5 % of the recovery gain over the RAG baseline. EM (secondary) agrees, except that
LER − Append four in Class B includes zero even nominally.

## 1. Class membership (diagnostic labels; trigger unchanged)

Labels from the recovery backbone's recorded initial Top-4 (`e0`) and pool, with the scorer's annotated support groups:
A = 406, B = 1,056, C = 0 (closed pools), no-gold = 0; identical to the campaign's `evidence_transitions.csv` on 1,462/1,462
triggers. Cohorts: A 139 / 145 / 122, B 334 / 351 / 371. Datasets: A 113 (HotpotQA) / 145 (2Wiki) / 148 (MuSiQue),
B 76 / 411 / 569. The four-policy study has the same 1,462 triggers with byte-identical `e0`; every added passage lies in
the pool (both studies). The labels are used identically for all policies.

## 2. Outcomes by class (tables T1, T2; per-question rows in `tables/rows_*.csv`)

Recovery study, LER: Class A 143 new answers (86 exact, 34 partial, 23 zero), 263 remaining abstentions; Class B 515
(415 / 62 / 38), 541 remaining — exactly the published 143 / 86 and 515 / 415. Cohort 2's Class-A LER cell is
53 admitted / 27 exact (variant B; the supplement cell has been corrected accordingly). Whole-pool rereading: A 140 / 75,
B 607 / 484. F1 over all class triggers (abstentions = 0), pooled / macro9: LER A 0.269 / 0.276, B 0.426 / 0.505;
whole pool A 0.239 / 0.246, B 0.498 / 0.574.

Four-policy study (separate execution, same triggers): LER A 137 / 82, B 509 / 407; Append two A 123 / 73, B 295 / 226;
Append four A 139 / 81, B 464 / 376; Title only A 127 / 73, B 426 / 351. Class-B macro9 F1: LER 0.500, Append two 0.282,
Append four 0.461, Title only 0.409; Class-A macro9 F1: 0.266, 0.246, 0.256, 0.242.

## 3. Within-class matched comparisons (table T3; exploratory, pre-defined weighting)

Weighting defined before computing: equal-weighted mean over the nine cohort × dataset strata of the stratum mean
per-trigger difference (macro9); trigger-weighted pooled mean reported as sensitivity. No stratum is empty (smallest:
Class B HotpotQA 23 / 27 / 26). Paired question bootstrap within strata over sorted question keys, seed 20261002,
20,000 replicates, one shared draw stream per class.

| Class | Contrast | ΔF1 macro9 | 95 % | 99.17 % (Bonf. 6) | ΔF1 pooled | ΔEM macro9 (95 %) |
|---|---|---|---|---|---|---|
| A | LER − Append two | +0.020 | [−0.011, +0.051] | [−0.021, +0.061] | +0.020 | +0.022 [−0.008, +0.053] |
| A | LER − Append four | +0.009 | [−0.018, +0.037] | [−0.027, +0.046] | +0.006 | +0.008 [−0.018, +0.034] |
| A | LER − Title only | +0.024 | [−0.006, +0.054] | [−0.016, +0.064] | +0.024 | +0.023 [−0.008, +0.053] |
| B | LER − Append two | **+0.217** | [+0.177, +0.258] | [+0.163, +0.272] | +0.186 | +0.188 [+0.148, +0.228] |
| B | LER − Append four | +0.038 | [+0.002, +0.075] | [−0.011, +0.086] | +0.037 | +0.019 [−0.016, +0.055] |
| B | LER − Title only | **+0.090** | [+0.050, +0.132] | [+0.035, +0.147] | +0.058 | +0.075 [+0.035, +0.117] |

The pooled Class-B estimates are smaller than macro9 for Append two and Title only because the equal-weighted strata
up-weight the small HotpotQA strata; the direction is the same under both weightings, and the intervals are reported for
the pre-defined macro9 weighting only.

## 4. Contributions to the overall gains (table T4; overall weights 1/4500, A + B = overall exactly)

| Contrast | Overall ΔF1 | from A | from B | B share | within-class mean ΔF1, A (pooled / macro9) | within-class mean ΔF1, B (pooled / macro9) |
|---|---|---|---|---|---|---|
| Recovery: LER − RAG baseline | +0.1243 | +0.0242 | +0.1001 | 80.5 % | +0.269 / +0.276 | +0.426 / +0.505 |
| Recovery: Whole pool − RAG baseline | +0.1384 | +0.0216 | +0.1169 | 84.4 % | +0.239 / +0.246 | +0.498 / +0.574 |
| Recovery: LER − Whole pool | −0.0142 | +0.0026 | −0.0168 | — | +0.029 / +0.031 | −0.072 / −0.069 |
| Four-policy: LER − Append two | +0.0455 | +0.0018 | +0.0437 | 96.0 % | +0.020 / +0.020 | +0.186 / +0.217 |
| Four-policy: LER − Append four | +0.0091 | +0.0005 | +0.0086 | 94.1 % | +0.006 / +0.009 | +0.037 / +0.038 |
| Four-policy: LER − Title only | +0.0157 | +0.0022 | +0.0136 | 86.1 % | +0.024 / +0.024 | +0.058 / +0.090 |

A contribution is the class's summed per-question difference divided by 4,500; it is not a within-class mean. For
LER − whole pool, −0.0168 is Class B's contribution to the overall −0.0142 under the 1/4500 weighting; the within-Class-B
mean difference is −0.072 (pooled) / −0.069 (macro9), while within Class A LER is above whole-pool rereading by
+0.029 / +0.031 (contribution +0.0026). EM decomposes the same way (T4). The RAG baseline scores 0 on every trigger, so no
relative improvement over a class baseline is reported.

## 5. Passage selection and answer outcomes within Class B (table T5; descriptive)

| Policy (study) | Support complete after augmentation | answered / exact given complete | answered / exact given incomplete |
|---|---|---|---|
| LER (recovery) | 646 / 1,056 (61.2 %) | 76.2 % / 63.0 % | 5.6 % / 2.0 % |
| Whole pool (recovery) | 1,056 (100 %) | 57.5 % / 45.8 % | — |
| LER (four-policy) | 646 (61.2 %) | 75.2 % / 61.3 % | 5.6 % / 2.7 % |
| Append two | 343 (32.5 %) | 74.1 % / 61.5 % | 5.8 % / 2.1 % |
| Append four | 612 (58.0 %) | 70.3 % / 59.8 % | 7.7 % / 2.3 % |
| Title only | 532 (50.4 %) | 76.1 % / 64.5 % | 4.0 % / 1.5 % |

Rendered-prompt visibility gives the same picture (LER: 638 visible → 76.8 % / 63.6 %; 418 not visible → 6.0 % / 2.2 %);
in 6–11 Class-B triggers per policy the support was selected but not fully rendered (clipping). Conditional on complete
support, the answer and exact rates of the four policies are within a few points of each other; the policies differ
mainly in **how often** they complete the annotated support (646 vs 343 / 612 / 532). LER's 804 remaining abstentions:
263 from initial Class A (252 with complete support visible) and 541 from Class B (148 visible, 393 not) = 400 visible /
404 not visible, as published.

## 6. What is supported and what is not

Supported by these saved outputs:
* Within Class B, LER's F1 gains over Append two and Title only are large and robust to the Bonferroni-6 adjustment; the
  overall matched gains are almost entirely Class-B contributions (86–96 %), as is 80.5 % of the recovery gain.
* LER completes the annotated support on more Class-B triggers than any matched control at the same budget, and complete
  support is strongly associated with answering.

Uncertain or not established:
* Class A: all three contrasts include zero at both levels (point estimates +0.009 to +0.024 on 406 triggers); this is an
  absence of evidence, not evidence that LER has no effect in Class A.
* LER − Append four within Class B (+0.038) is not significant after adjustment and confounds selection with budget.
* Causation: support completion is associated with answering, but a completed passage is not shown to have caused the
  answer, and presence of a passage does not prove all supporting text reached the reader (clipping cases exist).
* The recovery-study gain over the RAG baseline (+0.124) is a gain over an abstaining baseline and must not be read as an
  isolated selection benefit; the selection benefit is the four-policy Class-B contrast.
* Whole-pool rereading remains above LER within Class B (within-class mean −0.072 / −0.069; contribution −0.0168), while
  LER is slightly above whole-pool rereading within Class A (+0.029 / +0.031; contribution +0.0026), as already reported
  at the overall level (−0.0142).

## 7. Reproducing the class contrasts independently

`tables/rows_recovery.csv` (2,924 rows = 1,462 triggers × 2 policies) and `tables/rows_fourpolicy.csv` (5,848 rows =
1,462 × 4 policies) give study, cohort, dataset, question ID, initial class, policy, answered flag, outcome, EM, F1,
support-complete and support-visible flags per trigger. The two executions are kept separate. Within-class macro9
differences are the equal-weighted mean over the nine (cohort, dataset) strata of the stratum mean of per-question
(LER − control) differences restricted to the class; contributions are the class sum of differences divided by 4,500.
