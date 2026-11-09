# Evidence availability

Date: 2026-11-02. Everything here comes from existing records, read without changes. No model was called.

## 1. Manuscripts (read only)

| File | SHA-256 | Relevant text |
|---|---|---|
| `LER/manuscript/LER_manuscript_oct-28.tex` | `798dff2a57457d77b69981ce1d37e0de98ac16e27d317685f4a3dab1f0e1622f` | Lines 1115–1121 (658 new answers, 501 benchmark-exact); `tab:main` lower panel, lines 1847–1854 |
| `LER/manuscript/LER_supplementary_oct-28.tex` | `7f368db3461290ca0d9b7ede93a519c708c22c948c1255534dbc4d5fca817c87` | S3 `tab:visibility-outcomes`, line 895; `tab:v2-admissions` and line 931 |

`LER/manuscript/supplementary.tex` is byte-identical to the dated supplement.

## 2. Answer-recovery study: the population for human validation

**Records.** `RECOVER/reports/ler_tkde_validation_v1/AV2_AV3/cohort101–103/`.

* **Run:** 2026-10-02, `ler_v2_runner.py` `bb039c9f…`, method LER-v2.0, model digest `c6eb396d…`.
* **Files per cohort:** `backbone.jsonl` (initial answers and E0), `repair.jsonl` (LER and whole-pool answers, quotes, reasons, retry notes), `requests.jsonl` (every prompt and raw response), `run_manifest.json`.
* **Hashes:** all 35 inputs and outputs listed for the `answer_recovery` study in `closure_oct27/outputs/REPRODUCTION_MANIFEST.json` match.

**Reconciliation** (`code/reconcile_recovery.py` → `records/reconciliation.json`). It uses the variant-B scorer, which the manuscript has used since 26 Oct.

| Cohort | Triggers | LER admissions | Exact | Partial | Zero overlap |
|---|---:|---:|---:|---:|---:|
| 101 | 473 | 192 | 153 | 24 | 15 |
| 102 | 496 | 227 | 168 | 35 | 24 |
| 103 | 493 | 239 | 180 | 37 | 22 |
| **Total** | **1,462** | **658** | **501** | **96** | **61** |

Every count equals the manuscript. The official-normalisation scorer also gives 501 exact. The 658 admissions are 658 distinct questions.

**Displayed text: available exactly.** Aggregate CSVs do not contain it and were not used.

* All 10,598 request prompts hash to their logged `prompt_sha256`.
* For each of the 658 admissions, the evidence block was rebuilt from the cohort file. Each passage matched its logged pid, title and SHA-256, and the block (`GroundedReader.format_evidence`, 1,800-character clip) occurs verbatim in every LER request prompt for that question.
* Every admission displayed 6 passages: 4 initial and 2 added. Titles are shown, and 66 passages were clipped, ending in `...`.
* 59 answers came from the retry call, which reuses the same evidence block.

**Existing model-judge labels.** `FULL_V2/judge/c101/judgements.jsonl` holds Qwen3-30B-A3B judgements of all 192 cohort-1 admissions, made from the reader's own evidence block without gold. The labels are correct and supported, each yes / no / unclear. 68 of the 300 sampled items have them.

**Separate four-policy execution.** `review_closure_v1/four_policy/` (19 Oct) re-ran `LER_k2` on the same backbones and gave 646 admissions. It is **not** mixed with the 658. It supplies only the 24 calibration items, all on questions outside the main sample.

## 3. Independently labelled context-unanswerable cases: none

No existing LER run contains them.

* **Inputs:** every run used HotpotQA, 2WikiMultihopQA or MuSiQue-Ans dev. Every MuSiQue record in the cohorts and in `data/benchmarks/official/musique_dev.jsonl` has `answerable = true`.
* **Search:** a search of the project's data, cohort and experiment directories found no `answerable: false` field and no unanswerable key.
* **Not substitutes:** abstention-router classes (including Class C) and missing annotated support are not unanswerability labels.

**Question 1 therefore needs new inference.**

## 4. MuSiQue sources

| Item | Status |
|---|---|
| Official repository | `github.com/StonyBrookNLP/musique`, HEAD `922ac98f`. `README`, `download_data.sh`, `evaluate_v1.0.py` and `metrics/` saved in `external/musique_src/`. |
| Paper (TACL 2022) | **Not read.** From this server, aclanthology.org refused the connection and arxiv.org and direct.mit.edu failed to resolve. The facts below come from the evaluator and the released data. Check them against the paper before citing a construction detail. |
| Official data archive | **Not reachable.** Google Drive's download host (`drive.usercontent.google.com`) times out. |
| Data used | `musique_full_v1.0_dev.jsonl` from two independent Hugging Face mirrors (`voidful/MuSiQue`, `bdsaglam/musique`). The copies are byte-identical (SHA-256 `8cab31d5…`) and equal the Git LFS object ID. The same mirror's MuSiQue-Ans dev file equals the project's local copy on 2,417 of 2,417 records. |
| Residual risk | The Full file has not been compared with the official archive. |

**Verified from the evaluator and the data:**

* **Pairs:** 4,834 instances form 2,417 ids, each with one answerable and one unanswerable instance. The evaluator groups by `id`, asserts that each appears twice, and scores answers only on answerable instances. Its group metric credits a pair only when both sufficiency predictions are right.
* **Unanswerable member:**
  * The question text is identical to its answerable member's.
  * At least one supporting paragraph of the answerable member is absent: 1 in 1,219 pairs, 2 in 1,144, 3 in 48 and 4 in 6.
  * The missing hop's `paragraph_support_idx` is `null`.
  * 558 unanswerable contexts still contain the answer string somewhere.
* **Answerable member of MuSiQue-Full:** it has the same question and answer as MuSiQue-Ans dev but a **different paragraph set** in all 2,417 pairs. The campaign's answerable cases are therefore new contexts, not reruns of cohort instances.
* **Test split:** its labels are hidden, and it is not used.

## 5. What can be completed without inference

| Analysis | Without inference? | State |
|---|---|---|
| Reconcile 658 / 501 | Yes | Done |
| Exact displayed passages for the 658 | Yes | Done, hash-checked |
| Blinded human-annotation package | Yes | Done; labels require people |
| Human agreement, weighted estimates, judge-versus-human comparison | Yes, once labels exist | Scripts ready and tested on synthetic fixtures |
| Answerability, question 1 | **No** | Protocol, sample and inputs frozen; needs 10.5–15.3 GPU h |
| Grounding compared with another policy | No | Needs comparator annotations; outside this task |

## 6. Missing fields and limits

* **Ollama server version:** not recorded for the AV2_AV3 runs (`ollama_version: null`). GPU and driver versions are not archived with any run.
* **Answer types:** `answer_type` in the records is the runtime heuristic, not a gold type, so it is used only to spread the sample. The benchmark question type exists for HotpotQA and 2Wiki. MuSiQue has none; its hop count comes from the id prefix.
* **Pipeline equivalence:** the answerability campaign uses the Study 3 / four-policy implementation (`uniform_v2_runner` + `arms_v2_runner`), because the main-study runner has no Append-two arm. That implementation has not been shown equivalent to `ler_v2_runner`. On the same backbones, four-policy `LER_k2` admitted 646 answers against 658. See revision r2 on runner equivalence.
* **Reconstruction:** the evidence-block rebuild is the only one needed. It is checked by passage hashes and by verbatim occurrence in the logged prompts.
