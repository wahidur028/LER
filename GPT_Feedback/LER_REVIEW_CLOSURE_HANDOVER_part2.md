# LER review closure, part 2: confirmation of the matched-budget selection contrast on cohorts 2 and 3

17 October 2026. This supplements `LER_REVIEW_CLOSURE_HANDOVER.md` (8 October) and answers the reviewer's point that
the LER-versus-Append-two result was a single exploratory execution on cohort 1. Every number you need is written
here; the keyed outputs are in the attached package (`confirm/confirmation_comparison.json`,
`confirm/confirmation_scores.csv`, protocol and scripts).

## 1. What was run (pre-registered before any inference; protocol sha256 `059dda53…`)
- **Questions:** the frozen backbone abstentions of cohort 2 (496) and cohort 3 (493). The recorded backbone
  answers, selected passages and trigger populations were retained unchanged.
- **Arms**, all with the same repair reader (GroundedReader, P1 admission, 1,800-character clip, one retry,
  pinned Gemma, greedy): **LER** (conditioned ranking plus title link, append up to 2); **Append two** (cached
  question-only ranking, append up to 2; the equal-budget control); **Title only** (title-linked first, then pool
  order, no scorer).
- **Blocks:** three separately recorded execution blocks per cohort, arm order counterbalanced (each trigger
  ran under each starting arm once). Blocks are repeated executions of the same questions, not independent
  question samples.
- **Health:** 14,534 reader requests over the six blocks, 0 errors, 0 overflow risk, every block complete
  (496/496 and 493/493 triggers). Cross-encoder work: LER 5,225 pairs (cohort 2) and 5,424 (cohort 3) per block;
  the two controls spend none.
- **Analysis (fixed in the protocol):** end-to-end dataset-macro F1 over all 1,500 cohort keys (project scorer;
  official as sensitivity); C1 = LER − Append two (primary), C2 = LER − Title only; paired stratified bootstrap
  (20,000 replicates, seed 20261002) on per-question scores averaged over the three blocks, plus each block
  separately; execution variation reported as the three block-level estimates; Bonferroni 97.5% intervals for
  the joint claim over both controls. Replication criterion: block-averaged C1 interval above zero in both
  cohorts.

## 2. Result: replicated in both cohorts

End-to-end macro F1 (block-averaged; EM in parentheses):

| Cohort | LER | Append two | Title only |
|---|---|---|---|
| 2 (496 triggers) | 0.6173 (0.5156) | 0.5692 (0.4700) | 0.6043 (0.5049) |
| 3 (493 triggers) | 0.6390 (0.5400) | 0.5864 (0.4916) | 0.6175 (0.5218) |

Contrasts (block-averaged; 95% paired interval; Bonferroni 97.5% interval; block-level estimates):

| Contrast | Cohort 2 | Cohort 3 |
|---|---|---|
| **C1 LER − Append two (primary)** | **+0.0482 [+0.0364, +0.0602]**; 97.5% [+0.0347, +0.0621]; blocks +0.0444 / +0.0500 / +0.0501 (3 of 3 exclude zero) | **+0.0527 [+0.0404, +0.0653]**; 97.5% [+0.0385, +0.0670]; blocks +0.0561 / +0.0532 / +0.0487 (3 of 3) |
| C2 LER − Title only | +0.0130 [+0.0053, +0.0209]; 97.5% [+0.0042, +0.0220]; blocks +0.0079 / +0.0172 / +0.0139 (2 of 3) | +0.0215 [+0.0132, +0.0303]; 97.5% [+0.0121, +0.0315]; blocks +0.0222 / +0.0198 / +0.0225 (3 of 3) |
| C1, EM | +0.0456 [+0.0338, +0.0576] | +0.0484 [+0.0364, +0.0607] |
| C2, EM | +0.0107 [+0.0029, +0.0187] | +0.0182 [+0.0102, +0.0269] |
| C1, trigger macro F1 | +0.1468 [+0.1088, +0.1856] | +0.1563 [+0.1160, +0.1968] |
| C2, trigger macro F1 | +0.0441 [+0.0115, +0.0782] | +0.0655 [+0.0293, +0.1035] |

- **Official scorer** (sensitivity), C1 per block: cohort 2 +0.0441, +0.0495, +0.0500; cohort 3 +0.0558,
  +0.0528, +0.0478; every interval excludes zero.
- **Execution variation** is small: the block-level C1 estimates span 0.006 (cohort 2) and 0.007 (cohort 3).
- **Per dataset** (exploratory, block-averaged C1): cohort 2 HotpotQA +0.0177 [+0.0058, +0.0305], 2Wiki
  +0.1108 [+0.0830, +0.1396], MuSiQue +0.0160 [−0.0022, +0.0350]; cohort 3 HotpotQA +0.0097 [−0.0012,
  +0.0215], 2Wiki +0.1316 [+0.1030, +0.1620], MuSiQue +0.0167 [−0.0029, +0.0369]. The gain is concentrated in
  2WikiMultihopQA; the HotpotQA and MuSiQue intervals include zero in at least one cohort.
- **Trigger outcomes** (block 1 of each cohort, exact / partial / zero / abstained): cohort 2 LER 162/37/21/276,
  Append two 99/29/16/352, Title only 154/29/13/300; cohort 3 LER 180/33/20/260, Append two 101/22/19/351,
  Title only 150/27/20/296. Other blocks are within a few counts.
- **Resources, repair stage per trigger (block averages):** reader tokens, cohort 2: LER 2,736, Append two
  2,995, Title only 2,825; cohort 3: LER 2,672, Append two 2,986, Title only 2,795. Generation calls per block:
  LER 761–782, Append two 842–852, Title only 792–809. Summed request latency was lowest for LER in every
  block. LER additionally spends 5,225 / 5,424 cross-encoder pairs per block; the controls spend none.
- **Together with cohort 1** (exploratory execution, 8 October): C1 +0.0453 [+0.0338, +0.0572]. The three
  cohorts give +0.0453, +0.0482, +0.0527; the relative gains over Append two are 7.8%, 8.5% and 9.0%.

## 3. What this means for the manuscript
- **The headline may stand, with the right label.** The matched-budget selection contrast is now a
  pre-registered confirmation on two further frozen cohorts, with three execution blocks each, and it
  replicated in both. State it as "exploratory on cohort 1, confirmed on cohorts 2 and 3", never as the
  protocol-primary contrast of the cohort-1 execution (that was Append four, as the text already says).
- **Report absolute differences with intervals** in the abstract, contribution 3 and the conclusion. If a
  relative figure is kept, give all three cohorts (7.8%, 8.5%, 9.0%) or the range, not "7.82%" alone.
- **Conditioned scoring versus the title-only control:** LER exceeds Title only in both cohorts, with
  Bonferroni-adjusted intervals excluding zero (+0.0130 and +0.0215). Write this as a measured gain at the cost
  of cross-encoder scoring; do not write "empirically necessary".
- **Whole-pool re-reading remains more accurate than LER** (unchanged). The selection result concerns the
  equal-budget and title-only controls only.
- **Keep every rule of the earlier handover:** no tie or equivalence wording; exposed cohorts are supplementary
  executions, not an untouched test; blocks are not independent samples; version labels unchanged; the THOR
  caveat kept.

## 4. Edits
1. **§VI "Targeted selection under a matched budget"** (your `sec:res-expansion`): after the cohort-1 paragraph, add
   one paragraph: the confirmation design (two cohorts, three blocks, same reader, pre-registered), C1 and C2
   with the block-averaged intervals, the block ranges, and the per-dataset concentration in 2Wiki.
2. **Table** `tab:conditional-expansion`: keep it for cohort 1 and add a second table (or three columns) with the
   cohort-2 and cohort-3 block-averaged F1/EM for the three arms and the two contrasts; four decimals.
3. **Abstract, contribution 3, conclusion:** rephrase the selection claim as replicated on three cohorts, with the
   absolute gains and intervals; drop "7.82%".
4. **Supplement S9:** add the protocol (arms, blocks, counterbalancing, budget 8,901 invocations / 14,534 requests
   used), the per-block table, execution variation, official-scorer sensitivity, resources, and the
   per-dataset contrasts labelled exploratory.
5. **Threats to validity:** one sentence that the confirmation used already-exposed cohorts and one reader
   family.

## 5. Also in this package: dataset statistics (your request of 16 October)
`dataset_statistics/dataset_summary.csv`, `per_question_statistics.csv`, `metadata.json`. Means / sample SD over
1,500 questions: HotpotQA query 20.26 / 7.01 tokens, full pool 1,388.9 / 371.1, supporting passages 2.00 / 0.00;
2WikiMultihopQA 16.78 / 4.33, 968.8 / 420.2, 2.44 / 0.83; MuSiQue 21.80 / 7.42, 2,452.0 / 556.3, 2.70 / 0.75.
Tokenizer: the reader's own GGUF vocabulary (byte-fallback BPE, 262,144 pieces), validated against the server's
recorded token counts (exact up to the constant 16-token chat wrapper on 400 of 400 requests). Cohorts: 500
unique questions per file, no overlap.

Do not commit to the repository; the author will update it after reviewing your revision.
