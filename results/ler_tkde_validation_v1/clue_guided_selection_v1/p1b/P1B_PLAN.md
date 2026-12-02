# P1b: LER-A, an adaptive evidence budget (1–6) with a learned probability. Offline dev test in two settings.

**Status:** frozen before running, and before any P1 result was seen (2026-11-27).

**Approved by the author (2026-11-27):**
- DCR is excluded.
- Budget of 1–6 passages; each candidate's probability comes from LER's query plus the FLAN clue queries, with
  weights learned on dev; selection stops when the next passage is unlikely to help.
- Test both always-on and local repair.

**Scope:** dev only, no reader, no Ollama, no test question.

## 1. System (code: `tkde_validation/clue_guided_selection_v1/pa_learned.py`)
**LER is unchanged:**
- q₀ = `ler_query(question, current E0)`;
- candidate order: (linked to the current evidence first, then −score, then pool index).

**Clues (models only; no hand-written extraction or filter):**
- FLAN v3 decomposes the question into hops.
- The base FLAN-T5-large answers each (hop, evidence passage) pair, as in smoke V-A.
- Every answer except the model's own "unanswerable" output is a clue c_j, with confidence π_j (exp of the mean token
  log-probability).
- The P1 rules (confidence floor, question-copy filter) are **removed**. Their information enters as learned features.

**Learned probability that candidate d is a needed passage.** p(d) = σ(θ·φ(d)), where φ(d) has 7 features:
1. CE(q₀, d);
2. Σⱼ πⱼ·σ(CE(q₀ + cⱼ, d)) / (1 + Σⱼ πⱼ);
3. maxⱼ πⱼ·σ(CE(q₀ + cⱼ, d));
4. the same as feature 2 with each πⱼ multiplied by the clue's novelty (the share of its tokens absent from the
   question);
5. linked(d), a 0/1 flag;
6. log(1 + number of clues);
7. step index t.

**Fitting θ:** L2-regularized logistic regression (C = 1, standardized features), fitted on training folds only.
- Label: d lies in a gold group not covered by the current evidence.
- Training rows: the first-step candidates relative to E0.

**Adaptive loop:**
- Each step: re-read clues from the current evidence, recompute φ, order by LER's key with p(d) as the score.
- Always add the first passage (k_min = 1).
- Then add while p(top) ≥ τ, up to k_max = 6.

## 2. Populations (seeds 43/44 dev300; pools from `data/benchmarks/full_validation`; E0 = the v2 cross-encoder top 4)
| Setting | Questions | Meaning |
|---|---|---|
| **Local repair** | The 563 unique dev triggers (`trigger_manifest_seed43_44.jsonl`) | Selection runs only after a NOT_FOUND (proxy triggers from the archived backbone; disclosed) |
| **Always-on** | All 1,738 unique dev questions (`strong_baselines_verified_full300` rows) | Selection runs for every question |

Each setting is fitted and evaluated separately: 5-fold cross-validation by question, stratified by dataset, seed
20261127.

## 3. Arms (all evaluated out of fold)
| Arm | Definition |
|---|---|
| LER k = 1..6 | Current LER with a fixed budget; this defines the fixed-k line |
| LER-A full | Learned p with all features |
| LER-A LER-only | Features 1, 5 and 7 only (ablation: is FLAN needed?) |
| Fixed-2 learned | One-shot top 2 by p (clues from E0) |

**Operating points for τ.** τ is chosen on the training folds from {0.02, 0.04, …, 0.98}:
- **OP4:** the smallest average k whose training full support ≥ LER k=4;
- **OP6:** the same against LER k=6;
- if no τ qualifies, the τ with the highest support.

The out-of-fold frontier over all τ values is also reported.

## 4. Metrics
- **Selection:**
  - full support (every gold group in the evidence);
  - recall of missing groups;
  - precision of the added passages;
  - average k and its distribution.
- **Always-on only:** average k on questions whose E0 is already complete (waste) and on incomplete ones.
- **Breakdowns:** by dataset.
- **Cost:**
  - cross-encoder pairs and FLAN prompts per question;
  - estimated inline seconds.
- **Bootstrap:** paired, stratified by dataset, 20,000 replicates, numpy seed 20261002. Each replicate recomputes the
  interpolated fixed-k line at that replicate's average k.

## 5. Gate (per setting)
- **G1, non-inferior at lower cost.** Both must hold:
  - OP4 support ≥ LER k=4 − 0.010 with average k ≤ 3.0;
  - OP6 support ≥ LER k=6 − 0.010 with average k ≤ 4.5.
- **G2, above the line.** Support minus the fixed-k line at the arm's own average k is > 0, with the 95% interval
  excluding 0, for OP4 or OP6.
- **G3, is FLAN needed?** At the same operating rule, LER-A full minus LER-A LER-only has support > 0 with the
  interval excluding 0, or equal support at a lower average k.
- **PASS for a setting = G1 and G2.** G3 decides whether FLAN stays; if not, the simpler LER-only adaptive version is
  carried forward.

**Always-on vs local repair:** compared here at the evidence level only. The answer-level comparison needs a reader
run (P2, separate approval).
