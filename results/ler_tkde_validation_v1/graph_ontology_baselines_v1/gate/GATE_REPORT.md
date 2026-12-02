# GO-v1 dev gate (30 dev questions; PROTOCOL_GO.md section 6)

| Method | Mode | Dev macro F1 | F1 HotpotQA / 2Wiki / MuSiQue | Total tokens | Errors / empty / length stops | Other |
|---|---|---|---|---|---|---|
| hipporag | N | 0.7677 | 0.829 / 0.867 / 0.607 | 636,700 | 0 / 0 / 0 | pipeline_error_questions=0, filter_fallback_questions=5, openie_outputs_replaced_chunks=7 |
| hipporag | T | 0.7535 | 0.844 / 0.767 / 0.650 | 1,141,857 | 0 / 0 / 0 | pipeline_error_questions=0, filter_fallback_questions=7, openie_outputs_replaced_chunks=12 |
| ograg | N | 0.2165 | 0.411 / 0.188 / 0.050 | 264,789 | 0 / 0 / 0 | pipeline_error_questions=0, empty_context_questions=0, invalid_json_chunks=0 |
| ograg | T | 0.3568 | 0.490 / 0.432 / 0.148 | 317,231 | 0 / 0 / 0 | pipeline_error_questions=0, empty_context_questions=0, invalid_json_chunks=0 |

**Decision:** hipporag: mode N (F1 difference < 0.02: fewer total tokens); ograg: mode T (higher dev macro F1 (difference >= 0.02))
