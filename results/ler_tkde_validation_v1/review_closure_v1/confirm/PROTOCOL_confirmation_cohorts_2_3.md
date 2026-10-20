# Pre-registration: confirmation of the matched-budget selection contrast on cohorts 2 and 3

Written 2026-10-16T00:33Z, **before any run of this experiment**. Author-authorized 2026-10-16. It answers the
reviewer's point that the LER-versus-Append-two result (+0.0453 on cohort 1) is a single, exploratory execution on
previously examined questions, and the reviewer's proposed confirmation design (three recorded execution blocks).

## Status and scope
- Supplementary executions on the already-exposed cohort-2 and cohort-3 abstentions. Not a new held-out test set.
- Cohort 1's result stays labelled exploratory. Nothing in the existing results changes.
- Cannot establish optimality, equivalence, semantic correctness, or robustness beyond these cohorts and this reader.

## Inputs (identities checked by the runner at start)
- Cohort 2: the 496 abstentions of `AV2_AV3/cohort102/backbone.jsonl`, sha256 `85bf2a51f053bf8af01ca580dfdaa655be56f26152a2aa07fd2ae1e2411673c8`;
  questions `reports/recover_untouched_test_v1/cohorts/seed102/*_test500_seed102.jsonl`.
- Cohort 3: the 493 abstentions of `AV2_AV3/cohort103/backbone.jsonl`, sha256 `340a086ade742d35ad7e1f880f6bd869259680ca9a7a81c0138cd0998caaf1ed`;
  questions `.../seed103/*_test500_seed103.jsonl`.
- Recorded backbone answers, selected passages (E0, pid + text hash checked) and trigger populations are retained
  unchanged. The backbone is not rerun.
- Code: `arms_v2_runner.py` sha256 `8f72be5d0c90ecb455784b2624fbb1bc59702162a858a4e90af52233fecdb424` (unchanged from the cohort-1 control run); LER repository `e1108ea`.
- Model: gemma4:latest at the pinned digest c6eb396d…; decoding temperature 0, top_p 1, top_k 1, seed 42,
  num_ctx 32,768; default thinking mode; one request at a time (the same serving process as every earlier run).

## Arms (identical repair reader for all: GroundedReader, P1 admission, 1,800-character clip, one retry)
- **LER** (`LER_k2`): conditioned cross-encoder ranking plus the title-link prior; append up to 2.
- **Append two** (`Q_NOLINK`): the backbone's cached question-only cross-encoder order; append up to 2.
- **Title only, no scorer** (`LINK_ONLY`): title-linked candidates first, then pool order; no cross-encoder; append up to 2.
Every arm keeps E0 and every non-trigger backbone answer.

## Execution blocks (three per cohort, separately recorded)
- Block 1 arms list `LER_k2,Q_NOLINK,LINK_ONLY`; block 2 `Q_NOLINK,LINK_ONLY,LER_k2`; block 3 `LINK_ONLY,LER_k2,Q_NOLINK`.
  The runner rotates the order by trigger index within a block, so across the three blocks each trigger is run
  under each of the three starting arms exactly once (counterbalanced).
- Blocks are repeated executions of the same questions, not independent question samples.
- Order of execution: smoke (cohort 2, one trigger per dataset, block-1 order, separate directory, execution check
  only), then cohort 2 blocks 1–3, then cohort 3 blocks 1–3, back to back, one GPU job at a time.
- Budget: 989 triggers × 3 arms × 3 blocks = 8,901 repair invocations; at most 17,802 reader generations under the
  one-retry contract (smoke excluded, counted separately).
- An interrupted block is resumed by the same command (rows are appended per trigger; a fingerprint guard refuses
  to resume under changed code). Incomplete coverage, if any, is reported; no question is dropped silently.
- No early stopping, no extra blocks, no additional cohorts, no selection of a best block or cohort. Every block
  is reported whatever it shows.

## Outcomes and analysis (fixed now)
- Scoring: frozen `GoldV2` (project scorer primary; official scorer as sensitivity). Policy = recorded backbone
  answers with the trigger answers replaced by the arm's answers; all 1,500 cohort keys enter (non-triggers
  contribute a paired difference of 0).
- **Primary outcome:** end-to-end dataset-macro F1. **Secondary:** EM; trigger-level macro F1; per-dataset
  differences (exploratory); exact/partial/zero/abstained counts.
- **Contrasts per cohort:** C1 = LER − Append two (**primary**); C2 = LER − Title only (secondary).
- **Question-sampling uncertainty:** paired stratified bootstrap over question keys within dataset
  (`common.stratified_bootstrap_delta` procedure, 20,000 replicates, seed 20261002), on per-question scores
  averaged over the three blocks (one score per question; repeated outputs are never counted as extra questions).
  Each block is also analysed on its own with the same bootstrap.
- **Execution variation:** reported separately as the three block-level point estimates of each contrast (mean,
  minimum, maximum) and the number of blocks whose own 95% interval excludes zero.
- **Multiplicity:** if superiority over both controls is claimed in a cohort, C1 and C2 use Bonferroni-adjusted
  97.5% intervals from the same replicate set, reported next to the 95% intervals.
- **Replication criterion:** in a cohort, the block-averaged C1 95% interval excludes zero. "Replicated across
  cohorts" requires this in both cohort 2 and cohort 3. If C2's interval includes zero, conditioned scoring is
  not described as empirically necessary. If the confirmation is inconclusive, the cohort-1 finding stays
  exploratory in the paper.
- **Resources, each reported separately:** repair-only and full-policy prompt/completion tokens, generation calls,
  cross-encoder pairs and time, summed request latency; latency is descriptive (no latency significance).
- Records: full-precision per-question scores, all predicted answers, request ids, prompt hashes, token counts,
  and passage identifiers per arm and block.
