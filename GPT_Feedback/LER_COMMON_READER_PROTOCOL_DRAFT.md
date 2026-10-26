# Common-reader study CR-v1: conditional LER versus uniform Top-6 and Top-8

**Status: DRAFT, not frozen (21 October 2026). No reader request has been sent for this study.** The protocol
is frozen by recording this file's SHA-256 in `RERUN_SCOPE.md` (amendment 5) after the author decides the
open items in section 10 and before the smoke run. Nothing below may change after the freeze.

CR-v1 is a separate study. Its scores are never pooled with, compared as one table against, or substituted for
the AV2/AV3 main evaluation, FULL_V2, the four-policy comparison or the confirmation run.

## 1. Existing evidence and what it cannot answer

| Existing result | What it shows | Why it does not settle this comparison |
|---|---|---|
| FULL_V2 context study (`FULL_V2/context/top{4,6,8}_{shipped,unconstrained}`, `ler_on_top4_*`) | Uniform top-6/top-8 and LER on the same questions; LER minus top-8 (unconstrained reader) −0.0098 [−0.0433, +0.0233] | 300 questions only (100 per dataset, all from cohort 102); one execution; uniform policies read with the backbone `AnswerAgent` while LER's repair reads with `GroundedReader`, so the reader contracts differ |
| Four-policy comparison, Append four (`review_closure_v1/four_policy/`) | LER versus reading eight question-ranked passages, same `GroundedReader`, 4,500 questions, three cohorts | The eight-passage read happens only on the 1,462 primary abstentions; the initial Top-4 read is the `AnswerAgent` backbone. It is a conditional top-8, not a uniform one |
| FULL_V2 ablation STAGE1 (`FULL_V2/ablations_c101`) | `GroundedReader` re-reading the top-4 on cohort-1 abstentions: 59 of 473 answered, 1.88 reader calls each | Abstentions only; used here for the runtime estimate |
| Frozen inputs: `AV2_AV3/cohort10{1,2,3}/backbone.jsonl` | 1,500 rows per cohort; every row's recorded question-only ranking covers its whole pool, and E0 equals the first four ranked passages (checked 21 October) | **Reused as inputs** (pools, passage hashes, question-only ranking, E0). No earlier answer or score is reused |

## 2. Reader contract, and what it changes relative to the primary pipeline

Every policy reads with the same reader, exactly as frozen in `READER_CONTRACT.md` (policy P1):
- **Reader:** `GroundedReader` from `RECOVER_ANCHORED_CASCADE_V1/reader.py`, unchanged. Its prompt carries the
  question, the answer-type hint and family from `HeuristicSupportUnitExtractor`, and the named options.
- **Passage formatting:** passages are rendered `[i] <title>` plus the first 1,800 characters, in ranked order,
  with no document cap.
- **Parsing and retry:** the reader parses, cleans and canonicalises with the archived `AnswerAgent` helpers.
  It makes one retry when the model answers NOT_FOUND.
- **Admission (P1):** the answer is admitted if it is yes/no, a named option, or present in the full unclipped
  passage text. Otherwise it becomes NOT_FOUND. The quote is logged only, and there is no verifier.
- **Decoding:** `gemma4:latest`, digest `c6eb396d…`, through `/api/chat`, with temperature 0, top_p 1, top_k 1,
  seed 42, num_ctx 32,768, no output cap, and the server's default thinking, as in every LER-v2 run.

**What changes relative to the primary pipeline.** The primary pipeline's initial Top-4 read uses `AnswerAgent`:
a span-list prompt, a sentence filter, 45 candidate spans, a document cap of 8, and its own retry and
guardrails. Its repair read uses `GroundedReader`. Here the initial read also uses `GroundedReader`, so:
- Top-4 answers and abstentions differ from the primary backbone's.
- LER fires on a different set of abstentions from the 1,462 primary triggers.
- CR-v1's LER is "LER on a grounded Top-4 read", a matched-contract variant. The selection algorithm, pools,
  E0, cross-encoder, k = 2, admission rule and repair reader are unchanged.

CR-v1 therefore asks: *under one reader contract, does conditional repair beat reading more passages for every
question?* It does not re-evaluate the primary pipeline.

**Alternative, not recommended:** use `AnswerAgent` for every policy, with LER's repair as the existing LEGACY
arm. That keeps the primary backbone but changes LER's own repair reader. Its sentence filter and span list
also make "displayed passages" ill-defined.

## 3. Questions, inputs and policies
- **Questions:** 4,500, made of cohorts 101 / 102 / 103 with 500 per dataset (HotpotQA, 2WikiMultihopQA,
  MuSiQue). The frozen files have SHA-256 recorded in `recover_untouched_test_v1/cohorts/cohort_manifest.json`.
  Pool passages come from `closed_pool_passages`, and their text hashes are checked against the backbone rows.
- **Question-only ranking:** fixed. Selection uses the recorded ranking in the backbone rows
  (bge-reranker-v2-m3, sha `d9e3e081`).
- **Policies:**
  - **TOP4:** the first 4 ranked passages.
  - **TOP6:** the first 6 ranked passages.
  - **TOP8:** the first 8 ranked passages.
  - **LER:** the same execution's TOP4 final answer, kept verbatim unless it is NOT_FOUND. On NOT_FOUND,
    `ler_select` picks up to 2 passages from the pool outside E0. E0 is the first 4 ranked passages; selection
    puts linked passages first, then sorts by conditioned cross-encoder score, then by pool index. The reader
    then reads E0 plus the added passages, with its own single retry.
- **Pool-size edge cases:** displayed passages equal min(K, pool size). In HotpotQA, 12 / 9 / 5 of the 4,500
  questions have pools smaller than 8 / 6 / 4, and 9 questions have fewer than two LER candidates.
- **Clipping:** of the top-8 passages, 0.66% (HotpotQA), 2.6% (2Wiki) and 0.31% (MuSiQue) exceed 1,800
  characters and are clipped in the prompt. Admission still uses the full text.
- **Excluded:** no gold, no tuning, and no other policy.

## 4. Executions and scheduling
- **Executions:** three per cohort, nine in all, each a fresh process. Every execution runs all four policies
  on all 1,500 questions with its own fresh TOP4. LER uses only that execution's TOP4.
- **Execution order:** c101-e1, c102-e1, c103-e1, c101-e2, c102-e2, c103-e2, c101-e3, c102-e3, c103-e3.
- **Question order:** shuffled within each execution by `random.Random("CR-v1:<cohort>:<execution>")`, and
  recorded.
- **Request order per question:** one of the 12 orders of {TOP4, TOP6, TOP8, LER-repair} in which LER-repair
  comes after TOP4. The order index is (position + 4 × (execution − 1)) mod 12, which uses each order about 125
  times per execution, and it is recorded. LER-repair is skipped when TOP4 answered.
- **Warm-up:** each execution starts with a digest check and loads the reader with keep_alive −1. It then runs
  three warm-up generations on a fixed prompt from a development question outside the cohorts, and one
  cross-encoder batch. All are logged as `warmup` and excluded.
- **Caching:** Ollama's prompt-prefix cache cannot be switched off per request, and the arms share the
  instructions, the question and the leading passages.
  - In the four-policy run, prompt evaluation took 0.15–0.21 s of the 6.1–6.4 s per request, about 2–3%. So the
    cache can shift latency by at most that share.
  - Orders are balanced across policies.
  - `prompt_eval_duration` and `eval_duration` are recorded and reported separately.
- **GPU exclusivity:** one GPU job at a time. The driver waits until no other GPU job is running, including the
  Reader_Failures chain. It then reloads the reader and checks its digest.
- **Failures:**
  - A crashed execution resumes by fingerprint.
  - A question's row is written only after all its requests finish. Requests of an unfinished question stay in
    the log, marked by invocation, and are counted as discarded.
  - Two failures of one execution stop the campaign.
- **No interim results:** no score is computed or read before all nine executions finish, and there is no
  early stopping.

## 5. Records
- **Per request:**
  - Identifiers: request id, execution, policy, and role (first or retry).
  - Content: the prompt and its SHA-256, and the raw output.
  - Counts and timing: `prompt_eval_count`, `eval_count`, the server durations, and the client wall time.
  - Status: `done_reason`, any error, and the overflow flag.
- **Per question and policy:**
  - Displayed passages: pid, sha, rank, characters and clipped flag, plus the displayed count.
  - Outcome: final answer, reader reason, `quote_found`, `recovered_by_retry`, reader calls and tokens.
  - LER only: the trigger flag, added pids, link flags, cross-encoder pairs, selection seconds,
    cross-encoder seconds, and the cross-encoder peak GPU allocation. The peak comes from
    `torch.cuda.max_memory_allocated`, reset before each selection.
- **Shared per question:**
  - The question-only ranking is re-scored for timing only, with its pairs and seconds recorded. Selection
    still uses the recorded ranking, and the agreement between the two orders is recorded.
  - Extractor and options time.
- **Per execution:** `profile_resources.py` samples every 2 s: device GPU memory, runner RSS and Ollama RSS.

## 6. Validation gates (all must pass before any score is reported)
- **Inputs:** input hashes match.
- **Completeness:** each execution has 1,500 questions, each with all four policy results.
- **Displayed passages:**
  - Top-K: the displayed pids equal the recorded ranking[:K] in order, with count min(K, pool).
  - LER: displays E0 first, then up to 2 added passages that are not in E0.
- **LER preservation:** LER's answer equals the TOP4 answer whenever TOP4 is not NOT_FOUND, and repair runs only
  when TOP4 is NOT_FOUND.
- **Selection agreement:** where a question was also a primary trigger, LER's selection matches the four-policy
  LER_k2 selection. Any disagreement is reported.
- **Requests:** `done_reason` is `stop` for every request, prompt plus output stays below 32,760 tokens, and no
  error is left unresolved.
- **Model and ledger:** the digest is unchanged, and tokens and calls reconcile with the request log.

## 7. Outcomes and analysis (`analyze_common_reader.py`)
- **Metrics:** the primary metric is end-to-end dataset-macro F1 with the project scorer, where NOT_FOUND
  scores 0. EM and official-scorer F1 are secondary.
- **Repeated executions:** each question's score per policy is the mean over its three executions, so a question
  counts once and never as three observations.
  - Aggregate: the mean over the nine cohort × dataset strata, equally weighted, of the stratum mean paired
    difference.
  - Inference: a paired stratified bootstrap over questions, with 20,000 replicates, seed 20261002 and the
    campaign's index-quantile convention.
- **Primary contrasts (family of two):** LER − TOP6 and LER − TOP8, with two-sided Bonferroni 97.5% intervals;
  95% intervals are also reported.
  - Decision rule: a lower bound above zero means LER is higher; an upper bound below zero means LER is lower.
    Any other result means no difference is established.
  - **No equivalence or non-inferiority margin is defined, and no tie is claimed.** A margin can only be added
    to this section before the freeze.
- **Secondary contrasts (exploratory, 95%):**
  - LER − TOP4, TOP6 − TOP4, TOP8 − TOP4 and TOP8 − TOP6.
  - EM, per cohort with dataset strata, and per dataset.
  - The prespecified question-type sensitivity that excludes the 329 bridge_comparison questions
    (`review_closure_v1/question_types/question_type_map.csv`).
- **Execution variation (descriptive):**
  - The nine per-execution estimates of each primary contrast, the within-cohort SD and sign agreement.
  - Per-question answer agreement across executions.
  - An exploratory two-stage bootstrap that resamples executions within cohort, then questions.
- **Changes against the same execution's TOP4, per policy:** abstention to exact, partial or zero-overlap
  answer; answer to abstention; exact to non-exact; non-exact to exact; F1 up; F1 down; changed answer with the
  same F1; unchanged. Counts are summed over executions and given per execution.
- **Resources per question over the complete workload** (1,500 per cohort, averaged over executions):
  - Reader input tokens, output tokens, and reader calls including retries.
  - Cross-encoder pairs: the shared question-only ranking, reported separately, and LER's conditioned scoring,
    per question and per trigger.
  - Conditioned-scoring seconds.
  - **Complete policy latency:** shared ranking time plus the policy's reader request time (initial read,
    repair and retries), plus LER's selection time. LER includes its TOP4 requests once.
  - Resource differences are given with bootstrap intervals, as description only.
- **Memory:**
  - Attributable: device GPU peak and baseline per execution, and the cross-encoder peak allocation attributable
    to LER's conditioned scoring.
  - Not attributable per policy: the reader's memory is one Ollama allocation at num_ctx 32,768. Host RAM is
    shared.

## 8. Estimated volume (to be recalibrated by the smoke run)

| Per execution (1,500 questions) | Reader calls |
|---|---|
| TOP4 (1.35–1.45 calls per question) | 2,030–2,180 |
| TOP6 (1.25–1.40) | 1,880–2,100 |
| TOP8 (1.25–1.40) | 1,880–2,100 |
| LER repair (31–38% TOP4 abstentions, 1.6 calls each) | 750–910 |
| **Total per execution** | **6,500–7,300** |
| **Nine executions** | **59,000–66,000** |

- **Basis:** primary abstentions are 31.5% of questions. The grounded reader answered 12.5% of them on a top-4
  re-read, using 1.88 calls each. On the other questions, it is assumed to abstain on 5–15% and to retry on
  10–25%. These rates are estimates, because no grounded Top-4 read of answerable questions exists.
- **Runtime:** 5.5–6.4 s per call, observed, gives about 90–117 h of exclusive GPU time, or 3.8–4.9 days, at
  10–13 h per execution. Re-scoring the question ranking adds about 7 min per execution.
- **Storage on the server:** about 5–6 KB per request, which is 0.3–0.4 GB of request logs, plus about 0.05 GB
  of question rows. GitHub gets only the analysis outputs, about 15 MB.

## 9. Implementation (new files only; no existing code changes)
- **`tkde_validation/common_reader_v1/cr_runner.py`:** one execution, all four policies over all questions.
  - Reuses `v2_common` (Recorder, `closed_pool_passages`, `ler_select`, `linked`) and `reader.GroundedReader`
    with `question_options`.
  - Also reuses the `AnswerAgent` helpers, `HeuristicSupportUnitExtractor` and `ManualCrossEncoderReranker`.
  - Adds the order schedule, shared re-scoring timing, cross-encoder peak memory, fingerprint resume and
    atomic question rows.
- **`common_reader_v1/run_common_reader.sh`:** the driver.
  - Gates on the GPU, including the Reader_Failures chain, then loads Ollama with gemma4 and checks the digest.
  - Runs the smoke on 2 questions per dataset in cohort 101, kept separate, which gates on zero errors and every
    section-6 check and logs a runtime estimate.
  - Then runs the nine executions under `profile_resources.py`.
- **`common_reader_v1/analyze_common_reader.py`:** section 6 checks, section 7 analysis, CSVs, LaTeX tables and
  FINDINGS.md.
- **`common_reader_v1/test_cr_runner.py`:** CPU functional tests against `mock_ollama.py`.
- **Outputs:** `reports/ler_tkde_validation_v1/common_reader_v1/` holds `PROTOCOL.md`, `_smoke/`,
  `c10X_eY/`, `profile/`, `logs/` and `analysis/`.

## 10. Decisions required before the freeze
1. **Reader contract:** `GroundedReader` for every policy (recommended) or `AnswerAgent` for every policy.
2. **Executions:** three per cohort, about 4–5 GPU days, or a smaller design.
3. **Margin:** no equivalence or non-inferiority margin (recommended), or a margin stated now.
4. **GPU slot:** the Reader_Failures chain currently holds the GPU, and the driver waits for it to finish.
