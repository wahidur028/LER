# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed request latency (not wall clock).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 0/1 | - | 4.0 | 3,234 | 2.00 | 14.2 | 10.0 |
| FIRST_TOP6 | 0.000 | 0.000 | 0/1 | - | 6.0 | 3,343 | 2.00 | 12.4 | 10.0 |
| FIRST_TOP8 | 0.000 | 0.000 | 0/1 | - | 8.0 | 3,404 | 2.00 | 10.3 | 10.0 |
| FIRST_POOL | 0.000 | 0.000 | 0/1 | - | 10.0 | 3,867 | 2.00 | 11.2 | 10.0 |
| LER_ADD2 | 0.000 | 0.000 | 0/1 | 1 | 6.0 | 6,627 | 4.00 | 28.1 | 16.0 |
| LER_ADD4 | 0.000 | 0.000 | 0/1 | 1 | 8.0 | 6,931 | 4.00 | 28.5 | 16.0 |
