# P1: probabilistic adaptive LER selection (PA-LER), offline dev gate. Plan frozen before running (2026-11-27)

**Approved by the author** ("we have to build a probabilistic and adaptive system", 2026-11-27, after the smoke test).

**Scope:**
- Dev only, no reader, no Ollama, no test-cohort question.
- Gold labels are used only to score and to fit parameters, inside cross-validation.

## 1. System (code: `tkde_validation/clue_guided_selection_v1/pa_core.py`)
LER is kept unchanged. q₀ = `ler_query(question, E0)` (220-character snippets); the order is (linked first, −score,
pool index). PA-LER changes only the score.

1. **Decomposition.** FLAN v3 (`models/recover_su_flan_t5_large_qwen30b_train1000_v3`), training prompt, 4 beams.
   - The hops are the relation_step and bridge_requirement units, at most 3. If there are none, the question is the
     only hop.
2. **Clues.** The base FLAN-T5-large reads (hop, passage) pairs with the smoke V-A prompt (greedy decoding).
   - Each answer is a clue c with confidence π = exp(mean token log-probability).
   - Dropped: null answers, clues contained in the question, and clues with π < floor.
   - Duplicates (same normalized text) keep the maximum π. At most 6 clues are kept, by π.
3. **Probabilistic augmentation.**
   - Weights: P(no clue) = π₀ / Z and P(c_j) = π_j / Z, with Z = π₀ + Σπ_j.
   - Query for each clue: q_j = q₀ + "\nClue: " + c_j.
   - Score: **S(d) = P(no clue)·σ(CE(q₀, d)) + Σ_j P(c_j)·σ(CE(q_j, d))**.
   - With no clues, S(d) = σ(CE(q₀, d)), whose order is identical to LER (verified on every trigger).
4. **Calibration.** p(d) = σ(a·logit S(d) + b) (Platt scaling).
   - Fitted on training folds over the candidates at the first step.
   - Label: d belongs to a gold group that E0 does not cover.
5. **Adaptive selection, one passage at a time.**
   - Each step:
     - recompute the clues from all current evidence (E0 plus the passages already added);
     - recompute S;
     - links are taken from the current evidence;
     - take the top candidate under the LER order.
   - Stop when k ≥ k_min and either:
     - **(R1)** p(top) < τ; or
     - **(R2)** R1, or every hop has a clue with π ≥ floor from the current evidence (chain complete).
   - Always stop at k_max = 4.
   - Variants: R1 and R2, each with k_min ∈ {1, 2}.

## 2. Data
- **Questions:** the unique (dataset, id) pairs in `LER/results/trigger_manifest_seed43_44.jsonl` (dev300 seeds 43/44
  triggers).
- **Pools and gold:** `data/benchmarks/full_validation`, with `score_v2.GoldV2` groups.
- **E0:** the v2 cross-encoder top 4.
- **Disclosed:**
  - the triggers come from the archived cascade backbone, so they are a proxy for v2 triggers;
  - the 20 smoke questions are included;
  - the clue filters were suggested by the smoke test.

## 3. Arms, evaluated out of fold (5-fold CV by question, stratified by dataset, seed 20261127)
| Arm | Definition |
|---|---|
| LER k = 1, 2, 3, 4 | The current method |
| LER-fullE0 k=2 | Control: q₀ uses the full E0 texts instead of 220 characters (no clues) |
| PA k=2 | One-shot: clues from E0 only, links from E0, top 2 |
| PA-adaptive R1/R2 × k_min 1/2 | §1.5 |

**Parameter fitting (training folds only):**
- **PA k=2:** (floor, π₀) chosen from floor ∈ {0.5, 0.7, 0.8, 0.9, 0.95} × π₀ ∈ {0.25, 0.5, 1, 2, 4}, to maximize
  full support at k=2. Ties go to the larger π₀, then the larger floor.
- **Adaptive:** uses the same (floor, π₀) and the Platt fit. τ ∈ {0.05, 0.10, …, 0.95} is the τ with the **smallest
  average k** whose training full support is ≥ LER k=4. If none qualifies, use the τ with the highest full support.

## 4. Metrics
- **Selection:**
  - **full support** (every gold group in E0 ∪ added), reported both on all questions and on those where E0 misses
    gold;
  - recall of the gold groups missing from E0;
  - precision of the added passages;
  - average k and its distribution.
- **Cost:**
  - cross-encoder pairs and FLAN generations per question;
  - estimated online time (decomposition, clue extraction and cross-encoder, measured in the feature step).
- **Breakdowns:** by dataset.
- **Bootstrap:** paired, resampling questions within dataset strata, 20,000 replicates, seed 20261002, pooled rate.

## 5. Gate G1 (from DESIGN_REVIEW.md §3.4). PASS needs all three:
1. PA k=2 − LER k=2 full support ≥ +3.0 points, with the 95% interval excluding 0.
2. Best adaptive variant: full support > the LER fixed-k line (linear between k=1..4) at its average k.
3. PA k=2 − LER-fullE0 k=2 > 0 (the gain is not just a longer query).

**Outcomes:**
- **PASS:** go to P2, a dev reader run, which needs approval.
- **FAIL:** report it as a negative result; no reader time is spent.
