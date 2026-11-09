# Resource plan

* **Hardware.** One A100 40 GB GPU.
* **Serving.** Ollama 0.34.2 with one request at a time, as in every frozen run.
* **GPU memory.** Peak 26.9 GB during the smoke run, with the Ollama reader, cross-encoder and ICR selector (bf16)
  loaded together.
* **Projection.** From the smoke timings, assuming evaluation abstentions cost about the same as development ones:

| Step | Units | Rate (smoke) | Per execution | × 3 |
|---|---|---|---|---|
| Studies 1/2 (5 arms) | 1,462 triggers | ~46 s per trigger | ~18.6 h | ~56 h |
| Study 3 fresh LER backbone | 300 questions | ~10 s per question | ~0.8 h | ~2.5 h |
| Study 3 LER_k2 repair | ~100 fresh abstentions | ~9 s per trigger | ~0.25 h | ~0.8 h |
| Study 3 Iter-RetGen (3 iterations) | 300 questions | ~17.7 s per question | ~1.5 h | ~4.4 h |
| **Total inference** | | | | **~63 h** |

* **Finish estimate.** Main inference starts on 2026-10-28 at about 12:00 UTC. It should finish around 2026-10-31
  03:00 UTC, which is 12:00 KST, give or take about 8 h. Scoring, the variant-D sensitivity, tables and packaging then
  take about 3 h of CPU work.
* **Larger risks.** An Ollama restart costs about 1 minute per retry. A container restart, which is what stopped DCR
  today, would need a manual relaunch of `code/run_main.sh`, which resumes by key.
* **Storage.** About 3 GB of raw records are expected. They stay on the server and are not pushed.
* **Costs reported** (none are hidden as zero):
  * the selector model's size and precision;
  * cross-encoder rescoring for the title-free arms;
  * the ICR forward passes (query and N/A);
  * every reader call.
