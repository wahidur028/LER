# AV2/AV3 report: all three cohorts (LER-v2.0)

All three reruns completed on their first attempt under one frozen configuration (fingerprint unchanged):
cohort 101 at 08:19 UTC, 102 at 14:12, 103 at 20:05 on 2026-10-02. Scored with `score_v2.py` and
`hist_vs_revised.py` (CPU). Cohort 101 is the protocol's primary population; 102 and 103 are replications.
This report supersedes `INTERIM_REPORT_COHORT101.md` where the two differ (see §3).

## 1. Gates (all pass, every cohort)
- Triggers: 473, 496 and 493 (1,462 in all; historical 1,517). Each was repaired by both arms.
- Invariants hold: E0 preserved in both arms, appended passages within the pool, no duplicates,
  0 retrieval calls in repair.
- Requests: 3,508, 3,549 and 3,541, every one ending with `done_reason=stop`, with 0 errors and
  0 overflow risk. The largest prompt was 5,129 tokens.
- Determinism probe: a repeated LER request returned the same answer in 19/20, 20/20 and 18/20 cases.

## 2. Primary contrasts (macro F1, project scorer; paired stratified bootstrap, 20,000 replicates)

| Cohort | Triggers | Backbone | LER | Whole pool | **LER − backbone** [95% CI] | Historical gain | **LER − whole pool** [95% CI] |
|---|---|---|---|---|---|---|---|
| 101 (primary) | 473 | 0.5098 | 0.6219 | 0.6342 | **+0.1121** [+0.0971, +0.1277] | +0.1036 | **−0.0123** [−0.0223, −0.0023] |
| 102 | 496 | 0.4936 | 0.6189 | 0.6364 | **+0.1253** [+0.1099, +0.1413] | +0.1228 | **−0.0175** [−0.0274, −0.0076] |
| 103 | 493 | 0.5065 | 0.6394 | 0.6513 | **+0.1330** [+0.1169, +0.1494] | +0.1262 | **−0.0119** [−0.0212, −0.0028] |
| Mean | 1,462 | 0.5033 | 0.6268 | 0.6406 | +0.1235 | +0.1175 | −0.0139 |

- The gain over the corrected backbone replicates on every cohort and is slightly larger than the
  historical gain on each.
- A whole-pool re-read triggered by the same abstention, read by the same reader, is more accurate than
  LER on every cohort, with every interval excluding zero.
- No equivalence claim is made.

## 3. On the triggers (pooled over 1,462)

| Arm | Admitted | Exact | Zero-F1 (rate among admitted) | Prompt tokens per trigger | Total tokens per trigger | Gen. calls per trigger | Σ latency per trigger |
|---|---|---|---|---|---|---|---|
| LER | 658 | 496 | 64 (9.7%) | 1,596 | 2,723 | 1.58 | 10.6 s |
| Whole pool | 747 | 552 | 88 (11.8%) | 3,229 | 4,436 | 1.52 | 11.5 s |

- Zero-F1 rate by cohort, LER vs whole pool: 7.8% vs 13.5% (101), 11.0% vs 10.8% (102), 10.0% vs
  11.3% (103). **The large precision gap in cohort 101 did not replicate.** Pooled, the difference is
  2.1 points and inconsistent by cohort; it is not a claim.
- Marginal tokens per extra exact answer over the corrected backbone:
  - LER: 8,643 / 8,074 / 7,454.
  - Whole pool: 12,931 / 11,499 / 10,998.
- The robust difference is cost: LER sends half the prompt tokens per trigger (49%), uses 61% of the
  total tokens, and accumulates about 8% less request latency.

## 4. Diagnostics
- Passage-level taxonomy, class A share: 29.4%, 29.2% and 24.7%. Pooled: A 406 (27.8%), B 1,056
  (72.2%), C 0. The historical title-level figure was 32.6% / 67.4%.
- ψ_k2 is 0.964, 0.964 and 0.951.
- Trigger provenance: all 1,462 triggers are raw model refusals.
- Historical versus revised:
  - E0 changed on 158 / 171 / 165 questions.
  - Backbone answers agree on 89.6% / 90.4% / 89.2% of the identical-E0 questions (serving variation).
  - The gain rises by +0.009 / +0.003 / +0.007.
  - MuSiQue LER F1: 0.399 → 0.447, 0.395 → 0.422, 0.379 → 0.416.

## 5. Consequences for the manuscript (Track B)
1. The headline effect stands on all three cohorts under passage-faithful identity: mean +0.1235
   (+0.123 at three decimals; 0.12346 before rounding), against +0.1175 (+0.118) historically. Report the LER-v2 values with version labels (handover §6.2).
2. Against the same-reader conditional whole-pool re-read, LER is **less accurate** by about 0.012–0.018
   macro F1 on every cohort. Its advantage is **cost**: half the prompt tokens per abstention and about
   30% fewer tokens per extra exact answer. Do not claim higher precision; the pooled difference is
   small and does not hold on cohort 102. The interim cohort-101 report's "more precise" wording is
   withdrawn.
3. Marker M3: every abstention in the corrected runs is a raw model refusal.
4. Abstract and §I: replace the A/B split with the passage-level 27.8% / 72.2% (pooled; label
   passage-level).
