# AV1 — Passage identity, what reaches the reader, and the reader contract

**Status: COMPLETE_VALID** for inspection and tests (no model inference; the e0 check used the
cross-encoder only). Scripts: `tkde_validation/av01_audit.py`, `av01_open_domain.py`, `test_v2.py`,
`ler_v2_runner.py --mode e0-check`. Ledger: `AV1_CASE_LEDGER.csv` (one row per historical trigger).
Reconciliation of every audit observation: `../audit_reconciliation.csv`.

## 1. Passage identity
All three loaders build `evidence_id = "<title>__<index>"` — a unique per-question identity — but every
downstream component keyed on the title (`source_doc_id`):

| Where | Rule | Historical effect (1,517 triggers) |
|---|---|---|
| Backbone `_dedup` | lower-cased title; keeps the higher retrieval score | **1,328 passages in 440 trigger pools never scored** by the cross-encoder; 243 triggers have a gold passage inside such a group |
| Repair incumbents (`cascade_runner` `bymap`) | `tnorm` title; keeps the **last** passage | **319 triggers AMBIGUOUS** (MuSiQue 307, 2Wiki 12, HotpotQA 0) |
| Repair candidates (`hop_completion`) | excludes every passage whose `tnorm` title matches an incumbent | same 319 triggers lost at least one legitimate candidate |
| Gold coverage / taxonomy | `tnorm` title | 244 triggers have a gold title shared with a non-gold passage |
| Judge and annotation inputs | global `(dataset, tnorm title) -> text` map over the whole cohort | judge saw a different passage on 31/184 items; annotation items on 31/141 |
| Open-domain union corpus | exact title; keeps the first | 1,658 distinct MuSiQue passages dropped; 212/500 MuSiQue questions lost a gold passage |

Ledger classes: **1,198 UNAMBIGUOUS_RECONSTRUCTION, 319 AMBIGUOUS, 0 MISMATCH**. No historical row stores
passage identity, so no historical case can be classed EXACT.

**Migration check (cohort 101, cross-encoder only).** The LER-v2 backbone (every passage scored, identity by
`pid`) selects **exactly the historical four passages, in order, on 1,214/1,214 questions without duplicate
titles**; on the 286 duplicate-title questions it reproduces the order on 128 and the set on 133. The ID
migration is therefore provably neutral wherever titles are unique, and changes the selected evidence on
~10% of questions (all MuSiQue or 2Wiki).

## 2. What reached the reader (historical)
Historical runs logged neither rendered prompts nor raw outputs, so levels 3-4 of the plan's visibility
ladder (support survives clipping and formatting; request fits the window) are **UNAVAILABLE** for
LER-v1. What can be reconstructed: 56 admitted answers had a passage longer than the 1,800-character clip;
**0** admitted answers were grounded only in text beyond the clip. LER-v2 logs every rendered request, raw
response, `done_reason` and token count, and AV2 reports all four levels.

## 3. The reader contract actually run
`GroundedReader` asks for a quote but admits on `grounded` alone (yes/no always; named option by
construction; otherwise the answer string must occur in the unclipped evidence). **74/622** admitted
answers had `quote_found = False` (56 span, 18 named-option); **221/622** admissions were named-option
answers. Declared as policy **P1 (permissive)** in `READER_CONTRACT.md`; a strict-visible P2 verdict is
logged in LER-v2 as a retrospective filter only.

The backbone's `NOT_FOUND` arises on five paths in `AnswerAgent`, several of them post-processing
guardrails rather than model refusals; historical raw outputs were not logged (**UNRESOLVED** for
LER-v1; measured in LER-v2).

## 4. Other code facts
* Oracle arm: appends exactly k=2 on 483/483 triggers (gold first, filler after); full title coverage on
  464; 18 triggers miss more than two gold titles. A fixed-budget gold-prioritized reference, not a ceiling.
* `random` arm: seeded with process-randomized `hash()` — not reproducible across processes.
* `hybrid_alpha = 0.5` is consumed only by the no-rerank direct-hybrid baseline, never by the backbone.
* Reader non-determinism: two identical-configuration cohort-102 runs with identical inputs disagree on
  53/529 final answers.
* Open domain: pools equal BM25 top-P in order on 1,500/1,500 questions at both P — the dense list never
  contributed.

## 5. Regression tests (gate for inference)
`../tests/AV1_REGRESSION_TESTS.json`: **21/21 pass**, including six NEGATIVE tests that reproduce each
historical defect on the historical code (same-title candidate excluded; wrong incumbent rebuilt; backbone
dedup drops a passage; `hash()` seeding; fixed-budget oracle) and four contract tests that document what P1
admits (no-quote answers, named options without evidence) rather than enforcing a policy never run.
