# Integration note: development evidence and the canonical supplement

Integrated on 27 October 2026 (commit `5f18689`) and corrected on 28 October 2026 on branch `tkde-integration-oct26`.
This is a repository integration, not the final scientific audit. The full check table, the preservation comparison
and the reproduction boundary are in `integration_oct28/REPOSITORY_INTEGRATION_REPORT.md`.

## What is in the repository

* `dev_evidence_oct27/` mirrors the server package `reports/ler_tkde_validation_v1/dev_evidence_oct27/`. It holds the
  report, the tables T1–T6, 3,000 per-question rows, the analysis script, the run log, validation and hashes.
  `HASHES.sha256` verifies all 17 files. On 28 October a wording correction was made in both copies; the details are in
  `ERRATA_2026-10-28.md`. No number changed, and the 27 October version remains at commit `5f18689`.
* `manuscript/supplementary.tex` is the canonical supplement. Since 28 October it holds the author's
  `LER_supplementary_oct-28.tex` (sha256 `7f368db3…`). That replaces the 27 October file (`e10f8040…`), which itself
  had replaced the 2 October version.
* **The replacement is intentional.** The author's working tree had deleted `manuscript/supplementary.tex` when the
  dated copies were introduced. The authorized integration of 27 October superseded that deletion by writing the
  supplied supplement to the canonical path, and this note records that. The deletion is not to be restored. The
  author's other working-tree deletions and edits are untouched and uncommitted: `manuscript.tex`, `README.md`,
  `MANUSCRIPT_PATCH_MAP.md` and `stub_compile_check.py` in `manuscript/`, plus the top-level `README.md` and
  `.gitignore` edits.
* `manuscript/references.bib` is the author's 27 October bibliography (sha256 `0208f912…`), unchanged on 28 October.
* The main manuscript `manuscript/manuscript.tex` was not edited.
* `classAB_v2_oct26/` and `closure_oct27/` are committed on 28 October because the canonical supplement cites them:
  the Class-A/B script and rows files, and `closure_oct27/outputs/fourpolicy_policy_scores_B.csv`.

## Findings to keep straight

* **Historical live300 diagnosis (recorded 2026-09-22, title level).** Of the 94 initial abstentions, 30 had every
  annotated supporting document among the four selected passages and 64 lacked at least one that the pool contained.
* **Retrospective passage classification (computed 2026-10-27).** The same 94 abstentions are 29 Class A, 64 Class B
  and 1 undetermined. The undetermined case is a MuSiQue question whose gold title occurs twice in its pool.
* **Pooled development abstentions.** The four development cohorts hold 2,775 distinct questions and 3,000
  question-executions. The pooled count of **896** abstentions keeps one record per question under the fixed
  record-selection priority seed 42 > live300 > seed 43 > seed 44. That priority is a selection rule, not chronological
  order: seeds 43 and 44 reuse cached June 2026 backbone answers, which predate the seed-42 reference answers of
  2026-09-07. Separately, **900** distinct questions abstained in at least one recorded execution: the 896 plus 4
  MuSiQue questions that abstain only in a lower-priority record. 888 abstained in every execution, and no question
  changes class between executions.
* **Seed-42 reconstruction defect.** The September development cascade rebuilt the seed-42 incumbents from normalised
  title ids and dropped ids it could not map, on 80 of 302 abstentions. The defect affects the historical development
  runs on that cohort and their recorded title-level coverage (84 / 200 / 14–18). Their recorded scores remain
  unchanged and are reported as recorded. The corrected coverage on the backbone's actual selection is 100 / 199 / 3.
* **Evaluation findings.** The 1,462 abstentions and the 72.2 % Class-B share belong to the 4,500-question
  evaluation of 2 October 2026. They are not development results.
* **Exposure.** The development questions and the 4,500 evaluation questions share no dataset-qualified identifier.
  That separation does not establish the absence of broader project exposure: a support-unit model of the prior system
  was trained on splits of the full dev sets. It also says nothing about exposure through model pretraining, which is
  unknown.

## Reproduction boundary (summary)

* **From tracked files alone:** run `python results/ler_tkde_validation_v1/integration_oct28/verify_from_tracked.py`.
  It checks the package hash inventories and re-derives the development counts and overlaps. It also recomputes the
  Class-A/B outcome tables and within-class contrasts from the rows files, and checks the alias-inclusive four-policy
  export. The four-policy and common-reader contrasts reproduce with
  `python results/ler_tkde_validation_v1/closure_oct27/work/verify_two_stage_tracked.py --repo .`.
* **Needs the private archive:** re-running `dev_evidence_oct27/work/reconstruct_dev_evidence.py`,
  `classAB_v2_oct26/work/classAB_analysis.py`, or the raw-record scripts of `closure_oct27/work/`. These read the full
  benchmark dev sets and the raw development and evaluation records. Each package lists its required inputs with
  sha256 (`inputs/INPUT_HASHES.sha256` and `INPUT_HASHES.sha256`). A clean checkout cannot run them, and this
  repository does not distribute those inputs.
