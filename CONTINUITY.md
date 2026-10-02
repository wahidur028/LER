# Continuity: how to pick this project up in a fresh session

**Audience:** a future AI session (or collaborator) given only this repository. Reading this file
plus the two reports in `docs/` restores the full working state. Nothing essential lives outside
this repo except raw benchmark downloads, model weights and the original lab server; all three are
reconstructable from instructions below.

---

## 1. What this project is

**Local Evidence Repair (LER)** — the paper name; the code calls it a *cascade* (directory
`anchored_cascade/`, result folders named `*cascade*`). One method, two names; use LER in prose.

Claim in one line: when a multi-hop RAG system abstains (`NOT_FOUND`), the evidence it needed is
usually already retrieved and merely mis-ranked; re-ranking the discarded pool conditioned on the
evidence in hand, and appending the top two documents, recovers a large share of abstentions with
zero new retrieval, never changing a committed answer.

**Read in this order:**
1. `docs/TECHNICAL_REPORT.md` — v2, the manuscript source: architecture, all results (held-out
   campaign + ablations + follow-up studies E1–E12), claims register (§16), reproducibility trace
   (§17). *All numbers for the paper come from here.*
2. `docs/PROJECT_HISTORY.md` — every failed design, bug and corrected claim. *Never feed this into
   manuscript drafting; use it for audit questions.*
3. `README.md` — quickstart and layout.

## 2. Status at freeze (2026-09-30)

* Held-out campaign complete: 3 disjoint cohorts × 1,500 questions; macro F1 0.497 → 0.614
  (mean +0.118, all CIs > 0); 0 non-abstaining answers changed; 0 coverage regressions.
* All follow-up studies E1–E12 complete and folded into the report, including the context-ceiling
  finding (E8/E9), the fair cost comparison (E10/E11: accuracy tie with rerank-K=16; LER −14%
  tokens, +50% wall-clock) and resource profiling (E12).
* Manuscript: not yet drafted. Title, abstract skeleton, figure list: report §0, §18, §19.

**Current state (2026-10-02): read `agent_handover_report.md` first.** It supersedes the list below for
the validation campaign on branch `tkde-validation` (running experiments, pending manuscript updates).

**Outstanding work (the only open items):**
1. Human answer audit: **not part of this manuscript** (author decision, 2026-10-02), to be run only if
   reviewers request it, with `anchored_cascade/tkde_validation/av5_build_package.py` (blinded items drawn
   from LER-v2 logged inputs). The earlier sheets in `results/experiments/experiments/e5_judge/
   human_annotation/` are withdrawn: their passages were looked up by title (wrong text on 31 of 141).
2. Optional completeness run: LER with the qwen3:30b reader in the open-domain setting.
3. Manuscript draft itself.

## 3. Repository map

```
docs/                TECHNICAL_REPORT.md (manuscript source) · PROJECT_HISTORY.md (audit) ·
                     DESIGN_AND_PROTOCOL.md (pre-registration) · held-out/dev results ·
                     literature survey · FILE_INVENTORY.md
anchored_cascade/    every script: runners (backbone_runner, cascade_runner, opendomain_runner),
                     experiment drivers (exp_e*.{sh,py}), scorers (score_*.py, manuscript_report,
                     end_to_end*, comparison_table, per_dataset_table), infrastructure
                     (instrumentation.py = exact token counting, profile_resources.py,
                     build_exposure.py, build_test_cohort.py, common.py), self_test.py
results/heldout/     the campaign: per-seed backbone + LER predictions, 16+ ablations, both
                     exposure registries (exposure_cascade = the one cohorts were drawn from;
                     exposure_full_project = the broad scan behind the §6.1 disclosure)
results/experiments/ E1–E12: rows, manifests, status, cost summaries, judge outputs, resource traces
results/baselines/   cached predictions of every prior-system baseline (dev cohorts)
results/prior_work/  frozen reference + five-control rows of the superseded beam-search system
data/                the 300-question live cohort; cohort ID lists + SHA-256 for everything else
SHA256SUMS.txt       digest of every tracked file (see §6)
```

Every run directory contains `run_manifest.json` (exact configuration), `status.txt`
(PASS/FAIL + counts) and the prediction rows. Runners never load gold; scorers open gold only after
predictions exist; the two oracle diagnostics are flagged `gold_used` in their manifests.

## 4. Recreating the environment (only needed to run NEW experiments)

Verifying published numbers needs **no GPU and no models** — see §5. To run new inference:

| Piece | How |
|---|---|
| Python | 3.10, torch 2.5.1+cuda, transformers 5.7.0, plus `requirements.txt` (lab server: `/home/jovyan/anaconda3/envs/care/bin/python`) |
| Retriever / reranker | `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3` from Hugging Face (server copies: `models/hf/…-complete`) |
| Reader | Ollama ≥0.34 serving `gemma4:latest` (8B Q4_K_M) and optionally `qwen3:30b`; launch `OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 ollama serve` (server install: `~/.local/ollama/bin/ollama`; note port 22 egress was blocked there — GitHub over `ssh.github.com:443`) |
| Benchmarks | HotpotQA / 2WikiMultihopQA / MuSiQue dev sets from their official releases; rebuild any cohort from `data/cohort_ids/` + `data/heldout_cohorts/` ID lists and check the recorded SHA-256 (`data/README.md`, `data/heldout_cohorts/README.md`) |
| Sanity check | `python anchored_cascade/self_test.py` — dependency-free, must print SELF_TEST=PASS |

Known measurement pitfalls when running on shared/containers (all hit once; details in
PROJECT_HISTORY §Phase 7): don't benchmark while another GPU job runs; unique prompts or the
server's prompt cache fakes prefill times; changing `num_ctx` reloads the model; `nvidia-smi`
per-process attribution fails in containers (use torch counters); `pgrep -f` matches your own
monitoring shells (use marker files).

## 5. Verifying the published numbers from this repo alone (offline)

All predictions are committed, so every table regenerates without models:

```bash
# any single run, trigger-subset tables:
python anchored_cascade/score_cascade.py --root . \
  --rows results/heldout/seed101/main_stage2/cascade_rows.jsonl \
  --dataset-file hotpotqa=data/benchmarks/official/hotpotqa_dev.jsonl \
  --dataset-file 2wiki=data/benchmarks/official/2wiki_dev.jsonl \
  --dataset-file musique=data/benchmarks/official/musique_dev.jsonl
```

For the seed cohorts, first rebuild their question files from the ID lists (§4, Benchmarks), then
point `--dataset-file` at them; `manuscript_report.py` reproduces T1–T7, `score_e1_efficiency.py`,
`score_e9_why_context_fails.py` and `score_e11_aggregate_cost.py` reproduce the E-series tables.
Expected outputs are committed beside each study (`*_scores.{txt,json}`, `analysis/`,
`docs/RESULTS_*.md`), so verification is a diff.

## 6. Integrity

`SHA256SUMS.txt` at the repo root covers every tracked file:
`sha256sum -c SHA256SUMS.txt` must pass. Regenerate it from the git index, never from the working
tree (ignored files such as `*.log` would be listed but never published), after staging and before
committing:
`git ls-files -z | grep -zv '^SHA256SUMS.txt$' | xargs -0 sha256sum > SHA256SUMS.txt`. Cohort files reconstructed from the official benchmarks
must match the digests recorded in `data/heldout_cohorts/cohort_manifest.json` and
`data/README.md`. If any digest fails, trust nothing downstream of it and say so.

## 7. Ground rules a resumed session must keep

1. **Preservation and monotonicity are contracts.** Any change to `cascade_runner.py` must keep:
   repair fires only on exact `NOT_FOUND`; evidence is only ever added.
2. **k = 2 is the pre-registered headline.** k = 4 looked better on one test seed and did not
   replicate (report §8.3). Do not silently promote it.
3. **Gold never enters a runner.** Oracle modes exist for diagnostics only and stamp
   `gold_used: true`.
4. **The claims register (report §16) governs the manuscript.** The "do not write" list is binding.
5. **The exposure disclosure (report §6.1) must accompany any test-set claim.**
6. **Corrections are public.** If a published number turns out wrong, correct it visibly (add to
   PROJECT_HISTORY's index), never quietly.
7. Keep the two GitHub repos in sync for overlapping content: `wahidur028/LER` (this, the
   publication repo) and `wahidur028/RECOVER` (the original project's release). Server source of
   truth: `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER` (165 GB working tree, not on GitHub).

## 8. Naming map (repo ↔ paper)

| In code / paths | In the paper |
|---|---|
| cascade, `cascade_runner`, `main_stage2` | Local Evidence Repair (LER) |
| `ce_evidence_link` rank mode | evidence-conditioned re-ranking with the structural link prior |
| stage 2 | the repair step (stage 1, a re-read pass, was ablated out) |
| trigger / `NOT_FOUND` | abstention ⊥ |
| backbone | the frozen retrieve–rerank–read pipeline |
| A/B/C buckets | reader / selection / retrieval failure classes |
