# Summary tables (recomputed from saved records)

## T1. LER answer rates by original evidence class (original selection, no added retrieval)

Answered = admitted answer (not NOT_FOUND); exact = project EM. Open: AV4 cohort 1. Closed: AV2_AV3 evidence_transitions.csv. Descriptive; no test.

| Setting | Population | n | Answered | Rate | Exact |
|---|---|---|---|---|---|
| Open, P = 20 | Class A | 60 | 23 | 38.3% | 12 |
| Open, P = 20 | Class B | 83 | 42 | 50.6% | 28 |
| Open, P = 20 | Class C | 568 | 14 | 2.5% | 1 |
| Open, P = 20 | A + B (pool complete) | 143 | 65 | 45.5% | 40 |
| Open, P = 50 | Class A | 68 | 25 | 36.8% | 11 |
| Open, P = 50 | Class B | 161 | 78 | 48.4% | 48 |
| Open, P = 50 | Class C | 478 | 13 | 2.7% | 1 |
| Open, P = 50 | A + B (pool complete) | 229 | 103 | 45.0% | 59 |
| Closed pool, cohort 1 | Class B | 334 | 146 | 43.7% | 120 |
| Closed pool, cohort 1 | A + B (all) | 473 | 192 | 40.6% | 152 |
| Closed pool, cohorts 1–3 pooled | Class B | 1056 | 515 | 48.8% | 413 |

## T2. Annotated-support passage completion: original selection versus each expansion (diagnostic aggregates; transitions derived)

Completion = every gold group has a passage in E0 + the 2 added passages. Class A and C transitions follow from the definitions (A: E0 already complete and kept; C: the original pool cannot complete). Class B per-question transitions were not saved: ranges are logical bounds.

| Budget | Class | Condition | n | Original complete | Expanded complete | Net | Gained | Lost | Unchanged complete | Unchanged incomplete | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P = 20 | A | cond+10 | 60 | 60 | 60 | 0 | 0 | 0 | 60 | 0 | exact |
| P = 20 | A | qonly+10 | 60 | 60 | 60 | 0 | 0 | 0 | 60 | 0 | exact |
| P = 20 | A | cond+20 | 60 | 60 | 60 | 0 | 0 | 0 | 60 | 0 | exact |
| P = 20 | A | qonly+20 | 60 | 60 | 60 | 0 | 0 | 0 | 60 | 0 | exact |
| P = 20 | B | cond+10 | 83 | 50 | 46 | -4 | 0–33 | 4–37 | 13–46 | 0–33 | bounds |
| P = 20 | B | qonly+10 | 83 | 50 | 47 | -3 | 0–33 | 3–36 | 14–47 | 0–33 | bounds |
| P = 20 | B | cond+20 | 83 | 50 | 44 | -6 | 0–33 | 6–39 | 11–44 | 0–33 | bounds |
| P = 20 | B | qonly+20 | 83 | 50 | 47 | -3 | 0–33 | 3–36 | 14–47 | 0–33 | bounds |
| P = 20 | C | cond+10 | 568 | 0 | 145 | 145 | 145 | 0 | 0 | 423 | exact |
| P = 20 | C | qonly+10 | 568 | 0 | 32 | 32 | 32 | 0 | 0 | 536 | exact |
| P = 20 | C | cond+20 | 568 | 0 | 168 | 168 | 168 | 0 | 0 | 400 | exact |
| P = 20 | C | qonly+20 | 568 | 0 | 46 | 46 | 46 | 0 | 0 | 522 | exact |
| P = 50 | A | cond+10 | 68 | 68 | 68 | 0 | 0 | 0 | 68 | 0 | exact |
| P = 50 | A | qonly+10 | 68 | 68 | 68 | 0 | 0 | 0 | 68 | 0 | exact |
| P = 50 | A | cond+20 | 68 | 68 | 68 | 0 | 0 | 0 | 68 | 0 | exact |
| P = 50 | A | qonly+20 | 68 | 68 | 68 | 0 | 0 | 0 | 68 | 0 | exact |
| P = 50 | B | cond+10 | 161 | 92 | 84 | -8 | 0–69 | 8–77 | 15–84 | 0–69 | bounds |
| P = 50 | B | qonly+10 | 161 | 92 | 91 | -1 | 0–69 | 1–70 | 22–91 | 0–69 | bounds |
| P = 50 | B | cond+20 | 161 | 92 | 82 | -10 | 0–69 | 10–79 | 13–82 | 0–69 | bounds |
| P = 50 | B | qonly+20 | 161 | 92 | 89 | -3 | 0–69 | 3–72 | 20–89 | 0–69 | bounds |
| P = 50 | C | cond+10 | 478 | 0 | 131 | 131 | 131 | 0 | 0 | 347 | exact |
| P = 50 | C | qonly+10 | 478 | 0 | 20 | 20 | 20 | 0 | 0 | 458 | exact |
| P = 50 | C | cond+20 | 478 | 0 | 148 | 148 | 148 | 0 | 0 | 330 | exact |
| P = 50 | C | qonly+20 | 478 | 0 | 32 | 32 | 32 | 0 | 0 | 446 | exact |
| P = 20 | all | cond+10 | 711 | 110 | 251 | 141 |  |  |  |  | net only |
| P = 20 | all | qonly+10 | 711 | 110 | 139 | 29 |  |  |  |  | net only |
| P = 20 | all | cond+20 | 711 | 110 | 272 | 162 |  |  |  |  | net only |
| P = 20 | all | qonly+20 | 711 | 110 | 153 | 43 |  |  |  |  | net only |
| P = 50 | all | cond+10 | 707 | 160 | 283 | 123 |  |  |  |  | net only |
| P = 50 | all | qonly+10 | 707 | 160 | 179 | 19 |  |  |  |  | net only |
| P = 50 | all | cond+20 | 707 | 160 | 298 | 138 |  |  |  |  | net only |
| P = 50 | all | qonly+20 | 707 | 160 | 189 | 29 |  |  |  |  | net only |

## T3. Supporting text visible after formatting and the 1,800-character clip

Original selection: measured with the score_v2 L3 rule on the logged prompts. Expansions: no reader prompts exist, so only bounds: passage completion implies displayable support except in questions whose supporting text lies beyond the clip (display-infeasible).

| Budget | Class | Condition | Passage complete | Display-infeasible questions | Support text visible | Basis |
|---|---|---|---|---|---|---|
| P = 20 | B | original_LER | 50 | 1 | 50 | measured from prompts |
| P = 20 | B | cond+10 | 46 | 1 | 45–46 | bound (no prompts) |
| P = 20 | B | qonly+10 | 47 | 1 | 46–47 | bound (no prompts) |
| P = 20 | B | cond+20 | 44 | 1 | 43–44 | bound (no prompts) |
| P = 20 | B | qonly+20 | 47 | 1 | 46–47 | bound (no prompts) |
| P = 20 | C | original_LER | 0 | 9 | 0 | measured from prompts |
| P = 20 | C | cond+10 | 145 | 9 | 136–145 | bound (no prompts) |
| P = 20 | C | qonly+10 | 32 | 9 | 23–32 | bound (no prompts) |
| P = 20 | C | cond+20 | 168 | 9 | 159–168 | bound (no prompts) |
| P = 20 | C | qonly+20 | 46 | 9 | 37–46 | bound (no prompts) |
| P = 20 | all | original_LER | 110 | 10 | 110 | measured from prompts |
| P = 20 | all | cond+10 | 251 | 10 | 241–251 | bound (no prompts) |
| P = 20 | all | qonly+10 | 139 | 10 | 129–139 | bound (no prompts) |
| P = 20 | all | cond+20 | 272 | 10 | 262–272 | bound (no prompts) |
| P = 20 | all | qonly+20 | 153 | 10 | 143–153 | bound (no prompts) |
| P = 50 | B | original_LER | 92 | 1 | 92 | measured from prompts |
| P = 50 | B | cond+10 | 84 | 1 | 83–84 | bound (no prompts) |
| P = 50 | B | qonly+10 | 91 | 1 | 90–91 | bound (no prompts) |
| P = 50 | B | cond+20 | 82 | 1 | 81–82 | bound (no prompts) |
| P = 50 | B | qonly+20 | 89 | 1 | 88–89 | bound (no prompts) |
| P = 50 | C | original_LER | 0 | 9 | 0 | measured from prompts |
| P = 50 | C | cond+10 | 131 | 9 | 122–131 | bound (no prompts) |
| P = 50 | C | qonly+10 | 20 | 9 | 11–20 | bound (no prompts) |
| P = 50 | C | cond+20 | 148 | 9 | 139–148 | bound (no prompts) |
| P = 50 | C | qonly+20 | 32 | 9 | 23–32 | bound (no prompts) |
| P = 50 | all | original_LER | 160 | 10 | 160 | measured from prompts |
| P = 50 | all | cond+10 | 283 | 10 | 273–283 | bound (no prompts) |
| P = 50 | all | qonly+10 | 179 | 10 | 169–179 | bound (no prompts) |
| P = 50 | all | cond+20 | 298 | 10 | 288–298 | bound (no prompts) |
| P = 50 | all | qonly+20 | 189 | 10 | 179–189 | bound (no prompts) |

## T4. Why expanded candidates still fail: (a) support absent, (b) more than two additions needed, (c) selector miss

Budget need = minimum number of passages that match every gold group missing from E0 (exact hitting set; no passage matches two groups). (a) from the diagnostic's reach counts; (b)/(c) exact only for the question-only control at P = 20, where candidate pools are recomputable.

| Budget | Class | Dataset | Condition | n | Need > 2 (any pool) | (a) absent | (b) need > 2 | (c) selector miss | Status |
|---|---|---|---|---|---|---|---|---|---|
| P = 20 | B | musique | cond+10 | 39 | 0 | 0 | 0 | 30 | exact |
| P = 20 | B | musique | qonly+10 | 39 | 0 | 0 | 0 | 29 | exact |
| P = 20 | B | musique | cond+20 | 39 | 0 | 0 | 0 | 31 | exact |
| P = 20 | B | musique | qonly+20 | 39 | 0 | 0 | 0 | 29 | exact |
| P = 20 | B | all | cond+10 | 83 | 0 | 0 | 0 | 37 | exact |
| P = 20 | B | all | qonly+10 | 83 | 0 | 0 | 0 | 36 | exact |
| P = 20 | B | all | cond+20 | 83 | 0 | 0 | 0 | 39 | exact |
| P = 20 | B | all | qonly+20 | 83 | 0 | 0 | 0 | 36 | exact |
| P = 20 | C | musique | cond+10 | 248 | 38 | 198 | 0–24 | 0–24 | bounds |
| P = 20 | C | musique | qonly+10 | 248 | 38 | 223 | 0 | 16 | exact |
| P = 20 | C | musique | cond+20 | 248 | 38 | 186 | 0–34 | 0–34 | bounds |
| P = 20 | C | musique | qonly+20 | 248 | 38 | 207 | 0 | 27 | exact |
| P = 20 | C | all | cond+10 | 568 | 39 | 385 | 0–38 | 0–38 | bounds |
| P = 20 | C | all | qonly+10 | 568 | 39 | 519 | 0 | 17 | exact |
| P = 20 | C | all | cond+20 | 568 | 39 | 349 | 0–39 | 12–51 | bounds |
| P = 20 | C | all | qonly+20 | 568 | 39 | 491 | 0 | 31 | exact |
| P = 50 | B | musique | cond+10 | 80 | 0 | 0 | 0 | 63 | exact |
| P = 50 | B | musique | qonly+10 | 80 | 0 | 0 | 0 | 58 | exact |
| P = 50 | B | musique | cond+20 | 80 | 0 | 0 | 0 | 65 | exact |
| P = 50 | B | musique | qonly+20 | 80 | 0 | 0 | 0 | 59 | exact |
| P = 50 | B | all | cond+10 | 161 | 0 | 0 | 0 | 77 | exact |
| P = 50 | B | all | qonly+10 | 161 | 0 | 0 | 0 | 70 | exact |
| P = 50 | B | all | cond+20 | 161 | 0 | 0 | 0 | 79 | exact |
| P = 50 | B | all | qonly+20 | 161 | 0 | 0 | 0 | 72 | exact |
| P = 50 | C | musique | cond+10 | 207 | 33 | 159 | 0–31 | 0–31 | bounds |
| P = 50 | C | musique | qonly+10 | 207 | 33 | 199 | 0–3 | 0–3 | bounds |
| P = 50 | C | musique | cond+20 | 207 | 33 | 144 | 0–33 | 6–39 | bounds |
| P = 50 | C | musique | qonly+20 | 207 | 33 | 189 | 0–11 | 0–11 | bounds |
| P = 50 | C | all | cond+10 | 478 | 34 | 300 | 0–34 | 13–47 | bounds |
| P = 50 | C | all | qonly+10 | 478 | 34 | 451 | 0–7 | 0–7 | bounds |
| P = 50 | C | all | cond+20 | 478 | 34 | 269 | 0–34 | 27–61 | bounds |
| P = 50 | C | all | qonly+20 | 478 | 34 | 427 | 0–19 | 0–19 | bounds |

## T5. Question-only control at P = 20: candidate pools recomputed from the saved top-50 lists

The P + R pool is a fresh fusion at depth P + R (min-max over the deeper lists), not the original pool plus R passages. It nevertheless kept every original pool member and added exactly R new ones for all 711 abstentions; only scores and order changed.

| R | Class | n | Novel = R | Original member dropped | First 20 same set | First 20 same order | Reach (recomputed) | Reach (diagnostic) |
|---|---|---|---|---|---|---|---|---|
| 10 | all | 711 | 711 | 0 | 244 | 156 | 192 | 192 |
| 10 | B | 83 | 83 | 0 | 24 | 17 | 83 | 83 |
| 10 | C | 568 | 568 | 0 | 201 | 127 | 49 | 49 |
| 20 | all | 711 | 711 | 0 | 106 | 55 | 220 | 220 |
| 20 | B | 83 | 83 | 0 | 11 | 6 | 83 | 83 |
| 20 | C | 568 | 568 | 0 | 90 | 47 | 77 | 77 |

## T6. Exact answers when the original LER evidence displayed complete support

Source of the earlier 'about half' sentence: AV6/post_queue/visibility_by_outcome.json (486 of 1,031, pooled closed-pool cohorts, all classes). Exact = project EM. Original LER selection only; no expanded condition has reader output.

| Setting | Population | n | Exact | Share |
|---|---|---|---|---|
| Closed, cohort 1 | all abstentions, support text visible after LER | 319 | 150 | 47.0% |
| Closed, cohort 1 | Class B, support text visible after LER | 186 | 118 | 63.4% |
| Closed, cohort 1 | Class B, passage complete after LER (L2) | 190 | 119 | 62.6% |
| Closed, cohorts 1–3 pooled | all abstentions, support text visible after LER | 1031 | 486 | 47.1% |
| Closed, cohorts 1–3 pooled | Class B, support text visible after LER | 638 | 404 | 63.3% |
| Closed, cohorts 1–3 pooled | Class B, passage complete after LER (L2) | 646 | 405 | 62.7% |
| Open, P = 20 | all abstentions, support text visible after LER | 110 | 40 | 36.4% |
| Open, P = 20 | Class B, support text visible after LER | 50 | 28 | 56.0% |
| Open, P = 50 | all abstentions, support text visible after LER | 160 | 58 | 36.2% |
| Open, P = 50 | Class B, support text visible after LER | 92 | 47 | 51.1% |
