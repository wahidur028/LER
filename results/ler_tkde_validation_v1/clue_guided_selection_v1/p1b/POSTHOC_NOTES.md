# P1b post-hoc notes (2026-11-27). NOT part of the frozen gate.

**Frozen gate (RESULTS.md): FAIL in both settings.**
- G1 is false and G2 is false.
- G3 is "True" in local repair, but only nominally.
  - OP6: full − LER-only support is −0.0018 [−0.0124, +0.0089], at 0.13 fewer passages.
  - OP4: full − LER-only support is +0.0124 [+0.0000, +0.0266], at 0.14 more passages.
- G3 is false in always-on: full − LER-only support is −0.0213 [−0.0316, −0.0115]. The FLAN features hurt.

## Why the learned probability cannot stop early

**1. One pooled logistic regression is asked two different questions:**
- (a) is the current evidence already complete?
- (b) which candidate is the missing one?

**Always-on fits.** Seventy percent of the training questions have a complete E0, so every candidate in them is
labeled 0. The weight on LER's own score CE(q0, d) collapses as a result:
- full model, per fold: +.014, −.053, −.095, −.086, −.047;
- LER-only, per fold: +.054, +.025, −.005, +.012, +.019.

**Consequences:**
- The FLAN features then reorder candidates, and support drops.
- Average k on complete-E0 questions is 5.92, against 5.95 on incomplete ones. The features cannot see
  completeness.

**2. The learned score is used for ordering, so it can override LER's ranking.**
- One always-on LER-only fold has a negative CE weight. In that fold, LER's order is reversed within each linked
  group.
- This conflicts with the author's rule "we will not remove the ranking method".
- A cleaner design keeps LER's order fixed and uses p only to decide when to stop.

## Exploratory: out-of-fold τ frontier (τ picked by looking at evaluation data; no CI; hypothesis only)

| Setting | Arm | τ | Avg k | Support | Fixed-k line at that k | Δ | LER k=2 |
|---|---|---|---|---|---|---|---|
| Local repair | LER-only | 0.34 | 1.36 | 0.7158 | 0.674 | +0.042 | 0.7442 |
| Local repair | Full | 0.32 | 1.38 | 0.7123 | 0.676 | +0.036 | 0.7442 |
| Always-on | LER-only | 0.32 | 1.25 | 0.8608 | 0.840 | +0.020 | 0.8763 |
| Always-on | Full | 0.28 | 1.24 | 0.8498 | 0.840 | +0.010 | 0.8763 |

**Reading:**
- The stop signal carries some information about whether to stop at 1 passage or go to 2.
- Every such point is still below fixed LER k=2.
- The LER-only version is at least as good as the full version, so FLAN adds nothing.
- At the pre-registered operating points (match LER k=4 or k=6), adaptivity saves nothing.
