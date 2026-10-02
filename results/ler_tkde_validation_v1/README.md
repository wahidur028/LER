# TKDE validation campaign (branch `tkde-validation`)

Response to the validation plan in `GPT_Feedback/editonal_experimnts.md`. Historical results and code are
untouched; everything here is new and versioned. Method version for new runs: **LER-v2.0** (passage-faithful
identity; historical readers and admission policy unchanged).

| Package | Status | Where |
|---|---|---|
| AV0 inputs + score reproduction | COMPLETE_VALID — 79/79 historical headlines reproduce; official-scorer re-score moves gains ≤ 0.0007 | `AV0/` |
| AV1 identity, prompt and reader-contract audit | COMPLETE_VALID — all 10 audit observations CONFIRMED, 7 new findings; 21/21 regression tests | `AV1/`, `tests/`, `../../audit_reconciliation.csv` |
| AV2 corrected main evaluation | RUNNING — cohorts 101, 102, 103 under one frozen configuration | `AV2_AV3/` (added when complete) |
| AV3 matched conditional whole-pool comparator | RUNNING — same runs (LER_MATCHED vs POOL_MATCHED on every trigger) | `AV2_AV3/` |
| AV4 corrected open retrieval | READY, queued after AV2/AV3 — corpus manifest + 6/6 fusion tests done | `AV4/` |
| AV5 human audit | WAITING — rebuilt from LER-v2 logged inputs after AV3; the old 141-item package is withdrawn | `annotation/` |
| AV6 claims reconciliation | PENDING | `AV6/` |

Read first: `RERUN_SCOPE.md` (what is reused, rescored or rerun, and why), `READER_CONTRACT.md` (the admission
policy actually run), `protocol_frozen.json` (fixed before any new inference), `MANUSCRIPT_PATCH_MAP.md`.
