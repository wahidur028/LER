# Anchored Recovery Cascade: design rationale and frozen evaluation protocol

Date: 2026-09-22. Status: DEVELOPMENT_DIAGNOSTIC. Written before the full trigger runs were scored.

## 1. Problem statement

A frozen multi-hop RAG backbone (BGE-M3 hybrid retrieval, cross-encoder reranking, top-4 paragraphs, fixed
AnswerAgent) returns the explicit sentinel `NOT_FOUND` on 31 to 34 percent of questions. A large share of these are
false abstentions: the corpus (the example's own 10 to 20 paragraphs) always contains the answer. The conditional
method invokes a recovery branch only on `NOT_FOUND` and never changes an ordinary backbone answer. The research
question is which recovery branch recovers the most correct answers per unit of compute while preserving abstention
when the evidence is genuinely insufficient.

## 2. Diagnosis that motivates the design

All numbers come from `reports/recover_conditional_false_abstention_final/diagnostics_20260922/` (gold used only
after prediction). "Live" is the 94-trigger run of 2026-09-11; "historical" is the frozen 302-trigger collection.

| Finding | Live | Historical |
|---|---:|---:|
| Backbone already held every gold document (generator false abstention) | 30 / 94 | 84 / 302 |
| Backbone missing at least one gold document | 64 / 94 | 200 / 302 |
| Of those, exactly one document missing | 57 / 64 | 139 / 200 |
| RECOVER beam search *lost* gold coverage from a full-coverage start | 25 / 30 | 33 / 84 |
| RECOVER reached full coverage from a partial start | 10 / 64 | 31 / 200 |
| RECOVER answered with F1 > 0 given full coverage after search | 10 / 15 | 33 / 82 |
| RECOVER still `NOT_FOUND` given full coverage after search | 4 / 15 | 47 / 82 |
| Gold answer literally in backbone evidence text but absent from the regex candidate-span list | 32 / 51 | 84 / 178 |
| Sentence filter dropped a gold supporting sentence (full-coverage cases) | 2 / 30 | 10 / 84 |

Cost mechanism of the current branch (call-graph audit): retrieval calls scale with beam width times steps times
support units, early stop is hard-coded off, no query cache, the whole question is re-searched for every beam state,
and LLM repair re-runs the whole beam. Measured: 416 retrieval calls and 2.4 generation calls per trigger, 18.6 s,
of which about 15 ms per retrieval call and 3.7 s per generation call.

Model-free and cross-encoder pilots on the partial-coverage triggers (finding the missing gold document inside the
already-retrieved pool of about 11 unselected paragraphs):

| Candidate mechanism | Live n=64, full coverage reached | Historical n=200 | Cost |
|---|---:|---:|---|
| RECOVER beam search (current) | 10 | 31 | ~416 retrieval calls |
| Title link only (pool title mentioned in incumbent text) | 29 (all missing) | 64 | 0 |
| Cross-encoder, query = question + incumbent snippet, top-2 | 29 | 80 | ~11 pairs |
| Same with title-linked documents first, top-1 / top-2 | 28 / 37 | 70 / 108 | ~11 pairs |

Evicting the lowest-scored incumbent would remove a gold document in 4 percent of triggers; the reader accepts up to
8 documents, so augmentation without eviction is used.

Interpretation: false abstentions split into a generator-side population (about one third) and an evidence-side
population (about two thirds) in which the missing hop is almost always a single document that is already in the
pool and is usually name-linked to the incumbent evidence. The current branch is mismatched to both: it discards the
evidence it should keep, searches globally for a local defect, and hands the result to a reader that abstains on
sufficient evidence more than half of the time.

## 3. Method

```text
run backbone
if normalized answer != NOT_FOUND: return it unchanged                      (preservation by contract)
E0 = backbone's selected documents (incumbent); P = backbone's candidate pool
Stage 1: a = GroundedRead(q, E0)                 if a != NOT_FOUND: return a
Stage 2: E1 = E0 + TopK(LocalHopRank(q, E0, P \ E0), k=2)
         a = GroundedRead(q, E1)                 if a != NOT_FOUND: return a
Stage 3 (optional, budgeted): bounded global search; else return NOT_FOUND
```

* LocalHopRank: cross-encoder score s(q ⊕ snippet(E0), d) for d in the pool; documents whose title is mentioned in
  the incumbent text are ranked first. No retrieval call; |P \ E0| cross-encoder pairs.
* GroundedRead: full paragraphs, answer type and question family from the heuristic extractor, options named in the
  question admissible for comparison questions, verbatim support quote required, answer admitted only if grounded in
  the evidence (string-level check) or in the named options; one retry on abstention; optional yes/no verification call.
* Invariants: E0 ⊆ E1 (monotone augmentation), no gold or score used for routing, escalation only on `NOT_FOUND`.
* Expected recovery cost per question = p_NF · [c1 + P(stage 2 | trigger) · (c_hop + c2) + P(stage 3 | trigger) · c3].

## 4. Hypotheses (frozen before scoring)

* H-A (recovery quality): on the frozen trigger population, cascade trigger-subset macro F1 exceeds CURRENT_RECOVER,
  paired stratified bootstrap 95 percent CI excluding zero.
* H-B (cost): cascade uses zero retrieval calls, at most about 16 cross-encoder pairs, and at most 3 generation calls
  per trigger, and lower measured latency than CURRENT_RECOVER.
* H-C (evidence): the fraction of triggers whose final evidence covers all gold documents is higher for the cascade than
  for CURRENT_RECOVER, and the fraction that lost coverage relative to the incumbent is exactly zero.
* H-D (reader versus evidence factorization): `--reader legacy` on the same augmented evidence isolates the evidence
  effect; Stage-1-only isolates the reader effect. Both contributions are reported separately.
* H-E (precision): zero-F1 answers among admitted recovery answers do not exceed CURRENT_RECOVER's share (5/16 live).

## 5. Predeclared runs

| Run | Population | Purpose |
|---|---|---|
| live94_grounded | 94 live triggers | primary development estimate, comparable to the 2026-09-11 run |
| hist302_grounded | 302 historical triggers | larger sample; comparison against all five cached controls |
| live94_legacy | 94 live triggers, archived AnswerAgent as reader | evidence-only effect (H-D) |
| ablations | `--stages 1`, `--stages 2`, `--k-add 1`, `--no-link-first`, `--no-retry`, `--verify` | component attribution |
| fixed_recover (planned) | RECOVER with answer type supplied and heuristic fallback on parse failure | fairer baseline |

Metrics: trigger-subset macro F1 and EM (equal dataset weight), exact / partial / zero-F1 rescues, remaining
abstention rate, gold-doc coverage of final evidence, coverage-loss count (must be zero), generation calls,
cross-encoder pairs, retrieval calls, latency mean/p50/p95. Statistics: paired question-level deltas, stratified
bootstrap with 20,000 replicates, seed 20260922.

## 6. What these runs cannot claim

They are trigger-conditioned and development-exposed (the historical 302 were used by prior control studies; 17 of the
live 300 overlap the dev900 cohort). They establish which recovery branch is better and cheaper on the same
abstentions. The end-to-end conditional claim (macro F1 gain with preservation) requires the fresh, question-disjoint
cohort of Experiment I with the backbone re-run and the preservation check performed. Open-domain first-stage
retrieval and a second LLM are required before any generalization claim.
