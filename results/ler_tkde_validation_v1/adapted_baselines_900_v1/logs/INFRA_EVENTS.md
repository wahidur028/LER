# Infrastructure events (technical failures; not abstentions)

## 1. Container moved to a new host; all processes killed (2026-11-11 about 06:04 UTC)

**Evidence of the move.**
- Host uptime changed from about 356 days to 122 days.
- The pod name changed from `…-dbcf67898-2rc2n` to `…-58d69bddb4-nxjlv`.
- The last GPU-monitor sample is 06:04:20Z. The last THOR row was written at 06:04:19Z.

**What was killed.** The driver (`run_new.sh main`, PID 502484) and the Ollama server (PID 15168). No exit status was logged.

**State at the kill.**
- Cohort 101: all five methods were complete.
- Cohort 103: THOR had 206/300 rows and 6,815 requests.
  - Every line parses.
  - There are no orphan requests: the kill fell between questions.
  - No row was lost or truncated.

**Detected and repaired** 2026-11-12 06:42 UTC, after about 24.6 h idle.
- **Ollama restarted** with the original command: `OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 ollama serve`.
  - Version 0.34.2, as before.
  - `gemma4:latest` digest c6eb396dbd59, unchanged.
  - The server-config line matches the previous server for NUM_PARALLEL, KEEP_ALIVE, FLASH_ATTENTION and CONTEXT_LENGTH.
  - Log: `logs/ollama_serve.log`.
- **GPU** on the new host: NVIDIA A100-SXM4-40GB, driver 575.57.08, the same model and driver as before.
- **Driver relaunched unchanged.** It skips completed runs and resumes THOR cohort 103 by question key; the fingerprint check guards the configuration.

**Consequences for analysis.**
- THOR cohort 103 runs in two parts: questions 1–206 on the old host and server process, the remaining 94 on the new host and new process. The other four cohort-103 runs are entirely on the new host.
- Timings and outputs from different server processes are not interchangeable: identical prompts can produce different outputs (documented in the 300-question reconciliation). This is disclosed, and no question is dropped or rerun.
