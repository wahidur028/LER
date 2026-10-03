# TKDE validation campaign (branch `tkde-validation`)

Response to the validation plan in `GPT_Feedback/editonal_experimnts.md` and to the audit package that
followed it (`GPT_Feedback/LER_TKDE_REPOSITORY_AUDIT.md`, `audit_*.json`, `source_evidence.md`). Historical
results and code are untouched; everything here is new and versioned. Method version for new runs:
**LER-v2.0** (passage-faithful identity; historical readers and admission policy unchanged).

| Package | Status | Where |
|---|---|---|
| AV0 inputs + score reproduction | COMPLETE_VALID: 79/79 historical headlines reproduce; the official-scorer re-score moves gains by ≤ 0.0007 | `AV0/` |
| AV1 identity, prompt and reader-contract audit | COMPLETE_VALID: all 10 plan observations and all 13 audit-package checks CONFIRMED from our own records, 8 new findings (N1–N8); the 319 ambiguous reconstructions resolved by deterministic replay (319/319 reproduce the recorded selection): 89 EXACT, 230 MISMATCH, i.e. the historical repair read a different same-title passage on 230 of 1,517 triggers; 22/22 regression tests | `AV1/`, `tests/`, `audit_reconciliation.csv` |
| AV2 corrected main evaluation | RUNNING: cohorts 101, 102, 103 under one frozen configuration. The scorer was smoke-tested on a partial snapshot (values not read): every invariant holds, 0 request errors, 0 overflow risk | `AV2_AV3/` (added when complete) |
| AV3 matched conditional whole-pool comparator | RUNNING: same runs (LER_MATCHED vs POOL_MATCHED on every trigger) | `AV2_AV3/` |
| AV4 corrected open retrieval | RERUNNING since 2026-10-03 21:25 UTC: the first run (2–3 Oct) is invalid because the BGE-M3 tokenizer was missing (reconciliation N9; archived unscored in `AV4_invalid_missing_tokenizer/`); fixed tokenizer, guards, 8/8 tests; scorer `score_av4.py` committed before scoring | `AV4/` |
| AV5 human audit | DEFERRED (author decision, 2026-10-02): no human annotation in this manuscript unless reviewers request it; the builder is kept, smoke-tested and unused; the old 141-item package is withdrawn | `annotation/` (empty) |
| AV6 claims reconciliation | IN PROGRESS: historical re-scores done (four-arm contrasts, cost accounting over one reference; `av6_historical_rescore.py` regenerates them byte for byte); claims register and final report follow AV2–AV5 | `AV6/` |

Read first: `RERUN_SCOPE.md` (what is reused, rescored or rerun, and why), `READER_CONTRACT.md` (the
admission policy actually run), `protocol_frozen.json` (fixed before any new inference),
`MANUSCRIPT_PATCH_MAP.md` (rows 1–20: round 1; rows 21–32: round 2, after the audit package),
`audit_reconciliation.csv` (rows A1–A10 and N1–N7: plan observations and new findings; F1–F13: audit
package).
