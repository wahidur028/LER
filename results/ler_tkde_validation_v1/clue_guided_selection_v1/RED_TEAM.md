# Red-team of the reasoning-guided LER plan (2026-11-27)

**Data:** saved outputs only, no new model runs. The 900-question adapted-baseline study, restricted to its 266 LER
triggers. Sources:
- LER: `AV2_AV3/cohort10x/repair.jsonl`;
- Iter-RetGen (IRG): `adapted_baselines_900_v1/runs/c10x/iterretgen` and `addexp_v1_oct28/runs/study3/exec1/iterretgen`;
- gold: GoldV2 groups.

Script: `scratchpad/irg_vs_ler.py`. **These are test-set diagnostics. Nothing here may be tuned on; every design
decision must be confirmed on dev.**

## Loop
| # | Claim attacked | Evidence | Verdict |
|---|---|---|---|
| 1 | IRG beats LER because its draft-guided search finds missing evidence | Full support on the 266: **LER E0+2 = 195, IRG T2 = 187**, IRG T1 = 114 | False. Draft-guided search lifts IRG to about LER's level, not above it. |
| 2 | The draft search is at least complementary | Only LER supported: 34. Only IRG supported: 26 (21 MuSiQue). Of IRG's +17 exact: +13 on its 26, +8 on the 161 both-supported (with +42 wrong), −7 on LER's 34, +3 elsewhere. | Partly true |
| 3 | Reasoning-guided search adds evidence that more passages would not | Of the 71 LER-unsupported: LER k=4 → 22, **k=6 → 38**, LER top 2 + IRG top 5 (similar budget) → 39 | **False at equal budget.** The cheap lever is a larger, adaptive k; it needs no reasoning text and no extraction (this also meets the "no hard rules" requirement). |
| 4 | More evidence converts to answers | Both supported (161): LER answers 91 (70 exact). **70 abstain with support visible.** The v2 ablation shows the zero-F1 rate does not rise at k=4. | Evidence alone is not enough. The biggest remaining lever is the reader, which is **DCR's line, not LER's**. |
| 5 | "Beat IRG T2 F1" is the right target | IRG answers 100% (123 wrong vs LER's 15). Its F1 includes partial credit for guesses. | Wrong target. Use exact answers, wrong answers and the error-penalty utility; report F1 secondary. |
| 6 | Hard-to-reach MuSiQue chains | "Neither" = 45 (43 MuSiQue). k=6 recovers 23. | Deep chains need a bigger budget, or hop-by-hop chaining (FLAN clues, P1). |
| 7 | The plan is rule-free | Rules remain in the FLAN JSON repair parser, P1's two clue filters and LER's lexical admission check | Reasoning-text extraction is dropped entirely. Replace the clue filters with learned weights. Keep the published admission check for comparability; a learned NLI verifier is optional. |
| 8 | The evidence is trustworthy | Test-set diagnosis; the IRG runs come from different sessions than LER | Replicate on dev, and run all arms in one session before any claim |

## Solid solution: LER-A (adaptive evidence budget), integrated with DCR
1. **Keep LER's selector and ranking.** They are as good as IRG's draft-guided search: 195 vs 187.
2. **Replace the fixed k=2 with a calibrated, adaptive budget k ∈ [1, 6]:**
   - p(d) = calibrated probability that d is a needed passage;
   - stop when the next passage is unlikely to be needed, or when the evidence is likely complete;
   - scores come from LER's query plus FLAN clue queries as weighted sources (P1), with learned weights and no
     hand-set rules.
3. **Read with the DCR commit read plus grounded admission.** This is the integration point with the DCR line; no new
   reasoning research here.
4. **Reasoning-guided search is dropped as a core part.** It stays an optional mixture source, only if dev shows a
   gain beyond adaptive k.

**Gates:**
- **Dev offline:** the adaptive curve must beat the fixed LER k = 1..6 line. P1 runs with k_max 4, so this needs a
  new pre-registered P1b with k_max 6.
- **Dev reader run (needs approval):** a 2 × 2 of {LER k=2, LER-A} × {LER reader, DCR read}.
- **Test:** the 900 set, then the 4,500, against LER, LER k=4 and IRG T2. Primary outcomes are exact answers, wrong
  answers and utility.
