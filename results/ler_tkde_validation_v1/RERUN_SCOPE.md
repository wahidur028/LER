# Rerun scope (decided before inference; 2026-10-02)

Decisions follow the plan's reuse table and are made on **input validity and configuration
compatibility**, never on whether an old answer was right. Evidence: `AV1/av1_counts.json`,
`AV1/e0_check_cohort101/e0_check_summary.json`, `AV1/av1_open_domain.json`.

## Findings that force reruns

| Finding (verified from data) | Consequence |
|---|---|
| Backbone `_dedup` keys on lower-cased title: 1,328 passages in 440 trigger pools never scored | Backbone selection must be rerun with passage identity |
| Corrected backbone E0 = historical E0 on **1,214/1,214** unique-title questions (cohort 101), differs on 153-158 of 286 duplicate-title questions | Rerun the whole coherent block (backbone + repair); the 1,214 identical-input questions measure serving noise |
| 319/1,517 triggers rebuilt incumbents by title with a different rule than the backbone | Historical LER inputs deviate from the declared method on these triggers |
| Identical-config cohort-102 runs: identical inputs, 53/529 answers differ | Never mix responses across runs; paired arms run together, order balanced |
| Open domain: pool = BM25 top-P on 1,500/1,500 questions at P=20 and P=50; 1,658 distinct MuSiQue passages dropped; 212/500 MuSiQue questions lost a gold passage at corpus construction | AV4 rerun with passage-preserving corpus and the documented hybrid fusion |
| Judge and annotation inputs built from a global title->text map: judge saw a different passage on 31/184, items on 31/141 | AV5 rebuilt from logged reader inputs; historical judge kept as historical only |

## Block-by-block decision

| Block | Treatment | Reason |
|---|---|---|
| Cohorts 101-103, historical backbone + LER-v1 + 16 ablations | **RETAIN as historical, RESCORED** (AV0) | Valid records of the historical code; reproduced to 4 d.p.; labelled LER-v1, never presented as LER-v2 results |
| Cohort 101: backbone + LER_MATCHED + POOL_MATCHED | **RERUN under LER-v2** | AV2 reference population and AV3 comparison |
| Cohorts 102, 103: same three arms | **RERUN under LER-v2, after 101, configuration unchanged** | Needed to keep a three-cohort claim; also replicates AV3 |
| 16 historical ablation arms | **RETAIN as historical** | Not repeated (plan section 16); mechanism contrasts re-derived on LER-v2 rows where possible |
| Second reader (qwen3:30b, cohort 103) | **RETAIN as historical, label it** | Re-running is ~10 h for a transfer claim; claim narrowed to "historical LER-v1" unless re-run later |
| Matched IRCoT / Adaptive-RAG (300 q) | **RETAIN as historical** | Their own code paths do not use the title-keyed repair; label backbone dedup caveat |
| E1/E9-E12 context and cost studies | **RETAIN as historical** | Not affected by repair identity; title dedup affects only duplicate-title pools in the whole-pool arm (caveat) |
| Open domain P=20, P=50 | **RERUN (AV4)** with passage-preserving corpus + documented alpha=0.5 min-max hybrid fusion | Historical pools were BM25-only and the corpus dropped gold |
| E5 judge | **HISTORICAL only**; not rerun unless its result stays a paper claim | Inputs were wrong for 31/184 items |
| Human audit | **REBUILT (AV5)** from LER-v2 logged inputs; WAITING_FOR_HUMAN | Old package invalid for 31/141 items |

## Model-call budget (from trigger counts and maximum attempts)

Per closed-pool cohort: backbone <= 2 calls x 1,500 = 3,000 (historical mean 1.33 -> ~2,000);
repair <= 2 calls x 2 arms x T, plus <= 2 x 20 duplicate-probe calls. With T ~ 480-530:
**<= 5,160 calls, expected ~3,700 per cohort; three cohorts <= 15,500, expected ~11,000.**
Open domain, per P: backbone <= 3,000 + LER <= 2 x T_P (T_P ~ 750-780) -> **<= 4,560 per P, <= 9,120 for both.**
**Campaign ceiling ~24,600 calls.** No arm, seed or retry is added after results are seen.

## Order
101 -> 102 -> 103 (one driver, no edits between cohorts) -> AV4 (P=20, then P=50) -> AV5 package -> AV6.

## Amendment, 2026-10-02 (author decision)

Human audit (AV5): **deferred**. The author decided that this manuscript will not include human
annotation unless reviewers request it. The decision was made before any LER-v2 score was read and
changes no inference. `av5_build_package.py` and `av5_score_human.py` stay in the repository for a
reviewer request; no package is built or published. The order becomes:
101 -> 102 -> 103 -> AV4 (P=20, then P=50) -> AV6.

## Amendment 2, 2026-10-03 (defect found after the first AV4 run)

The first corrected open-domain run (2 Oct 20:13 to 3 Oct 08:40 UTC) is **invalid**: the BGE-M3 model
directory has no tokenizer files, so every word became `<unk>` and the dense retriever returned
length-only scores (reconciliation row N9). The defect was found from the implausible abstention rate
(77% against 52% historically). No accuracy was computed on that run, and it is archived unscored in
`AV4_invalid_missing_tokenizer/`. AV4 is rerun with the identical design, adding only the official BGE-M3
tokenizer (`models/hf/bge-m3-safetensors-tokfix`, same weights) and fail-fast guards. Closed-pool results
(AV2/AV3) are unaffected, because their candidate set is the whole pool and the cross-encoder scores every
passage.
