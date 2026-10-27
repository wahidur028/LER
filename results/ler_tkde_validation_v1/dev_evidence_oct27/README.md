# dev_evidence_oct27 — reconstruction of the development evidence behind LER (2026-10-27)

* `DEVELOPMENT_EVIDENCE_REPORT.md` — findings, chronology, limitations, recommendation.
* `SUGGESTED_INTRO_WORDING.md` — minimal introduction wording distinguishing recorded observations from retrospective analysis.
* `outputs/T1_populations.md` — cohorts, sizes, seeds, dates, overlaps, source paths.
* `outputs/T2_classes_by_cohort_dataset.{csv,md}` — abstentions and Class A / B / C / undetermined by cohort and dataset, with denominators and the aggregation rule.
* `outputs/T3_chronology.md` — dated sequence of observations and design decisions with evidence.
* `outputs/T4_repeated_executions.csv` — inventory of repeated executions on the same questions.
* `outputs/T5_differences_dev_vs_final.md` — reader, prompt, scoring, identity, population differences.
* `outputs/T6_recorded_vs_recomputed.json` — recorded development numbers next to today's recomputation.
* `outputs/per_question_rows.csv` — one row per question-execution (3,000) with class and reasons.
* `outputs/validation.json` — 23 checks, the seed-42 incumbent finding, input sha256 (46 files), script hash.
* `work/reconstruct_dev_evidence.py`, `work/populations_ids.json`, `work/reconstruct.log` — analysis code and log.
* `HASHES.sha256` — sha256 of every file in this directory.

Run: `nice -n 19 /home/jovyan/anaconda3/envs/care/bin/python work/reconstruct_dev_evidence.py` (CPU, single process, ~1 minute; reads only existing records).
