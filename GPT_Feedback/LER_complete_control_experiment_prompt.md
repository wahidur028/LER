# Claude handover: complete four-policy LER comparison

## Task and scope

Run and analyze a complete head-to-head comparison of **Append two, Append four, Title only, and LER** on all three existing cohorts. Return a complete result matrix with no missing policy–cohort cells.

The existing LER-versus-Append-two finding already has three-cohort evidence. The gap is uniform coverage of the additional controls. Do not treat this experiment as a rescue of an unsupported headline claim.

This request authorizes the experiment below. Do not edit the manuscript or supplement, overwrite prior runs, push to GitHub, tune the method, or launch unrelated experiments. Report unfavorable or inconclusive results as clearly as favorable ones.

## 1. Inspect and freeze the inputs

The earlier launcher records the project root as:

`/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER`

Earlier handovers are under:

`/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/GPT_Feedback/`

Verify these locations. Inspect the existing runners, manifests, frozen cohort files, recorded baselines, reader implementation, and confirmation protocol. Locate the source files from those manifests rather than inventing paths.

First check whether a genuinely complete, compatible four-policy execution already exists for every cohort. If so, analyze it and document its provenance instead of duplicating inference. Do not combine partial executions to pretend a complete shared run exists.

Otherwise create a new, separate campaign:

- **One fresh execution block per cohort**, with all four policies interleaved.
- Retain the same 1,500 questions per cohort: 500 each from HotpotQA, 2WikiMultihopQA, and MuSiQue.
- Reuse the recorded initial answers, initial evidence, candidate pools, and final abstention triggers.
- Expected trigger counts: cohort 1 = 473; cohort 2 = 496; cohort 3 = 493. Verify these and all input hashes before inference.
- Do not rerun the initial RAG pipeline or resample questions.
- Three blocks are not required to complete this matrix. Preserve the earlier three-block cohort-2/3 campaign as separate execution-stability evidence; do not pool its outputs into the new campaign.

Write and hash the protocol, analysis plan, arm-order schedule, input manifests, and code before the first scored request. These questions have already been evaluated. Describe this as a prospectively specified follow-up on existing cohorts, not a new unseen test set.

## 2. Implement exactly these four policies

All additions come from the cached pool after excluding the initial passages by passage identity. Preserve the initial passage order and text exactly.

| Display name | Existing arm identifier | Selection and addition |
|---|---|---|
| Append two | `Q_NOLINK` | Append up to two candidates in the recorded question-only ranking; up to six passages total. |
| Append four | `Q_TOP8_CONDITIONAL` | Append up to four in that same ranking; up to eight passages total. |
| Title only | `LINK_ONLY` | Use the existing normalized, nonempty title-match rule. Matched candidates first; pool order within groups. Append up to two. No additional scorer. |
| LER | `LER_k2` | Use the existing title-first, evidence-conditioned cross-encoder ranking. Append up to two; up to six passages total. |

Verify these mappings against the current code. In particular:

- `LINK_ONLY` is **not** `Q_LINK`: the latter uses question-only scores within title groups.
- Append four is **not** LER with four additions and is **not** unconditional initial top-eight reading.
- Whole-pool rereading, uniform top-six/top-eight policies, component-removal studies, and adapted published systems remain separate existing experiments. Do not rerun them for this task.
- Passage counts are upper bounds because some pools are smaller than nominal.

## 3. Match the reader and execution conditions

Every policy must use the same repair-reader checkpoint/digest, prompt, answer-type/options procedure, display clipping, parsing, acceptance rules, and retry policy.

Verify and preserve the previous settings: Gemma primary-reader digest beginning `c6eb396dbd59`, temperature 0, top-p 1, top-k 1, seed 42, 32,768-token context, 1,800-character passage display, the existing evidence-digest settings, and at most one retry under the existing trigger rule. Pin the full digest; do not trust a mutable model tag alone. No new verification call, prompt optimization, stricter acceptance filter, or hidden passage cap.

Keep all non-trigger answers unchanged. Gold answers and supporting-passage annotations must not enter selection, prompting, or acceptance. Use them only in separate scoring and explicitly labeled diagnostics.

Use serial requests and a fixed, counterbalanced arm-order schedule within each cohort and dataset. Record the actual order for every trigger. Separate any warm-up/smoke requests from scored requests. Run a small smoke check of all four arms before launching the full campaign.

Do not reuse a previous reader answer as a new policy output, including when two policies happen to select identical evidence. Deterministic selection artifacts may be reused only with explicit accounting.

Expected scored repair invocations:

`(473 + 496 + 493) × 4 = 5,848`

The one-retry contract permits at most **11,696 scored reader generations**, excluding separately logged smoke calls and infrastructure failures. These are counts, not a runtime estimate. Estimate runtime from the smoke execution and report it before the long run.

Resume safely using cohort/dataset/question/block/arm keys. Preserve partial request records; do not silently drop failed questions, rerun completed arms, select the best outputs, or stop because results look favorable. Report infrastructure failures and any extra requests separately.

## 4. Measure resources correctly

For every arm and question, retain:

- Prompt, completion, and total reader tokens, including the permitted retry.
- Reader-generation count.
- Additional cross-encoder pairs and measured scoring time.
- Selection/preparation time, reader time, and total repair latency under explicit boundaries.
- Actual selected and displayed passage counts; passage IDs and text hashes.

**Fix the earlier timing boundary.** In the inspected arm runner, `ler_select(...)` runs before the per-arm timer starts, so `arm_wall_s` excludes conditioned reranking. Do not label that field as including selection.

In the new run, measure LER's digest preparation and conditioned scoring explicitly and include the attributable work in total repair latency. Separate shared preparation and model-loading overhead. Keep token savings, cross-encoder work, and elapsed time distinct.

Report both repair-only resources per trigger and reconstructed full-policy reader resources per question, adding the recorded baseline cost exactly once. Identify reconstructed accounting separately from newly measured elapsed time. If recorded baseline resource fields are unavailable, mark full-policy accounting incomplete rather than estimating missing values.

If host RAM and GPU-memory peaks can be measured reliably without perturbing the run, provide them in a separate resource profile with sampling method, interval, resident models, and attribution limits. Otherwise mark them unavailable. Do not infer RAM/VRAM savings from token counts.

## 5. Freeze the analysis before inference

### Accuracy and uncertainty

Primary outcome: end-to-end dataset-macro token F1. Secondary outcomes: EM, trigger-level F1/EM, and exact/partial-overlap/zero-overlap/abstained counts.

Compose each complete policy from the same recorded initial answers and its newly generated trigger outputs. All 1,500 questions enter each cohort's end-to-end scores. Also report per-dataset results and verify them under the existing alternative scorer.

Use paired question-level bootstrap resampling, 20,000 replicates, seed 20261002. For aggregate 4,500-question contrasts, stratify by both cohort and dataset; for cohort-specific contrasts, stratify by dataset. Preserve pairing and document the quantile convention.

Predefine the three aggregate F1 contrasts: LER minus Append two, LER minus Append four, and LER minus Title only. Report ordinary 95% intervals and Bonferroni **98.3333% marginal intervals** for this three-contrast family, targeting nominal 95% family-wise coverage.

Also return cohort-specific contrasts with 95% intervals. If claiming superiority across all nine cohort-specific LER-versus-control comparisons, additionally report the corresponding Bonferroni **99.4444% marginal intervals** for that nine-contrast family. Keep the aggregate and cohort-specific families clearly distinguished.

Return all six pairwise policy contrasts as a supplementary descriptive comparison; label control-versus-control analyses exploratory. Per-dataset analyses are also exploratory. Do not claim significance, equivalence, or non-inferiority merely from point estimates or intervals that include zero.

### Summaries

For every policy, return:

1. Each cohort's end-to-end F1 and EM.
2. Mean ± **sample SD across the three cohort estimates**, using unrounded values and ddof=1.
3. Each cohort's absolute and relative LER-versus-control differences.
4. Mean relative improvement across cohort ratios, explicitly distinguished from the relative improvement calculated from aggregate means.
5. Resource summaries with clear denominators and both cohort means and pooled trigger-weighted means where relevant.

One block per cohort does not provide a within-cohort execution SD. Do not label the across-cohort SD as model-call variability. Do not reuse the old 8.42% headline automatically: compute the new campaign's results independently.

## 6. Return an auditable package

Create a separate output directory and return:

- `PROTOCOL.md`, frozen manifests, code hashes, checkpoint digest, environment details, and exact commands.
- `policy_scores.csv`: all four policies on all 4,500 question keys (18,000 score rows), with source flags distinguishing recorded non-trigger answers from new repair outputs.
- `repair_outputs.jsonl`: new arm outputs with passage IDs/hashes, raw-response references, acceptance/retry decisions, and request IDs.
- `request_ledger.csv`: one row per request with arm, cohort, question, retry status, tokens, and timings.
- `cohort_accuracy.csv`, `dataset_accuracy.csv`, and `across_cohort_summary.csv`.
- `paired_contrasts.csv`: unrounded differences, relative improvements, ordinary/adjusted intervals, analysis population, and multiplicity family.
- `resources.csv`: costs and measurement definitions; add a separate memory-profile file if available.
- Scripts reproducing every reported table from the saved outputs.
- A compact LaTeX table: policies as rows; cohorts 1–3 as column groups containing F1 and EM; a lower mean ± sample SD panel for **all four** policies. No missing cells.
- A second compact resource table and a short `FINDINGS.md` explaining what the results support and what remains unresolved.
- A ZIP containing the protocol, analysis, manifests, and portable records. If raw prompts/responses cannot be included, retain them on the server and provide exact paths and hashes.

Validation must check all expected question/arm keys, unique request IDs, unchanged non-trigger answers and initial evidence, pool-confined additions, consistent scoring, and token/call reconciliation. Do not provide an apparently complete table if any required cell is incomplete.

## Interpretation boundary

This experiment evaluates conditional selection policies after the same recorded abstentions. It does not establish that conditional repair beats unconditional initial top-six reading, that all abstentions were caused by selection, or that LER is superior on every dataset.

The Title-only contrast measures the benefit of adding the conditioned reranker to title guidance; it does not isolate conditioning from the presence of a scorer. Append four tests additional context at a larger budget. Additional reader tokens, cross-encoder work, answer errors, and adverse comparisons must remain visible.

Return the evidence first. Do not rewrite the manuscript or recommend stronger claims until these results have been checked.

