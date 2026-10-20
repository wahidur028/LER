# TKDE validation campaign (branch `tkde-validation`)

Response to the validation plan in `GPT_Feedback/editonal_experimnts.md` and to the audit package that
followed it (`GPT_Feedback/LER_TKDE_REPOSITORY_AUDIT.md`, `audit_*.json`, `source_evidence.md`). Historical
results and code are untouched; everything here is new and versioned. Method version for new runs:
**LER-v2.0** (passage-faithful identity; historical readers and admission policy unchanged).

| Package | Status | Where |
|---|---|---|
| AV0 inputs + score reproduction | COMPLETE_VALID: 79/79 historical headlines reproduce; the official-scorer re-score moves gains by ≤ 0.0007 | `AV0/` |
| AV1 identity, prompt and reader-contract audit | COMPLETE_VALID: all 10 plan observations and all 13 audit-package checks CONFIRMED from our own records, 8 new findings (N1–N8); the 319 ambiguous reconstructions resolved by deterministic replay (319/319 reproduce the recorded selection): 89 EXACT, 230 MISMATCH, i.e. the historical repair read a different same-title passage on 230 of 1,517 triggers; 22/22 regression tests | `AV1/`, `tests/`, `audit_reconciliation.csv` |
| AV2 corrected main evaluation | COMPLETE_VALID (2026-10-02): cohorts 101, 102, 103 under one frozen configuration; every gate passes; 473 / 496 / 493 triggers; LER minus backbone, end-to-end macro F1: +0.1121 [+0.0971, +0.1277], +0.1253 [+0.1099, +0.1413], +0.1330 [+0.1169, +0.1494] | `AV2_AV3/REPORT_THREE_COHORTS.md`, `AV2_AV3/cohort*/scores/` |
| AV3 matched conditional whole-pool comparator | COMPLETE_VALID (2026-10-02): same runs (LER_MATCHED vs POOL_MATCHED on every trigger). LER minus whole-pool re-read: −0.0123 [−0.0223, −0.0023], −0.0175 [−0.0274, −0.0076], −0.0119 [−0.0212, −0.0028] (the whole-pool re-read is more accurate). Prompt tokens per trigger, pooled: 1,596 vs 3,229 | `AV2_AV3/` |
| AV4 corrected open retrieval | COMPLETE_VALID (2026-10-04): rerun with the official BGE-M3 tokenizer; every gate passes at both pool sizes. P=20: 711 triggers, LER minus backbone +0.0347 [+0.0262, +0.0439], ψ 20.1%. P=50: 707 triggers, +0.0529 [+0.0423, +0.0639], ψ 32.4%. The first run (2–3 Oct) is invalid because the tokenizer was missing (reconciliation N9; archived unscored in `AV4_invalid_missing_tokenizer/`); scorer `score_av4.py` committed before scoring | `AV4/P20/scores/`, `AV4/P50/scores/` |
| AV5 human audit | DEFERRED (author decision, 2026-10-02): no human annotation in this manuscript unless reviewers request it; the builder is kept, smoke-tested and unused; the old 141-item package is withdrawn | `annotation/` (empty) |
| AV6 claims reconciliation | IN PROGRESS: historical re-scores done (four-arm contrasts, cost accounting over one reference; `av6_historical_rescore.py` regenerates them byte for byte). Post-queue analyses of the corrected main runs done in `AV6/post_queue/`: visibility × outcome, question types, and per-dataset LER minus whole pool. The corrected four-arm contrasts follow the ablation rerun | `AV6/` |
| FULL_V2 full rerun | COMPLETE_VALID 2026-10-06 14:27 UTC: 36 stages, 0 failed. Across all runs, 29,732 reader requests had 0 errors; one request in `context/all_shipped` stopped at the length limit. Finalized 14:32 UTC; every result is in `FULL_V2/RESULTS_SUMMARY.md`, built from score files only. The Search-o1 (EMNLP 2025) and THOR (ACL 2026) baselines (RERUN_SCOPE amendment 3) are complete and scored in `e4/ircot/scores_e4.json` | `FULL_V2/` |
| Review closure | COMPLETE_VALID 2026-10-20 (RERUN_SCOPE amendment 4): offline reanalyses of saved records; conditional top-8 control on cohort 101, LER minus Append four +0.0145 [+0.0042, +0.0250]; confirmation on cohorts 102 and 103 with three blocks each, LER minus Append two +0.0482 [+0.0364, +0.0602] and +0.0527 [+0.0404, +0.0653]; four-policy comparison with one block per cohort, 9,603 generations and 0 errors, aggregate LER minus Append two +0.0454 [+0.0381, +0.0527], minus Append four +0.0088 [+0.0028, +0.0148], minus Title only +0.0158 [+0.0107, +0.0210]; dataset statistics and the closure report are analysis-only. Raw prompts and responses (`*.jsonl`) stay on the server; `four_policy/analysis/raw_record_hashes.json` lists their digests | `review_closure_v1/` (handovers, `confirm/`, `four_policy/analysis/FINDINGS.md`) |

Read first: `RERUN_SCOPE.md` (what is reused, rescored or rerun, and why), `READER_CONTRACT.md` (the
admission policy actually run), `protocol_frozen.json` (fixed before any new inference),
`MANUSCRIPT_PATCH_MAP.md` (rows 1–20: round 1; rows 21–32: round 2, after the audit package),
`audit_reconciliation.csv` (rows A1–A10 and N1–N7: plan observations and new findings; F1–F13: audit
package).
