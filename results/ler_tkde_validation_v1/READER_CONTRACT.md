# Reader contract (declared before the LER-v2 runs; 2026-10-02)

## Backbone reader — `AnswerAgent` (historical code, unchanged)

Receives the question context and the four selected passages. Depending on the question it issues one
prompt (candidate-span choice, yes/no, or free extractive) and at most one retry. Its final answer can be
`NOT_FOUND` for two different reasons, which the historical runs did not distinguish:

* the model itself output a refusal, or
* a post-processing guardrail converted the model's output into `NOT_FOUND` (non-yes/no output to a
  yes/no prompt; output not resolvable to a candidate span; empty after cleaning).

**Trigger definition (unchanged):** the backbone's *final* answer is exactly `NOT_FOUND`. In LER-v2
every raw model output is logged, so each trigger is classified post hoc as `raw_refusal` or
`postprocess_rejection`. The paper must call the trigger a *pipeline abstention*, not a model refusal.

## Repair reader — `GroundedReader` (historical code, unchanged)

### Policy P1 — permissive (historical behaviour; PRIMARY in all LER-v2 runs)

1. Prompt: question, answer-type hint, named options for comparison questions, and every passage
   rendered as `[i] <title>` + the first **1,800 characters** of its text. **No total document cap**
   in LER-v2 (historically 8; LER's m + k = 6 never reached it, so LER is unaffected).
2. The model is **asked** for a verbatim supporting quote and a short answer.
3. Parse; clean and canonicalise the answer with the backbone's own helpers.
4. If the answer is `NOT_FOUND`: **one retry** with a re-read instruction.
5. **Admission:** an answer is admitted when it is *grounded*, defined as any of
   * a yes/no answer (always grounded),
   * an answer equal to a named option of the question (grounded by construction),
   * an answer string occurring in the normalised text of the passed passages (**full, unclipped text**).
6. The quote is checked (`quote_found`) and **logged, but not used for admission.** The check runs on the
   passages joined by single spaces (title, then text), after normalization, and also accepts a match of
   the quote's first 60 characters; a quote that runs across two adjacent passages can therefore match.
   P2 below uses the same joined form, clipped to the rendered text.
7. No verification call.

What P1 does **not** establish: that the quote supports the answer, that the answer is entailed by the
evidence, or that a multi-hop chain was followed. Lexical presence of the answer string is necessary for a
span answer, not sufficient for correctness. 35.5% of historical admissions (221/622) were named-option
answers, for which the check carries no evidential content.

Historical facts this contract corrects in the manuscript: 74 of 622 admitted answers had
`quote_found = False`; the manuscript's sentence "admitted only if the quotation is found" describes a
policy that was never run.

### Policy P2 — strict-visible (LOGGED ONLY; retrospective filter, never used for admission)

Computed on the final P1 output: admit only if the quote is found in the **rendered (clipped)** text and
the answer is grounded in the rendered text (or is yes/no / a named option). Because it is applied to
completed P1 responses, a P2 estimate is a **retrospective filter**, not a simulation of a run whose prompts,
retries and admissions follow P2. It is reported as such.

## Identity (LER-v2)

Passages are addressed by `pid = <dataset>:<question_id>:<index>` plus the SHA-256 of their text; titles
are features only. E0 is carried as the backbone's exact passage objects; both repair arms assert that
E0 appears first with identical hashes.
