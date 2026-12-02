# 300-question adapted-baseline reconciliation: record (2026-11-10)

**Scope.** Cohort 102 (`reports/experiments/e4_cohort`), 100 questions per dataset. Scoring uses variant-B references
(2Wiki aliases) and the project scorer. CIs come from a joint stratified paired bootstrap: 20,000 replicates, seed
20261002, Bonferroni over 8 contrasts.

**Files.**
- `code/consolidate.py`, 71/71 checks.
- Outputs: `outputs/TABLE.md`, `RESULTS.json`, `per_question.csv`.
- Post-hoc ICR run: `PROTOCOL_ADDENDUM.md`, `run_icr.sh`, `runs/icr_q/`.

**Status.** This table is now the cohort-2 **sensitivity analysis** for the 900-question extension in `../adapted_baselines_900_v1/`. That extension uses each method's earliest compatible execution, as the author decided on 2026-11-10.

## Table (LER − method; LER appears once; no Append-two row)

| Method | Exec. | F1 | EM | LER − method, F1 [95% CI] | Bonferroni CI | Tokens/q | Calls/q | Time s/q |
|---|---:|---:|---:|---|---|---:|---:|---:|
| LER (fresh) | 3 | 0.6262 | 0.5333 | — | — | 2,435 | 1.77 | 8.53 |
| IRCoT | 1 | 0.5990 | 0.5100 | +0.0273 [−0.0038, +0.0591] | [−0.0161, +0.0710] | 4,590 | 3.80 | 17.17 |
| Adaptive-RAG-style | 1 | 0.5781 | 0.4867 | +0.0481 [+0.0173, +0.0802] | [+0.0062, +0.0921] | 3,970 | 3.87 | 16.34 |
| Search-o1 | 1 | 0.6211 | 0.4867 | +0.0051 [−0.0412, +0.0517] | [−0.0604, +0.0697] | 7,829 | 5.31 | 8.42 |
| THOR | 1 | 0.5492 | 0.4567 | +0.0771 [+0.0284, +0.1267] | [+0.0077, +0.1468] | 39,957 | 31.02 | 153.68 |
| Iter-RetGen T = 1 | 3 | 0.5822 | 0.4767 | +0.0440 [−0.0004, +0.0886] | [−0.0168, +0.1068] | 3,428 | 1.00 | 4.81 |
| Iter-RetGen T = 2 | 3 | 0.6728 | 0.5767 | −0.0466 [−0.0889, −0.0045] | [−0.1054, +0.0111] | 6,752 | 2.00 | 9.42 |
| Iter-RetGen T = 3 | 3 | 0.6426 | 0.5433 | −0.0164 [−0.0562, +0.0235] | [−0.0733, +0.0386] | 10,091 | 3.00 | 14.15 |
| ICR-Q | 3 | 0.5903 | 0.5011 | +0.0359 [+0.0114, +0.0620] | [+0.0020, +0.0733] | 2,501 | 1.80 | 8.74 |

**Row definitions.**
- **Tokens:** Ollama prompt + output tokens over all LLM requests, including the initial reading.
- **Time:** summed request latency plus cross-encoder or selector compute. It is not a measured wall clock.
- **ICR-Q:** its attention forward passes are not LLM tokens and are excluded from the token column.

## What was reused, rescored or rerun

| Item | Action | Source |
|---|---|---|
| LER (fresh) | reused, rescored | `addexp_v1_oct28/runs/study3/exec{1,2,3}`. The answers are identical across executions on 300/300. |
| IRCoT, Adaptive-RAG-style, Search-o1, THOR | reused, rescored | `FULL_V2/e4/*`, one execution each, 2026-10-04 to 10-07. Recorded variant-B scores reproduce exactly. |
| Iter-RetGen T = 1/2/3 | reused, rescored | `study3/exec{1,2,3}/iterretgen`, with cumulative endpoints. |
| ICR-Q | **rerun** (GPU, 3 × 16 min) | The existing Study 1/2 ICR records reused the 2 October initial answers, which differ from the fresh reference on 25/300 even though the prompts are byte-identical. They also have 90 triggers against 89, with 85 shared. The rerun uses the fresh 89 frozen triggers. |

## Verified facts

**The fresh pipeline is the manuscript's LER.** Checked on real runs:
- `uniform_v2_runner` K = 4 equals `ler_v2_runner`'s backbone: E0, cross-encoder scores and first prompts on 1,500 questions.
- `arms_v2_runner` LER_k2 equals `ler_v2_runner` LER_MATCHED: added passages, rankings and first prompts on 2,431 trigger pairs.
- The runner change `fd32d133` → `e72fa2b4` adds only timing fields and a new arm.

**Why the archived (2026-10-04) and fresh LER results differ.**
- All 522 aligned requests have byte-identical prompts (checked independently), but 106 outputs differ. The result is 31 different final answers, 91 vs 89 triggers, and F1 0.6104 vs 0.6262.
- The divergence is between two Ollama server processes. The 4 October server configuration was not logged, so the cause is **not established**. It is not attributed to randomness, and no execution averaging is applied.

## Caveats

- **Different serving sessions.** The four October baselines, the fresh LER and Iter-RetGen (29–31 October) and ICR-Q (10 November) ran in different sessions. LER's own drift between sessions is 0.0158 F1.
- **Search-o1 ran with thinking off,** as pre-registered after the thinking-on gate failed. Its output tokens therefore exclude hidden reasoning, while the other methods' tokens include it.
- **The cohort-2 sample is not random.** It is `head -100` of sorted-ID cohort files: all MuSiQue questions are 2-hop, and the selection is independent of method outcomes.
