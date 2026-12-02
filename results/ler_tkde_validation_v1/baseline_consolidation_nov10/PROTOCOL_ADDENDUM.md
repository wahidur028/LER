# Consolidated adapted-baseline comparison (300 questions): ICR-Q addendum

**Status.** Written 2026-11-10, before this run. The ICR-Q run is a post-hoc addition outside the frozen protocol of
`addexp_v1_oct28/PROTOCOL.md`.

## Why a new run

The existing ICR-Q records come from Study 1/2 (cohort 102, 3 executions). They cannot serve the matched-selector
comparison against the fresh LER reference (`addexp_v1_oct28/runs/study3`, F1 0.6262):
- They reused the initial answers from 2026-10-02 (`AV2_AV3/cohort102`). Those differ from the fresh reference's initial answers on 25 of the 300 questions, even though the prompts are byte-identical.
- Their trigger set differs: 90 triggers against 89, with 85 shared.

## Design

| Item | Setting |
|---|---|
| Frozen inputs | For execution e = 1, 2, 3: `addexp_v1_oct28/runs/study3/exec{e}/ler_backbone`, the fresh reference's initial answers, E0, pools and trigger decisions. The 89 triggers are identical across the three executions. Initial reading is not repeated. |
| Arm | `S_ICR_Q` only (k = 2, question-only ICR attention ranking over pool \ E0), via `addexp_v1_oct28/code/selection_runner.py`, unchanged. |
| Model | ICR model `models/hf/gemma-4-E4B-it@ee0ef602`. |
| Repair reader | `GroundedReader`: 1,800-character clip, retry on, P1 admission. |
| Serving | Ollama `gemma4:latest`, digest c6eb396d, temperature 0, top-p 1, top-k 1, seed 42, 32,768-token context, one request at a time. |
| Executions | 3, run sequentially (e = 1, 2, 3) in the same Ollama server process that served the fresh reference: PID 15168, started 2026-10-28. |
| Outputs | Only under `baseline_consolidation_nov10/runs/icr_q/exec{e}/`. No existing record is modified. |
| Questions without a trigger | Keep the fresh reference's initial answer. |

**Departure from Study 1/2.** That study interleaved five arms per trigger in a rotated order, whereas this run reads `S_ICR_Q` alone, as the fresh LER repair was run.

## Analysis

The analysis is fixed now, before any result.

**Scope.** Every method is scored on all 300 questions with the same references and the same project EM/F1 scorer:
variant B, which adds the 2WikiMultihopQA aliases.

**Comparisons.** For each method, the paired difference against the single fresh LER reference is computed as follows:
- Each question's score is averaged over that method's executions.
- A stratified paired bootstrap (by dataset) gives the 95% confidence interval.

**Family.** This is a retrospective family covering IRCoT, Adaptive-RAG-style, Search-o1, THOR, Iter-RetGen (T = 1, 2, 3) and ICR-Q. The number of contrasts is reported with the table.
