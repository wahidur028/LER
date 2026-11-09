# Common-reader comparison (CR-v1): original records for all nine executions

Units per question: LER_UNIT, TOP6, TOP8; one GroundedReader for all; six unit orders
(`run_manifest.json` `orders`); Ollama 0.34.2; reader digest c6eb396dbd59….

| Cohort | Execution | Questions | Rows | Reader calls (status) | Request records | Started | Finished |
|---|---|---|---|---|---|---|---|
| 101 | 1 | 1500 | 1500 | 6869 | 6872 | 2026-10-21T05:35:55+0000 | 2026-10-21T16:54:14+0000 |
| 101 | 2 | 1500 | 1500 | 6862 | 6865 | 2026-10-22T15:46:28+0000 | 2026-10-23T03:05:41+0000 |
| 101 | 3 | 1500 | 1500 | 6868 | 6871 | 2026-10-24T01:54:00+0000 | 2026-10-24T13:12:16+0000 |
| 102 | 1 | 1500 | 1500 | 6972 | 6975 | 2026-10-21T16:55:06+0000 | 2026-10-22T04:29:09+0000 |
| 102 | 2 | 1500 | 1500 | 6964 | 6967 | 2026-10-23T03:06:38+0000 | 2026-10-23T14:38:17+0000 |
| 102 | 3 | 1500 | 1500 | 6960 | 6963 | 2026-10-24T13:13:11+0000 | 2026-10-25T00:47:23+0000 |
| 103 | 1 | 1500 | 1500 | 6898 | 6901 | 2026-10-22T04:29:17+0000 | 2026-10-22T15:45:52+0000 |
| 103 | 2 | 1500 | 1500 | 6878 | 6881 | 2026-10-23T14:38:49+0000 | 2026-10-24T01:53:53+0000 |
| 103 | 3 | 1500 | 1500 | 6901 | 6904 | 2026-10-25T00:48:23+0000 | 2026-10-25T12:06:47+0000 |

**Layout.** `cohortNNN/executionE/` holds `rows.jsonl`, `requests.jsonl`, `run_manifest.json` and `status.txt`.
Cohorts and executions are kept separate; nothing is pooled or averaged here.

**Backbone identity.** Every manifest records `config.backbone_run` = `reports/ler_tkde_validation_v1/AV2_AV3/cohortNNN`
and `inputs.backbone`. All nine recorded hashes equal the AV2_AV3 `backbone.jsonl` packaged in package 1 (checked
at build time). The protocol hash `inputs.protocol` equals `shared/PROTOCOL.md` (see `MANIFEST.tsv`).

**Raw-record identity.** Every `rows.jsonl` and `requests.jsonl` matches the hash recorded by the frozen CR-v1
analysis on 2026-10-25 (`common_reader_v1/analysis/validation.json`, `inputs`) and the frozen-file lists written
before and after the 2026-10-26 alias scoring update (`common_reader_v1_alias_scoring/frozen_{before,after}.sha256`).
The runs themselves do not hash their outputs.

**Not included.** Smoke runs (`_smoke`, `_smoke_v1.0`), the frozen analysis outputs, profiles and logs.

**Scope.** Byte copies of existing files plus a few generated descriptive files (kind `generated` in
`MANIFEST.tsv`). No inference, retrieval, encoding or scoring was run; no frozen code or result was changed;
no manuscript was edited; nothing was committed or pushed.

**Manifest.** `MANIFEST.tsv` maps every packaged file to its original source path (relative to
`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/`), size, SHA-256 and line count, and lists every recorded hash
the file was checked against. The build stops on any mismatch, so every listed check passed.
