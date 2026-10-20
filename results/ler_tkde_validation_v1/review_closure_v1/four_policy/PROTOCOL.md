# Pre-registration: complete four-policy comparison on cohorts 1–3 (one fresh execution block per cohort)

Written 2026-10-19T05:32Z, before any scored request of this campaign. Author-authorized via
`LER/GPT_Feedback/LER_complete_control_experiment_prompt.md` (19 October 2026). A prospectively specified follow-up on
already-evaluated cohorts, not a new unseen test set. No existing run is overwritten; the three-block cohort-2/3
campaign stays separate as execution-stability evidence and is not pooled with this one.

## Why a new campaign
No complete, compatible four-policy execution exists: the cohort-1 ablation execution (5 Oct) has LER, Append two
and Title only but not Append four; the cohort-1 control execution (8 Oct) has LER, Append two and Append four but not
Title only; the cohort-2/3 confirmation blocks have no Append four. Partial executions are not combined.

## Inputs (identities checked by the runner before inference)
- Cohort 1: 473 abstentions of `AV2_AV3/cohort101/backbone.jsonl` (sha256 `410a9acabc1e1dee213e6824aa430208f854c3f0c500a0839fe6d64be82c26d4`);
  questions `reports/recover_untouched_test_v1/cohorts/seed101/{hotpotqa,2wiki,musique}_test500_seed101.jsonl`
  (sha256 `7a9d61f608a8…`, `93e22cbe8a31…`, `eb112e0e4a98…`).
- Cohort 2: 496 abstentions of `AV2_AV3/cohort102/backbone.jsonl` (sha256 `85bf2a51f053bf8af01ca580dfdaa655be56f26152a2aa07fd2ae1e2411673c8`); seed102 files.
- Cohort 3: 493 abstentions of `AV2_AV3/cohort103/backbone.jsonl` (sha256 `340a086ade742d35ad7e1f880f6bd869259680ca9a7a81c0138cd0998caaf1ed`); seed103 files.
- Recorded initial answers, initial passages (E0, pid + text hash verified), candidate pools and triggers are
  reused unchanged; the backbone is not rerun; questions are not resampled.
- Code (sha256): `arms_v2_runner.py` `e72fa2b4fe1a6f3ed8a9a5d94a491efd8a3028a049f5cdfe3ead405526f0e762` (timing boundary fixed
  2026-10-19: selection_s, ce_score_s, reader_s, total_repair_latency_s, shared_prep_s, passage counts, schedule
  rotation recorded; selection logic unchanged); `v2_common.py` `01a58aa750f936a9fff6817a6823a0ed476fbd1d8d23acaa39fbb87ef5bac1eb`;
  `reader.py` `3fbf799d7dc8f3209aaee69410bf62922785376d7a268120132b9b2966b8c502`; `answer_agent.py` `9f7843b97bbaadb0485393946e8be23cebaa3e4a266d26b0d63674db73908057`;
  `support_unit_extractor.py` `4fb117dbc75057a505cded1dfdec5164e1f33b83f798b34a1fbbc086f8198356`.
- Reader: gemma4:latest, Ollama manifest digest `c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb` (pinned;
  the runner refuses any other digest); temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32,768; GroundedReader
  with 1,800-character display clip, P1 admission, existing answer-type/options procedure, at most one retry on
  an initial NOT_FOUND; the evidence-digest settings of every earlier run (snippet 220 characters, m = 4).
  Serial requests; one GPU job at a time (the launcher waits until no other runner uses the GPU).

## Policies (existing arm identifiers; verified against the code)
| Display | Arm | Rule |
|---|---|---|
| Append two | `Q_NOLINK` | recorded question-only cross-encoder order (reused scores), append up to 2 (≤ 6 passages) |
| Append four | `Q_TOP8_CONDITIONAL` | same order, append up to 4 (≤ 8 passages) |
| Title only | `LINK_ONLY` | normalized non-empty title match first, pool order within groups, no scorer, append up to 2 |
| LER | `LER_k2` | title-first, evidence-conditioned cross-encoder ranking, append up to 2 |
All additions come from the cached pool minus E0 by passage identity; E0 order and text are preserved; counts are
upper bounds for small pools. Gold never enters selection, prompting or acceptance. Every arm generates fresh
answers; the only reused artifact is the recorded question-only ranking (deterministic, accounted as 0 new
cross-encoder pairs).

## Schedule
Arm list `LER_k2,Q_NOLINK,Q_TOP8_CONDITIONAL,LINK_ONLY`; for trigger index t (dataset-sorted, within cohort) the order
is the list rotated by t mod 4 (cyclic Latin square: over any four consecutive triggers each arm occupies each
position once; within each dataset the four rotations occur ⌊n/4⌋ or ⌈n/4⌉ times). The actual order and rotation
are recorded per trigger. One block per cohort, in the order cohort 1, 2, 3. Smoke: one trigger per dataset,
cohort 1, all four arms, separate directory, execution check only; its wall time gives the runtime estimate.
Budget: (473 + 496 + 493) × 4 = 5,848 scored repair invocations; ≤ 11,696 scored generations. No early stopping, no
re-selection, no extra blocks. Resume by the same command (fingerprint-guarded); failures reported, never dropped.

## Resources
Per arm and trigger: prompt/completion/total reader tokens incl. retry; generation count; cross-encoder pairs;
selection_s (digest/query preparation + conditioned scoring; attributed to LER only); ce_score_s (forward passes);
reader_s (sum of request wall times); arm_wall_s (pick + reader; excludes selection); total_repair_latency_s =
selection_s + arm_wall_s; shared_prep_s (extractor, options, link flags, cached ordering; per trigger, unattributed);
selected/displayed passage counts; passage ids and text hashes. Full-policy accounting = recorded backbone cost
(prompt/completion tokens, generations, 10/20 cross-encoder pairs, ce_s, request latency per question) added once
to the repair totals, labelled reconstructed. Host RAM / GPU memory: `profile_resources.py` samples every 2 s around
each block (device total, per-process GPU memory, RSS of runner and Ollama); attribution limits stated.

## Frozen analysis
- Scoring: frozen GoldV2, project scorer primary, official scorer as verification; policy = recorded backbone
  answers + the arm's trigger outputs; all 1,500 keys per cohort.
- Primary: end-to-end dataset-macro token F1. Secondary: EM; trigger-level F1/EM; exact/partial/zero/abstained
  counts; per-dataset (exploratory).
- Bootstrap: paired question-level resampling, 20,000 replicates, seed 20261002, the campaign procedure
  (common.stratified_bootstrap_delta re-implemented bit-exactly); strata = dataset for cohort-specific contrasts,
  cohort × dataset (9 strata, equal weight) for aggregate 4,500-question contrasts; quantile convention: sorted
  replicates, index int(alpha/2 × (N−1)) and int((1−alpha/2) × (N−1)), all levels from the same draws.
- Families: (A) three aggregate contrasts LER − Append two, LER − Append four, LER − Title only: 95% and Bonferroni
  98.3333% marginal intervals; (B) nine cohort-specific LER-versus-control contrasts: 95% and Bonferroni 99.4444%;
  (C) all six pairwise policy contrasts, aggregate and per cohort: descriptive; control-versus-control exploratory;
  (D) per-dataset: exploratory. No claim of significance, equivalence or non-inferiority from intervals that
  include zero.
- Summaries per policy: each cohort's F1/EM; mean ± sample SD (ddof = 1) across the three cohort estimates
  (across-cohort variation, not call variability); absolute and relative LER − control per cohort; mean of cohort
  relative improvements, distinguished from the relative improvement of aggregate means; resources with
  denominators, cohort means and pooled trigger-weighted means.
- Validation before any table: all 5,848 trigger×arm keys present; unique request ids; E0 unchanged and equal to the
  backbone's; additions pool-confined; tokens/calls reconciled against the request ledger; scorer agreement.
- Outputs: policy_scores.csv (18,000 rows), repair_outputs.jsonl, request_ledger.csv, cohort_accuracy.csv,
  dataset_accuracy.csv, across_cohort_summary.csv, paired_contrasts.csv, resources.csv, memory_profile.csv (if
  measured), LaTeX accuracy and resource tables, FINDINGS.md, scripts, ZIP.

## Interpretation boundary
Conditional selection policies after the same recorded abstentions. Not evidence about unconditional initial
top-6/top-8 reading, about the cause of abstentions, or about every dataset. Title only measures the benefit of
adding the conditioned reranker to title guidance; Append four tests a larger budget. Adverse results are reported.
