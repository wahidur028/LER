LER saved-data submission-readiness package - 21 October 2026

This is an exploratory reanalysis of already saved outputs. It does not use
ongoing common-reader results and makes no network, retrieval or model calls.
Author manuscript files and frozen experiment files are unchanged.

Run: OPENBLAS_NUM_THREADS=1 python analyze_saved_data.py
Dependencies used: Python 3.12, NumPy 2.3.5, pandas 2.2.3.
Inputs and outputs are relative to the script. Read ANALYSIS_PLAN.txt first.
build_deliverables.py additionally needs ReportLab and regenerates the report,
manual instructions and release ZIP. Do not treat the plan as preregistered.

Deliverables: issue register, report PDF, exact manual edits and S17 insertion.
results/: all 24 penalty contrasts (ordinary and Bonferroni intervals), coverage,
strict-filter outcomes, title diagnostics, cost summaries, input hashes and
validation. The human audit template is unlabelled and needs source export.

Execution scope: four-policy scores have one fresh repair execution per cohort
on 4,500 questions, 1,462 frozen triggers, 5,848 repairs, 9,603 requests. Original
headline/whole-pool accounting and cohort-1 title diagnostics are separate.
The current common-reader study is separate again. Never pool these as repeats.

Project and official EM disagree on four preserved initial answers; these cancel
in all planned contrasts. The total-repair timer is read separately from the
arm timer, accounting for small positive timing gaps (maximum 0.000114 s).
Neither difference is a failed input integrity gate. No metric or comparison
was selected for favorable results.

Question-bootstrap intervals condition on recorded executions. Stratified
multinomial resampling of joint categorical outcome vectors is exactly the
paired question bootstrap for these outcomes. All 24 exploratory penalty
contrasts share one Bonferroni family; adjusted intervals are 99.7916667%.
Tail estimates use 20,000 replicates and are Monte Carlo approximations.

No human semantic labels, unanswerable evaluation, causal title-removal result,
execution-variance estimate or proof of uncontaminated testing is produced.
The original accounting/replay validation JSON records are supplied evidence,
not a claim that this script reruns the full original system. Fresh per-repair
ledger reconciliation is performed directly by this script.
