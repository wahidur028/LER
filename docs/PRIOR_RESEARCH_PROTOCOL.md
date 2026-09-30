# Frozen Research Protocol

## 1. Primary research question

When a frozen BGE-M3 hybrid-rerank multi-hop QA system returns the explicit sentinel `NOT_FOUND`, can a bounded RECOVER evidence-repair branch recover more correct answers than compute-matched retry, reranking, and query-rewrite alternatives, while preserving every non-abstaining backbone answer?

The method is a conditional fallback. RECOVER is not evaluated as an always-on replacement in the primary claim.

## 2. Primary hypotheses

### H1 — conditional value

On a question-disjoint final cohort, the conditional hybrid has a positive paired macro-F1 difference over the frozen backbone:

```text
Delta_F1 = mean_i(F1(hybrid_i) - F1(backbone_i)) > 0
```

The 95% stratified question-bootstrap confidence interval must exclude zero.

### H2 — recovery mechanism

On the frozen backbone-trigger subset, CURRENT_RECOVER has a positive paired difference over the strongest predeclared compute-matched control. The comparison is not allowed to use an unconstrained 230-call RECOVER run against a 0–2-call control.

### H3 — preservation

For every non-triggered question:

```text
final_answer == backbone_answer
```

The observed count of changed normal answers must be exactly zero.

### H4 — conditional cost

If `p_NF` is the backbone abstention rate, the expected recovery work of the conditional system is:

```text
E[recovery work | conditional] = p_NF * recovery work per trigger
```

The report must compare this with always-on RECOVER and give both measured wall-clock and primitive call counts.

## 3. Frozen systems

### Backbone

```text
BGE-M3 hybrid sparse+dense retrieval
  -> BGE reranker
  -> fixed AnswerAgent and prompt
  -> exact NOT_FOUND parser
```

### Proposed conditional hybrid

```text
run backbone
if normalized backbone answer is not exactly NOT_FOUND:
    return backbone answer unchanged
else:
    run the frozen CURRENT_RECOVER procedure
    return its ordinary answer, or retain NOT_FOUND
```

No confidence threshold, answer score, dataset name, gold label, gold evidence, or post-prediction score may route a question.

## 4. Trigger definition

The active trigger is deliberately strict:

```python
str(answer).strip().upper() == "NOT_FOUND"
```

If the production parser has a canonical normalization step, that exact canonical step must be versioned and hashed. Broad phrases such as “insufficient evidence” are not silently added to the active trigger.

## 5. Required arms on the same triggered questions

For each frozen trigger question, collect the following arms:

| Arm | Evidence action | Purpose |
|---|---|---|
| `same_evidence_retry` | unchanged BGE evidence; repeat the answer request | tests answer nondeterminism and retry benefit |
| `bge_evidence_learned_context` | unchanged BGE documents; learned-completed context | isolates context construction |
| `larger_bge_pool` | larger BGE candidate pool and same reranker | tests ordinary retrieval expansion |
| `query_rewrite_bge` | deterministic support-unit query decomposition followed by BGE | tests simple query reformulation |
| `current_recover` | frozen RECOVER search and recovery context | proposed recovery arm |

The primary mechanism comparison must add at least one budget-matched RECOVER curve. The historical 230.7-call result is a feasibility diagnostic, not a fair cost comparison.

## 6. Budget-matched experiment

The pilot result should be used only to define a predeclared budget grid. A practical grid is:

```text
2, 8, 32, 128, and 256 retrieval calls per trigger
```

If a different grid is chosen, record it before running the final cohort. For each budget:

1. cap every arm at the same retrieval-call budget or an explicitly justified normalized cost;
2. cap generation calls and maximum input tokens;
3. record actual wall-clock latency, retrieval calls, generation calls, input/output tokens if available, and GPU/CPU identity;
4. stop the branch and retain `NOT_FOUND` when the cap is exhausted;
5. do not make answer calls for every unselected candidate evidence state.

Because retrieval-call types have different costs, report both a primitive-call analysis and a measured-latency analysis. The main conclusion should survive both or be described as budget-dependent.

## 7. Evidence/context factorization

On the trigger subset, run a predeclared 2 × 2 factorial comparison:

| | Backbone context | Learned-completed context |
|---|---:|---:|
| BGE evidence | BGE + backbone context | BGE + learned context |
| RECOVER evidence | RECOVER + backbone-format context | RECOVER + current context |

Use the same frozen AnswerAgent, decoding settings, and output parser. The analysis estimates whether gains are associated with changing evidence, changing context construction, or their interaction.

## 8. Recoverability labels used only after prediction

After all predictions are stored, use gold support annotations to classify each trigger:

1. `candidate_missing`: a required support document was not in the legal candidate pool;
2. `candidate_available_dropped`: required support existed in the pool but was not selected by BGE;
3. `selected_support_generator_abstention`: required support was selected but the answerer returned `NOT_FOUND`;
4. `recovered_exact`: recovery answer exactly matches the normalized reference;
5. `recovered_partial`: non-zero partial overlap but not exact;
6. `recovered_zero`: generated answer receives zero benchmark F1.

These labels are for diagnosis, not runtime routing. Gold must never be present in the input to retrieval, RECOVER, or AnswerAgent.

## 9. Component ablations

Run one-at-a-time ablations only after the budget-matched primary comparison is frozen:

- no support-unit guidance;
- no linked-entity candidate expansion;
- no connectivity bonus;
- no hop-aware trajectory score;
- no post-beam LLM repair;
- no minimal evidence edit, replaced by the strongest simple baseline.

Use the same triggers, same budget, same answer model, and same metrics. Do not tune a new variant on the final cohort.

## 10. Metrics

### End-to-end quality

- macro F1 and exact match, averaged per dataset and with equal dataset weighting;
- per-question paired deltas;
- exact rescue count from backbone `NOT_FOUND`;
- partial rescue count;
- remaining abstention rate;
- exact-match rate among returned outputs.

### Reliability

- normal-backbone answers changed;
- incorrect non-abstaining assertions on the trigger subset;
- independently judged answer correctness and evidence support on a blinded sample;
- abstention preservation under missing-hop and contradiction interventions.

### Retrieval and mechanism

- support recall and exact support-set rate;
- candidate-pool availability;
- candidate survival through beam/final selection;
- evidence-set size and token count;
- evidence/context factorial effects.

### Cost

- retrieval calls;
- generation calls;
- input/output tokens;
- wall-clock latency;
- recovery invocation rate;
- expected cost per 900 or 1,000 questions;
- correct recovery answers per 1,000 additional retrieval calls or GPU-seconds.

## 11. Statistical analysis

Use paired, question-level comparisons. The primary confidence interval is a stratified bootstrap over question IDs, resampling within each dataset and giving each dataset equal macro weight. Use at least 20,000 replicates and record the seed. For several control comparisons, use Holm correction or explicitly label the contrasts exploratory.

Do not use the same development cohort to tune a threshold and then report it as a final confirmatory result. The final cohort must be question-disjoint from all previous development, verifier, selector, oracle, control, and answer-event work.

## 12. Final acceptance rules

The project may make the strong claim only if all of the following pass on untouched data:

1. conditional hybrid `Delta_F1 > 0` with a 95% CI excluding zero;
2. positive exact-rescue count and improved coverage;
3. zero changed normal backbone answers;
4. positive difference over the strongest budget-matched control, or an honest statement that the gain is only a larger-budget effect;
5. no unacceptable per-dataset regression under a predeclared margin;
6. cost and latency are fully reported;
7. independent correctness/evidence audit does not show that gains are mostly unsupported assertions.

If only the first three pass, use the narrower statement “conditional fallback is feasible on this evaluation.” If H2 fails, do not claim that RECOVER’s structured mechanism is responsible. If the untouched test is not run, call every result development or retrospective.

## 13. Required result labels

Every run must declare one of:

```text
RETROSPECTIVE_REPRODUCTION
DEVELOPMENT_DIAGNOSTIC
READY_FOR_CONFIRMATORY_EVALUATION
CONFIRMATORY_RESULT
CLAIM_REJECTED_OR_NARROWED
```

The current project is `DEVELOPMENT_DIAGNOSTIC`; it is not yet a confirmatory result.
