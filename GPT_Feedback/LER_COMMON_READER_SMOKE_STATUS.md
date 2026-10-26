# LER common-reader study (CR-v1): engineering checkpoint

**Report time:** 2026-10-21 13:40 KST (04:40 UTC). This is a read-only inspection: nothing was launched, rerun or
scored for this report, and no accuracy figure is given.

## 0. Correction to the request's premise
**The LER experiment is not running.**
- The first launch (protocol v1.0) stopped at its own smoke gate at 12:07 KST, before any main execution.
- No main-run data exists.
- The relaunch under an amended protocol (v1.1, below) is prepared but has **not** been frozen or started. The
  latest instruction is not to launch inference, so it waits for the author's go-ahead.
- DCR is paused, no DCR job runs, and the GPU is idle (0%, 5,329 MiB: the reader model loaded in Ollama).

## 1. Frozen protocol export
- **File:** `LER_COMMON_READER_PROTOCOL_FROZEN.md`, a byte-for-byte copy (checked with `cmp`).
- **SHA-256:** `8d5fe6b13afb2489fade18ab70352e5cd6f8ee99cfef3592cdb1791b75f8fd36`
- **Original path at launch:**
  `RECOVER/reports/ler_tkde_validation_v1/common_reader_v1/PROTOCOL.md`. After the stop it was renamed, with
  unchanged bytes, to `PROTOCOL_v1.0.md`, with its hash in `PROTOCOL_v1.0.sha256`.
- **Hash matches the launch record:** yes, in all four places:
  - the driver log (`protocol sha256 8d5fe6b13afb2489`);
  - `RERUN_SCOPE.md` amendment 5;
  - the smoke run manifest;
  - `PROTOCOL_v1.0.sha256`.

### 1a. Differences between the earlier draft the GPT agent reviewed and frozen v1.0
The earlier draft is `LER_COMMON_READER_PROTOCOL_DRAFT.md` in this folder.
- **Scope** (new section 1): a separate study, never pooled with or substituted for earlier results.
- **Trigger and retry sequence** (new 4.1): LER repairs only after TOP4's full procedure ends in NOT_FOUND, meaning
  the first attempt, the retry when the model abstained, and P1 admission. LER reuses that exact TOP4 result and
  counts its cost once.
- **Scheduling:**
  - Before: twelve dependency-respecting orders of four steps.
  - Now: TOP4 plus its repair form one uninterrupted unit. Three units run in the six orders, with index
    (position + 2 × (execution − 1)) mod 6.
  - The six orders balance position and immediate predecessor exactly, and give each question three different
    orders.
- **Timing (new section 6):** the measured uninterrupted policy time is kept apart from the reconstructed sum of
  components. The clock starts at the unit's first reader request. Retrieval, initial ranking, question
  preparation and warm-up are outside the boundary, and the ranking re-score is measured separately.
- **Cache (new section 7):**
  - The earlier "about 3%" bound was removed.
  - Model warm-up was separated from cache handling.
  - A flush before every unit, a smoke cache probe and a cache gate were added.
- **Memory (new section 8):** shared provisioning is never attributed to a policy. Only the cross-encoder
  allocation per LER scoring call counts as attributable, and per-policy isolated profiling is not done.
- **Statistics:** the two primary F1 contrasts with 97.5% intervals are unchanged. EM and subgroups are labelled
  secondary, and every execution's contrasts are reported next to the per-question averages.
- **Smoke, failures and stopping (new section 12):**
  - Smoke: nine fixed smoke questions, never scored, and no answers in the logs.
  - Timeouts: a 900 s request timeout and a 60-minute stall watchdog.
  - Failures: two attempts per execution.
  - Budget stops: a smoke estimate above 140 h, more than 10,000 reader calls per execution, more than 20 h per
    attempt, and a 7-day campaign limit.
- **Design choices** recorded from the author: grounded reader, three executions per cohort, no margin. The GPU
  plan became: pause DCR, run CR-v1, then resume DCR.

### 1b. Pending amendment v1.1 (not frozen, not launched)
- **Location:** `common_reader_v1/PROTOCOL.md`, now holding the v1.1 text. No `PROTOCOL.sha256` exists, so the
  driver refuses to start.
- **Why it exists:** the v1.0 smoke gate found that the server keeps several cached prompts, so the flush could not
  clear them. The author chose to accept the cache and report it.
- **What v1.1 changes:**
  - It removes the unit flushes and the cache gate.
  - It reports latency twice: as measured, and without prompt evaluation.
  - It adds first-attempt prompt cost by unit position.
  - It records the v1.0 smoke facts in a new section 16.
- **Unchanged:** the reader, prompts, policies, schedule, questions and statistics.

## 2. Smoke status (v1.0)
- **Quiet-GPU check:** passed at 12:00 KST, with two checks ten minutes apart.
- **Smoke:** ran 12:00–12:07 KST on all 9 of the 9 fixed questions (cohort 101). Its status file says COMPLETE.
- **Gate:** **FAILED** on one check.
- **Engineering checks:** 12 of 13 passed:

| Check | Result |
|---|---|
| Status COMPLETE; rows = the fixed smoke list | pass |
| Displayed passages = recorded ranking[:K] | pass |
| Repair iff TOP4 final NOT_FOUND; repair evidence = E0 + ≤2 added | pass |
| LER preserves TOP4 answers | pass |
| Every scored request referenced once | pass |
| No request error; every done_reason `stop`; no context-overflow risk | pass |
| Three flushes per question; warm-up logged | pass |
| **Flush clears prefix reuse** | **fail**: reuse detected (warm/cold 0.26); after a flush 0.33 of cold, below the 0.75 required |

- **Errors, retries and failures:** 0 request errors, 4 retries, 0 overflows, and the one gate failure above.
- **Request counts:** 33 scored reader calls, plus 3 warm-up calls, 27 cache-probe calls and 45 flushes.
- **Reader-call time:** 5.54 s per call on average (range 3.55–8.12 s).
- **Per question:** 21.05 s for all units and 3.67 reader calls. Prompt evaluation took 3.7% of request time on
  average, and 8.3% at most.
- **Runtime estimate from the smoke:** 79 h for the nine executions.
- **First main execution:** **not started**, so there is no execution ID and 0 completed questions.

## 3. Operational status
**Observed:**
- The v1.0 launch had a detached session. The wrapper `run_cr_then_resume_dcr.sh` ran as session leader with PID
  1329389, and the driver `run_common_reader.sh` with PID 1329392. **Both exited at 12:07 KST**, and none is alive.
- **Logs:** `common_reader_v1/logs/driver.log` (main) and `logs/orchestration.log`.
- **Current phase:** stopped at the v1.0 smoke gate, marked `STOPPED_SMOKE_v1.0`. v1.1 is prepared and waiting for
  the author.
- One test-mode driver instance may appear while CPU tests run. It uses the mock server on port 11502 and writes to
  a scratch folder only.

**Configured behaviour of the driver:**
- **Two-failure stop:** an execution gets two attempts, with a fingerprint-checked resume. A second failure, or a
  fingerprint refusal, writes `STOPPED_FAILURE` and ends the campaign.
  - Observed in a CPU test: both stalled attempts were stopped, and the campaign ended with `STOPPED_FAILURE`.
  - Not observed in production.
- **Smoke estimate above 140 h:** this stops before any main execution (`STOPPED_BUDGET`, exit 6).
  - Configured. It did not fire, because the estimate was 79 h, and no test exercises it.
- **Other stops:** 10,000 reader calls per execution (the runner exits with 5), 20 h per attempt, 7 days per
  campaign, and a 900 s request timeout. All are configured, and none has been observed in production.

**Automatic DCR-resume hook: present, flagged.**
- `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/common_reader_v1/run_cr_then_resume_dcr.sh` still exists.
- If it is used for the relaunch, it starts DCR, via `Reader_Failures/.../code/run_test2_chain_resume_e6.sh`, as
  soon as CR-v1 has `all.done` and its analysis is written.
- Observed at 12:07 KST: it did **not** resume DCR, because CR-v1 did not complete, and it then exited.
- The DCR `STATUS.md` hold note and a message to the DCR session also say that DCR resumes automatically after
  CR-v1.
- To relaunch without auto-resume, start `run_common_reader.sh` directly instead of the wrapper.

## 4. CPU test results (mock server, no model)

| Code version | Runner tests | Analysis tests | Driver tests |
|---|---|---|---|
| v1.0 (launched) | 33/33 | 25/25 | refusal, full flow, stall watchdog: pass |
| v1.1 (pending) | 33/33 | 25/25 (after the fix below) | refusal, full flow (analysis validation PASS), stall watchdog: all pass |

The first v1.1 analysis rerun found one bug, a crash when the now-absent `flush.jsonl` was read, and it was fixed.

## 5. Completion estimate (provisional; no main execution has run)
- **Basis:** the smoke measured 21.05 s per question for all units. That gives 13,500 question-executions × 21 s ≈
  79 h. The planning range from the protocol is 79–124 h.
- **Uncertainty:**
  - Only 9 questions were measured, chosen for engineering coverage, not at random.
  - The smoke used 3.67 calls per question, against the 4.3–4.9 planned.
  - The share of grounded Top-4 abstentions on the full set is unknown.
- **Window:** finish ≈ relaunch + about 20 min of smoke + 79 to 124 h, plus about 30 min of analysis. Relaunched at
  15:00 KST today, that is **about 23:00 KST on 24 October to about 20:00 KST on 26 October**. Each hour of delay
  in the go-ahead shifts it by an hour.

## 6. Needs the author's attention
1. **Go-ahead for v1.1:** freeze `PROTOCOL.md` v1.1, write its hash and the amendment, and relaunch. The latest
   instruction forbids launching, so nothing will start until the author confirms.
2. **DCR auto-resume:** keep the wrapper so DCR resumes automatically after CR-v1, or launch the driver directly so
   DCR waits for a manual decision.
3. **GPU:** it is idle while LER waits for its go-ahead, and DCR is paused.
