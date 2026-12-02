# CAO-v1, part 1: always-on LER selection, policies U1 (no retry) and U2 (with retry)

Status: DRAFT until `PROTOCOL_U.sha256` exists. Nothing scored runs before the freeze.

## 0. Change record
- 2026-11-25 02:01Z: the U1-only protocol (`PROTOCOL_U1.md`, sha 1cbe560e) was frozen and its run started.
- 2026-11-25 02:19Z: the author asked for both conditions, without and with the retry. The U1-only run stopped at
  170 of 1,500 questions of c101-e1, before any scoring. Its records are in `runs/_stopped_U1_only_20261125/`; they are
  kept and excluded from every analysis. This protocol supersedes `PROTOCOL_U1.md`.
- 2026-11-25: the author asked to keep the policy-inference web page server running during the run (section 7).

## 1. Purpose
Measure always-on LER selection on all 4,500 frozen test questions (cohorts 1, 2 and 3) in two conditions:
- U1, without the retry;
- U2, with the retry.

The conditional-repair records cover the same questions, so the policies compare head to head (section 8.1). Always-on
selection is an experimental comparator; it does not replace the proposed LER method.

## 2. Policies
Always-on selection, for every question, with no initial Top-4 reader call:
1. Take E0 = the first 4 passages of the recorded question-only ranking.
2. Build the augmented query: the question, "Already known:", then "<title>: <first 220 stored characters>" of each E0 passage.
3. Score every pool passage outside E0 with bge-reranker-v2-m3 on the augmented query (batch 16).
4. Put linked passages first. A passage is linked if its normalized title occurs in the normalized E0 text.
   Then sort by score. Equal scores keep the pool order.
5. Append the first 2 passages to E0 (6 passages). If fewer remain, append what remains.
6. Send the plain question and the passages to the reader.

- **U2 (with retry):** one read with the standard common-reader retry. One more request is made only when the cleaned
  first answer is `NOT_FOUND`, with the same passages and the re-read instruction. An admission rejection is not
  retried. This is the same reader rule as conditional LER.
- **U1 (without retry):** the first request of the same execution only.
  - Answer: U2's answer when no retry was made; `NOT_FOUND` when a retry was made, because the first answer was
    `NOT_FOUND`.
  - Cost: the first request's tokens and one call.
  - U1 is therefore exactly U2 without its retry, and the two are perfectly paired.

The selection function is `v2_common.ler_select`, as in every LER run. The reader is the common-reader `GroundedReader`
(READER_CONTRACT.md, P1) with `allow_retry=True`. The selector does not use answers, generated reasoning, reference
answers or supporting-passage labels.

## 3. Fixed configuration (inherited from CR-v1; verified in code)
| Item | Value |
|---|---|
| Questions | 4,500: cohorts 101/102/103 × HotpotQA/2Wiki/MuSiQue × 500 (`reports/recover_untouched_test_v1/cohorts/seed{c}/`) |
| Pools and ranking | AV2_AV3 backbone rows (`reports/ler_tkde_validation_v1/AV2_AV3/cohort{c}/backbone.jsonl`); passage hashes checked |
| m, k, digest | 4, 2, title + first 220 characters |
| Reader | gemma4:latest, digest c6eb396d…cf982eb, Q4_K_M; temperature 0, top-p 1, top-k 1, seed 42, num_ctx 32,768; thinking at server default |
| Reader view | `[i] <title>` + first 1,800 characters per passage; no document cap |
| Admission | P1 (unchanged) |
| Serving | Ollama 0.34.2, OLLAMA_NUM_PARALLEL=1, OLLAMA_KEEP_ALIVE=-1, A100 40 GB (`logs/ollama_settings.json`) |

## 4. Schedule
- Executions: 3 per question. Order: c101-e1, c102-e1, c103-e1, c101-e2, c102-e2, c103-e2, c101-e3, c102-e3, c103-e3.
- Question order within an execution: `random.Random("CAO-v1:U:<cohort>:<execution>").shuffle` of dataset-then-file order.
- Warm-up at each invocation: 3 generations and one cross-encoder batch, as CR-v1 (logged as `warmup`, never scored).
- Totals: 13,500 question-executions. Reader requests number 13,500 plus the retries.

## 5. Measurements
For each question-execution and for each of U1 and U2, record:
- the answer and its admission;
- input, output and total reader tokens (Ollama counters; output includes thinking), and `prompt_eval_cached_count`;
- reader calls;
- cross-encoder pairs and scoring seconds;
- selection seconds;
- policy time;
- the added passages with their link flags, the augmented query, and the full LER ranking.

Policy time:
- U2: measured from selection start to the final answer.
- U1: selection plus the read when no retry was made. When a retry was made, it is selection plus the first request's
  wall time, a reconstruction flagged in the record.

Shared costs are outside the boundary and recorded separately: question preparation, and one re-scoring of the
question-only ranking (timing only).

Prompt-cache note: the logged `prompt_eval_count` includes cached tokens. CR-v1 shows the same tokens per character at
low and high cache use (0.251 vs 0.253), so token counts are unbiased; only time is affected.

## 6. Checks before scored inference
1. Selector check (done, valid for both conditions): for all 556 questions that triggered repair in CR-v1 c101-e1,
   always-on selection reproduced the following, with a score difference of 0.0 (`checks/selector_c101_e1/`):
   - E0;
   - the augmented query;
   - the ranking and link flags;
   - the added passages;
   - the first reader prompt (SHA-256).
2. Smoke run with this runner: execution 0 on the same 6 test questions (2 per dataset). It is unscored, stored apart
   and excluded. It checks the retry path, the U1/U2 records, timing and resume.

## 7. Concurrent use of the web page server (author decision)
- The page server stays running. Its requests share the GPU and the Ollama server, so they can delay this run's requests.
- Every page job is logged with start and end time (`policy_inference_nov24/ui_server.log`).
- Time results are reported twice: for all questions, and without the questions whose requests overlap a page job.
- Answers and token counts are not expected to change, apart from the documented run-to-run variation.

## 8. Failure recovery (frozen)
- **Driver stops:** if the container moves or the server stops, restart Ollama with the same settings, then rerun
  `run_u.sh`.
- **Unfinished questions only:** the runner resumes by question. A question without a finished row is read again;
  its earlier requests stay in the log as discarded. A finished row is never replaced.
- **Refusals:** a resume is refused if the code, configuration, inputs or Ollama version differ.
- **Event log:** every interruption goes into `logs/INFRA_EVENTS.md`.
- **Failures are not abstentions:** infrastructure failures are recorded separately and never counted as model abstentions.

## 9. Analysis
Scoring uses the alias-inclusive project scorer (variant B), and abstentions score 0. Results are averaged over the 3
executions per question, then macro-averaged over datasets. For U1 and U2, the report covers:
- E2E macro F1 and EM;
- coverage and final abstention;
- exact, non-exact and zero-overlap admissions;
- tokens, calls, cross-encoder pairs and time per question;
- results by dataset, by cohort and by execution.

### 9.1 Head-to-head with conditional repair (pre-specified)
- **Policy C:** conditional LER as executed in CR-v1: the `LER` unit, TOP4 then conditional repair, both reads with
  the retry. Its records are `common_reader_v1/c10{1,2,3}_e{1,2,3}`: the same 4,500 questions with 3 executions each.
  C's repair and always-on selection use the same selector and reader prompt (section 6).
- **Pairing:** by question. Each policy's three executions are averaged per question first.
- **Bootstrap:** paired question bootstrap with 20,000 replicates and seed 20261002, resampled within the 9
  cohort–dataset strata, with equal dataset weights.
- **Primary contrast:** ΔF1 = E2E macro F1(C) − F1(U2), with a two-sided 95% interval. Both policies use the same retry rule.
- **Secondary contrasts:**
  - ΔF1(C − U1);
  - the retry effect, ΔF1(U2 − U1), from paired generations.
- **Resource contrasts:** C − U2 for reader tokens per question and policy time per question, with unadjusted 95% and
  Bonferroni 97.5% intervals. Reader calls and cross-encoder pairs per question are reported for C, U1 and U2.
- **Policy-time boundary:** shared preparation and the question-only ranking are excluded from every policy. C's clock
  runs from TOP4's first request to its final answer; U's runs from selection to its answer.
- **Secondary results:**
  - EM and coverage differences, by dataset, cohort and execution.
  - Answer transitions, grouped by C's TOP4 outcome (exact / non-exact / abstention). Execution e of C is paired with
    execution e of U, defined per execution.
  - The error-penalty utility with c = 0.5, 1 and 2, with Bonferroni 98.33% intervals.
- **Stated limits:**
  - C's generations come from the October 2026 CR-v1 serving sessions; U's come from new sessions. Model digest,
    Ollama version and code path are the same, but run-to-run variation can contribute.
  - The page server runs concurrently (section 7).
  - A fresh, interleaved C run would remove the session difference; it needs its own protocol.
