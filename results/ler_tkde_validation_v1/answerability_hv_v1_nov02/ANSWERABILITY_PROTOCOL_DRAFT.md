# Answerability study: protocol draft

**Status: draft, not yet approved. Nothing has been run.** The sample, inputs, commands and analysis code below are fixed
now, before any model output exists. After the author approves, every change needs a dated amendment in this file.

## 1. Question and scope

**How often does LER produce an answer when its candidate pool does not contain sufficient evidence?**

* **Scope:** *unanswerable from the supplied candidate pool*. The pool is the instance's own MuSiQue-Full context of up to
  20 paragraphs, used as the closed pool, exactly as in the paper's experiments. This is not "no answer exists in the world".
* **Interpretation:** an answer emitted on such a case is an **answerability error** under the evidence-based task definition.
  It is not automatically a false statement about the world. 90 of the 400 sampled unanswerable contexts still contain the answer string.

## 2. Data and sample (frozen)

| Item | Setting |
|---|---|
| Source | MuSiQue-Full dev, `musique_full_v1.0_dev.jsonl`, SHA-256 `8cab31d5…` (two mirrors agree; see `EVIDENCE_AVAILABILITY.md` section 4). Official contexts are used unchanged; no label is created by deleting text. |
| Unit | One official pair: the answerable and unanswerable instances sharing an `id`, as the official evaluator groups them |
| Frame | The 1,559 MuSiQue dev ids that the exposure registry marks as untouched by cascade development (`recover_untouched_test_v1/exposure_cascade/untouched_musique.txt`). The 858 ids used to develop or evaluate the cascade are excluded. |
| Strata | Hop count from the id prefix: 2-hop 744, 3-hop 542, 4-hop 273 |
| Size | 400 pairs (800 instances), proportional allocation: 191 / 139 / 70. Inclusion probability about 0.2565 in every stratum; weights are recorded and used. |
| Draw | Seed 20261103, simple random sampling within strata; order shuffled with seed 20261104 |
| Manifest | `answerability/sample_manifest.csv`, hashes in `answerability/SAMPLE_HASHES.sha256` |

**Why 400** (`plans/sample_size_plan.json`, worst-case variances, no outcome used):

* **Single rates:** 400 pairs give a 95 % half-width of at most ±0.049, and ±0.062 at the Bonferroni level.
* **Paired policy differences:** with discordance up to 0.3–0.4, the half-width is at most ±0.054–0.062, and ±0.068–0.079 at the Bonferroni level.
* **Smaller samples:** 300 pairs widen these to ±0.057–0.072; 200 pairs to ±0.069–0.11.

**Overlap with earlier project data.** It is recorded per pair in the manifest. **No question here is previously unseen.**

* **Questions:** 385 of the 400 question texts appeared in cohorts 101–103 as MuSiQue-Ans questions, with a different context.
  31 are in the 300-question e4 set, and 74–97 are in each `official_random500` list.
* **Project-wide:** all 400 appear in the project-wide exposure scan, because the dev split was used throughout the project.
* **Contexts:** neither member's context occurred in earlier runs. The answerable member's paragraph set differs from MuSiQue-Ans in all 400 pairs.

**Gold isolation.** The runtime files (`answerability/runtime/`) contain only `id`, `question` and each paragraph's
`idx`, `title` and `paragraph_text`.

* **Same passages:** for 200 of 200 tested instances, the frozen loader builds the same passages, in the same order and with the same evidence ids, from stripped and full records.
* **Labels:** answers, aliases, support flags, decompositions and answerability labels are only in `answerability/scoring/`, which is read after the runs.
* **Runners:** both runners refuse gold unless a diagnostic flag is passed, and the analysis checks that every manifest records `gold_use = none`.

## 3. Policies

All policies share each execution's initial outputs and use the same model, prompts, scoring, 1,800-character clipping,
budgets and retry rule. No verifier is added, and nothing is tuned on evaluation data.

| Policy | Definition | Code |
|---|---|---|
| BASE | Frozen initial RAG pipeline: cross-encoder top-4 over the closed pool, historical answer agent | `uniform_v2_runner.py` `7b5d5ca5…` (K = 4, rerank, top-k) |
| LER | BASE; on BASE's abstentions, LER k = 2 with the grounded repair reader | `arms_v2_runner.py` `e72fa2b4…`, arm `LER_k2` |
| APP (Append two) | BASE; on BASE's abstentions, the next two passages in BASE's question-only cross-encoder order, same repair reader | same run, arm `Q_NOLINK` |

* **Shared run:** LER and APP run in one `arms_v2_runner` call per condition and execution, with arm order rotated by trigger index.
* **Frozen code:** the 44 hashes in `answerability/FROZEN_CODE.sha256` must match at launch. They are the 37 addexp hashes, which match today, plus the dataset loaders, schemas and config.
* **Runner choice:** the main answer-recovery study used `ler_v2_runner.py`, which has no Append-two arm. This campaign therefore uses the Study 3 / four-policy implementation. **Equivalence between the two LER implementations is not verified:** on identical backbones, four-policy `LER_k2` admitted 646 answers against 658. Report results as this implementation's.

## 4. Execution

* **Executions:** three, each with fresh responses. Answerable and unanswerable members share ids, so each condition runs separately. Odd executions run answerable first; even executions run unanswerable first.
* **Smoke run:** 5 pairs, both conditions. Only completeness and file format are checked; no accuracy or emission rate is computed or inspected.
* **Exclusions:** none. A failed step is retried up to 3 times after an Ollama health check, then the campaign stops. The analysis refuses incomplete or mismatched outputs.
* **Launch guard:** the script refuses to start without `ANSWERABILITY_LAUNCH_APPROVED=1` and `NO_OTHER_OLLAMA_CLIENTS=1`. It also refuses if any frozen hash has changed or if a non-Ollama process is using the GPU. It does not stop other jobs.

**Resource estimate.** Measured MuSiQue costs, warm service: backbone about 7.2 s per question, repair about 11.5 s per abstention per arm.

| Scope | GPU hours |
|---|---|
| Smoke | about 0.2 |
| One execution | 3.5–5.1 |
| Three executions | **10.5–15.3** |

The range runs from an unanswerable abstention rate equal to the answerable planning rate (0.37) up to 1.0. Wall-clock time is
longer if the GPU is shared.

**Commands.** Run from `RECOVER/`, after approval and only when the GPU is free:

```bash
W=reports/ler_tkde_validation_v1/answerability_hv_v1_nov02
ANSWERABILITY_LAUNCH_APPROVED=1 NO_OTHER_OLLAMA_CLIENTS=1 bash $W/code/run_answerability.sh smoke
ANSWERABILITY_LAUNCH_APPROVED=1 NO_OTHER_OLLAMA_CLIENTS=1 bash $W/code/run_answerability.sh main
/home/jovyan/anaconda3/envs/care/bin/python $W/code/analyze_answerability.py
```

## 5. Outcomes

Emission means a final answer other than `NOT_FOUND`. The trigger is BASE's abstention.

**Unanswerable cases (U).**

* Final answer-emission rate and abstention rate for BASE, LER and APP.
* Newly emitted answers after an initial abstention, over all U cases (LER, APP).
* The same conversion, given an initial abstention: a ratio whose denominator is the initial abstentions.
* Paired differences: LER − BASE, LER − APP, APP − BASE.
* Descriptive only: emitted answers that match the answerable member's reference.

**Answerable cases (A).**

* EM and token F1, with variant-B scoring (`score_v2.GoldV2`, `project`: MuSiQue answer plus aliases); the `official` normalisation is a sensitivity analysis.
* Coverage, which is the emission rate.
* Recovery after an initial abstention, any answer and exact answers, over initial abstentions.
* Accuracy among emitted answers: EM over emitted answers. The mean denominators per execution are reported.

**Pairs.**

* Pair consistency: A answered exactly and U abstained, per policy, plus differences.

**Identity.** LER never removes a BASE answer, so its emission rate on U cannot fall below BASE's.

* The analysis verifies on every instance that LER and APP emission are never below BASE's.
* It verifies that repair rows equal BASE's abstentions exactly.
* It reports LER − BASE on U as the additional answerability errors, with counts per execution.

## 6. Analysis (fixed; `code/analyze_answerability.py`)

* **Averaging:** each pair's indicators are averaged over the three executions before any interval, so executions are not treated as questions.
* **Weights:** estimates use the design weights; rates with a denominator are ratio estimators.
* **Intervals:** a paired bootstrap over pairs, stratified by hop, resampling the A and U members together. 20,000 replicates, seed 20261104, percentile intervals.
* **Primary family (m = 4), Bonferroni-adjusted 98.75 % intervals:**
  1. U emission, LER − BASE
  2. U emission, LER − APP
  3. A token F1, LER − BASE
  4. A token F1, LER − APP
* **Secondary results:** all other estimands get nominal 95 % intervals and no multiplicity claim.
* **Descriptive only:** subgroups (hop; answer string present in the U context), execution-level values and between-execution identity.
* **No AURC:** the three policies are operating points, not thresholds of one ordered confidence score. Results are reported as operating points.

**Interpretation rules, fixed now:**

* **No safety claim from an interval that includes zero.** Such an interval shows uncertainty, not equivalence.
* **No risk margin is pre-specified.** If the author wants a non-inferiority or acceptable-risk margin, it must be written here with its justification **before** launch. Otherwise none is used.
* **LER − BASE on U is non-negative by construction.** Report its size and interval as the added error rate, not a test of whether it exceeds zero.

## 7. Files

| Path | Contents |
|---|---|
| `answerability/sample_manifest.csv`, `sample_summary.json` | Sample, probabilities, weights, overlap flags, data properties |
| `answerability/runtime/` | Label-stripped runner inputs; empty HotpotQA / 2Wiki files |
| `answerability/scoring/` | Official records for scoring, unchanged |
| `answerability/FROZEN_CODE.sha256`, `SAMPLE_HASHES.sha256` | Launch checks |
| `code/build_answerability_sample.py`, `plan_sample_sizes.py`, `run_answerability.sh`, `analyze_answerability.py` | Code |
| `code/test_analysis_synthetic.py` | Synthetic-fixture tests of the analysis (passed; fixtures deleted) |
