# Commands, configuration and identifiers

All paths below are relative to the `RECOVER/` root.

The full identifiers, with SHA-256 for every model file, are in `outputs/ENVIRONMENT.json`. Model weights are hashed there; they are not included.

## Original diagnostic (2026-11-03, GPU; not re-run)

```
cd RECOVER/reports/ler_tkde_validation_v1/open_retrieval_diag_nov03
/home/jovyan/anaconda3/envs/care/bin/python code/diag_conditioned_retrieval.py > diag.log 2>&1
```

| Item | Value |
|---|---|
| Launched | 2026-11-03T09:36:51Z, from the transcript timestamp of the command |
| Output written | 2026-11-03 11:32 local time, from the file mtime |
| GPU | default CUDA device; the index is not recorded. The server has one NVIDIA A100-SXM4-40GB, driver 575.57.08 |
| Script SHA-256 | `diag_conditioned_retrieval.py` = `e962be583a8591c3d1c6f0d65f25c928f65832f2346c7c18a529b30e911165df` |
| Inputs | AV4/P20 and AV4/P50 (pools, E0, recorded LER additions), the seed-101 cohorts and the AV4 corpora |

**Configuration of the diagnostic**

* **Search settings:**
  * P ∈ {20, 50}, R ∈ {10, 20}, k = 2;
  * E0 = 4 passages;
  * LER query snippet of 220 characters.
* **Fusion:** `fuse()` with α = 0.5, using min-max normalization over the union of the sparse top-n and dense top-n lists, sorted by (−fused, cpid) and cut to n = P + R.
* **BM25:** k1 = 1.5, b = 0.75.
* **Dense retriever:** `models/hf/bge-m3-safetensors-tokfix`.
  * max_length 512, normalized embeddings, batch size 64.
  * Weights are a symlink to `bge-m3-safetensors-complete/model.safetensors`, SHA-256 `993b2248…`.
  * The tokenizer hashes match the AV4 run manifest.
* **Cross-encoder:** `models/hf/bge-reranker-v2-m3-complete`, batch size 16. Weights SHA-256 `d9e3e081…`.
* **Indexes:**
  * BM25 and dense indexes are built in memory from `AV4/P20/corpus_<ds>.jsonl`. These files are byte-identical to the P50 copies, and no index file is saved.
  * Corpus SHA-256:
    * HotpotQA `ade67947…`
    * 2Wiki `f9254d73…`
    * MuSiQue `1ea4b39e…`
* **Software:**
  * Python 3.10.19 in the `care` environment: torch 2.5.1, transformers 5.7.0, tokenizers 0.22.2, numpy 2.2.5, safetensors 0.7.0, sentence-transformers 5.4.1.
  * Package versions were read on 2026-11-04 from the same environment; they were not recorded at run time.
* **Code hashes:**
  * The AV4 runner modules listed in `AV4/P*/run_manifest.json` still hash to their recorded values; this is checked in `VERIFICATION.json`.
  * The remaining module hashes are in `ENVIRONMENT.json`.

## This verification (2026-11-04, CPU only)

```
cd RECOVER/reports/ler_tkde_validation_v1/open_retrieval_diag_nov03_r1
CUDA_VISIBLE_DEVICES= /home/jovyan/anaconda3/envs/care/bin/python -I code/verify_openret_diag.py   # 91/91 checks
/home/jovyan/anaconda3/envs/care/bin/python -I code/make_tables.py                                 # summary tables
/home/jovyan/anaconda3/envs/care/bin/python -I code/record_environment.py                          # identifiers (reads model files; loads no model)
```

* **Running time:** about 15 s.
* **What it uses:**
  * The verification imports only `fuse` (`opendomain_v2_runner`), `linked`, `rnorm`, `is_nf` and `visible_text` (`v2_common`), and `GoldV2` (`score_v2`).
  * It loads no model.
* **Running it from the ZIP:** run the same commands from the unzipped `RECOVER/…/open_retrieval_diag_nov03_r1/` directory, using any Python ≥ 3.10.
  * Only the bundled modules are needed; no model or GPU is required.
  * `record_environment.py` needs the server model directories and is not expected to run from the ZIP.
