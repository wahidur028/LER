# Anchored Recovery Cascade: dev300 three-seed results and ablations

Date: 2026-09-23. Status: **DEVELOPMENT_DIAGNOSTIC** (Experiments A/B/C of `RESEARCH_PROTOCOL.md`). Not a confirmatory result.

All scoring is post-prediction: the runner never loads gold. Answer normalization is the project's own
`cessa_phase1/evaluation/metrics_answer.py`; MuSiQue takes the best score over answer aliases. Macro F1 weights the
three datasets equally. Confidence intervals are paired stratified question bootstraps, 20,000 replicates, seed 20260922.

## 1. Headline: end-to-end conditional QA on three dev300 seeds

Each cohort is 900 questions (300 per dataset). The backbone is the frozen BGE-M3 hybrid + bge-reranker-v2-m3 top-4 +
gemma4 answer agent. Only questions where the backbone emits exactly `NOT_FOUND` enter the recovery branch; all other
answers are returned unchanged.

| Cohort | Backbone macro F1 | Old RECOVER | **Cascade** | Cascade − backbone (CI95) | Triggers | Abstentions left |
|---|---:|---:|---:|---:|---:|---:|
| seed 42 | 0.5097 | 0.5567 | **0.6071** | +0.0974 [0.0790, 0.1164] | 302 | 302 → 196 |
| seed 43 | 0.5099 | not run | **0.6303** | +0.1204 [0.1005, 0.1411] | 280 | 280 → 150 |
| seed 44 | 0.4953 | not run | **0.6138** | +0.1185 [0.0987, 0.1386] | 306 | 306 → 171 |
| **mean** | **0.5050** | — | **0.6171** | **+0.112** | 296 | 296 → 172 |

Per-dataset macro F1 (backbone → cascade):

| Cohort | HotpotQA | 2Wiki | MuSiQue |
|---|---|---|---|
| seed 42 | 0.686 → 0.755 | 0.498 → 0.660 | 0.345 → 0.407 |
| seed 43 | 0.715 → 0.764 | 0.480 → 0.699 | 0.335 → 0.429 |
| seed 44 | 0.684 → 0.741 | 0.498 → 0.707 | 0.303 → 0.393 |

Supporting facts that hold on every seed:

* **Preservation is exact.** Normal backbone answers changed by the cascade = 0, by construction (verified row by row
  on seed 42's live cohort; guaranteed by the routing contract elsewhere).
* **The BM25 rerank baseline is not a different system on this cohort.** On seeds 43 and 44 it scores 0.5088 and 0.4948
  macro F1 against the BGE backbone's 0.5099 and 0.4953, so the cascade's +0.12 is a gain over both strong baselines.
* **Old RECOVER was only run on seed 42.** Seeds 43 and 44 have no cached RECOVER comparator, so the cascade-vs-RECOVER
  contrast rests on seed 42 (900 questions) and the 302-trigger control collection.

## 2. Trigger-population comparison (the mechanism claim)

Same abstentions, different recovery branch. "Zero-F1" counts admitted answers that score nothing against gold.

Live 94-trigger cohort (100 questions per dataset, 2026-09-11 run):

| Recovery branch | Answered | Exact | Zero-F1 | Trigger macro F1 | Retrieval calls | Gen calls | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| CURRENT_RECOVER (beam search) | 16 | 6 | 5 | 0.143 | 416 | 2.41 | 18.6 s |
| Cascade, stages 1+2 | 43 | 32 | 2 | 0.438 | 0 | 3.35 | 17.3 s |
| **Cascade, stage 2 only** | 39 | **33** | **0** | 0.437 | 0 | **1.56** | **8.6 s** |

Paired bootstrap, cascade (1+2) − CURRENT_RECOVER: **+0.295 [0.189, 0.403]**.

Historical 302-trigger collection (the frozen five-control cohort, seed 42 dev300):

| Recovery branch | Answered | Exact | Zero-F1 | Trigger macro F1 | Retrieval calls |
|---|---:|---:|---:|---:|---:|
| same_evidence_retry | 17 | 9 | 4 | 0.062 | 0 |
| bge_evidence_learned_context | 19 | 8 | 4 | 0.069 | 0 |
| larger_bge_pool | 17 | 9 | 4 | 0.062 | 2 |
| query_rewrite_bge | 38 | 21 | 10 | 0.101 | 2 |
| CURRENT_RECOVER | 59 | 34 | 11 | 0.189 | 231 |
| **Cascade (1+2)** | **106** | **78** | 13 | **0.390** | **0** |

Paired bootstrap, cascade − CURRENT_RECOVER: **+0.200 [0.121, 0.277]**. The cascade beats every control on the same
questions while issuing no retrieval call at all.

## 3. Ablations (live 94 triggers)

| Configuration | Answered | Exact | Zero-F1 | Trigger macro F1 | Gen calls | Latency |
|---|---:|---:|---:|---:|---:|---:|
| Full cascade (stages 1+2, k=2, link-first, retry) | 43 | 32 | 2 | 0.438 | 3.35 | 17.3 s |
| **Stage 2 only (drop the re-read)** | 39 | **33** | **0** | 0.437 | **1.56** | **8.6 s** |
| No retry inside the reader | 43 | 31 | 3 | 0.431 | 1.88 | 9.8 s |
| Legacy reader on the same augmented evidence | 45 | 32 | 2 | 0.466 | — | — |
| k = 1 added document instead of 2 | 32 | 21 | 3 | 0.338 | 3.46 | 17.6 s |
| No title-link-first ordering | 37 | 26 | 2 | 0.382 | 3.40 | 17.4 s |
| With yes/no verification call | 20 | 14 | 1 | 0.214 | 3.96 | 19.6 s |

Readings:

1. **Stage 1 buys a little accuracy at roughly double the cost.** Re-reading the same evidence recovers only 9 of 94
   triggers on its own, and its trigger-subset score is *not* better than CURRENT_RECOVER (delta −0.057, CI includes
   zero). Dropping it halves generation calls and latency for a small accuracy cost, measured on all three cohorts in
   §3b below. On the 94-trigger sample the two configurations were indistinguishable (0.437 vs 0.438) and stage-2-only
   produced no zero-F1 answers at all; **that particular result did not replicate on the larger cohorts**, so the
   honest statement is a cost/accuracy trade-off, not a free win.
2. **The gain is evidence, not prompting.** The archived answer agent, run unchanged on the cascade's augmented
   evidence, scores 0.466 — as good as or better than the new reader. The contribution is finding the missing hop, not
   the new prompt. The grounded reader's value is precision (it rejects ungrounded answers) rather than recall.
3. **Adding two documents matters; adding one is not enough** (0.338 vs 0.438). The second slot covers questions whose
   missing hop is not the top-ranked candidate.
4. **Title-link-first ordering contributes about +0.056 macro F1.** This is a real effect but it exploits dataset structure: HotpotQA
   builds bridge questions along Wikipedia hyperlinks, and 2Wiki (built from Wikidata triples, not hyperlinks)
   requires the bridge entity to be mentioned in the first passage. It must be disclosed as a dataset prior and is
   nearly absent on MuSiQue.
5. **The yes/no verification call is harmful as implemented** (0.438 → 0.214). It rejects correct answers at a high
   rate. Do not ship it; if answer precision must be raised, use an entailment model rather than a second gemma4 call.

### 3b. Stage-2-only versus the full cascade on all three cohorts

The ablation table above is the 94-trigger sample. Repeating the comparison on every cohort:

| Cohort | Metric | Full cascade (stages 1+2) | Stage 2 only | Cost, full → stage 2 only |
|---|---|---:|---:|---|
| live 94 triggers | trigger macro F1 | 0.4376 | 0.4367 | 3.35 → 1.56 gen calls, 17.3 → 8.6 s |
| seed 42, 302 triggers | trigger macro F1 | 0.3895 | 0.3658 | 3.47 → 1.68 gen calls, 19.9 → 10.4 s |
| seed 43, 900 questions | end-to-end macro F1 | 0.6303 | 0.6270 | — |
| seed 44, 900 questions | end-to-end macro F1 | 0.6138 | 0.6091 | — |

Zero-F1 answers among admitted recoveries: live 94 — 2 (full) vs 0 (stage 2 only); seed 42 — 13 vs 11;
seed 43 — 14 vs 8; seed 44 — 17 vs 14. Stage 2 only is consistently at least as precise, but the "zero wrong answers"
figure was specific to the small sample.

**Recommendation.** Report stage-2-only as the efficient default: it costs about half the generation calls and half the
latency for a loss of roughly 0.02 trigger macro F1 and 0.004 end-to-end macro F1, and it is never less precise. Report
the full cascade as the accuracy-maximising variant. Both beat every baseline by a wide margin.

End-to-end, stage 2 only: seed 43 macro F1 0.6270 (+0.1170 over backbone, CI [0.0975, 0.1371]), seed 44 0.6091
(+0.1139, CI [0.0946, 0.1334]).

## 4. Where the remaining abstentions are

After stage 2, on the 302-trigger cohort, 176 of 274 evidence sets cover every gold document (incumbent: 84), and
evidence coverage never decreases. Yet 183 of those triggers still return `NOT_FOUND`. The residual failure is
therefore overwhelmingly a **reader** failure on sufficient evidence, concentrated in MuSiQue (trigger macro F1 0.120
versus 0.425 on 2Wiki and 0.623 on HotpotQA). This is consistent with published analyses reporting 33 to 53 percent of
multi-hop answer errors at perfect retrieval recall.

## 5. What these results do not establish

* All three cohorts are **development** data. Seeds 42/43/44 were used by earlier experiments in this project, and the
  302-trigger collection was used by the prior control study. No untouched cohort has been run.
* One answer model (gemma4) and one retriever stack. No second LLM family, no open-domain corpus.
* EM/F1 only. No blinded human or LLM-judge correctness audit of the admitted answers.
* The end-to-end numbers for seeds 43 and 44 reuse **cached** backbone answers; the backbone was not re-run.

## 6. Artifacts

All under `reports/recover_anchored_cascade_v1/`:

| File | Contents |
|---|---|
| `trigger_manifest.jsonl`, `trigger_manifest_seed43_44.jsonl` | frozen, label-free trigger lists |
| `live94_grounded/`, `hist302_grounded/`, `dev300_seed4{3,4}_grounded/` | per-trigger rows, run manifests, status |
| `live94_{stage2only,noretry,k1,nolink,verify,legacy}/` | ablation rows |
| `*_scores.txt`, `*_scores.json` | trigger-subset scoring |
| `live300_end_to_end.txt`, `dev300_seed4{2,3,4}_end_to_end.txt` | end-to-end conditional scoring |

Reproduce any scoring with `score_cascade.py` (trigger subset) or `end_to_end.py` / `end_to_end_baseline.py`
(end to end), using the `care` conda Python.
