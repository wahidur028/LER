# Development evidence behind LER: reconstruction from the archived records (27 October 2026)

Scope executed: CPU-only, single-process analysis of saved records (`nice -n 19`); no inference, no model-server request, no GPU use; DCR (GPU process, 10 GB) left running and untouched; no manuscript, original result or frozen protocol edited; nothing committed or pushed. Everything new is in `RECOVER/reports/ler_tkde_validation_v1/dev_evidence_oct27/` (`work/reconstruct_dev_evidence.py`, `outputs/`, this report). Input and output hashes: `outputs/validation.json`, `HASHES.sha256`.

## 1. Findings in brief

1. **The development population is real and identifiable.** "300" means two different things in the records: the **live300** cohort of the 2026-09-11 conditional run is 300 questions in total (100 per dataset); the **dev300** cohorts are 300 questions *per dataset*, i.e. 900 per seed, for seeds 42, 43 and 44. Together they contain **2,775 unique questions** (945 HotpotQA / 972 2Wiki / 858 MuSiQue), exactly the set the 2026-09-24 exposure registry excluded. They overlap one another (52–62 questions between seed pairs, 17–23 with live300) and overlap the **4,500 evaluation questions in zero cases** (T1).
2. **The evidence-location diagnosis was recorded during development, dated 2026-09-22, and precedes the cascade design and runs** (T3). The design document of that date cites it as motivation and freezes the hypotheses "before the full trigger runs were scored". The three-seed development results (2026-09-23) precede the held-out draw (2026-09-24). The chronology of the development cascade runs themselves is known only to the day (their manifests carry no start time).
3. **The recorded development numbers are of two kinds.** The live300 figures (94 abstentions of 300; 30 full / 64 partial title-level coverage; 57 of 64 missing exactly one document) reproduce exactly from the rows and are clean. The seed-42 "historical 302" coverage figures (84 / 200 / 14 or 18) were computed on incumbent sets that the development cascade rebuilt from normalised title ids, dropping 1–4 of the four selected passages on **80 of 302 abstentions** (45 of them lost a selected gold title). On the backbone's actual selection the title-level buckets are **100 / 199 / 3**. All recorded answer-quality numbers (live94 43 / 32 vs 16 / 6; hist302 106 / 78 vs 59 / 34 and the five controls; end-to-end +0.0974 / +0.1204 / +0.1185 with their intervals; the seven live94 ablations) reproduce exactly with the development-time scorer (T6).
4. **Retrospective passage-aware classification of the development abstentions** (T2): per cohort, Class A = 23.5–30.9 %, Class B = 63.9–68.1 %, Class C = 0 (by construction), undetermined 1.1–9.6 % (MuSiQue questions whose gold title occurs more than once in the pool). Over the 896 unique development abstentions: **A 252 (28.1 %), B 585 (65.3 %), C 0, undetermined 59 (6.6 %)**. These are new numbers computed today, not development findings.
5. **What the development evidence supports**: it motivates revisiting the discarded pool after an abstention (Class B is the majority everywhere) and preserving the initial selection (the prior beam search lost coverage in 25 of 30 full-coverage cases). It only *motivates* conditioning on the incumbent evidence (model-free title-link oracle and a cross-encoder pilot; no development ablation isolates conditioning against question-only ranking) and it *inherits*, rather than derives, conditional application (the conditional trigger predates the diagnosis). The mechanism claims rest on the October four-policy study, not on development data.
6. **Recommendation**: the proposed two-stage narrative (development-stage motivation, then evaluation on 4,500 questions) **is supported, with four conditions**: cite the live300 numbers as recorded (title level), cite seed-42 coverage only in its corrected form and labelled retrospective, label every pooled class count as a 2026-10-27 retrospective analysis, and describe the 4,500 questions as disjoint from every development question and from the full exposure registry but not as "unseen" (prior-system training data covered the whole dev sets; model pretraining exposure is unknown). Keep 1,462 abstentions and 72.2 % Class B attached to the 4,500-question evaluation. Minimal wording in §7.

## 2. The development population (brief item 1)

See `outputs/T1_populations.md` for sources. Summary:

| Cohort | Questions | Abstentions (H / 2W / MuS) | Abstention rate | Backbone execution | Dates |
|---|---:|---|---:|---|---|
| live300 | 300 (100 each) | 94 (12 / 34 / 48) | 31.3 % | conditional run of 2026-09-11 | run id `20260911_075449` |
| dev300_seed42 | 900 (300 each) | 302 (33 / 114 / 155) | 33.6 % | reference answers of 2026-09-07 | cohort sampled 2026-06-13 |
| dev300_seed43 | 900 | 280 (32 / 114 / 134) | 31.1 % | cached June baseline rows | sampled June 2026 (metadata 06-16) |
| dev300_seed44 | 900 | 306 (38 / 114 / 154) | 34.0 % | cached June baseline rows | sampled June 2026 (metadata 06-17) |
| unique | 2,775 | 896 (111 / 367 / 418) under the fixed record-selection priority; 900 abstain in at least one execution | — | one record per question: seed42 > live300 > seed43 > seed44 (selection rule, not chronology) | — |

Repeated executions of the same questions (`outputs/T4_repeated_executions.csv`): the 94 live abstentions were run 8 times (prior RECOVER branch + 7 cascade variants including the legacy-reader arm), the 302 seed-42 abstentions 7 times (4 controls + prior branch + 2 cascade variants), the seed-43/44 abstentions twice each (grounded, stage-2-only). Per unique abstention the cascade alone was executed 2 to 11 times. None of these repeats adds questions; every table counts questions, not executions.

Other 300-question sets are **not** development evidence: the October context-ceiling, baseline and cost experiments use a separate 300-question set (`exp_e1_efficiency/cohort`, 100 per dataset) drawn for evaluation; the prior system's RECOVER-era cohorts (`aaai_dev100_*`, `3dataset100_*`, June method runs on seed 42) predate the conditional pivot.

## 3. Chronology (brief item 2)

`outputs/T3_chronology.md` lists every dated artefact. Findings demonstrably recorded during development, with their 2026-09-22 sources: 30 / 64 live coverage split, 57 / 64 missing exactly one document, 25 / 30 coverage lost by the beam search, 10 / 64 reached full coverage by the beam search, title-link oracle 29 / 64, cross-encoder pilot 29 and 37 / 64 (top-2, link-first), 84 / 200 / 14 historical split (defective incumbents, see §4). Development results recorded 2026-09-23: live94 and hist302 cascade scores, three-seed end-to-end gains, seven ablations. Diagnostics calculated now: everything in T2 (passage-aware classes, corrected seed-42 coverage, pooled unique counts), the overlap matrix, the incumbent-reconstruction statistics, the hist302 title-link oracle on the actual selection (81 / 202 vs the recorded 64 / 200 on reconstructed incumbents). Chronology that cannot be established from the records: the start times of the cascade runs within 2026-09-22/23; the order of the pilots within 2026-09-22; whether the stage-1 re-read was dropped before or after the seed-42 results (the results document records both). The LER implementation of September (anchored recovery cascade v1: title-keyed, optional re-read, legacy-reader variant) is distinct from the final passage-preserving, augmentation-first LER-v2 of October; the reader source file is byte-identical across both (sha256 `3fbf799d…`), the runner and the passage identity handling are not (T5).

## 4. Evidence-location diagnosis reconstructed (brief item 3)

Method (`work/reconstruct_dev_evidence.py`): for every development question the pool is the question's own benchmark context (10 / 10 / 20 passages; verified equal to the `pool_size` recorded in every cascade row), the selected passages are the four titles recorded by the backbone execution (live rows `backbone_doc_ids`; seed-42 `same_evidence_retry` witness evidence; seed-43/44 baseline `selected_doc_ids`), the annotated support is read from the benchmark files (HotpotQA/2Wiki supporting-fact titles; MuSiQue `is_supporting` paragraphs), and the baseline output is the recorded backbone answer. A gold passage counts as selected only when its title is among the four and occurs once in the pool; when the title is duplicated in the pool the case is left **undetermined**; Class C would require a gold passage outside the pool and cannot occur in this closed-pool setting. Reader visibility (sentence filter, formatting) is **not** recoverable from the development records and is not claimed. Validation (23 checks, all pass): row counts, cohort ids, trigger sets equal to the frozen manifests, incumbent titles equal across records for live300 and seeds 43/44, pool sizes equal to context sizes.

Results (`outputs/T2_classes_by_cohort_dataset.md`; denominators = initial abstentions):

| Cohort | Abst. | A | B | C | Undetermined | A % | B % | title-level full / partial / none |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| live300 | 94 | 29 | 64 | 0 | 1 | 30.9 | 68.1 | 30 / 64 / 0 (= recorded) |
| dev300_seed42 | 302 | 71 | 202 | 0 | 29 | 23.5 | 66.9 | 100 / 199 / 3 (recorded 84 / 200 / 14–18 on defective incumbents) |
| dev300_seed43 | 280 | 83 | 179 | 0 | 18 | 29.6 | 63.9 | 101 / 177 / 2 |
| dev300_seed44 | 306 | 87 | 196 | 0 | 23 | 28.4 | 64.1 | 110 / 194 / 2 |
| unique (2,775 q) | 896 | 252 | 585 | 0 | 59 | 28.1 | 65.3 | 311 / 578 / 7 |

Per-dataset: Class A is highest on HotpotQA (50–75 %) and lowest on MuSiQue (11–27 %); Class B is 69–71 % on 2Wiki and 68–71 % on MuSiQue; every undetermined case is a MuSiQue question with a duplicated gold title. The historical "none" bucket (no gold title selected) is a sub-case of B.

The seed-42 defect: `cascade_runner.py` (line 266) maps the manifest's normalised incumbent ids back to pool titles with a different normalisation, and silently drops ids it cannot map; the reconstructed incumbent count is 4 on 222, 3 on 58, 2 on 16, 1 on 2 and 0 on 4 of the 302 triggers. The recorded coverage buckets reproduce exactly from the reconstructed sets (84 / 200 / 18), which pins the discrepancy to the reconstruction. This affected only the seed-42 cohort (its manifest was built from normalised control ids); live300 and seeds 43/44 carried original titles and their cascade incumbents equal the backbone selection on every trigger. It also means the recorded hist302 cascade scores were obtained with incomplete incumbents on 80 triggers; they are kept as recorded and should not be cited without this note.

## 5. What the development evidence supports (brief item 4)

| Design choice | Development evidence | Status |
|---|---|---|
| Revisit discarded passages after abstention | Class B is the majority of abstentions in every cohort (63.9–68.1 % passage-aware; 68.1 % live300 as recorded at title level); the pool always contains the support (benchmark property, not a finding) | **motivation**, well supported |
| Condition selection on the initially selected evidence | recorded pilots of 2026-09-22: title-link oracle reaches all missing gold on 29 / 64 live partial cases (reproduced: 29 / 64), cross-encoder conditioned on question + incumbent snippet reaches full coverage on 29 / 64 (top-2) and 37 / 64 with linked titles first (GPU pilot, recorded only); development ablation without link-first ordering 0.382 vs 0.438 on 94 triggers (reproduced). No development arm compares conditioned ranking with question-only ranking; that contrast exists only in the October four-policy study | **motivation only**; mechanism demonstrated later |
| Preserve the initial passages | the prior beam search lost full coverage in 25 / 30 live and 33 / 84 historical cases (recorded 2026-09-22); evicting the lowest incumbent would remove a gold passage in about 4 % (recorded GPU pilot); coverage never decreases by construction in every cascade run | **motivation**; no development comparison of preserve vs replace |
| Apply repair conditionally | the conditional trigger was adopted in Phase 1 (2026-09-11 run) before the diagnosis; development runs show 0 normal answers changed and gains confined to triggers | **inherited design**, consistent with the records |

Class B prevalence does not show that conditioned selection beats alternatives: the hist302 comparison against five controls is a comparison of whole recovery branches (different readers, contexts and budgets) run with the incumbent defect above, and the live94 ablations are single executions on 94 triggers. The only development comparison that isolates a factor is the legacy-reader arm on the same augmented evidence (0.466 vs 0.438), which supports "the gain is in the evidence, not the prompt" on 94 triggers.

Development comparisons verified today (`outputs/T6_recorded_vs_recomputed.json`, development scorer, seed 20260922): live94 cascade 43 answered / 32 exact / macro F1 0.4376 vs prior branch 16 / 6 / 0.1429, Δ +0.2947 [0.1894, 0.4027]; hist302 cascade 106 / 78 / 0.3895 vs prior branch 59 / 34 / 0.1891 and the four other controls, Δ +0.2004 [0.1208, 0.2765]; end-to-end live300 0.5326 → 0.6596 (+0.1270 [0.0918, 0.1638]), seed42 0.5097 → 0.6071 (+0.0974 [0.0790, 0.1164]), seed43 0.5099 → 0.6303 (+0.1204 [0.1005, 0.1411]), seed44 0.4953 → 0.6138 (+0.1185 [0.0987, 0.1386]); all seven live94 ablation arms. Every value equals the recorded one. Differences from the final experiments (reader version, passage identity, cached backbones, scoring variant, statistics, populations) are listed in `outputs/T5_differences_dev_vs_final.md`; historical scores are preserved and the 2026-10-27 recomputation is labelled as such.

Exposure: the 4,500 evaluation questions share no question with the 2,775 development questions (method-development overlap = 0) and none with the 140-file registry (broader project exposure for this method = 0). They are not disjoint from the splits used to train the prior system's support-unit model (100 % of the three dev sets), and exposure through the reader's pretraining is unknown. Do not write "unseen".

## 6. Numbers that can be cited, and where

| Number | Cite as | Source |
|---|---|---|
| 300 development questions (100 per dataset), 94 initial abstentions (31.3 %) | recorded, 2026-09-11 run | `prior_work/live300_conditional_rows.jsonl`; run manifest |
| 30 of 94 abstentions had every annotated document among the four selected passages; 64 lacked at least one that the pool contained; 57 of the 64 lacked exactly one | recorded 2026-09-22, title level | `diagnostics/failure_location.output.txt`, `edit_oracle.output.txt`; `DESIGN_AND_PROTOCOL.md` §2 |
| 29 / 64 / 1 (A / B / undetermined) on the same 94 | retrospective 2026-10-27, passage-aware | this report, T2 |
| 302 abstentions of 900 (seed 42); 100 / 199 / 3 title-level; 71 / 202 / 29 passage-aware | retrospective (corrected); the recorded 84 / 200 / 14 must not be cited without the reconstruction caveat | T2; §4 |
| 280 / 306 abstentions of 900 (seeds 43 / 44); 83 / 179 / 18 and 87 / 196 / 23 | retrospective | T2 |
| 2,775 unique development questions; 896 abstentions under the fixed record-selection priority (seed42 > live300 > seed43 > seed44); A 252 (28.1 %), B 585 (65.3 %), C 0, undetermined 59 (6.6 %); 900 distinct questions abstain in at least one execution | retrospective; the priority is a selection rule, not chronological order | T2 |
| cascade vs prior branch on 94 and 302 abstentions; three-seed end-to-end +0.112 mean | recorded 2026-09-23 (development; seed-42 run with the incumbent defect) | `RESULTS_DEV300_THREE_SEEDS.md`; T6 |
| 1,462 abstentions, 406 A / 1,056 B (72.2 %) | **evaluation**, 2026-10-02 passage-faithful run on the 4,500 questions | manuscript; `AV2_AV3` |

## 7. Suggested wording

See `SUGGESTED_INTRO_WORDING.md`.

## 8. Limitations

* Development records identify passages by title. Passage identity is certain only where the title is unique in the pool; 59 of 896 unique abstentions (all MuSiQue) are undetermined. Sentence-level visibility to the reader is not recoverable.
* The seed-42 cascade runs used defective incumbents on 80 of 302 triggers; the recorded historical coverage and the hist302 cascade scores reflect that defect. The corrected coverage uses the backbone's actual witness evidence of 2026-09-07.
* Seeds 43/44 reuse cached June 2026 backbone answers whose reader version is not named in the row files; the abstention sets of these cohorts are therefore those of a June execution, not of the September pipeline.
* The cross-encoder and swap-harm pilots were GPU runs recorded in September; they were not re-run and are cited as recorded only.
* Development scoring (single reference, MuSiQue aliases) differs from the manuscript's alias-inclusive scoring; development numbers are reported under their own scorer.
* Dates come from directory names, dated documents and manifests; the development cascade manifests have no timestamps, so run order within 2026-09-22/23 rests on the dated results document and the project history.
* No human review of any answer or annotation occurred; nothing here is a human-validated result.
