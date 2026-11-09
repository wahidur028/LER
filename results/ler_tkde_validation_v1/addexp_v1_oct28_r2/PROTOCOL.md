# Additional-experiment campaign: frozen protocol

Brief: `LER_additional_experiments_Claude_instructions_2026-10-28.txt`, revision 2 (sha256 `e5fdcb5e…`).
Frozen on 2026-10-28, after the engineering and development smoke checks and before any evaluation inference. No
evaluation accuracy had been computed or inspected when this was written. Code and input hashes are in
`CODE_HASHES.sha256` and `INPUT_HASHES.sha256`; source decisions are in `SOURCE_AND_ADAPTATION_LEDGER.csv`.

## 1. Shared components

| Component | Frozen setting |
|---|---|
| Primary (repair/reader) model | `gemma4:latest`, Ollama 0.34.2, digest `c6eb396dbd59…` (Q4_K_M); temperature 0, top_k 1, top_p 1, seed 42, num_ctx 32,768; one request at a time (`OLLAMA_NUM_PARALLEL=1`). Digest checked by every runner. |
| Reader (Studies 1/2 and the LER arm of Study 3) | `GroundedReader` (`reader.py` `3fbf799d…`): executable P1 prompt, 1,800-character display clip, admission checks, one retry. Identical for every Study 1/2 arm. No verifier is added to any arm. |
| Search component | `bge-reranker-v2-m3` cross-encoder (`ManualCrossEncoderReranker`, max_length 512), over the question's own closed pool only. |
| Passage identity | pid `dataset:qid:index`; the stored text sha256 is checked against the recorded backbone. |
| Gold use | None at runtime. No runtime module receives gold answers, aliases, support labels, question types or Class-A/B labels. Scoring runs afterwards on CPU. |

## 2. Study 1: matched conditional selection

* **Population.** The 4,500 evaluation questions (cohorts 101–103). The trigger set is the 1,462 recorded abstentions
  (473 / 496 / 493 by cohort; reconciled in `reconciliation/report.json`). For each one, the recorded Top-4 E0 is used
  as stored. Candidates C = pool − E0 by pid, in original pool order. Counts: HotpotQA 0–6 (one trigger has 0),
  2Wiki 6, MuSiQue 13–16.
* **Arms.** Each arm appends at most two original pool passages to E0 and keeps E0's ids, order and bodies.
  * **S_LER:** unchanged LER-v2 (`ler_select`, k = 2).
  * **S_APPEND2:** the backbone's recorded question-only cross-encoder order, first two.
  * **S_ICR_Q:** ICR `masked_NA_calibration` over C in pool order with query q, first two (`icr_adapter.py`).
    Backbone: `google/gemma-4-E4B-it` at revision `ee0ef602`, bf16, transformers 5.7.0. This backbone was the
    author's decision; it uses the project's model family with the ICR technique adopted as faithfully as possible.
    * Prompt, token spans, layer/head aggregation and calibration are as in the source.
    * Display: `title\nbody`, with the body clipped at 1,800 characters.
    * One full window; ties go to pool order.
    * Verified against the unmodified source on Mistral-7B-Instruct-v0.2: identical prompts, spans and rankings on
      5/5 inputs, scores within 0.2 % (`work/icr_tests/crosscheck.json`).
* **Execution.** One runner (`selection_runner.py`) runs all Study 1 and Study 2 arms back to back for each trigger,
  in one serving session.
  * Arm order is a cyclic Latin square: rotation = (trigger index + execution index) mod 5.
  * There are three executions, each with fresh repair responses.

## 3. Study 2: title-metadata sensitivity

Same triggers, E0, candidates, reader and execution as Study 1. Only the selector input changes. The selector sees
separate `EvidenceItem` copies with the title and metadata removed (checked per candidate); the reader receives the
original objects.

* **T_COND:** selector query `q + "\nAlready known: " + " ".join(body[:220] for E0)`; cross-encoder over candidate
  bodies; no link prior; key (−score, pool index); first two.
* **T_QONLY:** cross-encoder (q, candidate body), freshly rescored; key (−score, pool index); first two.
* **Title-bearing references:** S_LER and S_APPEND2 from the same executions.
* The existing COND_NOLINK ablation still shows titles to the cross-encoder and the digest. It is not reused.

## 4. Study 3: Iter-RetGen with small iteration budgets

* **Population.** The S5 300 questions (100 per dataset), their closed pools, and three executions.
* **Fresh LER arm.** The frozen S5 pipeline, re-executed unchanged:
  * `uniform_v2_runner.py` (`7b5d5ca5…`; K 4, rerank order, top-k, cross-encoder batch 8);
  * then `arms_v2_runner.py` (`e72fa2b4…`) arm LER_k2 on that execution's own abstentions.
  * Fresh initial responses can differ between executions. The old 1,462-trigger taxonomy is not used, and all 300
    questions stay in the denominator.
* **Iter-RetGen, closed-pool adaptation** (`iterretgen_runner.py`, `iterretgen_lib.py`). One 3-iteration trajectory
  per question; the endpoints T = 1, 2, 3 are the answers after iterations 1, 2 and 3.
  * Query: q at t = 1, then y_{t−1} + " " + q.
  * Evidence: the top 5 of the pool by cross-encoder score, replacing the previous round's evidence.
  * Prompt: the paper's 3-shot CoT demonstrations (Tables 12, 16, 20). Each `{Knowledge}` slot is filled with the top
    5 of that demonstration's own source context (frozen in `PROMPTS/iterretgen/demo_knowledge.json`). Passages are
    rendered as reader evidence.
  * One generation call per iteration, with the frozen system line (section 4.1).
  * y_t is the response up to its first "So the answer is" line. The answer is the text after the marker. Without a
    marker, a one-line response of at most 10 words counts as a direct answer; anything else counts as absent (score 0).
  * Each endpoint is charged its cumulative cost. No reader call or abstention gate is added.
  * Prefix equivalence of T = 1, 2 with T = 3 holds by construction: T never enters the prompt or state. It is checked
    on every row.
* **Arm order within an execution:** LER first in executions 1 and 3, Iter-RetGen first in execution 2.

### 4.1 Development repair recorded before freezing

In the first development smoke run, 77 of 108 Iter-RetGen responses from the chat model lacked the demonstrated
"So the answer is" line. Some were bare answers; others were prose such as "Based on the provided text, … is not
mentioned". Two changes followed, decided from format inspection only:
* the system line `SYSTEM` in `iterretgen_lib.py`, a chat adaptation comparable to the system instruction in
  EfficientRAG's reimplementation;
* the declared direct-answer / absent rule above, so reasoning text is never scored.

The first run is kept in `runs/smoke/iterretgen_v1_no_system/`. See `SMOKE_REPORT.md`.

## 5. Scoring and statistics (frozen)

* **Scorers.**
  * Primary, variant B: `score_v2.GoldV2` with the archived 2Wiki alias patch (`alias_refs.json`), scorer `project`.
    HotpotQA uses its reference answer and MuSiQue its supplied aliases.
  * Variant D: scorer `official`, run afterwards on the saved predictions.
  * `score_addexp.py --validate` reproduces the archived variant-B cohort-101 backbone and LER macro F1 exactly.
* **Outcome.** End-to-end dataset-macro token F1 is primary; EM is secondary.
  * Studies 1/2: 4,500-question scores, using fresh trigger answers plus recorded non-trigger answers.
  * Study 3: all 300 questions.
* **Aggregation.** Each question's metric is averaged over its executions first.
* **Bootstrap.**
  * Joint paired bootstrap over questions: 20,000 replicates, seed 20261002.
  * Strata: 9 cohort × dataset strata for Studies 1/2, 3 dataset strata for Study 3; stratum means are
    macro-averaged.
  * The quantile convention is `common.stratified_bootstrap_delta`'s; reproduced to the last floating-point digit.
* **Primary family** (frozen here, m = 5):
  1. LER − ICR-Q (Study 1);
  2. d_removed = T_COND − T_QONLY (Study 2);
  3. change = d_removed − d_full, where d_full = S_LER − S_APPEND2 (Study 2);
  4. fresh LER − Iter-RetGen T = 2 (Study 3);
  5. fresh LER − Iter-RetGen T = 3 (Study 3).

  Each contrast is reported with a nominal 95 % interval and a Bonferroni interval at 1 − 0.05/5, using tail
  quantiles 0.005 and 0.995. m stays 5 even if an arm fails.
* **Secondary.** d_full (LER − Append2, replication reference), ICR-Q − Append2, LER − Iter-RetGen T = 1,
  Iter-RetGen T3 − T2 and T2 − T1, per-dataset results, EM, support completion, admissions and costs. No secondary
  result is promoted to a headline.

## 6. Resource outcomes

* **Studies 1/2:** per arm, selection seconds, selector forward seconds (cross-encoder or ICR), reader seconds and
  tokens, calls and total repair latency. The ICR selector model (8B parameters with 4B effective, bf16, about 16 GB)
  counts as a cost; it has no generation, which is not the same as zero computation.
* **Study 3:** cumulative per endpoint, and the complete fresh LER pipeline (backbone plus repair), inside the same
  timing boundary.

## 7. Execution and safety

* `code/run_main.sh` runs the steps in the order: for e = 1..3, Study 1/2 execution e (cohorts 101, 102, 103), then
  Study 3 execution e.
* Every step resumes by key, refuses a changed fingerprint, and is retried up to 3 times after an Ollama health
  check.
* Outputs go only to `runs/`. No frozen experiment, score, manuscript or DCR file is modified, and nothing is
  committed, pushed or published.
* DCR stays stopped; see `DCR_PAUSE_RECORD.md`.
