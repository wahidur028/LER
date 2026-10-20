# Pre-registration: conditional top-8 control (review closure, section 6)

Written 2026-10-08, **before any code change or run for this experiment**. The design follows section 6 of the
reviewer's request (`LER/GPT_Feedback/LER_CLAUDE_REVIEW_CLOSURE.txt`). The author authorized it on 2026-10-08.

## Status and scope
- **Status:** a supplementary execution on the already-exposed cohort-1 questions. It is **not** a new held-out
  test set, and it changes none of the existing results.
- **Purpose:** test whether LER's selector does better than simply widening the cached question-only ranking
  while keeping every committed answer.
- **What it cannot establish:** universal optimality, equivalence, semantic correctness, or the provenance of
  earlier runs.

## Inputs (identities checked at run time)
- **Triggers:** the 473 cohort-1 abstentions of the main evaluation's backbone run,
  `AV2_AV3/cohort101/backbone.jsonl`, sha256 `410a9acabc1e1dee213e6824aa430208f854c3f0c500a0839fe6d64be82c26d4`.
- **Questions:** the cohort-1 dataset files `reports/recover_untouched_test_v1/cohorts/seed101/*_test500_seed101.jsonl`,
  as recorded in the backbone manifest.
- **E0:** each trigger's exact backbone passages. Pids and text hashes are checked against the backbone run, as
  in every arms run.
- **Repository state when this was written:** LER `e1108eaa804d75c9040c7a3be506a67b2c50044a`.

## Arms
All three arms run on the same triggers, in one new execution (`arms_v2_runner.py`).
- **A, `LER_k2`:** conditioned cross-encoder ranking plus the link prior; append 2.
- **B, `Q_NOLINK`:** the backbone's cached question-only cross-encoder order; append 2. This is the equal-budget
  control.
- **C, `Q_TOP8_CONDITIONAL`** (new arm, added after this protocol was written): the backbone's cached
  question-only order; append the next 4, giving 8 passages in total.

Rules common to all three:
- Every arm keeps E0 and every non-trigger backbone answer. Repair runs only on the 473 triggers.
- C is a different accuracy/resource point. It is not an equal-passage-budget ranking ablation.
- **Reader:** the same `GroundedReader` for all three arms, with:
  - P1 admission;
  - an 1,800-character display clip;
  - one retry on an initial NOT_FOUND;
  - gemma4:latest at the pinned digest c6eb396d…;
  - temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32,768, the default thinking mode;
  - one request at a time.

  This is exactly the protocol of the ablation run.
- **Arm order:** rotated by trigger index (`order = arms[t % 3:] + arms[:t % 3]`). This is a balanced schedule,
  fixed now, with arms given in the order A, B, C.
- **Selection work:** A recomputes the conditioned ranking with the same cross-encoder and query as every LER run,
  and that work is charged. B and C reuse the backbone's question-only scores, so they spend no new
  cross-encoder pairs.

There is no new training, no retrieval call, no tuning of k, and no post-hoc choice of the best arm.

## Budget and smoke
- **Smoke:** `--limit-triggers 1`, i.e. one trigger per dataset, 3 triggers × 3 arms. It is written to a
  separate directory and counted as a separate cost category. It checks execution only; accuracy is not read.
- **Full run:** at most 3 × 473 × 2 = 2,838 reader-generation requests under the one-retry contract.
- One execution only:
  - no repeats;
  - no extra seeds;
  - no added datasets;
  - no reruns to change an interval.
- **If the run cannot complete:** an interrupted run is resumed by the same command (rows are appended per trigger,
  and a fingerprint guard refuses to resume under changed code). If it still cannot complete, the incomplete
  coverage is reported. No question is silently dropped.

## Estimands and analysis
Scoring and bootstrap:
- **Scoring:** the project scorer is primary and the official scorer is a sensitivity check. Both are the frozen
  `GoldV2` implementation in `score_v2.py`.
- **Bootstrap:** paired and stratified by dataset (`common.stratified_bootstrap_delta`), with 20,000
  replicates and seed 20261002. Datasets are weighted equally, and each contrast is bootstrapped directly in the
  stated direction.

Contrasts:
- **Primary:** A minus C, end-to-end macro F1.
  - It covers all 1,500 cohort-1 keys. Non-triggers keep the backbone answer, so their paired difference is 0.
  - The interval is not a trigger-only interval scaled by a trigger fraction.
- **Secondary:**
  - A minus B, end-to-end macro F1 (a fresh replication of the equal-budget selector contrast);
  - A minus C and A minus B, trigger macro F1, reported separately because trigger prevalence differs by
    dataset;
  - per-dataset differences, EM, abstentions, exact/partial/zero answer counts, and the official-scorer
    sensitivity.
- **Resources:** each reported as its own quantity, never combined into one score:
  - total and repair-only tokens;
  - generation calls;
  - cross-encoder pairs;
  - summed request latency.

## Reporting rules
- Every arm is reported, whichever arm wins.
- An interval that includes zero establishes no difference; it is not a tie or an equivalence.
- A positive accuracy difference at greater token cost is a trade-off, not dominance.
- If C is both more accurate and cheaper, the practical conclusion of the paper is revised. More experiments are
  not added until LER wins.
- **Failures:** failures and retries are included, with intent-to-run denominators. Every call is logged with its
  request id, prompt hash, tokens and latency.
- **Version labels:** the existing main results keep their identity and labels. This execution is labelled
  "supplementary execution on exposed cohort-1 triggers".
