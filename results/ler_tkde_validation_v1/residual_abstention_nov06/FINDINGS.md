# Why LER leaves 804 of 1,462 initial abstentions unanswered

**Date:** 2026-11-06. **Population:** the recovery study (AV2_AV3 cohorts 1-3, LER_MATCHED arm, Gemma 4 E4B).
**Method:** saved records only, CPU only; no model was loaded or re-run. Gold annotations are used only for diagnosis.
Scoring uses the adopted variant-B references. Code: `code/analyze_residual.py`, `code/make_tables.py`.

## Reproduction

All 23 checks pass (`outputs/SUMMARY.json`). The analysis reproduces: 1,462 triggers, 658 answered, 804 unanswered,
501 exact; Class A 406 and Class B 1,056 (no other class); 143/515 answered and 86/415 exact by class; 646 Class-B
support sets completed; 400 visible and 404 not-visible final abstentions; 252 visible in Class A and 148 in Class B;
715 whole-pool abstentions. Classes and visibility equal `score_v2.py`'s `evidence_transitions.csv` for every trigger,
and every rebuilt passage text matches its recorded hash.

## Answer

Each unanswered question is assigned to the **first stage at which it fails** (Table 1 in `outputs/TABLES.md`).

| Stage | HotpotQA | 2Wiki | MuSiQue | Total | % |
|---|---|---|---|---|---|
| Support absent, more than two passages missing (budget) | 0 | 0 | 58 | 58 | 7.2 |
| Support absent, selection miss (at most two missing) | 10 | 23 | 296 | 329 | 40.9 |
| Support selected but beyond the 1,800-character display | 0 | 16 | 1 | 17 | 2.1 |
| Support visible, NOT_FOUND on both attempts | 58 | 150 | 164 | 372 | 46.3 |
| Support visible, answer failed the P1 lexical check | 2 | 3 | 5 | 10 | 1.2 |
| Support visible, no answer line | 3 | 8 | 7 | 18 | 2.2 |
| Total | 73 | 200 | 531 | 804 | 100 |

1. **Half are evidence failures, and most of those are selection misses, not budget limits.** 404 (50.2 %) lack some
   annotated supporting text in the repair prompt. Only 58 need more than two additions (all MuSiQue: 56 need three,
   2 need four). 329 are within the budget: 197 lacked one passage and 132 lacked two, yet the additions missed at least one.
   17 lose supporting text beyond the display clip (16 in 2Wiki).
2. **Why the selection misses.** 372 of the 389 missed gold passages are unlinked: their titles do not appear in the
   initial evidence, so the link prior cannot promote them. In 137 cases a linked non-supporting passage takes a slot. In
   175, an unlinked non-supporting passage receives a higher conditioned score. In 17, the gold passage is linked but outranked.
   The 389 are counted after repair, in the 329 selection-miss cases only, one per gold group (no missed group has a
   duplicate member passage): the 329 cases lacked 461 groups in E0, the additions supplied 72, and 389 remained
   (269 cases miss one, 60 miss two). The misses are mostly not near-misses: of the 389 missed passages, 68 rank third
   in the LER ordering, 126 fourth to sixth and 195 seventh or lower; per case, the best-ranked missed passage ranks third
   in 68, fourth to sixth in 112 and seventh or lower in 149 (corrected 2026-11-09: an earlier version attached the
   passage counts to cases). Completing support from the LER ranking would need three or four additions in 88 cases and more
   than six in 176. At k = 2, question-only order would complete 53 of these and conditioned scoring without the link prior 34.
   Both rules lose many other cases that LER completes.
3. **Half are reader-stage failures with the evidence in view.** In 400 (49.8 %), every annotated supporting text is in
   the prompt and the gold answer string appears in the prompt in all 400. The reader writes NOT_FOUND on both attempts in
   372. P1 rejection is rare (10; 1 exact, 5 partially correct), and 18 end with no answer line. All 49 no-answer-line
   outputs among the 804 (45 on the retry, 4 on the first attempt) are the bare line "Support:"; the parser then takes
   "Support:" as the answer and P1 rejects it. Every request ended with done_reason "stop" and none was flagged for
   context-overflow risk.
4. **Reader-stage failures are concentrated in Class A and specific question types.** 252 of the 400 are Class A, cases
   whose initial passages already held the support, against 141 of the 631 visible-support questions LER answers. By type:
   2Wiki compositional (114 abstentions of 223 initial abstentions of that type), 2Wiki inference (28 of 95), MuSiQue 2-hop (95 of 296),
   HotpotQA bridge (49 of 171). LER rarely fails on 2Wiki bridge-comparison: 15 of 234 remain unanswered.
5. **MuSiQue dominates.** 531 of 804 are MuSiQue, including 354 of the 387 budget and selection failures. MuSiQue 4-hop
   leaves 143 of 179 unanswered (55 budget, 79 selection).
6. **More evidence alone recovers a minority.** Whole-pool rereading shows the full support for 384 of the 387 budget and
   selection cases, but answers only 116 (whole pool answers 153 of all 804, 91 exactly).
   495 of the 804 receive no answer in any saved execution: the whole-pool arm, four ranking policies and twelve
   common-reader unit runs. This includes 251 of the 372 visible-support double abstentions.
7. **Run-to-run variation is not negligible.** A separate execution of the same LER policy on the same triggers
   (four-policy LER_k2) answered 41 of the 804 and lost 53 of the 658.
8. **Consistent across cohorts.** Selection misses 122/109/98 and double abstentions 122/128/122 (cohorts 1/2/3).

## Verification before export (2026-11-09)

`code/verify_export.py` re-derives every rule from the raw records; 83/83 checks pass (`outputs/VERIFICATION.json`).
`RULES.md` states the classification rules, denominators and the reconciliation with the recorded reasons;
`VERIFICATION.md` answers the five pre-export questions.

## Correction to existing supplement wording

The supplement says "404 of 804 final abstentions lack complete visible support, consistent with its two-passage
budget". The budget explains only 58 of the 404; 329 are selection misses within the budget and 17 are display clipping.
Suggested replacement is in `outputs/manuscript_text.tex`.

## What this analysis does not establish

* **That visible-support abstentions are reader errors.** It uses annotated support. Some questions may be unanswerable as
  written, carry incomplete or wrong annotations, or have false premises; abstaining would then be appropriate.
  Inspected examples include a likely false premise ("Which tour did The Beatles release their album Dark Horse?"). The split
  needs a human audit of a sample; that was not done.
* **Causes inside the reader.** Two exploratory signals are reported in `TABLES.md` (Table 5) and are not claims:
  * The quote heuristic finds at least one gold supporting sentence quoted in 204 of the 372 double abstentions.
  * Chain explicitness is lower among MuSiQue failures (19/176 versus 40/164 answered), but not in 2Wiki (146/161 versus 301/353).
* **Counterfactual effects.** Whole-pool, four-policy and common-reader runs are different policies and executions
  (common-reader runs also use a different initial reader); "never answered" is a descriptive union, not a matched test.
* **A gold-oracle reading of the 804** (would the reader answer with exactly the gold passages?) needs new GPU inference;
  it was not run.

## Files

`outputs/TABLES.md` (Tables 1-6), `outputs/table_residual_abstentions.tex`, `outputs/manuscript_text.tex`,
`outputs/EXAMPLES.md` (three deterministic examples per stage), `outputs/SUMMARY.json` (all counts and checks),
`records/triggers_1462.{jsonl,csv}` (one row per initial abstention, with stage, selection detail, reader attempts and
counterfactual outcomes).

Reproduce (CPU, about 15 s):

    /home/jovyan/anaconda3/envs/care/bin/python -I code/analyze_residual.py
    /home/jovyan/anaconda3/envs/care/bin/python -I code/make_tables.py
