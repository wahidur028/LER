# CAO-v1, part 1: Policy U1 (always-on LER selection, one read, no retry)

Status: DRAFT until `PROTOCOL_U1.sha256` exists. Nothing scored runs before the freeze.

## 1. Purpose
Part 1 of the conditional-versus-always-on study. Part 1 measures one policy, U1, on all 4,500 frozen test questions
(cohorts 1, 2 and 3), the same questions as the conditional-repair records, so the two compare head to head (section 8.1).
The author requested U1 first (2026-11-25). Policy C (conditional LER) and Policy U2 (always-on with retry) follow in
a later part with its own frozen protocol. U1 does not replace the proposed LER method.

## 2. Policy U1
For every question, with no initial Top-4 reader call:
1. Take E0 = the first 4 passages of the recorded question-only ranking.
2. Build the augmented query: the question, "Already known:", then "<title>: <first 220 stored characters>" of each E0 passage.
3. Score every pool passage outside E0 with bge-reranker-v2-m3 on the augmented query (batch 16).
4. Put linked passages first. A passage is linked if its normalized title occurs in the normalized E0 text.
   Then sort by score. Equal scores keep the pool order.
5. Append the first 2 passages to E0 (6 passages). If fewer remain, append what remains.
6. Send the plain question and the passages to the reader once. Do not retry.

The selection function is `v2_common.ler_select`, the function used by every LER run. The reader is the common-reader
`GroundedReader` (READER_CONTRACT.md, policy P1) with `allow_retry=False`. Nothing else differs from the common-reader
study (CR-v1). The selector does not use answers, generated reasoning, reference answers or supporting-passage labels.

## 3. Fixed configuration (inherited from CR-v1; verified in code)
| Item | Value |
|---|---|
| Questions | 4,500: cohorts 101/102/103 × HotpotQA/2Wiki/MuSiQue × 500 (`reports/recover_untouched_test_v1/cohorts/seed{c}/`) |
| Pools and ranking | AV2_AV3 backbone rows (`reports/ler_tkde_validation_v1/AV2_AV3/cohort{c}/backbone.jsonl`); passage hashes checked |
| m, k, digest | 4, 2, title + first 220 characters |
| Reader | gemma4:latest, digest c6eb396d…cf982eb, Q4_K_M; temperature 0, top-p 1, top-k 1, seed 42, num_ctx 32,768; thinking at server default |
| Reader view | `[i] <title>` + first 1,800 characters per passage; no document cap |
| Admission | P1 (unchanged) |
| Serving | Ollama 0.34.2, OLLAMA_NUM_PARALLEL=1, OLLAMA_KEEP_ALIVE=-1; one client; no concurrent workload |

## 4. Schedule
- Executions: 3 per question. Order: c101-e1, c102-e1, c103-e1, c101-e2, c102-e2, c103-e2, c101-e3, c102-e3, c103-e3.
- Question order within an execution: `random.Random("CAO-v1:U1:<cohort>:<execution>").shuffle` of dataset-then-file order.
- Warm-up at each invocation: 3 generations and one cross-encoder batch, as CR-v1 (logged as `warmup`, never scored).
- Totals: 13,500 question-executions and 13,500 reader calls.

## 5. Measurements
For each question-execution, record:
- the answer and its admission;
- input, output and total reader tokens (Ollama counters; output includes thinking), and `prompt_eval_cached_count`;
- reader calls (always 1);
- cross-encoder pairs and scoring seconds;
- selection seconds;
- policy time (selection start to final answer);
- the added passages with their link flags, the augmented query, and the full LER ranking.

Shared costs are outside the boundary and recorded separately: question preparation, and one re-scoring of the
question-only ranking (timing only).

Prompt-cache note: the logged `prompt_eval_count` includes cached tokens. CR-v1 records show the same tokens per
character at low and high cache use (0.251 vs 0.253), so token counts are unbiased; only time is affected.

## 6. Checks before scored inference
1. Selector check: for every question that triggered LER repair in CR-v1 cohort 101 execution 1, U1 must reproduce:
   - E0;
   - the augmented query;
   - the ranking and link flags;
   - the added passages;
   - the first reader prompt (SHA-256).

   Score differences are recorded. No model call is made.
2. Smoke run: execution 0 on 6 test questions (2 per dataset). It is unscored, stored apart and excluded from all
   analysis. It checks records, single-call reading, timing and resume. It is not used to change the method.

## 7. Failure recovery (frozen)
- **Driver stops:** if the container moves or the server stops, restart Ollama with the same settings, then rerun the driver.
- **Unfinished questions only:** the runner resumes by question. A question without a finished row is read again;
  its earlier requests stay in the log as discarded. A finished row is never replaced.
- **Refusals:** a resume is refused if the code, configuration, inputs or Ollama version differ.
- **Event log:** every interruption goes into `logs/INFRA_EVENTS.md`.
- **Failures are not abstentions:** infrastructure failures are recorded separately and never counted as model abstentions.

## 8. Analysis of part 1
Scoring uses the alias-inclusive project scorer (variant B), and abstentions score 0. Results are averaged over the 3
executions per question, then macro-averaged over datasets. The report covers:
- E2E macro F1 and EM;
- coverage and final abstention;
- exact, non-exact and zero-overlap admissions;
- tokens, calls, cross-encoder pairs and time per question;
- results by dataset, by cohort and by execution.

### 8.1 Head-to-head with conditional repair (pre-specified; author request 2026-11-25)
- **Policy C:** conditional LER as executed in CR-v1: the `LER` unit, TOP4 then conditional repair, both reads with
  the retry. Its records are `common_reader_v1/c10{1,2,3}_e{1,2,3}`: the same 4,500 questions with 3 executions each.
- **Same code path, checked:** C's repair and U1 run the same selector and reader prompt. The selector check (section 6)
  showed identical selections and prompts on all 556 cohort-101 triggers, with score differences of 0.0.
- **Pairing:** by question. Each policy's three executions are averaged per question first.
- **Primary contrast:** ΔF1 = E2E macro F1(C) − F1(U1). The test is a paired question bootstrap with 20,000 replicates
  and seed 20261002, resampled within the 9 cohort–dataset strata, with equal dataset weights, and a two-sided 95% interval.
- **Resource contrasts:** C − U1 for reader tokens per question and policy time per question, with unadjusted 95% and
  Bonferroni 97.5% intervals. Reader calls and cross-encoder pairs per question are reported descriptively.
- **Policy-time boundary:** shared preparation and the question-only ranking are excluded from both policies.
  C's clock runs from TOP4's first request to its final answer; U1's runs from selection to its answer.
- **Secondary results:**
  - EM and coverage differences, by dataset, cohort and execution.
  - Answer transitions, grouped by C's TOP4 outcome (exact / non-exact / abstention). Execution e of C is paired with
    execution e of U1, defined per execution.
  - The error-penalty utility with c = 0.5, 1 and 2, with Bonferroni 98.33% intervals.
- **Stated limits:**
  - C's generations come from the October 2026 CR-v1 serving sessions; U1's come from new sessions. Model digest,
    Ollama version and code path are the same, but run-to-run variation can still contribute.
  - C uses the retry and U1 does not.
  - A fresh, interleaved run of C and U2 (part 2) would remove both limits. It needs its own protocol.
