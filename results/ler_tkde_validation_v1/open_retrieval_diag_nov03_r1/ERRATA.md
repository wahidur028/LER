# Errata: open-retrieval diagnostic (revision r1)

* **Original:** `open_retrieval_diag_nov03/`, dated 2026-11-03.
  * The original files are unchanged.
  * Byte copies are in `original/`, and their hashes are in `original/ORIGINAL_FILES.sha256`.
* **Revision:** r1, dated 2026-11-04.
  * Every check below uses saved records only: CPU, no inference.

## A. Numerical corrections

**No reported count changes.**

* All 62 numbers printed in `RESULTS.md` reproduce from the saved records.
  * The check is `original_RESULTS_md_numbers_match_records` in `outputs/VERIFICATION.json`.
* One rate was attached to the wrong population: "about half"; see B5.

## B. Wording corrections

**B1. Class B is not "all complete pools".**

* 42/83 (50.6 %) at P = 20 and 78/161 (48.4 %) at P = 50 are rates for **Class B** only.
* With Class A included (every pool that contains all gold passages), the rates are:
  * 65/143 (45.5 %) at P = 20;
  * 103/229 (45.0 %) at P = 50.

**B2. "Works as well as in closed pools" is not established.**

* The 515/1,056 (48.8 %) closed-pool rate pools cohorts 1–3; the open-retrieval run uses cohort 1 only.
* Cohort-1 closed-pool Class B is 146/334 (43.7 %).
* The two runs differ in questions, pools and class membership, and no test was run.
* Report descriptive similarity only.

**B3. Added retrieval is a separate exploratory extension, not LER.**

* LER as evaluated performs no additional retrieval: the repair rows record 0 retrieval calls.
* Keeping the selector unchanged does not keep the policy. Each abstention gains:
  * 2 retrieval calls (BM25 and BGE-M3);
  * R more cross-encoder pairs.

**B4. The outcome is annotated-support passage completion, not visible support.**

* **What is measured:** whether every gold group has a passage among E0 plus the 2 added passages.
* **Original selection:** completion and visible support coincide (110/110 at P = 20, 160/160 at P = 50; measured on the logged prompts).
* **Expansions:** no prompts exist, so only bounds are available. For P = 20, + 10 conditioned, 241–251 of the 251 have visible support.
* **Earlier chat wording:** "abstentions whose shown passages contain all the evidence" should read "abstentions whose E0 plus two added passages contain every annotated supporting passage".

**B5. Traced population for "about half of complete-support repairs became exact answers".**

* **Source:** `AV6/post_queue/visibility_by_outcome.json`.
* **Measure:** 486 of 1,031 (47.1 %), project EM.
* **Population:** closed-pool abstentions pooled over cohorts 1–3, *all classes*, whose LER prompt displayed every gold supporting text.
  * This includes Class A, which needed no repair.
* **Class B only:** 404 of 638 (63.3 %).
* **Fix:** name the population with either figure, or delete the sentence.

**B6. "Conditioning is what helps, not merely more passages" must be narrowed.**

* **Matched at P = 20 (recomputed):**
  * the question-only control kept every original pool member;
  * it added exactly R novel candidates for all 711 abstentions;
  * the two arms score the same number of candidates (26 and 36).
* **Not matched:**
  * the control's pool is re-fused at depth P + R, so its scores and order change;
  * at P = 50, the control's composition cannot be checked.
* **Supported reading:** at P = 20, with matched candidate counts, conditioned candidates completed annotated support more often (251 versus 139).
  * This holds on one cohort that had been examined before, with no interval.

**B7. The bridge-entity explanation is a hypothesis.** No record or audit tests whether E0 snippets name the missing passage's entity.

**B8. "−4 / −8 in Class B" are net changes.**

* Per-question transitions were not saved.
* At P = 20 with + 10 conditioned, 4–37 Class-B questions lost completion and 0–33 gained it.

**B9. "MuSiQue is limited by the two-passage budget" is not supported.**

* **Conditioned arm, P = 20:** 198 of 248 Class-C MuSiQue abstentions still lacked support among the expanded candidates.
  * Of the 24 that were reached but not completed, the split between "needs more than 2" and "selector miss" is unknown (0–24 each).
* **Question-only control, P = 20 (recomputable):** all 16 such cases needed at most two additions. These are selector misses.
* **Class B:** no question needed more than two additions.
* **Supported reading:** in MuSiQue, the main limit is support still missing after expansion.

**B10. Not supported by this diagnostic, for any expansion:**

* F1, EM or semantic correctness;
* wrong-answer rates;
* reader-call counts;
* latency.

No reader was run.
