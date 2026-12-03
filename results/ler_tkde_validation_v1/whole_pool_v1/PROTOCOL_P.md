# WP-v1: whole pool for every question, policies P1 (no retry) and P2 (with retry)

**Status:** frozen before any scored run (2026-11-30). After the freeze, a change needs a new protocol version with a
new file name.

**Author request (2026-11-30):** "run the whole-pool policy for every question, then we can compare again". This is
item 4 ("Select All and generate response") of the cost analysis v1
(`cost_analysis_v1/HANDOVER.md`, sections 8a and 12).

## 1. Question
How do the accuracy and the cost of one read of the whole closed pool, for every question, compare with the nine
policies of the cost analysis v1? The nine policies are:
- Top-4, Top-6, Top-8;
- their no-retry versions;
- U1, U2;
- C (conditional LER).

## 2. Policies
- **P2 (whole pool, with retry):** one `GroundedReader` read of **every** pool passage, in the recorded question-only
  ranking order. It uses the standard retry: one more request only when the cleaned first answer is NOT_FOUND, with the
  same passages and the re-read instruction. An admission rejection is not retried. This is the reader rule of CR-v1
  Top-k, of C and of CAO-v1 U2.
- **P1 (whole pool, no retry):** the first request of the same execution only.
  - Answer: the P2 answer when no retry was made; NOT_FOUND when a retry was made.
  - Cost: the tokens of the first request and one call.
  - Time: the read time when no retry was made; otherwise the wall time of the first request (a reconstruction).
  - This is the U1 rule of CAO-v1. P1 and P2 are paired exactly.
- **No LER selection** and no cross-encoder call inside the policy. The shared question ranking is recorded outside the
  policy clock, as in CR-v1 and CAO-v1.

## 3. Fixed configuration (the same as CR-v1 and CAO-v1)
- **Reader:**
  - `gemma4:latest`, digest `c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb`, by Ollama 0.34.2;
  - `OLLAMA_NUM_PARALLEL=1`;
  - temperature 0, top_p 1, top_k 1, seed 42, `num_ctx` 32,768.
- **Prompt and admission:** the common-reader prompt and P1 admission (`READER_CONTRACT.md`), with no verifier.
- **Passages:**
  - Each passage is cut at 1,800 characters in the prompt, the same as all CR-v1 policies.
  - There is no limit on the number of passages (`max_docs` = 10⁶).
- **Inputs:**
  - Pools: `closed_pool_passages`, checked against the AV2/AV3 backbone rows (pid and text hash).
  - Order: the recorded question-only ranking (`AV2_AV3/cohort10x/backbone.jsonl`).
- **Questions:** the same 4,500 test questions (cohorts 101, 102 and 103 × 500 for each dataset). The order inside an
  execution is shuffled with `random.Random("WP-v1:P:<cohort>:<execution>")`.
- **Code:**
  - Runner: `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/whole_pool_v1/pool_runner.py`. Its hash and the hashes of
    the reader code enter each run manifest.
  - Driver: `whole_pool_v1/run_p.sh`.
  - Resource sampler: `whole_pool_v1/resource_sampler.py`.

## 4. Checks before the scored runs
1. **Prompt check (done, no model calls; `checks/prompt_check_c101_e1/`).**
   - For all 1,500 questions of cohort 101, this runner builds the Top-8 first prompt. The SHA-256 of each prompt is
     equal to the recorded first TOP8 request of CR-v1 `c101_e1`: 1,500 of 1,500.
   - The evidence and the question signature are also equal (1,500 of 1,500).
   - Each whole-pool prompt contains all titles of its pool. The median prompt has 6,592 characters and the largest
     has 20,540, so all prompts are inside the 32,768-token context.
2. **Smoke (execution 0, unscored, `smoke/run_P_e0/`).**
   - **Questions:** 6 test questions from cohort 101, the 2 largest whole-pool prompts of each dataset. The selection
     uses prompt size only. No answer or gold value is used.
   - **Required:**
     - 6 rows;
     - 1 or 2 requests for each question, with no error, `done_reason` stop and no context-overflow flag;
     - the row tokens equal the request log;
     - the evidence is the whole pool in ranking order;
     - the resource sampler writes rows;
     - a resume of the complete smoke does nothing.
   - **Not used:** the smoke answers are not scored and are not used for any decision.

## 5. Records (the same schema as CAO-v1 U)
- `runs/P/c10x_ey/rows.jsonl`, `requests.jsonl`, `status.txt` and `run_manifest.json`, with fingerprint and resume
  rules.
- Each row carries `shared`, `steps.P` (evidence, prompt, cost, Ollama durations, admission), `P1`, `P2` and
  `unit_wall_s.P`.
- **Gold use at run time:** none.

## 6. Executions and order
- 9 executions: for each execution 1, 2 and 3, cohorts 101, 102 and 103, in that order.
- A stop is resumed with the same fingerprint. A changed fingerprint, model digest or Ollama version stops the resume.
- **Estimated time:** about 8.0–8.5 s for each question, about 10.5 h for each execution and about 31–33 h in all.
- **Policy-inference web page (port 7860):** it stays running (standing rule of the author).
  - The driver records the byte offset of `ui_server.log` at the start of each execution (`logs/ui_log_offsets.txt`).
  - A question whose request overlaps a page job (with a 30 s margin) is flagged. These questions are removed only in
    the time sensitivity analysis (as CAO-v1).

## 7. Resource records (new in WP-v1)
**Sampler:** `resource_sampler.py` runs next to each execution and writes `logs/res_c10x_ey.csv` every 2 s. It
records:
- GPU use %, GPU memory used and GPU power, from `nvidia-smi` (whole device);
- CPU % and RSS of the runner process (with children) and of the Ollama processes;
- the whole-system CPU %.

**Use:** these values give, for P only:
- mean GPU use %;
- mean power;
- energy for each question (power × time / questions);
- CPU use and RAM.

**Limits:**
- The device values include any other GPU client, for example the web page.
- The nine earlier policies have no such record. Thus these values describe P alone and are **not** used in any
  contrast.

## 8. Analysis (pre-specified; it is done only after all 9 executions are complete)
The analysis is the cost analysis v1 pipeline (`cost_analysis_v1/analyze_costs.py`, `analyze_compute.py`) extended with
P1 and P2. It is written to a new folder `cost_analysis_v2/`. Everything else is unchanged:
- variant-B scoring;
- 3-execution means for each question and the mean of the 9 cohort × dataset groups;
- the paired stratified bootstrap (20,000 replicates, `random.Random(20261002)`, the same draw stream);
- the same metrics, tables and validation; the standalone recompute is extended to 11 policies.

**Contrasts:**
- **Primary:** ΔF1 = F1(C) − F1(P2), aggregate, two-sided 95%.
  - The interval above 0 means that C is more accurate than the whole pool.
  - The interval below 0 means that the whole pool is more accurate.
  - An interval that includes 0 means that no difference is shown. No equivalence claim is made.
- **Pre-specified resource contrasts:** C − P2 for total tokens and for end-to-end time for each question.
- **Secondary (descriptive, no adjustment):**
  - P2 − U2, P2 − Top-8, P1 − U1, P1 − Top-8_1;
  - P2 − P1 (the retry effect);
  - all contrasts by dataset;
  - error-penalty scores (c = 0.5, 1, 2);
  - time tails, GPU time, CPU-side time and memory;
  - section 7 resource values for P.

**Time sensitivity:** questions that overlap page jobs are removed from every policy.

## 9. Limits stated in advance
- WP-v1 is a third session period. The other sources are CR-v1 (October 2026) and CAO-v1 (November 2026). The same
  hardware model, reader digest and configuration are used. The decode speed (ms for each output token) is reported
  as a check.
- The whole pool is the closed pool of 10–20 passages. It is not open retrieval.
- With the 1,800-character cut, the whole pool is the whole pool **as the reader sees it**. The same cut applies to all
  policies.
