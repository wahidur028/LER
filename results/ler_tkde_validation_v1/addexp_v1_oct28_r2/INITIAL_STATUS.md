# Additional-experiment campaign (brief revision 2, 2026-10-28): initial status

Prepared before any GPU or model-server request.

## Resolved inputs (sha256 in INPUT_HASHES_initial.sha256)

* Brief: `LER_additional_experiments_Claude_instructions_2026-10-28.txt` (`e5fdcb5e…`).
* Papers supplied: `EfficientRAG.pdf` (`e2ff6788…`), `Enhancing Retrieval-Augmented.pdf` (`db24ab66…`, Iter-RetGen) and
  `Attention_in_Large_Langu.pdf` (`53084ec5…`, ICR).
* Latest manuscript sources on the server:
  * main manuscript: `LER/manuscript/LER_manuscript_oct-28.tex` (`798dff2a…`);
  * supplement: `LER_supplementary_oct-28.tex` (`7f368db3…`, identical to the committed `manuscript/supplementary.tex`);
  * bibliography: `references.bib` (`0208f912…`).
  Nothing newer exists elsewhere on the server.
* Executed runners:
  * four-policy arm runner `arms_v2_runner.py` (`e72fa2b4fe1a6f3e`, the prefix the supplement records);
  * `reader.py` (`3fbf799d…`), `hop_completion.py` (`18eee0a4…`) and `v2_common.py` (`01a58aa7…`);
  * scorer `score_v2.py` (`7a539bdc…`).
* Reader: `gemma4:latest`, manifest digest `c6eb396dbd59`, matching every run manifest.

## Populations

* Studies 1–2: the 4,500 evaluation questions (cohorts 101–103) with their recorded initial Top-4 outputs. The
  reconciliation targets are 1,462 abstentions (473 / 496 / 493), 406 Class A and 1,056 Class B; they will be verified
  before inference.
* Study 3: the S5 list `reports/experiments/e4_cohort/*_e4.jsonl`, identical to `exp_e1_efficiency/cohort`. It has 300
  questions, 100 per dataset. All 300 are inside the 4,500 evaluation questions, 0 are in the live300 sample and 0 are
  among the 2,775 development questions.

## Study matrix (as briefed)

| Study | Arms | Units | Executions | Repair or trajectory invocations |
|---|---|---|---|---|
| 1 matched selection | S-LER, S-Append2, S-ICR-Q | 1,462 abstentions; 4,500 end-to-end | 3 | 13,158 |
| 2 title-metadata sensitivity | T-Conditioned, T-QuestionOnly; references from Study 1 S-LER and S-Append2 | same | 3 | 8,772 |
| 3 Iter-RetGen closed-pool | fresh full LER; Iter-RetGen T = 1, 2, 3 (one trajectory, cumulative endpoints) | 300 questions | 3 | 900 LER pipelines + 900 trajectories (2,700 iterations) |

Primary family: LER − ICR-Q; d_removed; change; LER − Iter-RetGen T=2; LER − Iter-RetGen T=3. That is m = 5 with ICR and
4 without, frozen before any accuracy is inspected.

## ICR feasibility (source `OSU-NLP-Group/In-Context-Reranking` at `76d7dd8`, MIT)

* The source implements Llama and Mistral only (`src/custom/custom_modeling_{llama,mistral}.py`). Its multi-hop script
  defaults to `meta-llama/Meta-Llama-3.1-8B-Instruct`, with `mistralai/Mistral-7B-Instruct-v0.2` as the documented
  alternative.
* Neither model is on the server. Llama-3.1-8B-Instruct is gated (manual approval; no Hugging Face token here).
  Mistral-7B-Instruct-v0.2 is ungated, Apache-2.0, revision `63a8b0818953…`, and downloadable.
* The source pins torch 2.4.0, transformers 4.44.1, accelerate 0.33.0 and flash-attn 2.6.3, and reconstructs attention
  from the KV cache under FlashAttention-2. Its eager fallback would materialise full attention matrices. The current
  project environment has torch 2.5.1 and transformers 5.7.0, so an isolated, pinned environment is required. PyPI and
  the flash-attn release wheels are reachable; there is no local nvcc.
* Memory: the gemma4 reader (about 5 GB), the cross-encoder (about 2.5 GB) and a 7–8B selector in bf16 (about 15–16 GB)
  should fit the A100's 40 GB together. This must be confirmed in the smoke test.
* The gemma4 reader runs as a quantized GGUF through Ollama, which exposes no attention. It therefore cannot serve as
  the ICR backbone.

## DCR

See `DCR_STATE_AS_FOUND.md`. DCR was already stopped by an apparent container restart at about 05:00 UTC. Its test3 B0
has 1,272 of 1,500 rows and is resumable. It will not be resumed by this campaign.
