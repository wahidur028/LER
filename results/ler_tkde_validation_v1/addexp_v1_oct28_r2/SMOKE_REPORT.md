# Smoke report (development only)

* **Population.** The smoke set has 36 questions from the registered development cohort dev300_seed42:
  * 10 recorded abstentions per dataset by fixed hash order, plus 2 per dataset with the longest pools for the ICR
    length stress check (`work/smoke/SMOKE_SET.json`).
  * There is no overlap with the 4,500 evaluation questions or the S5 300.
  * No F1/EM was computed, and no gold, alias or support label was read.
* **Pipeline.** The runs used the code that is frozen (hashes in `CODE_HASHES.sha256`):
  * frozen uniform backbone, giving 31 abstentions;
  * `selection_runner.py` with all 5 arms;
  * frozen `arms_v2_runner.py` LER_k2;
  * `iterretgen_runner.py`.
  * Checks: `work/smoke_check.json` (`code/smoke_check.py`).

## Engineering checks (all pass)

| Check | Result |
|---|---|
| Selection rows = abstentions; all 5 arms on every row | 31 / 31 |
| E0 ids and order preserved; ≤ 2 added; added ⊂ candidates; reader gets original objects | asserted per arm |
| ICR: every candidate id scored, all scores finite | 31 / 31 (6 or 16 candidates); max prompt 3,231 tokens; 0.35 s per ranking |
| Title-free views: selector text = body only (asserted per candidate); rankings cover all candidates | pass |
| Reader requests: errors / context-overflow flags | 0 / 0 |
| Iter-RetGen: placeholders sent | 0 (asserted per prompt) |
| Iter-RetGen: endpoints T1/T2/T3 = answers of iterations 1/2/3 (prefix equivalence) | 36 / 36 |
| Iter-RetGen: request errors / overflow; max prompt tokens | 0 / 0; 4,263 |
| Cross-encoder pairs over 512 tokens (truncated), t = 1 / 2 / 3 | first run 7 / 10 / 12 of 480 each (logged) |
| Peak GPU memory (Ollama reader + cross-encoder + ICR Gemma 4 bf16) | 26.9 GB of 40 GB |

## Iter-RetGen format repair (history retained)

* **First run** (`runs/smoke/iterretgen_v1_no_system/`, verbatim few-shot only): 77 of 108 responses had no
  "So the answer is" line.
  * Many were a bare answer.
  * Others were prose ("Based on the provided text, … is not mentioned"), which the first fallback would have scored
    as reasoning text.
* **Repair, from format inspection only:**
  * one system line asking the chat model to keep the demonstrated format;
  * the declared rule: without a marker, a one-line response of ≤ 10 words is a direct answer, anything else is absent.
* **Second run** (`runs/smoke/iterretgen/`): 108 of 108 responses end with the marker after step-by-step reasoning,
  with no empty answers.

## Other engineering history

* **ICR source cross-check.**
  * `rerank()` in the source keeps the first call's document count as its window. The cross-check resets it per call;
    the adapter is stateless.
  * The source's Mistral query span stops one token early. It is reproduced only in the cross-check template.
  * Results: identical rankings 5/5, scores within 0.2 % (`work/icr_tests/crosscheck.json`).
* **Gemma 4 attention wrapper.**
  * Its logits are identical to stock SDPA.
  * Its query-row attention matches stock eager weights in the same forward (max abs 2.5e-3).
  * Remaining eager-vs-SDPA differences come from bf16 forward drift (`work/icr_tests/*.json`).
* **Iter-RetGen answer cleanup.** Removing a quote before a final period was fixed after a unit test (33/33 pass,
  `work/unit_tests.json`).
* **Admission counts.** `smoke_check.py` prints per-arm admission counts. They were not used for any decision, and no
  arm, prompt or selector setting was changed after they were seen.

## Timing on the smoke set (wall clock; used for RESOURCE_PLAN.md)

* **Backbone:** 36 questions in 6.2 min.
* **Selection:** 31 triggers × 5 arms in 24.1 min, about 46 s per trigger. Per-arm reading is 8–11 s, mostly reader
  calls (1.35–1.81 calls per arm).
* **LER_k2 repair:** 31 triggers in 4.6 min.
* **Iter-RetGen:** 36 questions × 3 iterations in 10.6 min, 5.9 s per iteration.
