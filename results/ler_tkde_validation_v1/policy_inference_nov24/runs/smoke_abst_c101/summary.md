# Policy inference, 2 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed request latency (not wall clock).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 0/2 | - | 4.0 | 2,733 | 2.00 | 12.6 | 15.0 |
| FIRST_TOP6 | 0.500 | 0.500 | 1/2 | - | 6.0 | 2,612 | 1.50 | 7.0 | 15.0 |
| FIRST_TOP8 | 0.500 | 0.500 | 1/2 | - | 8.0 | 3,261 | 1.50 | 8.5 | 15.0 |
| FIRST_POOL | 0.500 | 0.500 | 1/2 | - | 15.0 | 4,924 | 1.50 | 9.6 | 15.0 |
| LER_ADD2 | 0.500 | 0.500 | 1/2 | 2 | 6.0 | 5,658 | 3.50 | 22.4 | 26.0 |
| LER_ADD4 | 0.500 | 0.500 | 1/2 | 2 | 8.0 | 6,394 | 3.50 | 22.8 | 26.0 |
