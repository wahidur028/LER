# classAB_v2_oct26 — Class-A / Class-B analysis package (corrected; supersedes classAB_v1_oct26, which is preserved)

* `FINDINGS.md` — plain-English report (supported Class-B contrasts vs uncertain Class-A contrasts; whole-pool interpretation; reproduction notes).
* `SUGGESTED_WORDING.md` — minimal manuscript wording including the unfavourable/uncertain results.
* `DETERMINISM_CHECK.md` — deterministic key ordering; three PYTHONHASHSEED runs byte-identical; v1 → v2 endpoint changes (no decision changed).
* `tables/T1_class_outcomes_recovery.{csv,md}`, `T2_class_outcomes_fourpolicy.{csv,md}` — outcomes by class and policy (per-cohort cells included).
* `tables/T3_within_class_contrasts_fourpolicy.{csv,md}` — paired LER-minus-control contrasts within A and B (95 % and Bonferroni-6 99.1667 %; EM secondary).
* `tables/T4_contributions_to_overall_gains.{csv,md}` — contributions with the overall 1/4500 weights (A + B = overall) and the within-class mean differences.
* `tables/T5_classB_support_visibility_outcomes.{csv,md}` — support completion / rendered visibility × final outcome, Class B.
* `tables/rows_recovery.csv`, `tables/rows_fourpolicy.csv` — scored per-question rows (study, cohort, dataset, example_id, initial_class, policy, answered, outcome, EM, F1, support flags); separate executions.
* `values.json` — all table values; `validation.json` — class counts, reconciliation checks, run metadata.
* `INPUT_HASHES.sha256` — sha256 of every archived input read; `PACKAGE_FILES.sha256` — hashes of this package.
* `work/classAB_analysis.py` — the analysis code (`PYTHONHASHSEED=0 python classAB_analysis.py`; `CLASSAB_OUT` overrides the output directory); `work/run_seed0.log`; `work/determinism/seed{1,7}/` — the other two runs.

Environment: Python 3.10.19 (care), numpy 2.2.5. Nothing outside this directory was written; the manuscripts, the frozen
studies and the v1 package are untouched.
