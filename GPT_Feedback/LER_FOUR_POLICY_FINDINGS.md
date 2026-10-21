# Four-policy comparison: findings

20 October 2026. One fresh execution block per cohort, all four policies interleaved, pre-registered in
`../PROTOCOL.md` (sha256 `c431f504…`) before the first scored request. A prospectively specified follow-up on
already-evaluated cohorts, not a new unseen test set. Validation: PASS on every check (`validation.json`).

## What was run
- Cohorts 1 / 2 / 3: 473 / 496 / 493 recorded abstentions; recorded initial answers, E0 and pools reused; the
  backbone was not rerun. 5,848 scored repair invocations, **9,603 scored generations** (cap 11,696), 0 errors,
  0 abnormal finishes, at most one retry per arm. Arm order rotated per trigger (cyclic Latin square; each
  rotation used 118–124 times per cohort). Wall time 17.0 h (05:40–22:36 UTC, 19 Oct); the smoke estimate was 13.7 h.
- Same reader for every arm: gemma4:latest, digest `c6eb396d…`, greedy, num_ctx 32,768, 1,800-character clip,
  P1 admission, one retry. Reused artifact: the recorded question-only ranking (Append two / four); LER
  recomputes its conditioned ranking (measured).

## Accuracy (end-to-end dataset-macro over 1,500 questions per cohort; project scorer)

| Policy | Cohort 1 F1 / EM | Cohort 2 F1 / EM | Cohort 3 F1 / EM | Mean ± SD (ddof = 1, across cohorts) F1 | EM |
|---|---|---|---|---|---|
| Append two | 0.5829 / 0.4813 | 0.5700 / 0.4707 | 0.5837 / 0.4893 | 0.5789 ± 0.0077 | 0.4804 ± 0.0094 |
| Append four | 0.6147 / 0.5133 | 0.6136 / 0.5133 | 0.6180 / 0.5200 | 0.6154 ± 0.0023 | 0.5156 ± 0.0038 |
| Title only | 0.6092 / 0.5047 | 0.6013 / 0.5013 | 0.6149 / 0.5167 | 0.6084 ± 0.0068 | 0.5076 ± 0.0081 |
| LER | 0.6223 / 0.5193 | 0.6161 / 0.5133 | 0.6344 / 0.5353 | 0.6243 ± 0.0093 | 0.5227 ± 0.0114 |

The across-cohort SD describes variation between cohorts (one block each); it is not model-call variability.
Official-scorer F1 is 0.004–0.005 lower for every cell and changes no ordering (`cohort_accuracy.csv`).

## Pre-registered contrasts (paired bootstrap, 20,000 replicates, seed 20261002)

**Family A, aggregate 4,500 questions, 9 cohort×dataset strata; 95% and Bonferroni 98.3333% intervals:**

| Contrast | ΔF1 | 95% | 98.33% | relative (aggregate means / mean of cohort ratios) | ΔEM | 95% |
|---|---|---|---|---|---|---|
| LER − Append two | +0.0454 | [+0.0381, +0.0527] | [+0.0363, +0.0544] | 7.84% / 7.85% | +0.0422 | [+0.0349, +0.0496] |
| LER − Append four | +0.0088 | [+0.0028, +0.0148] | [+0.0015, +0.0162] | 1.43% / 1.43% | +0.0071 | [+0.0013, +0.0131] (98.33%: lower bound 0.0000) |
| LER − Title only | +0.0158 | [+0.0107, +0.0210] | [+0.0096, +0.0222] | 2.60% / 2.60% | +0.0151 | [+0.0100, +0.0204] |

**Family B, cohort-specific (dataset strata); 95% and Bonferroni 99.4444% intervals, ΔF1:**

| Contrast | Cohort 1 | Cohort 2 | Cohort 3 |
|---|---|---|---|
| LER − Append two | +0.0394 [+0.0273, +0.0517]; 99.44% [+0.0219, +0.0571] | +0.0461 [+0.0336, +0.0590]; [+0.0283, +0.0645] | +0.0507 [+0.0378, +0.0641]; [+0.0319, +0.0693] |
| LER − Append four | +0.0076 [−0.0020, +0.0172] | +0.0025 [−0.0083, +0.0130] | +0.0163 [+0.0057, +0.0272]; [+0.0017, +0.0314] |
| LER − Title only | +0.0131 [+0.0044, +0.0220]; [+0.0009, +0.0259] | +0.0148 [+0.0058, +0.0241]; [+0.0020, +0.0280] | +0.0195 [+0.0105, +0.0289]; [+0.0068, +0.0330] |

Seven of the nine cohort-specific intervals exclude zero even at 99.4444%; **LER − Append four includes zero in
cohorts 1 and 2**, so superiority over Append four is established in aggregate and in cohort 3, not in every
cohort. Trigger-level F1 (secondary): LER − Append two +0.134 / +0.151 / +0.143; LER − Append four +0.031
[−0.009, +0.070] / +0.004 [−0.033, +0.041] / +0.061 [+0.024, +0.100]; LER − Title only +0.042 / +0.064 /
+0.062 (all three exclude zero).

**Family C, control versus control (exploratory, aggregate):** Append four − Append two +0.0366 [+0.0301,
+0.0431]; Title only − Append two +0.0296 [+0.0223, +0.0370]; Append four − Title only +0.0070 [+0.0004,
+0.0134] (98.33% interval includes zero).

**Per dataset (exploratory):** the LER − Append two gain is concentrated in 2WikiMultihopQA (+0.076 / +0.107 /
+0.130, all excluding zero); HotpotQA +0.015 / +0.023 / +0.006 and MuSiQue +0.027 / +0.008 / +0.017 include zero
in at least one cohort. LER − Append four has negative point estimates on MuSiQue in cohorts 2 and 3 (−0.017,
−0.005) and on HotpotQA in cohort 2 (−0.002), all with intervals including zero; it is positive and excludes zero
only on 2Wiki (cohorts 2 and 3). LER − Title only excludes zero on MuSiQue in all three cohorts and on 2Wiki in
cohort 3.

## Trigger outcomes (exact / partial / zero-overlap / abstained)
Cohort 1: LER 153/24/18/278; Append two 96/21/15/341; Append four 144/21/19/289; Title only 131/27/9/306.
Cohort 2: LER 161/39/19/277; Append two 97/28/17/354; Append four 161/31/21/283; Title only 143/30/17/306.
Cohort 3: LER 171/36/25/261; Append two 102/23/19/349; Append four 148/31/27/287; Title only 143/33/20/297.
LER's zero-overlap admissions (18 / 19 / 25) are not lower than the controls'.

## Resources (repair stage, pooled trigger-weighted means over 1,462 triggers)

| Policy | Reader tokens | prompt / completion | Generations | Retries (c1/c2/c3) | CE pairs | Selection s (CE s) | Reader s | Total repair latency s | Passages displayed |
|---|---|---|---|---|---|---|---|---|---|
| Append two | 3,014 | 1,787 / 1,227 | 1.728 | 354/354/357 | 0 | 0 | 10.69 | 10.69 | 6 |
| Append four | 3,282 | 2,071 / 1,211 | 1.620 | 300/299/307 | 0 | 0 | 10.64 | 10.65 | 8 |
| Title only | 2,848 | 1,674 / 1,174 | 1.637 | 316/307/308 | 0 | 0 | 10.23 | 10.24 | 6 |
| LER | 2,732 | 1,600 / 1,133 | 1.583 | 290/290/273 | 10.9 | 0.224 (0.222) | 9.84 | 10.07 | 6 |

- Timing boundaries: selection s = digest/query preparation plus conditioned cross-encoder scoring (measured
  around `ler_select`; attributed to LER); reader s = sum of client-side request wall times; total repair
  latency = selection + candidate pick + reader; shared preparation (extractor, options, link flags, cached
  ordering) is 1.1–1.2 s per block in total and unattributed. Serial requests, one server; no cache effects
  separated.
- Reconstructed full-policy cost per question (recorded backbone added once; cohort 1 / 2 / 3): LER 2,594 /
  2,648 / 2,607 tokens and 16.8–16.9 cross-encoder pairs; Append two 2,682 / 2,726 / 2,716 and 13.3; Append four
  2,765 / 2,812 / 2,809 and 13.3; Title only 2,632 / 2,669 / 2,661 and 13.3. Reconstructed, not newly measured
  wall time.
- Memory profile (2 s sampling around each block, `memory_profile.csv`): device GPU peak 8,667–8,683 MiB against
  a 5,329–5,333 MiB loaded-reader baseline (about 3,340 MiB above baseline, the cross-encoder process); runner RSS
  peak 1.55–1.56 GB; Ollama RSS 11.5–12.1 GB. Per-process GPU attribution is unavailable in this container;
  system RAM is a shared host and not attributable to a policy.

## What the results support
1. LER is more accurate than the equal-budget Append two in aggregate and in every cohort (all intervals, including
   the 99.4444% ones, exclude zero), at fewer reader tokens and generations, with about 11 extra cross-encoder
   pairs and 0.22 s of scoring per trigger.
2. LER is more accurate than Title only in aggregate and in every cohort (all intervals exclude zero), at fewer
   reader tokens and generations. This measures the benefit of adding the conditioned reranker to title
   guidance, not conditioning in isolation.
3. Against Append four (a larger budget), LER is higher in aggregate (+0.0088 [+0.0028, +0.0148]) and in cohort 3,
   but not established in cohorts 1 and 2, and per-dataset point estimates on MuSiQue are negative. LER uses 17%
   fewer reader tokens than Append four. State this as a trade-off with a small, not-everywhere-established
   accuracy edge.
4. Relative improvement over Append two: 7.84% (aggregate means), 7.85% (mean of cohort ratios); the earlier
   8.42% figure is not reused.
5. Separate executions agree in direction: LER − Append two was +0.0402 and +0.0453 in the two earlier cohort-1
   executions, +0.0482 and +0.0527 in the three-block cohort-2/3 campaign (not pooled here).

## What remains unresolved
- Whether conditional repair beats unconditional initial top-6/top-8 reading under one reader contract (not
  tested here).
- Dataset-level generality: gains concentrate in 2WikiMultihopQA.
- Within-cohort execution variability for this campaign (one block per cohort; see the separate three-block
  campaign for cohorts 2 and 3).
- Whole-pool re-reading remains more accurate than every policy here (main evaluation).

Files: `policy_scores.csv` (18,000 rows), `repair_outputs.jsonl` (5,848), `request_ledger.csv` (9,603),
`cohort_accuracy.csv`, `dataset_accuracy.csv`, `across_cohort_summary.csv`, `paired_contrasts.csv`,
`resources.csv`, `memory_profile.csv`, `table_accuracy.tex`, `table_accuracy_panel.tex`, `table_resources.tex`,
`validation.json`. Raw prompts/responses stay on the server: `four_policy/cohort10{1,2,3}/{repair,requests}.jsonl`
(hashes in `raw_record_hashes.json`).

## Addendum, 21 October 2026: question-type sensitivity (exploratory)
Specified after the primary evaluation; CPU only; nothing above changes. Excluding the 329 2WikiMultihopQA
bridge_comparison questions (4,171 remain; the nine strata keep equal weight), LER − Append two is +0.0222
[+0.0159, +0.0286], LER − Append four +0.0037 [−0.0018, +0.0093] and LER − Title only +0.0118 [+0.0069, +0.0167].
The gains over Append two and Title only survive, including the three-contrast adjustment. The advantage over
Append four becomes uncertain, which does not establish equivalence. The excluded questions carry 56.8% / 70.6% /
26.7% of the original matched F1 gains; these are matched-selection gains, not the repair-policy gain over the RAG
baseline. Title guidance remains active, the remaining benchmarks are still Wikipedia-derived, and the intervals
do not measure execution variation. Details: `../../question_type_exclusion/REPRODUCTION.md`.
