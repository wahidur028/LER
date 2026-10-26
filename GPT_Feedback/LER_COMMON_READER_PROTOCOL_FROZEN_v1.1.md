# Common-reader study CR-v1: conditional LER versus uniform Top-6 and Top-8

**Status: FROZEN v1.1, 2026-10-21 05:19 UTC, before any main execution of this study.** Version 1.0 (sha256
`8d5fe6b13afb2489…`, frozen 02:47 UTC on 21 October, kept unchanged as `PROTOCOL_v1.0.md`) stopped at its
cache-isolation gate during its smoke, before any main execution. Section 16 records that stop and every change.
The SHA-256 of this file is in `PROTOCOL.sha256` and in `RERUN_SCOPE.md` amendment 5. The driver refuses to start
without it. Nothing below changes.

**Design choices fixed by the author (21 October 2026):**
- the grounded reader for every policy;
- three executions per cohort;
- no equivalence margin;
- the GPU: the Reader_Failures/DCR campaign stays stopped while CR-v1 runs, with its checkpoint preserved. It is
  **not** resumed automatically; only the author decides when it resumes (instruction of 21 October, v1.1).

## 1. Scope
CR-v1 is a separate common-reader policy comparison. It asks one question: under one reader contract, does
conditional repair beat reading more question-ranked passages for every question?
- Its initial answers, abstentions, triggers and LER scores may differ from the primary evaluation.
- Its results are never pooled with, substituted for, or shown as one series with:
  - the AV2/AV3 main evaluation;
  - FULL_V2;
  - the four-policy comparison;
  - the confirmation run;
  - the question-type analyses.
- Results carry the label "CR-v1".

## 2. Existing evidence and its limits

| Existing result | What it shows | Why it does not settle this comparison |
|---|---|---|
| FULL_V2 context study (`FULL_V2/context/top{4,6,8}_*`, `ler_on_top4_*`) | Uniform top-6/top-8 and LER on the same questions; LER minus top-8 (unconstrained reader) −0.0098 [−0.0433, +0.0233] | 300 questions only (100 per dataset, all from cohort 102), one execution. Uniform policies read with `AnswerAgent`, while LER's repair reads with `GroundedReader` |
| Four-policy comparison, Append four | LER versus an eight-passage read, same reader, 4,500 questions | The eight-passage read happens only on the 1,462 primary abstentions after an `AnswerAgent` Top-4. It is conditional, not uniform |
| FULL_V2 ablation STAGE1 | `GroundedReader` re-reading the top-4 on cohort-1 abstentions: 59 of 473 answered, 1.88 calls each | Abstentions only; used for the runtime estimate |
| Frozen inputs `AV2_AV3/cohort10{1,2,3}/backbone.jsonl` | 1,500 rows per cohort. Every recorded question-only ranking covers its whole pool, and E0 equals the first four ranked passages (checked) | **Reused as inputs** (pools, passage hashes, ranking, E0). No earlier answer or score is reused |

## 3. Reader contract, and what it changes relative to the primary pipeline
Every policy reads with the same reader, exactly as frozen in `READER_CONTRACT.md` (policy P1):
- **Reader:** `GroundedReader` (`RECOVER_ANCHORED_CASCADE_V1/reader.py`, unchanged). The prompt carries the
  question, the answer-type hint and family from `HeuristicSupportUnitExtractor`, and the named options.
- **Passage formatting:** passages are rendered `[i] <title>` plus the first 1,800 characters, in ranked order,
  with no document cap.
- **Parsing:** the answer is parsed, then cleaned and canonicalised with the archived `AnswerAgent` helpers.
- **Retry:** one retry when the model answers NOT_FOUND.
- **Admission (P1):** the answer is admitted if it is yes/no, a named option, or present in the full unclipped
  passage text. The quote is logged only, and there is no verifier.
- **Decoding:** `gemma4:latest`, digest `c6eb396d…`, through `/api/chat`, with temperature 0, top_p 1, top_k 1,
  seed 42, num_ctx 32,768, no output cap, and the server's default thinking.

**Relation to the primary pipeline.** The primary pipeline reads its initial Top-4 with `AnswerAgent` and repairs
with `GroundedReader`. Here the initial read also uses `GroundedReader`.
- **What differs:** the Top-4 answers and abstentions, and therefore which questions LER repairs.
- **What is unchanged:** LER's selection rule, pools, E0, cross-encoder, k = 2, admission rule and repair
  reader.
- CR-v1's LER is therefore "LER on a grounded Top-4", a matched-contract variant. CR-v1 does not re-evaluate the
  primary pipeline.

## 4. Questions, inputs and policies
- **Questions:** 4,500, made of cohorts 101 / 102 / 103 with 500 per dataset (HotpotQA, 2WikiMultihopQA,
  MuSiQue).
  - The frozen files have SHA-256 recorded in `recover_untouched_test_v1/cohorts/cohort_manifest.json`.
  - Pool passages come from `closed_pool_passages`, and their text hashes are checked against the backbone rows.
- **Question-only ranking:** fixed, the order recorded in the backbone rows (bge-reranker-v2-m3, sha
  `d9e3e081`). Retrieval and initial ranking are frozen inputs, not part of any policy run.
- **TOP4 / TOP6 / TOP8:** the first 4 / 6 / 8 ranked passages, or the whole pool if it is smaller. In HotpotQA,
  12 / 9 / 5 of the 4,500 questions have pools smaller than 8 / 6 / 4.
- **LER:** see 4.1. 9 questions have fewer than two passages outside E0, and 5 have none, in which case the repair
  re-reads E0, as the primary LER runner does.
- **Clipping:** 0.66% (HotpotQA), 2.6% (2Wiki) and 0.31% (MuSiQue) of top-8 passages exceed 1,800 characters and
  are clipped in the prompt. Admission uses the full text.

### 4.1 Trigger and retry sequence (one LER unit)
1. **TOP4 read, attempt 1:** a prompt without the retry line. The answer is parsed, cleaned and canonicalised.
2. **TOP4 read, attempt 2:** only if attempt 1's answer is NOT_FOUND. The same passages are read with the
   re-read instruction, and a non-NOT_FOUND answer replaces attempt 1's.
3. **TOP4 final result:**
   - If the answer is still NOT_FOUND, the final result is NOT_FOUND (`model_abstained`).
   - Otherwise, after the reader snaps any paraphrase to a named option, P1 admission decides. An answer that is
     not admitted becomes NOT_FOUND (`rejected_ungrounded`, no retry, as frozen). An admitted answer is final.
   - **The TOP4 result (answer, reason, requests, time) is recorded here, before anything else happens.** It is
     this execution's TOP4 policy outcome.
4. **Transition:** LER repairs if and only if TOP4's final result is NOT_FOUND, for either reason. Otherwise LER's
   answer is TOP4's answer, verbatim.
5. **Repair:**
   - `ler_select(question, E0 = ranking[:4], pool, k = 2)` adds up to 2 passages outside E0, ordered by link
     first, then conditioned cross-encoder score, then pool index.
   - The reader reads E0 followed by the added passages, with steps 1–3, so it has its own single retry.
   - LER's answer is the repair's final result, which may be NOT_FOUND.
6. **Cost:** LER reuses that execution's exact TOP4 result and counts its cost once. Reader calls are at most 2
   for TOP4, TOP6 and TOP8, and at most 4 for LER.

## 5. Executions and scheduling
- **Executions:** three per cohort, nine in all, each a fresh process. Every execution runs all policies on all
  1,500 questions with its own fresh TOP4. LER uses only that execution's TOP4.
- **Execution order:** c101-e1, c102-e1, c103-e1, c101-e2, c102-e2, c103-e2, c101-e3, c102-e3, c103-e3.
- **Question order:** `random.Random("CR-v1:<cohort>:<execution>").shuffle` of the questions, listed in dataset
  order and then file order, and recorded.
- **Units:** `LER_UNIT` runs TOP4, then the conditional repair, with nothing in between. `TOP6` and `TOP8` are
  single reads.
- **Unit order:** each question's three units run in one of the 3! = 6 orders, with index
  `(position + 2 × (execution − 1)) mod 6`, where position counts from 0 in the shuffled order:

| Index | Order |
|---|---|
| 0 | LER_UNIT, TOP6, TOP8 |
| 1 | LER_UNIT, TOP8, TOP6 |
| 2 | TOP6, LER_UNIT, TOP8 |
| 3 | TOP6, TOP8, LER_UNIT |
| 4 | TOP8, LER_UNIT, TOP6 |
| 5 | TOP8, TOP6, LER_UNIT |

- **Balance, per execution:** checked on all nine actual schedules by `schedule_check.py`
  (`schedule_check.json`):
  - each order is used exactly 250 times;
  - each unit holds each position 500 times;
  - each ordered pair of units is adjacent 500 times.
- **Not guaranteed per question.** Positions come from each execution's own shuffle, so a question's three orders
  are independent draws. In the actual schedules, per cohort:

| Distinct orders across a question's three executions | Questions per cohort |
|---|---|
| Three different orders | 819–848 of 1,500 |
| Two different orders | 605–637 |
| The same order three times | 44–52 |

  This design is kept. Balance is claimed only per execution and overall.
- **Why six orders replace twelve:** the earlier twelve orders let TOP6 or TOP8 run between TOP4 and its repair.
  Making TOP4 plus repair one uninterrupted unit rules that out. That leaves exactly the six permutations of three
  units, which balance position and immediate predecessor exactly.

## 6. Timing boundaries
- **Clock:** `time.perf_counter` in the runner process. These are client-side wall times, with one client and
  one server slot (`NUM_PARALLEL=1`).
- **Start and stop:** a policy's clock starts when its unit's first reader request is issued. That is after
  question preparation and the separately measured ranking. The clock stops when the policy's final answer is
  available, after parsing, canonicalisation and admission.
- **What the measured time is:** shared-server latency with prompt caching enabled (section 7). It is not
  cache-free latency.
- **Measured uninterrupted policy time:**
  - TOP6 and TOP8: the unit clock.
  - TOP4: from the start of `LER_UNIT` to TOP4's final result.
  - LER: from the start of `LER_UNIT` to LER's final answer. That covers TOP4, the transition, the conditioned
    selection with its cross-encoder scoring, and the repair read with any retry.
- **Reported separately:**
  - prompt-evaluation time and generation time, from the server's durations per request;
  - selection time, LER's conditioned selection including cross-encoder scoring;
  - measured policy wall time;
  - the reconstructed component sum (per-request wall times plus selection time), labelled reconstructed.
- **Component-exclusion diagnostic:** wall time minus prompt-evaluation time, where reported, carries exactly this
  label. It is never described as cache-free or as corrected deployment latency.
- **Outside every boundary:**
  - Retrieval and the initial question-only ranking, which are frozen inputs.
  - Question preparation (extractor and options, shared by every policy).
  - Warm-up requests, model loading, and file writes.
  - A re-scoring of the question-only ranking once per question, measured for timing only. It is reported as the
    shared initial-ranking cost, and its agreement with the recorded order is logged. Selection always uses the
    recorded order.

## 7. Model warm-up and prompt-cache handling
- **Model warm-up:** this is separate from cache handling. The driver loads the model with keep_alive −1 and
  num_ctx 32,768. Each runner invocation then checks the digest and runs three generations of a fixed synthetic
  prompt, plus one cross-encoder batch. These are logged as `warmup` and never scored. They make the weights
  resident and initialise the kernels.
- **Serving setup:** the shared Ollama server. At launch the driver records its version, loaded models and
  `OLLAMA_*` environment in `logs/ollama_settings.json`. At the freeze these were version 0.34.2,
  `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_KEEP_ALIVE=-1`. Every run manifest records the version, and a resume
  with a different version is refused.
- **Prompt cache:** the server reuses cached prompt prefixes across requests and keeps more than the latest prompt.
  The v1.0 smoke showed that a short unrelated request does not clear them (section 16), and the cache cannot be
  switched off per request.
  - No isolation is attempted, and no flush or cache probe is run.
  - Measured latency is therefore shared-server latency with prompt caching enabled.
- **Cached-token counts:** the installed server declares a response field `prompt_eval_cached_count`.
  - The runner keeps every server metadata field of each reply.
  - It records `prompt_eval_cached_count` when the server returns it, and null when it does not. Null is not read
    as zero.
- **Reported, not bounded:**
  - First-attempt prompt-evaluation time per token, cached-token counts, generation time and wall time, by policy
    and by unit position.
  - Per-request prompt-evaluation and generation seconds.
  - Balanced unit orders give every policy the same mix of positions per execution.
  - No upper bound on cache effects is derived. The nine-question v1.0 smoke percentages are descriptive only.

## 8. Memory
- **Shared provisioning, never attributed to a policy:**
  - The reader is one Ollama process holding the model at num_ctx 32,768, with weights and the KV cache allocated
    for the full window. The same allocation serves every policy.
  - The cross-encoder weights stay resident in the runner, for the shared ranking re-score and LER's selection.
  - Per execution, `profile_resources.py` samples every 2 s: device GPU baseline and peak, Ollama RSS, and runner
    RSS. These figures are labelled "shared provisioning".
- **Attributable per call:**
  - The cross-encoder's allocation during each LER conditioned-scoring call, measured as the torch peak minus the
    allocation just before the call.
  - The same measure for each shared ranking re-score, labelled shared.
- **Not done:** per-policy isolated profiling. The reader's allocation is set by num_ctx and is identical for
  every policy, and the server does not expose per-request KV use. No whole-job peak is assigned to any policy.

## 9. Records
- **`requests.jsonl`:** every reader request, appended as it finishes.
  - Identifiers: request id with invocation, cohort, execution, role, attempt (first or retry), and question key.
  - Content: the prompt and its SHA-256, and the raw output.
  - Counts and timing: `prompt_eval_count`, `eval_count`, the server durations, and the client wall time.
  - Status: `done_reason`, any error, and the overflow flag.
- **Server metadata per request:** every reply's metadata fields, and `prompt_eval_cached_count`, null when not
  returned. No `flush.jsonl` is written (v1.1).
- **`logs/ollama_settings.json`:** the serving setup at launch.
- **`rows.jsonl`:** one row per question, written only when all its units finish.
  - Schedule: position, order index and order.
  - Shared figures: preparation and ranking re-score seconds, cross-encoder pairs and memory, order agreement,
    pool size.
  - Unit clocks.
  - Per read: displayed passages (pid, sha, rank, characters, clipped), answer, reason, quote, `quote_found`,
    grounded, notes, prompt characters, the retrospective P2 verdict, wall time, request seconds,
    prompt-evaluation and generation seconds, and the request ledger.
  - For the repair: trigger reason, added pids and link flags, cross-encoder pairs, selection and scoring
    seconds, cross-encoder memory, and the selection ranking.
  - LER's answer and its source.
- **Per execution:** `run_manifest.json` holds the fingerprint, code, input and protocol hashes, the model digest,
  the Ollama version and the orders. `status.txt` holds the status. A profile is written for every attempt.

## 10. Validation gates (all must pass before any score is reported)
- **Completeness and identity:**
  - All nine executions are COMPLETE, with 1,500 unique questions each and the same question set within a cohort.
  - One model digest, one Ollama version, identical code hashes, one protocol hash, and identical fixed settings
    across executions.
    The backbone hashes match.
- **Displayed passages:**
  - TOP-K: the displayed pids equal the recorded ranking[:K] in order, with count min(K, pool).
  - Repair: shows E0 first, then up to 2 added passages that are not in E0.
- **Trigger and preservation:** repair runs if and only if TOP4's final result is NOT_FOUND. LER's answer equals
  TOP4's answer when there is no trigger, and the repair's answer when there is one.
- **Requests:**
  - Every referenced request exists and is referenced once.
  - Discarded requests, from unfinished questions of interrupted attempts, are counted.
  - No referenced request has an error, a `done_reason` other than `stop`, or a context-overflow risk.
  - Every referenced request carries the server metadata.
  - Tokens reconcile with the request log, and each read uses 1 or 2 calls.
- **Schedule and clocks:**
  - No flush request in any execution, and each unit's recorded position matches its order.
  - The order index and order follow section 5.
  - All unit clocks are positive, and the LER unit's clock covers its TOP4.
- **Selection agreement:** where both selected, LER's selection matches the four-policy LER_k2 selection for the
  same question.

## 11. Analysis (`analyze_common_reader.py`)
- **Metrics:** the primary metric is end-to-end dataset-macro F1 with the project scorer, where NOT_FOUND scores 0.
  EM and official-scorer F1 are secondary.
- **Per-question averages:** each question's score per policy is the mean over its three executions, so a
  question enters once and never as three observations.
  - Aggregate: the mean over the nine cohort × dataset strata, equally weighted.
  - Inference: one paired stratified bootstrap over questions, with 20,000 replicates, seed 20261002 and the
    campaign's index quantiles. It is shared by every contrast, metric and population, with cohort and dataset
    populations taken from the same draws.
- **Primary contrasts:** LER − TOP6 and LER − TOP8 on aggregate F1, with Bonferroni 97.5% two-sided intervals;
  95% intervals are also shown.
  - Decision rule: a lower bound above zero means LER is higher; an upper bound below zero means LER is lower.
    Any other result means no difference is established.
  - **No equivalence or non-inferiority margin is defined, and no tie is claimed.**
- **Secondary contrasts (95% and 97.5% shown, not used for decisions):**
  - LER − TOP4, TOP6 − TOP4, TOP8 − TOP4 and TOP8 − TOP6.
  - EM and official F1.
  - Per cohort with dataset strata, and per dataset with cohort strata.
  - The prespecified sensitivity that excludes the 329 2Wiki bridge_comparison questions, with its own draw stream
    from the same seed.
- **Every execution:** each of the nine executions' contrasts is reported (dataset strata, its own draws, same
  seed), next to the per-question-average analysis. So are the three execution-index aggregates, for executions
  1, 2 and 3 across cohorts.
  - Within-cohort SD and sign agreement of the primary contrasts.
  - Per-question answer agreement across the three executions, per policy.
  - An exploratory two-stage bootstrap that resamples executions within cohort, then questions, with 5,000
    replicates and seed 20261003.
- **Changes against the same execution's TOP4,** per policy: abstention to exact, partial or zero-overlap answer;
  exact or non-exact answer to abstention; exact to non-exact; non-exact to exact; changed with F1 up, F1 down or
  the same F1; unchanged. Counts are given per execution and summed. For LER, every change of an answered TOP4 is
  zero by construction, and this is checked.
- **Resources per question over the complete workload,** averaged over executions; LER counts its TOP4 once:
  - Reader input and output tokens, reader calls and retries.
  - LER's conditioned cross-encoder pairs and selection and scoring seconds, both per question and per trigger.
  - The measured policy wall time (shared-server latency, caching enabled) and the reconstructed component sum.
  - Prompt-evaluation, generation and selection seconds, each reported separately.
  - The component-exclusion diagnostic (wall time minus prompt-evaluation time), labelled as such.
  - First-attempt timing and cached-token counts by policy and unit position.
  - The shared preparation and ranking re-score, reported apart.
  - Resource differences LER − TOP6 and LER − TOP8, with bootstrap intervals, as description only.
- **Displayed passages and truncation:** the mean displayed per policy, question-executions below K, the clipped
  share of displayed passages, and the maximum prompt tokens.

## 12. Smoke, failures and stopping
- **Smoke:**
  - The smoke uses nine fixed questions from cohort 101, listed in `smoke_questions.json`. They were chosen in file
    order by one rule: for each dataset, the first primary abstention, the first answered question, and the first
    edge case. The edge cases are a 2-passage HotpotQA pool, a 2Wiki question and a MuSiQue question with clipped
    passages.
  - It runs as execution 0 into `_smoke/`. The v1.0 smoke stays in `_smoke_v1.0/` and is never mixed in.
  - Its outputs are never scored. The analysis reads only `c10X_eY`, progress lines carry no answers, and the
    smoke check computes no accuracy.
  - It serves only the engineering checks of section 10 and the runtime estimate. There is no cache gate (v1.1).
    Nothing in the design is chosen from smoke accuracy.
- **Timeouts:**
  - A request times out after 900 s on the client side; the error ends the attempt.
  - An attempt with no new question row for 60 minutes is stopped.
- **Failures and resume:**
  - Each execution gets at most two attempts.
  - The second attempt resumes only when the fingerprint matches. Finished rows are kept, an unfinished question
    is redone, and its earlier requests remain as discarded.
  - A second failure, or a fingerprint refusal, stops the campaign (`STOPPED_FAILURE`).
- **Budget stops:** these are engineering caps, independent of any score.
  - If the smoke runtime estimate exceeds 140 h, no scored execution starts. A mock test confirms this stop.
  - An execution that exceeds 10,000 scored reader calls, against an expected 6,500–7,300, stops with
    `STOPPED_BUDGET`. So does an attempt that runs longer than 20 h.
  - Once 7 days have passed since the driver started, no new execution starts (`STOPPED_WALL`).
- **After any stop:** no partial primary analysis is run. Completed executions are kept, and the author decides
  how to continue, by an amendment written before any score is computed.
- **No interim results:** no interim analysis and no early stopping. The frozen analysis runs only after all
  nine executions complete.

## 13. Volume and runtime estimate (to be recalibrated by the smoke)

| Per execution (1,500 questions) | Reader calls |
|---|---|
| TOP4 (1.35–1.45 calls per question) | 2,030–2,180 |
| TOP6 (1.25–1.40) | 1,880–2,100 |
| TOP8 (1.25–1.40) | 1,880–2,100 |
| LER repair (31–38% TOP4 abstentions × 1.6) | 750–910 |
| **Total per execution** | **6,500–7,300** |
| **Nine executions** | **59,000–66,000** |

- **Basis:** primary abstentions are 31.5% of questions. The grounded reader answered 12.5% of them on a top-4
  re-read, using 1.88 calls each. On the other questions it is assumed to abstain on 5–15% and to retry on 10–25%.
  No grounded Top-4 read of answerable questions exists yet, so these rates are assumptions.
- **Time per reader call:** the four-policy run observed 5.5–6.4 s, and the v1.0 smoke 5.54 s on average
  (3.55–8.12 s).
- **Total time:**
  - The v1.0 smoke measured 21.05 s per question for all units, which gives about 79 h for 13,500
    question-executions. That figure comes from 9 questions chosen for engineering coverage.
  - The planning range, 59,000–66,000 calls at 5.5–6.6 s, gives up to about 124 h.
  - **Expected: about 79–124 h of exclusive GPU time, 3.3–5.2 days.** The v1.1 smoke re-estimates it, and DCR
    stays stopped meanwhile.
- **Storage on the server:** about 0.35–0.45 GB of request logs and rows. GitHub gets only the analysis outputs.

## 14. Implementation (new files; no existing code changed)
- **Code location:** `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/common_reader_v1/`.
- **`cr_runner.py`:** one execution, as sections 4–9 describe.
- **`run_common_reader.sh`:** the driver, as sections 5, 7 and 12 describe. It refuses to start without the freeze.
- **`schedule_check.py`:** generates the nine actual schedules on CPU and checks the per-execution balance.
- **Retired:** `run_cr_then_resume_dcr.sh.retired`, the former DCR auto-resume wrapper, is not used.
- **`smoke_check.py`:** the smoke gate.
- **`analyze_common_reader.py`:** sections 10–11.
- **Tests:** `test_cr_runner.py` and `test_cr_analysis.py`, which run on CPU against `mock_ollama.py`. A driver
  test runs in `CR_DRIVER_TEST` mode.
- **CPU tests passed before the v1.1 freeze** (mock server, no model):
  - runner 35/35, including the nine actual schedules (`test_cr_runner.py`);
  - analysis 26/26, deterministic across two runs, with all 30 validation gates passing (`test_cr_analysis.py`);
  - driver: refusal without a freeze, the full flow (smoke gate, nine executions, analysis), the stall watchdog with
    two stopped attempts, and the 140 h smoke-estimate stop (`test_cr_driver.sh`).
- **Outputs:** `reports/ler_tkde_validation_v1/common_reader_v1/` holds `PROTOCOL.md`, `PROTOCOL.sha256`,
  `smoke_questions.json`, `_smoke/`, `c10X_eY/`, `profile/`, `logs/` and `analysis/`.

## 15. Freeze and launch
1. Write `PROTOCOL.sha256`, and add the v1.1 entry to `RERUN_SCOPE.md` amendment 5 with the protocol and code
   hashes.
2. Start `run_common_reader.sh` **directly**, detached, without the retired wrapper.
3. The driver runs the quiet-GPU check (two checks ten minutes apart), loads the reader, records the serving setup,
   and runs the v1.1 smoke and its gate.
4. If every gate passes, it continues to the nine executions without another approval round, then runs the frozen
   analysis.
5. DCR stays stopped throughout, and nothing resumes it automatically.

## 16. Amendment log
### v1.1 (2026-10-21 05:19 UTC), made before any main execution
- **The v1.0 stop:**
  - The v1.0 driver started at 02:48 UTC on 21 October and passed the quiet-GPU check at 03:00 UTC.
  - It ran the v1.0 smoke from 03:00 to 03:07 UTC on all 9 fixed questions.
  - 12 of 13 engineering checks passed. The cache-isolation gate failed, so the driver stopped (`STOPPED_SMOKE_v1.0`)
    **before any main execution**.
  - v1.0's protocol, hash, smoke outputs (`_smoke_v1.0/`), logs and failure marker are kept unchanged. They are
    separate from the amended study and are never analysed with it.
- **What the v1.0 smoke measured** (engineering timings only; no answer was scored):
  - Identical repeated prompt, warm against cold prompt evaluation: 0.26.
  - After a second flush, against cold: 0.33. The gate required at least 0.75, so the flush did not isolate the
    cache.
  - These are descriptive figures, not bounds.
- **The author's decisions (21 October):**
  - Accept the cache and report it.
  - Keep DCR stopped, with no automatic resumption.
  - Launch the driver directly.
- **Changes:**
  - The flush procedure, the cache probe and the cache gate are removed (sections 7 and 12).
  - Measured latency is labelled shared-server latency with prompt caching enabled. Prompt-evaluation, generation,
    selection and wall time are reported separately. Wall minus prompt-evaluation time is only a labelled
    component-exclusion diagnostic. No smoke percentage serves as a bound (sections 6, 7 and 11).
  - The Ollama version and settings are recorded, a resume is refused if the version changes, and every reply's
    metadata is kept, including `prompt_eval_cached_count` when returned (sections 7, 9 and 10).
  - The schedule claims are corrected to per-execution balance, verified on the nine actual schedules. The
    per-question three-distinct-orders claim is removed, and the actual distribution is reported (section 5).
  - The 140 h smoke-estimate stop now has a mock test (section 12).
  - The DCR auto-resume wrapper is retired (sections 14 and 15).
- **Unchanged:** the reader, prompts, policies, questions, passage selection, decoding, unit orders and order
  formula, primary contrasts, repetitions, statistical decision rules, and every other stop.
