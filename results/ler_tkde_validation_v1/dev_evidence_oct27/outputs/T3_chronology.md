# T3. Historical sequence (what preceded which design decision)

Dating evidence used: dates embedded in directory and file names, dated documents, run manifests (the development cascade manifests carry no start time) and the repository's git log (which begins only on 2026-09-30). Filesystem timestamps were used only as corroboration (seed 43/44 sampling). Entries marked ★ are the observations that the design document itself cites as motivation.

| Date | Event | Evidence | Status |
|---|---|---|---|
| 2026-06-13 | dev300 seed-42 cohort sampled (RECOVER era) | `outputs/dev300_random_seed42_20260613_014358` | recorded |
| 2026-06-16/17 | dev300 seed-43/44 cohorts sampled and the cached "verified strong baselines" run | `reports/dev300_random_seed4{3,4}_verified/sampled_official_files/sample_manifest.json` (seed, sizes; no timestamp) + directory metadata | recorded (date corroborated by metadata only) |
| 2026-08-18 | prior system reproduction package | `reports/RECOVER_EXACT_REPRO_20260818_075224` | recorded |
| 2026-09-07 | seed-42 reference backbone answers and candidate bank collected (defines the 302 abstentions) | `reports/listwise_frozen_verifier_dev300_confirmatory_v1/nohup_launcher_20260907_*`; `RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/PROVENANCE_AUDIT.json` | recorded |
| 2026-09-10 | five-control collection on the 302 frozen abstentions (prior RECOVER branch vs retry / larger pool / query rewrite / learned context) | `reports/recover_controlled_mechanism_collection_v1/run_20260910_053040`; `RESEARCH_PROTOCOL.md` (rule 7: "seed42 dev900 is development data") | recorded |
| 2026-09-11 | live300 conditional run (prior RECOVER branch as fallback): 94 abstentions, 16 recovered | `run_20260911_075449_XRMkMX` (manifest, status PASS); `RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL/RESEARCH_REPORT.md` dated 2026-09-11 | recorded |
| 2026-09-22 ★ | post-hoc diagnostics of the live run and of the 302 collection: 30 / 64 (live) and 84 / 200 / 14 (historical) title-level coverage; 57 / 64 missing exactly one document; beam search lost coverage 25 / 30; title-link and cross-encoder pilots | `diagnostics_20260922/*.output.txt` (README dated 2026-09-22); `DESIGN_AND_PROTOCOL.md` ("Date: 2026-09-22 … Written before the full trigger runs were scored") §2 | recorded, dated, cited as motivation |
| 2026-09-22/23 | anchored recovery cascade built and run: live94 (7 variants), hist302 (2), seed43/44 (2 each); hypotheses H-A…H-E frozen in the design document before scoring | `DESIGN_AND_PROTOCOL.md` §4–5; `RESULTS_DEV300_THREE_SEEDS.md` ("Date: 2026-09-23"); `PROJECT_HISTORY.md` Phases 2–4 | recorded (run start times not archived) |
| 2026-09-24 | exposure registry built (140 files; 945 / 972 / 858 questions excluded); held-out cohorts drawn | `results/heldout/exposure_cascade/PROVENANCE.md` ("Built 2026-09-24") | recorded |
| 2026-09-23 → 25 | first held-out campaign (LER v1, title-keyed identity): 1,517 abstentions, 495 A / 1,022 B / 0 C (title level) | `TECHNICAL_REPORT.md` v1 2026-09-28, v2 2026-09-30; `PROJECT_HISTORY.md` Phase 6 | recorded |
| 2026-09-30 → 10-01 | publication repository and manuscript draft | git log (`caac18f` … `4a90261`) | recorded |
| 2026-10-02 | passage-faithful LER v2 re-run of the 4,500 questions (manuscript evaluation): 1,462 abstentions, 406 A / 1,056 B / 0 C | `AV2_AV3/cohort10*/run_manifest.json` (started 2026-10-02) | recorded |
| 2026-10-19 → 26 | fresh four-policy study, common-reader study, alias-inclusive scoring | `review_closure_v1/four_policy`, `common_reader_v1`, `alias_sensitivity_v1_r3` | recorded |
| 2026-10-27 | this reconstruction | `dev_evidence_oct27/` | retrospective |

What this establishes: the evidence-location diagnosis (2026-09-22) is dated and documented before the cascade runs and before the design hypotheses were frozen, and the three-seed development results (2026-09-23) precede the held-out draw (2026-09-24). What it does not establish: the exact start times of the development cascade runs (no timestamps in their manifests), the internal order of the pilots within 2026-09-22, and the chronology of the prior system's design choices (the conditional trigger itself was adopted in Phase 1, before the 2026-09-22 diagnosis).
