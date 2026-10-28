# Environment record (closure item 4c) — captured 2026-10-27

Two things are deliberately kept apart: (A) the environment that **executed** the model runs in October 2026, as the
run manifests archived it, and (B) the environment used **now** for the CPU-only reproductions in this task. Nothing in
(B) authenticates (A); fields that the runs did not archive are marked as such and are not filled in from (B).

## A. Historical execution environment (from archived records only)

| Field | Value | Archived where | Status |
|---|---|---|---|
| Python | 3.10.19 (main, Oct 21 2025, GCC 11.2.0) | every `run_manifest.json` (`python`) | ARCHIVED |
| OS | Linux-5.4.0-135-generic-x86_64-with-glibc2.35 | every `run_manifest.json` (`platform`) | ARCHIVED |
| Reader model | `gemma4:latest`, digest `c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb` (8.0B parameters, Q4_K_M GGUF per the Ollama tags snapshot) | every `run_manifest.json` (`model_digest`, `config.expected_digest`); `FULL_V2/microbench/ollama_tags.json` | ARCHIVED |
| Second reader | `qwen3:30b`, digest `ad815644918f0eaab341c12b67837cc6dd4562342cdaf118f83d5d554cb37226` | `FULL_V2/qwen_c103/*/run_manifest.json`; Ollama tags snapshot | ARCHIVED |
| Decoding options | temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32768 on every reader request (Search-o1 adds num_predict 8192, stop strings) | `options` field of every `requests.jsonl` record | ARCHIVED |
| Thinking mode | not sent (server default) except Search-o1 (`think: false`); thinking text not logged; `eval_count` includes thinking tokens | request bodies in `requests.jsonl` | ARCHIVED (disclosed in supplement) |
| Ollama server version | 0.34.2 | `common_reader_v1/c10{1,2,3}_e{1,2,3}/run_manifest.json` (`ollama_version`) — **only the CR-v1 manifests record it**; the earlier manifests (AV2_AV3, FULL_V2, AV4, four-policy) do not | ARCHIVED for CR-v1 only; for earlier runs inferred from the serving process continuity recorded in `review_closure_v1/run_environment.json` (process started 2026-09-22, binary mtime 2026-09-17, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_KEEP_ALIVE=-1`) |
| Cross-encoder | local path `models/hf/bge-reranker-v2-m3-complete` (BAAI/bge-reranker-v2-m3 files: config.json, model.safetensors, tokenizer files) | `config.reranker_model` in 24 manifests | ARCHIVED path; **no HF revision hash archived**; `model.safetensors` sha256 is recorded below from the current file |
| Code | per-file sha256 of the runner, reader, answer agent and support-unit extractor | `code` block of every `run_manifest.json` | ARCHIVED |
| GPU / driver / CUDA / torch / transformers | **not archived by the runs**. Queried on 2026-10-08 (`run_environment.json`, supplement environment snapshot): A100-SXM4-40GB, driver 575.57.08, CUDA 12.9 (driver), torch 2.5.1+cu124, transformers 5.7.0 | — | CURRENT-at-the-time observation, not an archived per-run record |

## B. Current reproduction environment (this task; CPU only, no Ollama contact, no inference)

See `current_environment.txt` (captured by command) and `care_pip_freeze.txt` (full `pip freeze` of the `care` env).

| Component | Value |
|---|---|
| Host | Linux 5.4.0-135-generic x86_64, Ubuntu 22.04.3 LTS, glibc 2.35 (same host as the runs) |
| Python for the recomputations | `care` conda env: Python 3.10.19 (same interpreter build as the runs), numpy 2.2.5, torch 2.5.1 (CUDA 12.4 build; not used), transformers 5.7.0, sentence-transformers 5.4.1, scikit-learn 1.7.2, pandas 2.3.3 |
| Python for small text tools | anaconda base: Python 3.13.9, numpy 2.3.5, pypdf 6.19.0 (inventory, PDF text extraction) |
| LaTeX | pdfTeX 3.141592653-2.6-1.40.22 (TeX Live 2022/dev/Debian), BibTeX 0.99d; IEEEtran.cls V1.8b / IEEEtran.bst V1.14 and algorithmicx/algpseudocode from `audit_v2_oct26/work/texinputs/` (hashes in `TEXINPUTS.sha256`) |
| GPU driver now | NVIDIA A100-SXM4-40GB, 575.57.08 (not used by this task) |

Only the Python standard library (`random`, `statistics`, `json`, `csv`) and numpy are needed by the verification
scripts; torch/transformers are listed because the repository's analysis environment installs them for the
cross-encoder and because the README names them.

## C. Offline analysis command (does not contact Ollama or start inference)

From a checkout of the LER repository (tracked scored rows only):

```bash
python results/ler_tkde_validation_v1/closure_oct27/work/verify_two_stage_tracked.py --repo .
```

From a machine holding the private raw archive (`reports/ler_tkde_validation_v1/...`, cohort files, scorer):

```bash
export LER_PROJECT_ROOT=/path/to/RECOVER        # or pass --root
python results/ler_tkde_validation_v1/closure_oct27/work/verify_ksweep.py
python results/ler_tkde_validation_v1/closure_oct27/work/verify_aggregate.py
python results/ler_tkde_validation_v1/closure_oct27/work/verify_v2_costs.py
python results/ler_tkde_validation_v1/closure_oct27/work/verify_ranking.py
python results/ler_tkde_validation_v1/closure_oct27/work/verify_interaction_2wiki.py
```

Each script lists its inputs and exits with code 2 naming any missing file. None of them imports torch, opens a
network socket, or reads `OLLAMA_*`.

## D. Pins that remain missing (not fabricated)

* No HF revision / commit hash for `bge-reranker-v2-m3`; only the local directory name and the current file hash.
* No archived torch / transformers / CUDA / driver versions for the October runs.
* `requirements.txt` in the repository is unpinned; a pinned `requirements-analysis.txt` is proposed in the repository
  diff from the `care` freeze, labelled as the reproduction environment, not the execution environment.
