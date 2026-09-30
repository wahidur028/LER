# Literature Matrix: What Is Already Known and What RECOVER Must Demonstrate

The matrix is deliberately comparative. “Fallback trigger” means that the paper’s main method waits for a separate backbone to emit an explicit abstention/failure sentinel before starting recovery. “Non-interference” means that normal backbone answers are preserved by construction.

| Work | Main problem | Retrieval/adaptation mechanism | Explicit fallback trigger? | Multi-hop text QA? | Non-interference guarantee? | Relation to RECOVER |
|---|---|---|---:|---:|---:|---|
| RAG (Lewis et al., 2020) | Knowledge-intensive generation | Dense retrieval + generation | No | General QA | No | Foundation for the backbone |
| BeamDR (Zhao et al., 2021) | Multi-step evidence chains | Beam search in dense space | No | Yes | No | Closest early evidence-chain precedent |
| IRCoT (Trivedi et al., 2022) | Retrieval for multi-step reasoning | Interleaves CoT and retrieval | No | Yes | No | Supports state-conditioned retrieval |
| FLARE (Jiang et al., 2023) | Long-form generation | Retrieve on low-confidence future content | During generation | Not primarily | No | Selective retrieval precedent, different trigger |
| Self-RAG (Asai et al., 2023) | Factuality and retrieval control | Trained LM retrieves/reflects on demand | Internal reflection | Yes and broader | No | Adaptive retrieval, different model regime |
| Adaptive-RAG (Jeong et al., 2024) | Efficiency across query complexity | Classifier chooses retrieval depth | Before backbone failure | Yes | No | Cost-aware routing precedent |
| ReCoVERR (Srinivasan et al., 2024) | Unnecessary VLM abstention | Ask related questions for more visual evidence | Low-confidence abstention | Vision-language | Partly intended | Closest post-abstention recovery precedent |
| CRAG (Yan et al., 2024) | Poor retrieved documents | Retrieval evaluator, web correction, decomposition | Retrieval quality gate | Broad | No | Corrective retrieval precedent |
| HippoRAG (Jiménez Gutiérrez et al., 2024) | Associative memory | Knowledge graph + Personalized PageRank | No | Yes | No | Structured multi-hop retrieval |
| EfficientRAG (Zhuang et al., 2024) | Expensive iterative retrieval | Iterative query generation without repeated LLM calls | No | Yes | No | Efficiency baseline |
| RAGChecker (Ru et al., 2024) | RAG diagnosis | Fine-grained retrieval/generation metrics | N/A | Broad | N/A | Evaluation methodology |
| Sufficient Context (Joren et al., 2024/25) | Evidence sufficiency vs. model use | Classify context sufficiency, selective generation | Sufficiency decision | Broad | Not a fallback method | Motivates false-abstention diagnosis |
| KiRAG (Fang et al., 2025) | Missing information in iterative reasoning | Triple-based knowledge-driven retrieval | No | Yes | No | Bridge-gap retrieval competitor |
| Self-Routing RAG (Wu et al., 2025) | Selective source use | Learned routing between retrieval and parametric knowledge | Routing decision | Broad | No | Selective-cost precedent |
| PropRAG (Wang, 2025) | Interconnected evidence | Beam search over proposition paths | No | Yes | No | Evidence-path competitor |
| REPAIR (Kim et al., 2026) | Missing bridge documents | Reasoning-plan feedback for adaptive retrieval | Mid-course correction | Yes | Not stated as a preservation guarantee | Very close conceptual threat; withdrawn record |
| SentGraph (Liang et al., 2026) | Incoherent chunks | Sentence graph and entity bridges | No | Yes | No | Structured evidence competitor |
| BridgeRAG (Bacellar, 2026) | Bridge-conditioned later-hop ranking | Score question, bridge, candidate | No explicit backbone abstention | Yes | No | Closest recent bridge-aware preprint |
| STRIDE (Chen et al., 2026) | Strategic multi-hop control | Planner, supervisor, reformulation, fallback reasoner | Fallback in implementation | Yes | Not the same claim | Makes generic fallback novelty untenable |
| STEC (Li et al., 2026) | Final answer selection over trajectories | Answer-level evidence compression and verification | No separate backbone trigger | Yes | No | Evidence-aware final selection |

## Gap conclusion

The matrix does not justify the statement “no one has addressed this.” It supports a narrower statement:

> The exact combination of (i) a frozen strong multi-hop backbone, (ii) a strict observable abstention sentinel, (iii) a separate expensive support-guided evidence-repair branch, (iv) by-construction preservation of all normal answers, and (v) matched-budget trigger-population evaluation was not identified in this targeted review.

The burden of proof now moves to implementation: the final paper must show that the method beats matched alternatives and generalizes to an untouched question set. If it does not, the contribution should be reported as an informative feasibility study rather than a novel superior algorithm.
