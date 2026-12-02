# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed request latency (not wall clock).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 1/1 | - | 4.0 | 0 | 0.00 | 0.0 | 10.0 |
| FIRST_TOP6 | 0.000 | 0.000 | 1/1 | - | 6.0 | 0 | 0.00 | 0.0 | 10.0 |
| FIRST_TOP8 | 0.000 | 0.000 | 1/1 | - | 8.0 | 0 | 0.00 | 0.0 | 10.0 |
| FIRST_POOL | 0.000 | 0.000 | 1/1 | - | 10.0 | 0 | 0.00 | 0.0 | 10.0 |
| LER_ADD2 | 0.000 | 0.000 | 1/1 | 0 | 4.0 | 0 | 0.00 | 0.0 | 10.0 |
| LER_ADD4 | 0.000 | 0.000 | 1/1 | 0 | 4.0 | 0 | 0.00 | 0.0 | 10.0 |
