# Pre-export verification (2026-11-09)

**Scope.** Saved records only, CPU only. No inference was run, and no frozen code, result or manuscript was changed.

**Results.**
- `code/verify_export.py`: 85/85 checks pass. Every check is listed with the value it found and the value expected in `outputs/VERIFICATION.json`.
- `code/analyze_residual.py`: its 23 reproduction checks still pass, recorded in `outputs/SUMMARY.json`.

## 1. Are these the executions that produced 658 and 804?

Yes. The analysis reads only the `LER_MATCHED` arm of the AV2_AV3 recovery-study executions. The evidence:

- **File identity.** Each of the 9 run files (`backbone`, `repair` and `requests` for cohorts 101–103) has a SHA-256 equal to its entry in `review_closure_v1/availability_manifest.json` (generated 2026-10-08). The three `repair.jsonl` hashes are also listed in `alias_sensitivity_v1/originals_{before,after}.sha256`. That is the variant-B rescoring that yields 501 exact.
- **Run status.** Each run's `status.txt` says COMPLETE, and its model digest equals the expected Gemma digest.
- **Inputs and code.** The question files match the input hashes in `run_manifest.json`. `reader.py` and `v2_common.py` match the code hashes in the run manifests.
- **Counts per cohort.** Triggers, the counts of each `LER_MATCHED` reason, and `POOL_MATCHED` admissions equal each cohort's frozen `scores/scores.json`, which `score_v2.py` wrote at run time:
  - totals: 1,462 triggers; `answered_grounded` 658, `model_abstained` 744, `rejected_ungrounded` 60.
- **Analysis reproduction.** All of these reproduce: 658, 804, 501 exact, Class A/B 406/1,056, 646 completed, visible/not visible 400/404, and 715 whole-pool abstentions. Class and visibility equal `evidence_transitions.csv` for every trigger.
- **Overlay inputs.** The four-policy and CR-v1 files match their recorded hashes (`raw_record_hashes.json` and `frozen_{before,after}.sha256`). So do `alias_refs.json` and `score_v2.py`, against `classAB_v2_oct26/INPUT_HASHES.sha256`.
- **Files without a hash record.** `benchmark_loader.py` and `metrics_answer.py` have no run-time hash record. Each is verified by its output instead:
  - every rebuilt passage text matches its recorded pool hash;
  - the 501 exact answers are reproduced.

`INPUT_IDENTITIES.tsv` in the export lists every input with its path, role, SHA-256 and the record it matches.

## 2. Are 329, 58 and 17 explicit rules? How is budget infeasibility defined relative to E0?

Yes. `RULES.md` gives the full decision procedure. Each unanswered question receives exactly one stage, and the first match wins.

**Rules for the not-visible cases:**
- **Clip (17):** support not visible, but no gold group is absent from E0 + additions.
- **Budget (58):** otherwise, m0 > k = 2, where **m0 is the number of gold groups with no member in E0**, the 4 initially selected passages.
- **Selection (329):** otherwise; 1 ≤ m0 ≤ 2 and at least one group is absent after repair.

**Why budget cases are infeasible.** No passage belongs to two groups, so with m0 > 2 no rule adding two passages can complete the support.

**Supporting checks:**
- An independent re-implementation gives the same stage for all 804.
- The rules do not conflict.
- The additions are always the first two of the logged LER ranking, and the repair context is always E0 + additions.
- All 17 clip cases are true clips. Every supporting text that is not visible lies inside a selected passage, beyond its first 1,800 characters.

## 3. What do the 389 missed passages count?

They are gold groups still absent **after repair**, counted only in the 329 selection-miss cases, one per group.
- **Before and after repair.** The 329 cases lacked 461 groups in E0. The additions supplied 72, leaving 389.
- **Per case.** 269 cases miss one passage and 60 miss two.
- **Duplicates.** No missed group has a duplicate member passage, so no de-duplication applies.
- **Excluded:** budget, clip and visible cases, and all answered questions.

**Correction made.** The earlier text attached the rank counts 68 / 126 / 195 to cases, but they count passages. Per case, the best-ranked missed passage ranks:
- third in 68;
- fourth to sixth in 112;
- seventh or lower in 149.

`FINDINGS.md`, `TABLES.md` and `manuscript_text.tex` are corrected.

## 4. What are the denominators of 387, 384 and 116?

- **387** = 329 selection + 58 budget questions: unanswered, support not visible, and a gold group absent after repair.
- **384** = the questions among the 387 whose `POOL_MATCHED` prompts pass the same L3 rule. The other 3 lose supporting text to the 1,800-character limit.
- **116** = the questions among the 387 with an admitted `POOL_MATCHED` answer. 115 of them are among the 384, and 72 are exact.
- **By stage:** selection 326 visible and 103 answered; budget 58 visible and 13 answered.
- **Record coverage.** `POOL_MATCHED` comes from the same repair row (same execution and reader), and it is present for every trigger.

## 5. How do the new reader categories relate to 744 and 60? Do missing records count?

- **744 `model_abstained`** = 372 visible (`reader_abstained`) + 372 not visible.
  - The 372 not visible are 302 selection, 54 budget and 16 clip.
- **60 `rejected_ungrounded`** = 28 visible + 32 not visible.
  - Visible: 18 `reader_malformed_output` + 10 `reader_answer_rejected`.
  - Not visible: 26 selection, 4 budget, 1 clip, plus 1 selection case that gave an answer failing P1.
- **What the 60 consist of.** 49 are the bare output "Support:", which the parser takes as the answer and P1 rejects. The other 11 are well-formed answers that fail P1.
- **No missing record can count as an abstention.** Every trigger has a record in all 17 cross-run slots (whole pool, four ranking policies, 12 CR-v1 units). Every answer field is either `NOT_FOUND` or a non-empty string, with no CR-v1 error flags.

## Corrections made in this pass

| File | Change |
|---|---|
| `FINDINGS.md`, `outputs/TABLES.md`, `outputs/manuscript_text.tex` | The rank counts now apply to passages, not cases; per-case figures added. |
| `FINDINGS.md`, `outputs/manuscript_text.tex` | "none approached the context limit" → "none was flagged for context-overflow risk". |
| `FINDINGS.md`, `outputs/manuscript_text.tex` | The no-answer-line outputs are now stated precisely: each is the bare line "Support:". |

No count in any table changed.
