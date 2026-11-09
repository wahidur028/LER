# Handover: verification of the open-retrieval diagnostic (r1)

**Date:** 2026-11-04.

**Scope:**

* Saved records and CPU analysis only.
* No retrieval, encoding, cross-encoder scoring or reader inference was run.
* No manuscript was edited, and nothing was committed or pushed.
* The original diagnostic files are unchanged.

## Verified

1. **Every printed number reproduces.** All 62 numbers in the original `RESULTS.md` reproduce from the records. No count changes.
2. **Baseline selections follow the LER rule.** The recorded additions for all 1,418 trigger rows follow the LER rule, applied to the saved cross-encoder scores.
   * The diagnostic's baseline completion counts (110 and 160) equal the recorded selections' counts.
   * The rows cover 756 distinct questions; 662 triggered at both budgets.
3. **Gold isolation.** Gold annotations reach neither retrieval nor selection: a static taint check with a negative control, plus a source check of the functions.
4. **Original evidence classes.** Classes are computed from the original pool and are never reclassified.
5. **Class A and Class C transitions are exact.**
   * Class A: 60 and 68 stay complete.
   * Class C: none was complete before. With + 10 conditioned, 145 of 568 (P = 20) and 131 of 478 (P = 50) became complete, and none were lost.
6. **The P = 20 control is matched on candidate count.** The question-only control at P = 20 kept the whole original pool and added exactly R new candidates for all 711 abstentions. It scored the same number of candidates as the conditioned arm.
   * Its support reach, recomputed from saved scores, equals the diagnostic's reach in every cell.
7. **Visibility.**
   * Original selection: passage completion equals visible support (110/110, 160/160).
   * Expansions: visible support is at least completion − 10 per budget. For example, P = 20 with + 10 conditioned is 241–251.

## Not verifiable from existing records

* **Per-question records** for any expanded condition, which were never saved.
  * Consequently: Class-B paired transitions, where only bounds exist (net −4 means 4–37 lost at P = 20 with + 10 conditioned).
  * The budget-versus-selector split for the conditioned arm.
* **The P = 50 question-only pools.** The saved lists end at depth 50.
* **The diagnostic's GPU re-scoring match.** Only the logged count exists.
* **Accuracy, correctness, reader calls and latency** for any expansion. No reader was run.
* **Generalization.** The data are one cohort that had been examined before; there is no interval and no fresh cohort.

## Conclusions the records support

1. **Why the open-domain gain is low.**
   * Most open-retrieval abstentions are Class C: 568/711 and 478/707.
   * Pool-confined LER answers 2.5 % and 2.7 % of them.
   * In Class B it answers 50.6 % and 48.4 %; with Class A included, 45.5 % and 45.0 %.
   * This is a descriptive mechanism. It is not a claim that LER works equally well in open and closed pools (cohort-1 closed-pool Class B: 43.7 %).
2. **Exploratory retrieval-only result.** A conditioned second retrieval, which is a different policy with 2 extra retrieval calls, completed annotated support for more abstentions than an equal-count question-only expansion at P = 20.
   * P = 20: 251 versus 139 of 711.
   * P = 50: 283 versus 179 of 707, where the control's composition is unverified.
3. **MuSiQue.** The remaining limit is mainly support still absent from the expanded candidates (198 of 248 at P = 20, + 10 conditioned). The two-passage budget is not shown to be the limit.

## Not supported

* Improved F1, EM or correctness.
* "Works as well as closed pools".
* "Conditioning, not more passages" beyond the P = 20 matched-count comparison.
* The bridge-entity mechanism, which is a hypothesis.
* "MuSiQue is budget-limited".
* "About half of repairs became exact" without its population. The traced figures are 486/1,031 (47.1 %) for all classes in the closed pool, and 404/638 (63.3 %) for Class B.

## For the manuscript (the author's decision)

* **Main text:** conclusion 1 is already consistent with the open-domain claims permitted earlier (handover Part 13.7, claims 3 and 7).
* **Conditioned re-retrieval:** keep it out of the main results. At most, add one sentence in the Discussion or supplement, labelled exploratory and retrieval-only, giving annotated-support completion on one cohort with no reader. It is a separate extension, not LER.
* **A stronger claim would need:**
  * a frozen rule;
  * per-question logging;
  * a reader run on fresh cohorts.

  That is outside this request.

## Files

| Item | Path |
|---|---|
| Errata | `ERRATA.md` |
| Replay and comparison report | `VERIFICATION_REPORT.md` |
| Checks and derived tables | `outputs/VERIFICATION.json`; `outputs/SUMMARY_TABLES.md`, `outputs/summary_tables.csv` |
| Per-question records, original selection | `records/original_selection.{json,csv}` (1,418 rows) |
| Per-question records, question-only P = 20 fusion | `records/question_only_P20_fusion_check.json` |
| What is missing | `records/EXPANDED_CONDITIONS_UNAVAILABLE.json` |
| Commands and identifiers | `COMMANDS_AND_CONFIG.md`, `outputs/ENVIRONMENT.json` |
| Scripts | `code/verify_openret_diag.py`, `code/make_tables.py`, `code/record_environment.py` |
| Original files | `original/` (byte copies with hashes) |
| Hashes | `MANIFEST.sha256`; the ZIP's `INPUTS.sha256` |
