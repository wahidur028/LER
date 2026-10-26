# CR-v1 common-reader study: repository copy

**Status:** complete (25 October 2026). Nine executions (cohorts 101/102/103 × executions 1–3); the frozen analysis
passes 31 of 31 validation gates.
- **The study:** conditional LER versus uniform Top-6 and Top-8 under one grounded-reader contract, on 4,500 questions.
  It is a separate study, and its results are never pooled with the main, four-policy or confirmation results.
- **This folder:** a byte-identical copy of the frozen server study folder, without raw records. The README is the one
  file added here.

## Contents
- **Protocols:**
  - `PROTOCOL.md` is v1.1 (frozen 21 October 2026 05:19 UTC, before any main execution; sha256 in `PROTOCOL.sha256`
    and in `../RERUN_SCOPE.md` amendment 5).
  - `PROTOCOL_v1.0.md` and `STOPPED_SMOKE_v1.0` record v1.0's stop at its cache-isolation gate.
  - `PROTOCOL_DRAFT.md` is the pre-freeze draft.
- **Run records:** `schedule_check.json`, the smoke question list and rationale, and the completion markers.
- **`analysis/`:** the frozen analysis under the original scoring (A = primary normaliser, C = alternative normaliser,
  single 2Wiki answer):
  - `policy_scores.csv`: every policy × question × execution answer and score, 54,000 rows;
  - `paired_contrasts.csv`, `policy_levels.csv`, `per_execution_contrasts.csv`, `execution_variation.json`,
    `transitions_vs_top4.csv`;
  - resources, cache, memory and displayed passages;
  - `validation.json`.
- **Per execution:** `run_manifest.json` (code hashes, model digest, Ollama version, configuration) and `status.txt`;
  `logs/` (Ollama settings and console outputs); `profile/*_resources.json`.
  - The `*.log` files and `*.done` completion markers are excluded by this repository's `.gitignore` and kept on the
    server.
  - The server's `logs/driver.log` records all nine executions finishing on their first attempt (rc=0) and the
    analysis finishing with rc=0.
- **Code:** `anchored_cascade/tkde_validation/common_reader_v1/`. Its hashes equal those recorded in every run manifest.
- **Kept on the server only:** the raw `rows.jsonl` and `requests.jsonl` of each execution and smoke run (about 460 MB,
  including prompts and responses) and the memory sample streams. Their SHA-256 values are listed in
  `analysis/validation.json` under `inputs`.

## Scoring and results
The manuscript uses **B** (primary normaliser, with the official 2WikiMultihopQA aliases and demonyms). CR-v1 was
rescored under B and **D** (alternative normaliser, same references) as a recorded post-freeze scoring update in
`../common_reader_v1_alias_scoring/`. Its `SCORING_UPDATE.md` was written before rescoring, and the frozen A/C analysis
in this folder was first reproduced byte for byte.

| Result | A (frozen) | B (manuscript) | D |
|---|---|---|---|
| LER − Top-6, aggregate F1 [97.5%] | +0.0698 [+0.0603, +0.0794] | **+0.0699 [+0.0605, +0.0796]** | +0.0690 |
| LER − Top-8, aggregate F1 [97.5%] | +0.0261 [+0.0175, +0.0346] | **+0.0261 [+0.0175, +0.0345]** | +0.0254 |

- **Accuracy:** LER improves aggregate F1 over both uniform policies.
- **Cost:** it uses more input tokens (+315/+47 per question), output tokens (+432/+433), reader calls (+0.67/+0.71)
  and measured time (+3.65/+3.59 s) than Top-6/Top-8.
- **What LER's time includes:** its measured policy time already includes passage selection and cross-encoder scoring.
- **What it excludes:** the shared question preparation and question-only ranking re-score are measured separately.
  Retrieval pools and the initial ranking are frozen inputs, so they lie outside every policy's time.
