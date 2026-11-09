# Short handover: answerability and human validation

Date: 2026-11-02. Folder: `RECOVER/reports/ler_tkde_validation_v1/answerability_hv_v1_nov02/`.

* **Not done:** no inference was run, no manuscript was edited, nothing was committed, pushed or published, and no other job was touched.
* **No new results:** this folder contains no answerability result and no human label.

## 1. What existing evidence resolves

* **The 658 / 501 counts reconcile exactly from raw rows.** 1,462 triggers gave 658 LER admissions (192 / 227 / 239), of which 501 are
  benchmark-exact, 96 partial and 61 zero-overlap (`records/reconciliation.json`). The 646 four-policy admissions are a
  separate execution and are not mixed in.
* **The exact displayed evidence exists for all 658.** It was rebuilt from the cohort files, every passage hash matched, and every
  block occurs verbatim in the logged prompts: 6 passages each, with titles and the 1,800-character clip.
* **No existing run can answer question 1.** No project run contains independently labelled context-unanswerable cases.
* **MuSiQue-Full's structure is verified from the official evaluator and the released dev file.** Pairs share an `id`, and the
  unanswerable member lacks 1–4 supporting paragraphs. Neither the paper nor the official archive was reachable from this server;
  see `EVIDENCE_AVAILABILITY.md`.

## 2. What requires new inference

**Question 1 (answerability).** Everything up to launch is ready:

| Item | State |
|---|---|
| Protocol | `ANSWERABILITY_PROTOCOL_DRAFT.md` |
| Sample | 400 official MuSiQue-Full dev pairs, frozen |
| Inputs | Label-stripped runtime inputs and separate scoring files |
| Launch | Guarded launch script |
| Analysis | Analysis script tested on synthetic data |
| Cost | 10.5–15.3 GPU h for three executions, plus a 5-pair smoke run |

**Author decisions before launch:**

1. **Approve or amend the protocol.** It covers the frame, the 400 pairs, three executions, the four primary contrasts and the absence of any risk margin.
2. **Accept the Study 3 / four-policy implementation as "the frozen pipeline".** The main-study runner has no Append-two arm, and equivalence between the two LER implementations is unverified.
3. **Launch** only when the GPU and Ollama are free of other jobs, such as DCR.

## 3. What requires human labels

**Question 2 (semantic correctness and grounding of recovered answers).**

* **Package:** `annotation/` is ready to hand out.
  * **Items:** 300 blinded items, each with the question, the answer and the exact displayed passages.
  * **References:** in a separate folder, opened only after the grounding label is recorded.
  * **Sheets:** two annotator sheets, each in its own item order.
  * **Calibration:** 24 items, drawn from outside the sample.
  * **Adjudication:** a template.
  * **Guide:** `HUMAN_ANNOTATION_GUIDE.md`.
* **Key:** `annotation_key/` holds the sampling key (strata, probabilities, weights, scores, provenance and the existing judge labels). **Do not give it to annotators.**
* **Design:** all 96 partial and all 61 zero-overlap answers, plus 143 of the 501 exact answers drawn within datasets.
  The worst-case 95 % half-width is ±0.053 overall; the partial and zero strata have no sampling error.
* **Steps after people label:**
  1. `analyze_human_labels.py agreement` gives agreement before adjudication and the adjudication worklist.
  2. Adjudicate the worklist.
  3. `analyze_human_labels.py final` gives weighted estimates, benchmark-versus-human tables, judge-versus-human agreement on the 68 items with judge labels, and rule-based worked examples: one supported recovery and failures.
* **Needed from the author:** two annotators and one separate adjudicator, ideally not LER developers. If an author annotates, disclose it.
  The planning load is about 15 h per annotator at 3 min per item; replace that figure with the calibration timing.

## 4. What remains unverified

* **MuSiQue-Full source:** the dev file has not been compared with the official Google Drive archive. Two mirrors agree, and the mirror's MuSiQue-Ans file matches the project copy record for record.
* **Paper text:** the MuSiQue paper's description of how unanswerable contexts were built was not read; the structure was checked from the data and the evaluator.
* **LER implementations:** equivalence of `arms_v2_runner` `LER_k2` (this campaign) with `ler_v2_runner` (main study) is unverified.
* **Runtime environment:** the Ollama version and GPU environment of the main-study runs are not recorded.
* **Grounding comparison:** the human audit validates LER's recovered answers only. It cannot show better grounding than another policy without annotating that policy too.

## Files

| Deliverable | Path |
|---|---|
| Evidence availability | `EVIDENCE_AVAILABILITY.md` |
| Protocol draft, commands, resource estimate | `ANSWERABILITY_PROTOCOL_DRAFT.md`, `plans/sample_size_plan.json`, `code/run_answerability.sh` |
| Sample manifest | `answerability/sample_manifest.csv` |
| Annotation guide | `HUMAN_ANNOTATION_GUIDE.md` (copy inside `annotation/`) |
| Blinded package; sampling key | `annotation/`; `annotation_key/` |
| Analysis scripts | `code/analyze_answerability.py`, `code/analyze_human_labels.py`, `code/test_analysis_synthetic.py` |
| Reconciliation | `code/reconcile_recovery.py`, `records/` |
| Hashes | `MANIFEST.sha256` |
