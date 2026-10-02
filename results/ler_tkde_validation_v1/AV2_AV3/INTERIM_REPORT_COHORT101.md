# AV2/AV3 interim report: cohort 101 (primary population)

> **Superseded in part (2026-10-02 21:45 UTC) by `REPORT_THREE_COHORTS.md`.** The precision difference
> reported below (7.8% vs 13.5% zero-F1 among admitted answers) did not replicate on cohorts 102 and 103.
> LER's robust advantage over the whole-pool re-read is cost, not precision.

Run finished 2026-10-02 08:19 UTC (job wall 21,126 s), method LER-v2.0, fingerprint `f69ca1ad37f97962`;
scored 08:23 UTC with `score_v2.py` and `hist_vs_revised.py` (CPU). Cohorts 102 and 103 are still running
under the same frozen configuration and will show whether these estimates replicate.
Scores: `cohort101/scores/scores.json`; comparison with the historical run: `../AV6/hist_vs_revised_cohort101.json`.

## Gates (all pass)
1,500/1,500 questions; 473 triggers, all repaired by both arms. Invariants: E0 preserved in both arms,
appended passages within the pool, no duplicates, 0 retrieval calls in repair. 3,508 model requests:
every one ended with `done_reason=stop`, 0 errors, 0 context-overflow risk, largest prompt 5,129 tokens.
Determinism probe: 19 of 20 repeated LER requests returned the same answer.

## Primary results (macro F1, equal dataset weight; paired stratified bootstrap, 20,000 replicates)

| Contrast | Estimate [95% CI], project scorer | Official scorer |
|---|---|---|
| **AV2**: LER − corrected backbone | **+0.1121 [+0.0971, +0.1277]** | +0.1110 [+0.0961, +0.1267] |
| **AV3**: LER − whole-pool re-read (same reader) | **−0.0123 [−0.0223, −0.0023]** | −0.0118 [−0.0217, −0.0019] |
| Whole-pool re-read − corrected backbone | +0.1244 [+0.1088, +0.1407] | +0.1228 [+0.1073, +0.1390] |

| Policy | Macro F1 | Macro EM | Abstentions | HotpotQA | 2Wiki | MuSiQue |
|---|---|---|---|---|---|---|
| Corrected backbone | 0.5098 | 0.4173 | 473 | 0.6865 | 0.4906 | 0.3524 |
| LER (k=2) | 0.6219 | 0.5187 | 281 | 0.7462 | 0.6723 | 0.4473 |
| Whole-pool re-read | 0.6342 | 0.5280 | 243 | 0.7469 | 0.6872 | 0.4686 |

No equivalence or non-inferiority claim is made (protocol).

## On the 473 triggers

| Arm | Admitted | Exact / partial / zero-F1 | Zero-F1 rate among admitted | Trigger macro F1 | Prompt tokens per trigger | Total tokens per trigger | Gen. calls per trigger | Σ latency per trigger |
|---|---|---|---|---|---|---|---|---|
| LER | 192 | 152 / 25 / 15 | **7.8%** | 0.408 | 1,633 | 2,778 | 1.62 | 10.9 s |
| Whole pool | 230 | 166 / 33 / 31 | **13.5%** | 0.439 | 3,321 | 4,538 | 1.54 | 11.8 s |

- By evidence class:
  - On A (all gold already in E0; 139 triggers), LER answers 46 (32 exact) and the whole pool 44 (25 exact).
  - On B (gold in the pool but not in E0; 334 triggers), LER answers 146 (120 exact) and the whole pool
    186 (141 exact).
  - The whole pool's advantage comes from class B; on class A the extra passages cost exact answers.
- Marginal tokens per extra exact answer over the corrected backbone (whole cohort): LER 8,643,
  whole pool 12,931.
- The P2 strict-visible retrospective filter keeps 174 (LER) and 213 (whole pool) admissions.

## Diagnostics
- Passage-level taxonomy: A 139 (29.4%), B 334 (70.6%), C 0. Historical title-level, cohort 101: 34.8% / 65.2%.
  - HotpotQA 38 / 23; 2Wiki 46 / 122; MuSiQue 55 / 189.
- ψ = 1.0, ψ_k2 = 0.964, ψ_k1 = 0.797.
- Trigger provenance: all 473 triggers are raw model refusals (no post-processing rejections, no
  no-call triggers).

## Historical (LER-v1) versus revised (LER-v2)
- E0 is identical on 1,342 questions and changed on 158. Backbone answers agree on 89.6% of the
  identical-E0 questions, which is the serving-variation level, and on 65.8% of the changed ones.
- Triggers: 483 historical, 473 revised, 432 in common.
- Repair answers agree on 327/356 common unambiguous triggers and 58/76 common ambiguous ones.

| | Historical | Revised |
|---|---|---|
| Backbone macro F1 | 0.5068 | 0.5098 |
| LER macro F1 | 0.6104 | 0.6219 |
| Gain | +0.1036 | +0.1121 |

- Per dataset, LER: HotpotQA 0.7552 → 0.7462 (identity unchanged, so serving variation); 2Wiki
  0.6772 → 0.6723; **MuSiQue 0.3987 → 0.4473**, where the identity correction acts.

## What this changes in the manuscript (for the agent applying Track B)
1. The main effect survives the correction and is slightly larger on the primary cohort.
2. A conditional whole-pool re-read, triggered by the same abstention and read by the same reader, is
   slightly *more* accurate than LER, by 0.012 macro F1. LER's advantages over it are precision (7.8% vs
   13.5% wrong among admitted answers) and cost (about half the prompt tokens per trigger; 33% fewer tokens
   per extra exact answer). It is not accuracy. The paper must present LER as the cheaper, more precise
   repair, not the more accurate one, and must not describe the difference as a tie.
3. Every abstention in the corrected run is a raw model refusal (marker M3).
4. The abstract's A/B split changes once cohorts 102/103 are scored.
5. Exploratory, one cohort only: the error-rate difference and the class-A/B pattern need cohorts 102/103
   before they become claims.
