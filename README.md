# Local Evidence Repair (LER)

**Cheap local evidence repair beats expensive global search when a multi-hop RAG system abstains.**

> **LER** is the paper name of the method this codebase calls the *anchored recovery cascade*; the two
> names refer to the same thing (naming map in [CONTINUITY.md](CONTINUITY.md) §8). **Resuming work in a
> fresh session? Read [CONTINUITY.md](CONTINUITY.md) first** — it explains how to verify every published
> number offline from this repository alone and how to recreate the environment.

A strong retrieve-rerank-read pipeline answers most multi-hop questions, but on roughly a third of
HotpotQA / 2WikiMultihopQA / MuSiQue questions it returns the sentinel `NOT_FOUND`. We show that most of
those abstentions are *false*: the answer is reachable from documents the system had already retrieved.

The Anchored Recovery Cascade is a conditional fallback that fires **only** on that explicit abstention. It keeps the
documents the first pass selected, ranks the remaining already-retrieved candidates with a cross-encoder conditioned on
the question *and* the incumbent evidence, adds the top one or two, and re-reads. It issues **zero new retrieval
calls** and cannot change an answer the system was willing to give.

**Held-out test, three disjoint cohorts of 1,500 questions each (4,500 total), drawn from questions never used
to develop the method:**

| | Macro F1 | Unanswered | Non-abstaining answers changed |
|---|---:|---:|---:|
| BGE-M3 hybrid + cross-encoder rerank (backbone) | 0.497 | 1517 / 4500 | — |
| **Local Evidence Repair** | **0.614** (+0.118, every CI excludes zero) | **895 / 4500** | **0** |

Per triggered question: **0 retrieval calls**, 10.5 cross-encoder pairs, 1.6 generation calls. Against a prior
global evidence-set search on the same abstentions, trigger F1 rises 0.189 → 0.394 while 231 retrieval calls
become none. The method reaches 88.9% of the oracle ceiling at k=2. Twelve follow-up studies (E1–E12, all in
[docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md)) add: the gain transfers to a second reader family (+0.110 with
qwen3:30b); under matched conditions it beats re-implemented IRCoT by +0.170 and Adaptive-RAG by +0.139 at roughly half their token cost and latency; an independent judge rates 85.3% of admitted answers correct; the apparent failure of
long-context prompting is an implementation artifact, and once repaired, a 16-document context ties this method on
accuracy while costing 16% more tokens — the efficiency story is a measured trade-off, not a victory; and under
open-domain retrieval the locally-fixable share of abstentions falls to 17–26%, scaling with first-stage recall,
which bounds exactly where local repair is the right remedy.

> **Status.** The held-out test is complete and replicates the development estimate (+0.112 predicted, +0.118
> measured). Read [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md) §13 for exactly which claims the evidence
> supports, and §6.2 for the exposure disclosure that must accompany them.

---

## The method

```text
run the frozen backbone (hybrid retrieval → cross-encoder rerank → reader)
if the answer is not exactly NOT_FOUND:
    return it unchanged                                  ← preservation by contract
else:
    E0 = the documents the backbone already selected
    P  = the candidate pool the backbone already retrieved
    stage 1 (optional): re-read E0 with a grounded reader
    stage 2: E1 = E0 + top-k of LocalHopRank(question, E0, P \ E0)      ← 0 retrieval calls
             re-read E1
    return the answer, or keep NOT_FOUND
```

`LocalHopRank` scores each unused candidate with a cross-encoder on `question ⊕ snippet(E0)`, and places candidates
whose title is mentioned in the incumbent text first. Evidence is only ever **added**, never removed, so gold coverage
cannot decrease.

### Why it works (measured, not assumed)

On the 94 abstentions of the live cohort, with gold used only after prediction:

| Observation | Count |
|---|---|
| Abstentions where every gold document was **already in the prompt** (reader failure) | 30 / 94 |
| Abstentions missing gold documents, of which exactly one was missing | 64 / 94, 57 of them one doc |
| Prior beam search **destroyed** complete evidence it started with | 25 / 30 |
| Prior beam search reached full gold coverage | 15 / 94 |
| **Cascade reached full gold coverage** | **64 / 85** |

Full diagnosis and the scripts that produced it: [diagnostics/](diagnostics/).

---

## Results

| Document | Contents |
|---|---|
| [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md) | **start here** — technical report v2: architecture, all 12 experiments, claims register, reproducibility trace |
| [docs/PROJECT_HISTORY.md](docs/PROJECT_HISTORY.md) | the complete development record: failed designs, every bug, every corrected claim |
| [docs/RESULTS_HELDOUT_TEST.md](docs/RESULTS_HELDOUT_TEST.md) | held-out test: all seven result tables |
| [docs/RESULTS_DEV300_THREE_SEEDS.md](docs/RESULTS_DEV300_THREE_SEEDS.md) | development results, all ablations, cost |
| [docs/RESULTS_PER_DATASET.md](docs/RESULTS_PER_DATASET.md) | HotpotQA / 2Wiki / MuSiQue breakdown with per-dataset CIs |
| [docs/COMPARISON_TABLE.md](docs/COMPARISON_TABLE.md) | every cached baseline vs the cascade, three seeds |
| [docs/LITERATURE_SURVEY_AND_SOTA.md](docs/LITERATURE_SURVEY_AND_SOTA.md) | 2026 SOTA survey and honest novelty assessment |
| [docs/DESIGN_AND_PROTOCOL.md](docs/DESIGN_AND_PROTOCOL.md) | frozen design rationale and evaluation protocol |

Headline ablations, both measured on all three cohorts:

* **Dropping the stage-1 re-read halves the cost** (3.4 → 1.7 generation calls, 19.9 s → 10.4 s per trigger) for a
  small accuracy cost (end-to-end macro F1 0.630 → 0.627 and 0.614 → 0.609 on seeds 43 and 44). Stage 2 only is the
  efficient default; the full cascade is the accuracy-maximising variant.
* **The gain comes from the evidence, not the prompt.** Running the *original, unmodified* reader on the cascade's
  augmented evidence scores 0.466 trigger macro F1, as good as the new grounded reader (0.438). The grounded reader
  contributes precision, not recall.

---

## Reproducing

### 1. Environment

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install torch transformers          # for the cross-encoder
```

Tested with Python 3.10, torch 2.5.1, transformers 5.7.0, one NVIDIA A100.

### 2. Models (all public)

| Role | Model | Source |
|---|---|---|
| First-stage dense retrieval | `BAAI/bge-m3` | Hugging Face |
| Cross-encoder reranker (**used by the cascade**) | `BAAI/bge-reranker-v2-m3` | Hugging Face |
| Reader | `gemma4` via [Ollama](https://ollama.com) | `ollama pull gemma4` |

**The cascade itself needs only the reranker and the reader.** It does not use the fine-tuned support-unit model that
the prior beam-search branch required, which is why re-running it needs no custom checkpoint.

```bash
ollama serve &                       # reader must be reachable at :11434
ollama pull gemma4
```

### 3. Verify without any model

```bash
python anchored_cascade/self_test.py            # dependency-free unit tests
```

### 4. Re-score the published results without running anything

Every prediction is committed, so all tables can be rebuilt offline:

```bash
python anchored_cascade/score_cascade.py --root . \
  --rows results/live94_grounded/cascade_rows.jsonl \
  --dataset-file hotpotqa=data/benchmarks/official/hotpotqa_dev.jsonl \
  --dataset-file 2wiki=data/benchmarks/official/2wiki_dev.jsonl \
  --dataset-file musique=data/benchmarks/official/musique_dev.jsonl
```

For the seed cohorts, first obtain the original dev sets (see [data/README.md](data/README.md)) and point
`--dataset-file` at them; the question ids of each cohort are in [data/cohort_ids/](data/cohort_ids/).

### 5. Run the cascade

```bash
python anchored_cascade/cascade_runner.py --root . \
  --manifest results/trigger_manifest.jsonl --source live_run \
  --output-dir runs/my_run --stages 2 \
  --dataset-file hotpotqa=data/benchmarks/official/hotpotqa_dev.jsonl \
  --dataset-file 2wiki=data/benchmarks/official/2wiki_dev.jsonl \
  --dataset-file musique=data/benchmarks/official/musique_dev.jsonl
```

`--stages 2` is the recommended configuration. Other flags: `--k-add`, `--no-link-first`, `--no-retry`, `--verify`,
`--reader legacy`. The runner writes one JSON row per question with per-stage answers, evidence ids and costs, and
**never loads gold**.

---

## Layout

```
anchored_cascade/     the method: hop completion, reader, runner, scorers, self-test
cessa_phase1/         the frozen backbone package (retrieval, reader, metrics) this builds on
data/                 the 300-question live cohort + question-id lists for the seed cohorts
diagnostics/          the failure analysis scripts and their outputs
docs/                 design, protocol, results, per-dataset tables, literature survey
results/              every prediction row, run manifest and scoring output behind the tables
results/heldout/      the held-out campaign: cohorts, exposure registries, per-seed runs, ablations
results/experiments/  follow-up studies E1–E12: rows, manifests, cost and resource profiles
results/baselines/    cached predictions of all baselines, so comparisons need no re-run
results/prior_work/   the frozen reference and five-control rows of the prior system
CONTINUITY.md         fresh-session resume guide; SHA256SUMS.txt covers every tracked file
```

## Honest limitations

(Current list: [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md) §14. Earlier gaps — single reader,
no held-out test, no correctness audit, no open-domain setting — were closed by the held-out campaign
and studies E2, E3 and E5.)

* The gain concentrates where the first pass has high recall but mis-selects; under open-domain
  retrieval only 17–26% of abstentions are locally fixable (E3), so LER complements, not replaces,
  better retrieval.
* With the inherited document cap removed, a plain 16-document context ties LER on accuracy (E10); the
  remaining advantages are token cost, marginal cost per recovery, and working under the shipped cap.
* No human answer audit is reported (author decision): admitted answers are checked by the benchmark
  scorer and by a historical model judge whose inputs were defective on 31 of 184 items. A human audit
  would be run only on reviewer request.
* Title-link-first ordering exploits dataset structure: HotpotQA builds bridge questions along Wikipedia
  hyperlinks, and 2WikiMultihopQA (built from Wikidata triples, not hyperlinks) requires the bridge entity to be
  mentioned in the first passage. It is ablated ([docs/RESULTS_DEV300_THREE_SEEDS.md](docs/RESULTS_DEV300_THREE_SEEDS.md) §3)
  and contributes almost nothing on MuSiQue.
* MuSiQue remains weak: about 38 % of its questions are still unanswered after recovery.

## Datasets

This repository redistributes a 300-question subset (100 per dataset) for convenience. The source datasets are
HotpotQA (CC BY-SA 4.0), 2WikiMultihopQA (Apache 2.0) and MuSiQue (CC BY 4.0); please cite the original papers and
respect their licenses. See [data/README.md](data/README.md).

## License

MIT for the code and results in this repository; see [LICENSE](LICENSE). The bundled benchmark
subsets keep their original licenses, listed in [data/README.md](data/README.md).
