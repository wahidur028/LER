# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed request latency (not wall clock).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 0/1 | - | 4.0 | 1,388 | 2.00 | 5.8 | 8.0 |
| FIRST_TOP6 | 1.000 | 1.000 | 1/1 | - | 6.0 | 717 | 1.00 | 3.2 | 8.0 |
| FIRST_TOP8 | 1.000 | 1.000 | 1/1 | - | 8.0 | 740 | 1.00 | 2.8 | 8.0 |
| FIRST_POOL | 1.000 | 1.000 | 1/1 | - | 8.0 | 705 | 1.00 | 2.4 | 8.0 |
| LER_ADD2 | 1.000 | 1.000 | 1/1 | 1 | 6.0 | 2,289 | 3.00 | 10.0 | 12.0 |
| LER_ADD4 | 1.000 | 1.000 | 1/1 | 1 | 8.0 | 2,291 | 3.00 | 9.5 | 12.0 |
