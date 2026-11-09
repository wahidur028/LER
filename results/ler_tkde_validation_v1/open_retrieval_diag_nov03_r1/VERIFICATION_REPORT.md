# Replay and comparison verification

**Script:** `code/verify_openret_diag.py` (CPU only).

* **Run result:** 91 of 91 checks pass. Details are in `outputs/VERIFICATION.json`, and the tables in `outputs/SUMMARY_TABLES.md`.
* **Not run:** no retrieval, encoder, cross-encoder or reader was run.

## 1. The claimed 1,418/1,418 baseline-selection match

* **Verified on CPU:**
  * **Trigger counts:** 711 (P = 20) + 707 (P = 50) = 1,418 trigger rows. Each has one repair row, and non-triggers have none.
  * **Selection rule:** for every one of the 1,418, the recorded additions are exactly the top 2 under the LER rule, applied to the *saved* conditioned cross-encoder scores. The rule orders candidates by linked first, then score, then pool index. Link flags were recomputed from the passage text.
  * **Candidates:** the candidates are exactly the pool minus E0 (16 or 46 pairs).
  * **Evidence:** the evidence is E0 followed by the 2 additions.
  * **Diagnostic counts:** the diagnostic's per-cell abstention counts and baseline completion counts equal the values recomputed from the recorded selections, in all 26 cells.
* **Not re-runnable here:**
  * The diagnostic's own re-scoring with the GPU cross-encoder is documented only by the saved count `{"recorded_added_reproduced": 1418, "triggers": 1418}` and by `diag.log`.

## 2. Populations

* **Rows versus questions:** the 1,418 trigger rows are 756 distinct questions.
  * 662 triggered at both budgets, 49 at P = 20 only and 45 at P = 50 only.
* **E0 across budgets:** of the 662, 208 have the same E0 at both budgets.
* **Class transitions, P = 20 → P = 50:**

| Transition | Questions |
|---|---|
| C → C | 458 |
| B → B | 82 |
| A → A | 52 |
| C → B | 57 |
| C → A | 10 |
| A → B | 3 |

* **The two budgets are not independent samples.** Do not pool them as separate evidence.

## 3. Preservation and gold isolation

* **Conditioned arm (by construction, `diag_conditioned_retrieval.py` lines 74–77):**
  * candidates are the full original pool plus the R new passages;
  * E0 is passed unchanged;
  * the final evidence is E0 plus 2 additions.
  * No per-question record of this arm exists.
* **Question-only arm:**
  * E0 is passed unchanged.
  * At P = 20, the recomputed pools keep every original pool member and every E0 passage for all 711 abstentions.
  * At P = 50, this is unverified (see section 4).
* **Gold isolation:**
  * **Taint analysis:** a static taint analysis of the diagnostic's `main()` finds no path from gold-derived names to any retrieval, fusion, query or selection call. A negative control with an injected gold flow is flagged.
  * **Function sources:** `fuse`, `ler_select`, `ler_query`, `linked` and `build_corpus` read no gold fields.
  * **Runs:** both AV4 runs record `GOLD_USED=NONE`.
  * **Where gold is used:** only in `complete()` and in the class label, after the selection has been made.
* **Original class:** each question keeps its original evidence class. The class is computed from the original pool before any expansion and is never recomputed.

## 4. How each expansion obtains its candidates

| | Conditioned (+R) | Question-only (+R) |
|---|---|---|
| Query | question + "Already known:" + E0 title: text[:220] | question |
| Retrieval | BM25 + BGE-M3, `fuse()` at depth P + R | the same, at depth P + R |
| New candidates | first R fused candidates not in the original pool | a fresh top-(P + R) pool that replaces the original pool |
| Novel after deduplication | exactly R (by code: at most P of the P + R are pool members) | P = 20: exactly R for all 711 (recomputed); P = 50: unverified |
| Original pool kept | yes, by construction | P = 20: yes for all 711; P = 50: unverified |
| Cross-encoder candidates | P − 4 + R | P = 20: 26 and 36 for all 711, equal to the conditioned arm |
| Pool index of new candidates | P … P + R − 1 (after the pool) | position in the re-fused order |
| Extra retrieval calls | 2 | 2 (deeper) |

* **The deeper fusion changes normalization and order.**
  * Min-max normalization runs over the deeper lists, so fused scores move by up to 0.477.
  * The first 20 candidates keep the original order in 156/711 abstentions (R = 10) and 55/711 (R = 20).
  * They keep the same set in 244/711 and 106/711.
  * The P = 50 pool keeps the P = 20 order for 31 of 1,500 questions, and the same set for 80.
* **Order matters only through the pool-index tie-break.**
  * Order enters `ler_select` only after the link flag and the cross-encoder score.
  * Membership is what matters, and at P = 20 it is matched.
* **How the P = 20 recomputation was validated** (sizes 30 and 40):
  * Two separate executions, P20 and P50, gave identical sparse and dense top-20 lists for all 1,500 questions, with a maximum score difference of 0.
  * Fusing the saved P50 lists at depth 20 reproduces every recorded P20 pool.
  * The recomputed question-only support reach equals the diagnostic's own question-only reach in every P = 20 cell. This indirectly checks the diagnostic's fresh retrieval.
* **Limits of the recomputation:**
  * The saved lists end at depth 50, so the P = 50 question-only pools (60 and 70) cannot be recomputed.
  * No conditioned pool can be recomputed without new retrieval.

## 5. Support visibility

* **Original selection:**
  * The `score_v2` L3 rule was applied to the logged prompts.
  * Passage completion and visible support text coincide: 110 = 110 at P = 20 and 160 = 160 at P = 50, with no exceptions in either direction.
* **Expansions:** no prompts exist.
  * No gold group has more than one passage, so a complete passage set displays the support. The exception is questions whose supporting text lies beyond the 1,800-character clip: 10 per budget (8 2Wiki Class C, 1 MuSiQue B, 1 MuSiQue C).
  * Each condition's visible count is therefore at least its completion count minus 10. Table T3 gives the bounds.

## 6. What cannot be verified from existing records

* **Per-question records** for the eight expanded conditions (P ∈ {20, 50}, R ∈ {10, 20}, two strategies). The diagnostic saved aggregates only.
  * The missing fields: retrieved IDs, novel IDs, conditioned cross-encoder scores, final additions, and expanded or final completeness per question.
  * See `records/EXPANDED_CONDITIONS_UNAVAILABLE.json`.
* **Paired Class-B transitions** in any expansion. Only bounds are available.
* **The budget-versus-selector split** for the conditioned arm and for the P = 50 question-only arm. Only bounds are available.
* **The GPU re-scoring match** reported by the diagnostic. Only the logged count is available.
* **Accuracy, correctness, reader calls and latency** for any expansion. No reader output exists.

Obtaining any of these needs a re-run with per-question logging: retrieval plus the cross-encoder on a GPU. That was not done.
