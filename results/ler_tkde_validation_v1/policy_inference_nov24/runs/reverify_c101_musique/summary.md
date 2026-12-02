# Policy inference, 1 question(s)

Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + eval_count. LLM s = summed model request latency. Wall s = elapsed time to produce that policy's answer (ranking + reading; LER includes its top-4 first pass).

| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | Wall s | CE pairs |
|---|---|---|---|---|---|---|---|---|---|---|
| FIRST_TOP4 | 0.000 | 0.000 | 0/1 | - | 4.0 | 3,295 | 2.00 | 10.2 | 10.8 | 20.0 |
| FIRST_TOP6 | 0.000 | 0.000 | 0/1 | - | 6.0 | 4,194 | 2.00 | 10.4 | 11.0 | 20.0 |
| FIRST_TOP8 | 0.000 | 0.000 | 0/1 | - | 8.0 | 4,985 | 2.00 | 10.7 | 11.3 | 20.0 |
| FIRST_POOL | 0.000 | 0.000 | 0/1 | - | 20.0 | 8,258 | 2.00 | 13.7 | 14.4 | 20.0 |
| LER_ADD2 | 0.000 | 0.000 | 0/1 | 1 | 6.0 | 7,538 | 4.00 | 22.5 | 23.5 | 36.0 |
| LER_ADD4 | 0.000 | 0.000 | 0/1 | 1 | 8.0 | 9,004 | 4.00 | 25.0 | 25.9 | 36.0 |
