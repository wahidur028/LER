# Integration note: development evidence and the 27 October supplement

Integrated on 27 October 2026 on branch `tkde-integration-oct26`. This is a repository integration, not the final
scientific audit.

## What was added

* `dev_evidence_oct27/` is a byte-identical copy of the server package
  `reports/ler_tkde_validation_v1/dev_evidence_oct27/`. It holds the report, the tables T1–T6, 3,000 per-question
  rows, the analysis script, the run log, validation and hashes. `HASHES.sha256` verifies all 16 files.
* `manuscript/supplementary.tex` now holds the author's supplied `LER_supplementary_oct-27_updated.tex`
  (sha256 `e10f8040…`). It replaces the 2 October version. None of the 87 lines added by the 2 October commits appears
  verbatim in the new file. Ten key facts from them were checked by keyword: eight are present in reworded form, the
  dense-retriever row is superseded by the later tokenizer-defect correction, and the comparison-question rule is
  reworded at line 202. The remaining lines were not checked one by one.
* `manuscript/references.bib` is the author's 27 October bibliography (sha256 `0208f912…`). It is committed because the
  supplement cites `ling2026thor`, which the previous bibliography lacked.
* The main manuscript was not edited.

## Findings to keep straight

* **Historical live300 diagnosis (recorded 2026-09-22, title level).** Of the 94 initial abstentions, 30 had every
  annotated supporting document among the four selected passages and 64 lacked at least one that the pool contained.
* **Retrospective passage classification (computed 2026-10-27).** The same 94 abstentions are 29 Class A, 64 Class B
  and 1 undetermined. The undetermined case is a MuSiQue question whose gold title occurs twice in its pool.
* **Pooled development abstentions.** The four development cohorts hold 2,775 distinct questions and 3,000
  question-executions. 896 abstentions result from counting each question once at its first execution, in the order
  seed 42, live300, seed 43, seed 44. 900 distinct questions abstained in at least one execution: the 896 plus 4 MuSiQue
  questions that abstained only in a later execution. 888 abstained in every execution, and no question changes class
  between executions.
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

## Inputs and dependencies

* `work/reconstruct_dev_evidence.py` reads the private lab archive through hard-coded absolute paths under
  `/home/jovyan/wahidur_vol/RECOVER_ASTAR/`. Its inputs include the full benchmark dev sets under
  `RECOVER/data/benchmarks/full_validation/`, which this repository does not redistribute. They also include the
  seed-42 reference rows and the cascade run rows. `inputs/INPUT_HASHES.sha256` lists all 46 input files with their
  sha256.
* The script imports `cessa_phase1.evaluation.metrics_answer` and `anchored_cascade.common` from this repository and
  needs only the Python standard library (checked transitively; the recorded run used Python 3.10.19).
* A clean checkout cannot re-run the reconstruction, because the benchmark dev sets and the raw development records
  are not tracked here. What a clean checkout can do is listed below.
  * Verify the package hashes.
  * Read every table and per-question row.
  * Re-derive the counts above from `outputs/per_question_rows.csv`.
  * Re-check the identifier overlaps against the tracked id lists in `data/cohort_ids/`, `data/heldout_cohorts/` and
    `data/benchmarks/official/`.
* No inference, GPU job or model-server request was used to build or check the package.

## Known open items

* The supplement's trace table cites `classAB_v2_oct26/work/classAB_analysis.py`, `rows_recovery.csv` and
  `rows_fourpolicy.csv`. That package is not yet committed; it exists only in the working tree.
* The supplement does not yet mention the development-evidence reconstruction. The suggested wording is in
  `dev_evidence_oct27/SUGGESTED_INTRO_WORDING.md`.
