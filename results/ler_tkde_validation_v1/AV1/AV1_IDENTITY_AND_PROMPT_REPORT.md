# AV1 — Passage identity, what reaches the reader, and the reader contract

**Status: COMPLETE_VALID** for inspection and tests (no model inference; the e0 check used the
cross-encoder only). Scripts: `tkde_validation/av01_audit.py`, `av01_open_domain.py`, `test_v2.py`,
`ler_v2_runner.py --mode e0-check`, `av1_replay_ambiguous.py` (CPU replay). Ledgers: `AV1_CASE_LEDGER.csv`
(one row per historical trigger, by inspection) and `AV1_CASE_LEDGER_RESOLVED.csv` (after the replay).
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

Ledger classes by inspection: **1,198 UNAMBIGUOUS_RECONSTRUCTION, 319 AMBIGUOUS, 0 MISMATCH**. No historical
row stores passage identity, so inspection alone cannot class any case EXACT.

**Replay of the 319 ambiguous triggers (CPU, `av1_replay_ambiguous.py`).** The backbone's candidate stage
is deterministic given the pool: BM25 top-20 and BGE-M3 dense top-20 over the question's own passages, then
the real `_dedup` (applied twice, as in the backbone), then the cross-encoder. Re-running it fixes which
same-title passage the backbone kept, and the cross-encoder over the replayed candidates must reproduce the
recorded selection (titles, in order) before a case is classed.

| | EXACT | MISMATCH | unverified |
|---|---|---|---|
| Triggers | 89 (all MuSiQue) | 230 (MuSiQue 218, 2Wiki 12; cohorts 74 / 75 / 81) | 0 |

* The replay reproduces the recorded selection on **319/319**.
* EXACT: the repair's title map rebuilt the passages the backbone had read. MISMATCH: at least one incumbent
  was a different passage with the same normalized title (269 swaps in all), so the repair did not read the
  backbone's E0 on **230 of 1,517 triggers (15.2%)**.
* Robustness: every swap is decided by BM25 alone (the kept copy scores above 1, beyond any cosine), which
  is CPU-deterministic; 9 exact BM25 ties are broken by list order, identically in both runs.
* Gold: the swap replaced a gold passage by a non-gold one on **72** triggers and the reverse on **36**;
  43 of the 230 were admitted by the historical repair.
* One exact-title case: the backbone read `Shrek!` (gold); the repair rebuilt `Shrek` (non-gold, same
  normalized title) and abstained (cohort 102, `2hop__126299_396277`).

Consequence: the historical results on these 230 triggers are repairs of a perturbed E0, not of the
backbone's evidence. The passage-faithful re-run (AV2) measures the corrected effect.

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
* Execution-to-execution variation: two nominally identical cohort-102 executions on identical inputs
  disagree on 53/529 final answers (337/529 raw responses differ). The historical records pin neither the
  model digest nor the serving configuration, so serving variation cannot be separated from configuration
  drift. LER-v2 pins both and repeats the first 20 trigger requests as a determinism probe.
* Direct-candidate shortcut: 110/4,500 backbone rows (25/48/37 by cohort) were answered by a deterministic
  candidate shortcut with no model call (`answer_reason` ends in `direct_candidate`).
* Stored stage-2 cross-encoder scores are a title-keyed dict, so under duplicate titles the last score
  overwrites the others. Walking each stored ranked list (`ranked_pool_ids`) against the stored scores
  finds a within-link-group score increase on 45/59/59 triggers (cohorts 101/102/103), all among the
  72/87/84 lists that contain duplicate exact titles and none elsewhere: a logging limitation, not a
  sorting defect. LER-v2 logs (pid, score) pairs.
* Open domain: pools equal BM25 top-P in order on 1,500/1,500 questions at both P — the dense list never
  contributed.

## 5. Regression tests (gate for inference)
`../tests/AV1_REGRESSION_TESTS.json`: **22/22 pass**. Four NEGATIVE tests reproduce historical defects on
the historical code (same-title candidate excluded; wrong incumbent rebuilt; backbone dedup drops a passage;
`hash()` seeding); one documents the fixed-budget oracle; one confirms that the LER-v2 ranking equals the
historical ranking on unique-title pools. Six contract tests document what P1 admits (no-quote answers,
named options without evidence, yes/no without support), what it still rejects (absent spans), the single
retry, and the clipping boundary between P1 and the strict-visible filter, rather than enforcing a policy
never run. (The part-1 version of this paragraph said "six NEGATIVE tests"; there are four, plus the
oracle test.)
