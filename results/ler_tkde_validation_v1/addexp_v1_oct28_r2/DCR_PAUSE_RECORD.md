# DCR pause record

* DCR was not paused by this campaign. It had already stopped before the campaign started, apparently because of a
  container restart at about 05:00 UTC on 2026-10-28 (details and hashes in `DCR_STATE_AS_FOUND.md`).
* **Author decision (2026-10-28):** keep DCR stopped while this campaign runs.
* **What this campaign touches:**
  * no DCR file, checkpoint, environment or model;
  * it starts the shared Ollama server (same binary, same `gemma4:latest` digest `c6eb396dbd59`, `OLLAMA_KEEP_ALIVE=-1`,
    `OLLAMA_NUM_PARALLEL=1`), which DCR's resume also requires;
  * the isolated environment `envs/icr_src_env` and the new model directories (`models/hf/gemma-4-E4B-it@ee0ef602`,
    `models/hf/mistralai/Mistral-7B-Instruct-v0.2`) are additions DCR never reads.
* **Retained checkpoint:** `Reader_Failures/experiments/tkde_revision_v1/runs/test3/B0/backbone.jsonl` (1,272 / 1,500 rows,
  sha256 `82fea018c2d110bf…` at discovery), `requests.jsonl` (`83e2aab8648de11a…`) and `run_manifest.json`
  (`69981712e7729a83…`).
* **Update, 2026-10-31.** The author delegated the resume to the separate DCR Claude session and passed it a wait-and-check
  instruction. The checkpoint hashes were re-checked unchanged at 06:43 UTC. The LER driver logged ALL COMPLETE at 08:11:26 UTC,
  and test3 started at 08:11:43 UTC with no GPU overlap. By 08:54 UTC, B0 had reached 1,500 rows and test3 had moved to its next
  stage. The DCR session owns the record that B0 spans two server sessions.
* **Resume procedure as written before the campaign ended** (kept for the record; step 1's pattern needs the bracket form
  below, because the plain pattern matches the checking shell itself):
  1. Confirm no campaign process is running: `pgrep -f '[s]election_runner|[i]terretgen_runner|[u]niform_v2_runner|[a]rms_v2_runner'`
     returns nothing.
  2. Ollama must be serving; check `curl -s localhost:11434/api/tags | grep c6eb396dbd59`.
  3. Re-check the three hashes above. They must be unchanged.
  4. `cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/Reader_Failures/experiments/tkde_revision_v1/code && nohup ./run_test3.sh >> ../logs/test3.log 2>&1 &`
  5. B0 resumes from row 1,273. DCR's protocol should record that B0 spans two server sessions.
