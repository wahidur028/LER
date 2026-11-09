# Four-policy matched selection: original records

Arms (one execution per cohort, arm order rotated by trigger index): LER_k2, Q_NOLINK, Q_TOP8_CONDITIONAL, LINK_ONLY.

| Cohort | Backbone questions | Backbone triggers | Block triggers | Repair rows | Request records | Block finished |
|---|---|---|---|---|---|---|
| 101 | 1500 | 473 | 473 | 473 | 3152 | 2026-10-19T11:07:06+0000 |
| 102 | 1500 | 496 | 496 | 496 | 3234 | 2026-10-19T16:53:55+0000 |
| 103 | 1500 | 493 | 493 | 493 | 3217 | 2026-10-19T22:36:08+0000 |

**Layout.** One directory per cohort; populations are never pooled.

* `cohortNNN/four_policy/`: `repair.jsonl` (one row per trigger, all four arms), `requests.jsonl` (every reader
  exchange: rendered prompt, options, raw response, token counts, durations), `run_manifest.json`, `status.txt`.
* `cohortNNN/AV2_AV3_frozen_backbone/`: the `backbone.jsonl` the block read (pool, cross-encoder ranking, E0,
  backbone answer, trigger), with that run's manifest and status.
* `shared/four_policy_PROTOCOL.md`.

**Backbone identity.** Each block's `run_manifest.json` records `config.backbone_run` =
`reports/ler_tkde_validation_v1/AV2_AV3/cohortNNN` and `inputs.backbone` = SHA-256 of its `backbone.jsonl`;
the packaged backbone matches that hash for all three cohorts (see `MANIFEST.tsv`).

**Raw-record identity.** Every `repair.jsonl` and `requests.jsonl` matches the hash written by the four-policy
analysis on 2026-10-20 (`review_closure_v1/four_policy/analysis/raw_record_hashes.json`). The runs themselves do
not hash their outputs.

**Cohort question files.** Recorded in each manifest (`inputs.hotpotqa|2wiki|musique`). Cohort-2/3 files are in
package 3; cohort-1 files are not part of this export.

**Not included.** The smoke block (`four_policy/_smoke/`), derived analysis tables, profiles and logs.

**Scope.** Byte copies of existing files plus a few generated descriptive files (kind `generated` in
`MANIFEST.tsv`). No inference, retrieval, encoding or scoring was run; no frozen code or result was changed;
no manuscript was edited; nothing was committed or pushed.

**Manifest.** `MANIFEST.tsv` maps every packaged file to its original source path (relative to
`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/`), size, SHA-256 and line count, and lists every recorded hash
the file was checked against. The build stops on any mismatch, so every listed check passed.
