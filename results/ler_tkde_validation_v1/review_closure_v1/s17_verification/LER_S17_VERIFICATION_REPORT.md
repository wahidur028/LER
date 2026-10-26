# Supplement S17: verification against saved outputs

**Report time:** 21 October 2026, 18:20 KST. **Result: S17 is fully reproduced; no manuscript correction is
needed.**

This is an exploratory reanalysis of the saved four-policy outputs on CPU, with no model calls. It is separate from
the running common-reader study (CR-v1), which was left unchanged and was still running at report time, with no
accuracy read. DCR stays stopped. No human audit was prepared or used, `build_deliverables.py` was not run, and the
manuscript was not edited.

## Inputs
- **Authoritative text:** `LER_Oct-21.zip` (sha256 `b3ce86c3…`), supplement `LER_supplementary_oct-21_V3.tex`
  (`8c18e195…`), manuscript `LER_manuscript_oct-21_V3.tex` (`6734c57e…`).
- **Package:** `LER_saved_data_submission_package.zip` (sha256 `6abfa1cc…`). Its script `analyze_saved_data.py` was
  read in full before running. It reads only its inputs and writes only its `results/`.

## Checks passed
1. **Rerun in a separate working copy.** The command was `OPENBLAS_NUM_THREADS=1 python analyze_saved_data.py`,
   run with Python 3.10.19, NumPy 2.2.5 and pandas 2.3.3. The package used 3.12.14, 2.3.5 and 2.2.3. The run took
   4 s and reported `PASS: 40 checks`.
2. **validation.json:** status PASS, 40 of 40 checks, with the same check names as the supplied file. The only
   differing fields are the three version strings.
3. **Supplied results reproduced byte for byte:** 17 of the 18 result files the script writes are identical, and
   the 18th, `validation.json`, differs only in its version strings. The identical files include:
   - `penalized_contrasts.csv`, with all 24 contrasts and their 95% and Bonferroni intervals;
   - `policy_outcomes.csv`, `strict_filter.csv`, `stratum_outcomes.csv` and `scorer_disagreement.csv`;
   - `population_weights.csv` and `input_hashes.json`.

   One supplied file, `manual_edit_preflight.json`, comes from `build_deliverables.py` and was not regenerated.
4. **Input hashes:** the recomputed `input_hashes.json` equals the supplied one. Each of the 13 inputs is also
   byte-identical to its server original:
   - `four_policy/analysis/`: `policy_scores.csv`, `repair_outputs.jsonl`, `request_ledger.csv`, `resources.csv`,
     `paired_contrasts.csv` and `validation.json`;
   - `four_policy/PROTOCOL.md` and `question_types/question_type_map.csv`;
   - `mechanism/`: `title_link_diagnostics.csv` and `factorial_raw.json`;
   - `accounting/cost_reconciliation.json`, `refusal_provenance.json` and `refusal_provenance_triggers.csv`.
5. **S17 against the reproduced results: 126 of 126 values agree** at the printed precision. The tables were parsed
   from the LaTeX source, not retyped.
   - Coverage table: coverage, exact/answered, new admissions and new exact answers for all five policies. The
     baseline has 1,867 exact answers, 1,171 non-exact admitted answers and 1,462 abstentions.
   - Exclusion population: 4,171 questions. The 2Wiki strata hold 395 / 394 / 382 and the other six strata 500.
   - Penalty tables: all 24 contrasts (4 comparators × 3 penalties × 2 populations), each with its point estimate
     and its Bonferroni 99.7917% interval.
   - P2 table: kept answers, dropped exact, dropped non-exact and end-to-end F1 for all four policies. For LER,
     485/646 (75.08%) becomes 448/592 (75.68%), and F1 goes from 0.6243 to 0.6149.
   - Method details: 20,000 replicates, seeds 20261021 and 20261022, 99.7917% per contrast, and four project and
     official EM disagreements per policy, none on a repair answer.
6. **Narrative claims match the interval signs:**
   - Full sample: LER exceeds the baseline and Append two at every penalty. Append four is uncertain at every
     penalty. Title only is supported only at c = 0.5.
   - After exclusion: the baseline contrast is positive at c = 0.5 and c = 1 and uncertain at c = 2. Append two is
     supported only at c = 0.5. Append four and Title only are uncertain at every penalty.
7. **Main-text citations:** the c = 2 baseline contrasts, +0.0362 [0.0140, 0.0576] on the full sample and −0.0098
   [−0.0335, 0.0128] after exclusion, match. So do "Bonferroni … 24 exploratory contrasts (99.79%)" and the
   description of the utility. The penalty section is the 17th supplement section, so "Supplement S17" is
   consistent.
8. **Independent cross-check:** the coverage table's new and exact-new counts equal the sums of the per-cohort
   trigger outcomes in the four-policy `FINDINGS.md`:

| Policy | New | Exact new |
|---|---|---|
| LER | 646 | 485 |
| Append two | 418 | 295 |
| Append four | 603 | 453 |
| Title only | 553 | 417 |

9. **Monte Carlo stability of the adjusted conclusions** (an extra check that changes no reported number): 20
   alternative seed pairs (1001–1020 full, 2001–2020 excluded) left every point estimate unchanged. All 24
   positive-or-uncertain classifications agreed in 480 of 480 runs. The closest bounds stayed on the same side of
   zero:

| Contrast | Reported adjusted lower bound | Range across seeds |
|---|---|---|
| LER − Title only, c = 0.5, full | +0.0026 | +0.0023 to +0.0031 |
| LER − Append two, c = 0.5, excluded | +0.0028 | +0.0029 to +0.0035 |
| LER − Title only, c = 0.5, excluded | −0.0009 | −0.0014 to −0.0005 |
| LER − Title only, c = 1, full | −0.0029 | −0.0029 to −0.0020 |

## Unfavourable and uncertain findings, retained
- After the bridge-comparison exclusion, LER minus the baseline at c = 2 is negative, −0.0098, with an interval
  that includes zero.
- After the exclusion, LER minus Append four is negative at c = 1 and c = 2, −0.0009 and −0.0036, and uncertain.
- On the full sample, every Append four contrast is uncertain.
- P2 filtering lowers LER's end-to-end F1 from 0.6243 to 0.6149, and it drops 37 exact answers along with 17
  non-exact ones.

S17 reports all of these as they are.

## Discrepancies
**None in any number or claim.** Four non-substantive notes:
- `manuscript_source_hashes.json` in the package records the V2 manuscript and an earlier supplement, not the V3
  files. The V3 S17 nevertheless matches every reproduced value.
- `manual_edit_preflight.json` was not regenerated, because `build_deliverables.py` was not run, as instructed.
- The software versions differ from the package's, but the outputs are byte-identical.
- The script also writes human-audit template files as a side effect. They were neither used nor delivered.

## Manuscript corrections
None necessary.
