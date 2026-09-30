# Project scan and file classification for release

Date: 2026-09-23. Scan of `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER` (165 GB, 13,691 files) to decide what
belongs in a public, reproducible repository.

**Nothing was deleted or moved.** `build_release.sh` only *reads* the project and writes a clean copy elsewhere.

## 1. What the project contains

| Directory | Size | Verdict |
|---|---:|---|
| `reports/` | 87 GB | **exclude** except our three result folders; dominated by `RECOVER_EXACT_REPRO_*` (61 GB) and old trace dumps |
| `models/` | 68 GB | **exclude**; see §3 |
| `outputs/` | 5.3 GB | **exclude** except the cached baseline prediction rows we re-score |
| `tools/` | 3.5 GB | **exclude**; unrelated tooling |
| `data/` | 2.0 GB | **include only** the 300-question live cohort (2.2 MB) + question-id lists |
| `cessa_phase1/` | 1.7 MB clean | **include** (58 clean `.py`; 23 `.bak_*`/`.pre_*`/`.before_*` snapshots excluded) |
| `RECOVER_ANCHORED_CASCADE_V1/` | 448 KB | **include**, the method |
| `RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL/` | 216 KB | **include** the protocol, literature matrix and `common.py` |
| ~60 other `RECOVER_*` folders + 174 zips | ~90 MB | **exclude**; superseded experiments, kept in the project |
| `scripts/`, `notebooks/`, `tests/`, `tools/`, `archives/`, `memory/`, `cessa_phase1/__pycache__` | — | **exclude**; not needed to run or verify the method |

## 2. What goes in the repository (17 MB, 247 files)

| Path | Contents | Why |
|---|---|---|
| `anchored_cascade/` | 11 files: runner, hop completion, reader, manifest builder, 5 scorers, self-test, `common.py`, build script | the method and everything needed to score it |
| `cessa_phase1/` | 58 `.py` | the frozen backbone the method builds on; also lets others reproduce the baselines |
| `docs/` | design + protocol, three results documents, literature survey, prior protocol and matrix, 5 research-note files | the written record |
| `diagnostics/` | 8 analysis scripts + their outputs | the failure analysis that motivates the design |
| `results/` | every `cascade_rows.jsonl`, run manifest, status file and scoring output (13 runs) | all tables recomputable offline |
| `results/baselines/` | 15,300 cached baseline prediction rows, trimmed to 7 fields | comparison tables need no model re-run |
| `results/prior_work/` | frozen reference, five-control rows, live-300 conditional rows | the prior system's numbers |
| `data/benchmarks/official/` | 3 × 100-question dev files (2.2 MB) | the live cohort, runnable immediately |
| `data/cohort_ids/` | 2,700 `dataset<TAB>id` lines | rebuild the seed cohorts from the official releases |
| `README.md`, `data/README.md`, `.gitignore`, `requirements.txt` | — | entry point and hygiene |

## 3. Deliberate exclusions, with reasons

**Models (68 GB).** All excluded. The important point for reproducibility: **the cascade itself needs only public
checkpoints** — `BAAI/bge-reranker-v2-m3` for hop completion and `gemma4` via Ollama for reading. It does *not* use
`models/recover_su_flan_t5_large_qwen30b_train1000_v3` (21 GB), the fine-tuned support-unit model that the prior
beam-search branch required. Reproducing our method therefore needs no custom checkpoint. Reproducing the *prior*
RECOVER baselines does, which is why their predictions are shipped as cached rows instead.

**Full development sets (134 MB).** `data/benchmarks/full_validation/*.jsonl` are the benchmarks' own dev sets.
Not redistributed; `data/README.md` gives the download locations and the id lists to rebuild each cohort.

**Training data (1.5 GB).** `*_train.jsonl` — not used by the cascade.

**The `full10` baseline folder.** Excluded from every table: its MuSiQue predictions are degenerate single tokens
("It", "EA", "In") scoring 0.02 F1, confirmed by its own cached scores. A broken June run, not a valid baseline.

**Backup source snapshots (23 files).** `cessa_phase1/**/*.bak_*`, `*.pre_*`, `*.before_*` — superseded editing
snapshots that would confuse readers.

**Zips, logs, `.pid`, `.done`, `__pycache__`.** Duplicates of committed content or local run scaffolding.

## 4. Safety checks performed

| Check | Result |
|---|---|
| API keys, tokens, passwords, AWS/GitHub credentials | none — the only regex hits were the word "secretary" in reader keyword lists |
| Email addresses / personal identifiers | none |
| Absolute server paths (`/home/jovyan/...`) | present in 5 markdown files as example commands; harmless but rewritten to relative paths in the released README |
| Large binaries (`.pt`, `.safetensors`, `.bin`, `.joblib`, `.pkl`) | none staged; also blocked by `.gitignore` |
| Staged copy runs standalone | **verified**: `self_test.py` passes and `score_cascade.py` / `end_to_end.py` reproduce the published numbers exactly from the committed predictions |

## 5. Rebuilding the release

```bash
bash RECOVER_ANCHORED_CASCADE_V1/build_release.sh /path/to/new/copy
```

Refuses to overwrite an existing destination. Prints the file count and size when done.
