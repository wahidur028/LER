# LER common-reader study (CR-v1): v1.1 launch status

**Report time:** 2026-10-21 14:40 KST (05:40 UTC). This file supersedes the earlier checkpoint
(`LER_COMMON_READER_SMOKE_STATUS.md`), which describes the stopped v1.0 run. No accuracy figure is given.

## 1. Frozen protocol
- **File:** `LER_COMMON_READER_PROTOCOL_FROZEN_v1.1.md`, a byte-for-byte copy of
  `RECOVER/reports/ler_tkde_validation_v1/common_reader_v1/PROTOCOL.md`.
- **SHA-256:** `6df4ceb3d70da1ce6617f8307817bbacf8894f7377da9233dea29cfa44c6ee98`
- **Frozen:** 05:19 UTC. The same hash appears in the driver log, the smoke and execution manifests,
  `PROTOCOL.sha256` and `RERUN_SCOPE.md` amendment 5.
- **v1.0:** `LER_COMMON_READER_PROTOCOL_FROZEN.md`, sha256 `8d5fe6b1…`. It is kept unchanged, together with its
  smoke outputs and failure marker. v1.0 stopped at its cache-isolation gate before any main execution.

## 2. Change log, v1.0 to v1.1
1. **Cache:** the ineffective flush, the cache probe and the cache gate are removed. Measured latency is
   shared-server latency with prompt caching enabled.
2. **Timing:** prompt-evaluation, generation, selection and measured policy wall time are reported separately.
   Wall time minus prompt-evaluation time is reported only as a labelled component-exclusion diagnostic. No smoke
   percentage is used as a bound.
3. **Serving record:** the run records Ollama 0.34.2, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_KEEP_ALIVE=-1` and the
   loaded model (gemma4, context 32,768) in `logs/ollama_settings.json`. A resume is refused if the version changes.
   Every reply's metadata is kept. The server returns `prompt_eval_cached_count`, and it is logged.
4. **Schedule:** the claim is corrected after generating the nine actual schedules on CPU.
   - Per execution: each order runs 250 times, and positions and adjacencies are equal.
   - Per question, three distinct orders across the executions are not guaranteed. Per cohort, 819–848 questions
     get three different orders, 605–637 get two, and 44–52 get the same order three times.
   - The design itself is unchanged.
5. **Budget gate:** a mock test confirms that a smoke estimate above the limit stops the run before any main
   execution.
6. **DCR:** it stays stopped, with no automatic resumption. The wrapper is retired, and the driver is launched
   directly.
7. **Unchanged:** the reader, prompts, policies, questions, passage selection, decoding, unit orders, primary
   contrasts, repetitions, decision rules, and every other stop.

**CPU tests before the freeze:**
- runner 35/35;
- analysis 26/26, with all 30 validation gates passing;
- driver 4/4 scenarios: refusal without a freeze, the full flow, the stall watchdog, and the 140 h budget stop.

## 3. Smoke validation (v1.1)
- **Quiet-GPU check:** passed at 14:31 KST, with two checks ten minutes apart.
- **Smoke:** ran 14:31–14:35 KST on all 9 of the 9 fixed questions. Its status file says COMPLETE.
- **Engineering checks:** all 13 passed, and the gate passed:
  - status complete and rows equal to the fixed list;
  - displayed passages, the trigger rule, the repair evidence and LER preservation;
  - the request ledger, with 0 errors, every `done_reason` `stop`, and no overflow;
  - no flush request, server metadata on every request, and warm-up logged.
- **Requests:** 33 scored reader calls with 4 retries. Calls took 5.89 s on average (range 3.61–9.01 s).
- **Time per call, as shared-server timings with caching enabled:**
  - prompt evaluation 0.10 s;
  - generation 5.71 s;
  - wall 5.89 s.
- **Cached tokens:** returned on all 33 requests, with a mean of 452.
- **Smoke runtime estimate:** 82.0 h, at 21.86 s per question.

## 4. Launch status
- **Driver:** `run_common_reader.sh`, process 1348050, detached. Main log `common_reader_v1/logs/driver.log`.
- **First main execution: live.** c101_e1 started at 14:35 KST and had written 5 question rows by 14:38 KST.
- **Order of executions:** c101-e1, c102-e1, c103-e1, c101-e2, c102-e2, c103-e2, c101-e3, c102-e3, c103-e3. The
  frozen analysis runs only after all nine are complete.
- **DCR:** stopped. Its checkpoint is preserved at E6 FULL, with 104 rows, and nothing resumes it automatically.

## 5. Completion estimate (Korean time)
- **Basis:** 13,500 question-executions at the measured smoke rate of 21.9 s per question gives about 82 h. The
  planning range allows up to 124 h. The frozen analysis adds about 30 minutes.
- **Window:** from about 01:00 KST on 25 October to about 19:00 KST on 26 October. The most likely finish is the
  morning of 25 October.
- **Uncertainty:**
  - The smoke covered only 9 questions, chosen for engineering coverage.
  - It used 3.67 reader calls per question, against the 4.3–4.9 planned.
  - The abstention and retry rates on the full set are unknown.
- The estimate will be updated from the first complete execution, c101-e1, expected around 01:00–03:00 KST on
  22 October.

## 6. Attention
Nothing is blocking. The configured stops remain active:
- two failed attempts of an execution;
- 10,000 reader calls per execution;
- 20 h per attempt;
- 7 days per campaign.
