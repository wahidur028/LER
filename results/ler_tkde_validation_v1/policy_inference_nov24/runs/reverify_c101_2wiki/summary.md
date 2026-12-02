# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed model request latency. Wall s = elapsed time to produce that policy's answer (ranking + reading; LER includes its top-4 first pass).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | Wall s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 0/1 | - | 4.0 | 2,173 | 2.00 | 7.8 | 8.1 | 10.0 |
| FIRST_TOP6 | 1.000 | 1.000 | 1/1 | - | 6.0 | 1,138 | 1.00 | 4.0 | 4.4 | 10.0 |
| FIRST_TOP8 | 1.000 | 1.000 | 1/1 | - | 8.0 | 1,357 | 1.00 | 4.6 | 5.0 | 10.0 |
| FIRST_POOL | 1.000 | 1.000 | 1/1 | - | 10.0 | 1,439 | 1.00 | 3.8 | 4.1 | 10.0 |
| LER_ADD2 | 1.000 | 1.000 | 1/1 | 1 | 6.0 | 3,545 | 3.00 | 12.8 | 13.2 | 16.0 |
| LER_ADD4 | 1.000 | 1.000 | 1/1 | 1 | 8.0 | 3,831 | 3.00 | 13.7 | 14.1 | 16.0 |
