# Clue-guided selection: smoke test results (2026-11-27)

**Run:**
- Plan: `SMOKE_PLAN.md`, written before running.
- Script: `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/clue_guided_selection_v1/smoke_clues.py` (sha dfac2b3a…).
- Outputs: `smoke_rows.jsonl` (per question) and `smoke_summary.json`.
- Scope and cost:
  - 20 dev questions (8 MuSiQue, 6 2Wiki, 6 HotpotQA), drawn from 375 eligible dev triggers;
  - no reader, no Ollama, no test data;
  - 0 overlaps with the FLAN training data;
  - 308 s of wall time, 9.5 GB peak GPU.

**Not evidence:** 20 questions is a feasibility look only.

## Results
| Check | Result |
|---|---|
| FLAN v3 decomposition parses (training prompt / old array prompt) | 20/20 and 20/20. Every parse uses `flat_kv_repair`, because the T5 vocabulary has no `{` `}`. **The prompt mismatch caused no failures here.** |
| FLAN v3 units name a gold bridge from memory | 0/20 (no leak seen) |
| Decomposition quality | Often too short: 1–2 steps for 3- and 4-hop MuSiQue, and some duplicate steps. For 2Wiki comparison questions there is no step unit, so the whole question becomes the step. |
| **Clue found (V-A: step query only)** | 17/20 |
| **Clue matches a gold bridge or a missing gold title (V-A)** | **12/20** (bridge 11, title 9) |
| Same (V-B: main question + step) | 9/20 |
| Title equals clue (directed link), V-A | Right passage in 4 questions, wrong passage once |
| Full gold support at k=2: LER / clue order V-A / V-B | **13 / 13 / 14** |
| Added time per question | Decomposition 4.17 s (4 beams, fp32), clue extraction 0.39 s, clue cross-encoder 0.51 s |

## What it shows
1. **Zero-shot clue extraction works more often than not.** V-A meets the pre-written "promising" rule (at least half).
   Correct examples: Pedro Leopoldo, Titian, Bombardier Aerospace, Hans Schweikart, Lee Hazlewood, Rajesh Roshan,
   Da Nang.
2. **The clue order alone does not beat LER (13 vs 13).**
   - It **fixes deep misses**:
     - Gozzi Altarpiece: rank 6 → 1;
     - Learjet 60: rank 10 → 2;
     - John Phan (V-B): rank 9 → 2;
     - the 1920s president (V-B): rank 8 → 1.
   - It **breaks easy cases**:
     - The Hole: rank 1 → 4;
     - Volvo V50, from the clue "1950": rank 1 → 5;
     - Countess (V-B): rank 1 → 6.
   - **Conclusion:** the clue score must be **combined** with the LER score, as in the design (§2.4), not replace it.
3. **Bad clues seen.** These are hypotheses for P1, not tuned rules.
   - **Copies of the question's own entities** (The Hole, Life As It Comes): they add no information.
   - **Low-confidence guesses** ("1950" 0.79, "1974 sequel" 0.79).
   - **Confident hallucinations** ("Titanic" 0.99; Minneapolis and Boston next to the correct Phoenix).
   - **Possible filters:** "the clue is not in the question" and a confidence floor.
   - **Comparison questions:** LER already ranks the needed passages 1st–2nd, so these could keep LER.
4. **Latency.** Decomposition is too slow to run inline (4.2 s). It reads only the question, so it must either run in
   parallel with the first read or switch to greedy decoding in bf16. The inline part (clues plus cross-encoder) is
   about 0.9 s.

## Next step (needs approval): P1 offline gate
- **Data:** all dev triggers with gold missing from E0 (375, seeds 43/44). Still no reader.
- **Scorer:** the combined scorer (LER score + clue cross-encoder + directed link, with weights fitted by
  cross-validation within dev), the filters above, and the dynamic-k curve.
- **Pass rule (from DESIGN_REVIEW.md, G1):** full support at k=2 must improve by at least 3 points over LER, with the
  95% interval excluding 0.
