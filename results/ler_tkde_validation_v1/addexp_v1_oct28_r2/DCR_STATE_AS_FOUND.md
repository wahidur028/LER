# DCR state as found, 2026-10-28 ~10:00 UTC (before any campaign action)

DCR was **not paused by this campaign**. It was already stopped when this task began.

* Last DCR job: A15 test3 (`Reader_Failures/experiments/tkde_revision_v1/code/run_test3.sh`, log `../logs/test3.log`),
  started 2026-10-28T02:33:38Z after its frozen-hash check (RUNBOOK item 42; DCR repo commit `ed4e526`).
* It stopped during stage B0, the backbone on test3. `runs/test3/B0/backbone.jsonl` has 1,272 of 1,500 rows (424 per
  dataset) and `requests.jsonl` has 1,672 rows. Both were last written at 2026-10-28T04:48:39Z. Every line parses and no
  line is partial. There is no `status.txt`, so B0 is not COMPLETE, and no later stage started.
* Cause, as far as the records show: every process in this container started about 4.9 h before 09:56 UTC, i.e. near
  05:00 UTC. The previously running Ollama server (pid 3862) is gone, while the host uptime is 344 days. This points to
  a container restart, not a DCR failure or an operator action. The test3 log ends after the model-loading lines, with
  no FAILED marker.
* Current state: no DCR process, no watcher, empty crontab, Ollama server not running, GPU 0 MiB / 0 %.
* Hashes at discovery (sha256): `backbone.jsonl` `82fea018c2d110bf…`, `requests.jsonl` `83e2aab8648de11a…`,
  `run_manifest.json` `69981712e7729a83…`.
* Resume behaviour: `diag_runner.py` skips completed `(dataset, example_id)` keys and refuses to resume when the
  configuration fingerprint differs (lines 155–197). The wrapper re-runs its frozen-hash check first.
* Resume procedure, for the author to run only after this campaign:
  1. Start the Ollama server.
  2. Confirm the `gemma4:latest` digest prefix `c6eb396dbd59`.
  3. `cd Reader_Failures/experiments/tkde_revision_v1/code && nohup ./run_test3.sh >> ../logs/test3.log 2>&1 &`
  The B0 resume will span two server sessions; DCR's own protocol should note that.
* This campaign will not resume DCR and will not modify any DCR file.
