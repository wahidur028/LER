# What this exposure registry does and does not exclude

Built 2026-09-24. Used to draw the held-out test cohorts for the Anchored Recovery Cascade.

## Excluded (treated as exposed)

Every benchmark question appearing in any artifact of the work that **developed or evaluated the
cascade**. 140 files across:

| Source | What it was |
|---|---|
| `reports/recover_anchored_cascade_v1/` | every cascade run and ablation |
| `reports/recover_conditional_false_abstention_final/` | the 300-question live run and the failure diagnostics |
| `reports/recover_controlled_mechanism_collection_v1/` | the frozen five-control collection (302 triggers) |
| `RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/` | the dev900 seed-42 reference |
| `outputs/dev300_random_seed4{2,3,4}_*/` | the three dev300 seed cohorts used for comparison |
| `data/benchmarks/official/*_dev.jsonl` | the 100-per-dataset live cohort |

Result: 945 HotpotQA, 972 2Wiki and 858 MuSiQue questions excluded.

## NOT excluded, and why

A separate, broader scan of the whole project (`../exposure/`) found that **100 % of the dev sets of
all three benchmarks** appear somewhere in the project. The cause is specific and identifiable: the
fine-tuned support-unit model's training data was carved directly out of the dev sets.

| Dataset | train split | dev split | test split | total | dev set size |
|---|---:|---:|---:|---:|---:|
| 2Wiki | 7,545 | 2,515 | 2,516 | 12,576 | 12,576 |
| HotpotQA | 4,443 | 1,481 | 1,481 | 7,405 | 7,405 |
| MuSiQue | 1,450 | 483 | 484 | 2,417 | 2,417 |

(`reports/RECOVER_EXACT_REPRO_20260818_075224/04_DATA/learned_su/raw_splits/`)

Those questions are **not** excluded here, because the evaluated system does not use that model:

* `backbone_runner.py` runs with `support_extractor_type="heuristic"`;
* the cascade package contains zero references to `LearnedSupportUnitExtractor`;
* the cascade's only learned components are `bge-reranker-v2-m3` and `gemma4`, both off-the-shelf and
  never fine-tuned in this project.

## How to state this in the manuscript

The honest form is: *our test questions are disjoint from every question used to develop, tune or
evaluate the proposed method. They are not disjoint from the data used to train a support-unit model
belonging to the prior system, which our pipeline does not use; that prior system therefore has a
contamination advantage on these questions, not a disadvantage.*

Do not describe the cohort as "never seen by any part of this project". It is a **held-out** test for
the proposed method, which is the claim the evidence supports.
