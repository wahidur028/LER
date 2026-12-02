# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed model request latency. Wall s = elapsed time to produce that policy's answer (ranking + reading; LER includes its top-4 first pass).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | Wall s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 1/1 | - | 4.0 | 1,530 | 1.00 | 7.5 | 7.9 | 10.0 |
| FIRST_TOP6 | 0.000 | 0.000 | 0/1 | - | 6.0 | 3,302 | 2.00 | 11.9 | 12.3 | 10.0 |
| FIRST_TOP8 | 0.000 | 0.000 | 0/1 | - | 8.0 | 3,885 | 2.00 | 14.3 | 14.7 | 10.0 |
| FIRST_POOL | 0.000 | 0.000 | 0/1 | - | 10.0 | 3,927 | 2.00 | 11.6 | 12.0 | 10.0 |
| LER_ADD2 | 0.000 | 0.000 | 1/1 | 0 | 4.0 | 1,530 | 1.00 | 7.5 | 7.9 | 10.0 |
| LER_ADD4 | 0.000 | 0.000 | 1/1 | 0 | 4.0 | 1,530 | 1.00 | 7.5 | 7.9 | 10.0 |
