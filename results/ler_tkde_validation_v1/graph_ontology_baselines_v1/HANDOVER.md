# Full handover: GO-v1, graph RAG (HippoRAG 2) and ontology RAG (OG-RAG) as adapted baselines on the 900-question set

**Prepared:** 2 December 2026, by Claude on the server, for the GPT agent. This file is complete without the
conversation.

**Package:** `LER_GO_V1_FULL_HANDOVER_2026-12-02.zip`, with a `.sha256` file. Its root holds this file.

**What this package replaces:** it supersedes `LER_GO_V1_GRAPH_ONTOLOGY_BASELINES_2026-12-01.zip`. The data and the
numbers are the same. This package adds:
- all raw data: the request logs, the extraction caches, the run logs and the superseded partial analysis;
- 14 result tables that include all 13 rows (the 9 earlier rows and the 4 new rows);
- one complete report.

**Status:** complete.
- The protocol is version 1.2 (SHA-256 `79da55ff…`), and it was frozen before any test question.
- The dev gate and both 900-question test runs are complete, with 0 pipeline errors.
- The full analysis passes its 5 internal checks.
- In this package:
  - the recompute passes 19 of 19 checks, exactly on Python 3.10;
  - the table check passes;
  - the server checks pass 19 of 19.

**Path shorthand:**
- `R` = `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER`.
- `S` = `R/reports/ler_tkde_validation_v1/graph_ontology_baselines_v1` (the study folder; the package copy is `study/`).
- `C` = `R/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/graph_ontology_baselines_v1` (the code folder; the package
  copy is `code/`).

**Where to start:**
1. Read section 1 for the findings and the claims that the data supports.
2. Read section 2 for all tables. The same tables are in `tables/*.csv`.
3. Use section 10 for facts about the methods and the adaptations that the manuscript must disclose.

---

## 1. Main findings (most important first)

1. **HippoRAG 2 and LER have the same accuracy.**
   - F1: 0.6370 for LER and 0.6338 for HippoRAG 2. EM: 0.5378 and 0.5322.
   - The difference LER − HippoRAG 2 is +0.0032 F1. The 95% interval is [−0.0222, +0.0280], and the 99.5% interval
     is [−0.0332, +0.0384]. The EM difference is +0.0056, with a 99.5% interval of [−0.0333, +0.0444].
   - Thus there is no difference at either level (T1, T7).
2. **LER costs much less than HippoRAG 2.**
   - Tokens per question: 2,481 for LER and 19,330 for HippoRAG 2, or 7.8 times fewer for LER.
   - Time per question: 9.59 s for LER and 38.86 s for HippoRAG 2, or 4.1 times less for LER.
   - Most of the HippoRAG 2 cost (14,402 tokens and 33.90 s) is the graph that it builds for each question, with 2
     model calls for each passage (T1, T11).
3. **With the same reader, LER's evidence is better than the HippoRAG 2 evidence.** When the same final reader reads
   the HippoRAG 2 top 5 passages, F1 falls to 0.5606. LER is then 7.6 points higher: +0.0764, 95% interval
   [+0.0525, +0.1004]. This is a secondary contrast (T8).
4. **OG-RAG is much less accurate than LER and than every other method.**
   - Its F1 is 0.2262, and its EM is 0.1600.
   - LER − OG-RAG is +0.4108 F1, with a 99.5% interval of [+0.3661, +0.4572].
   - OG-RAG also costs more than LER: 10,737 tokens (4.3 times) and 56.58 s (5.9 times) per question (T1, T7).
5. **LER answers selectively.**
   - LER answers 742 of the 900 questions, with an F1 of 0.7726 on them. HippoRAG 2 has an F1 of 0.7237 on the same
     questions.
   - On the 158 questions where LER outputs NOT_FOUND, HippoRAG 2 has an F1 of only 0.2117 and an EM of 0.1456.
   - These numbers are descriptive and post hoc (T10).
6. **Earlier results do not change.**
   - Iter-RetGen T=2 is still the most accurate method, with an F1 of 0.6705. LER − Iter-RetGen T=2 is −0.0335, with
     a 95% interval of [−0.0589, −0.0089]. The 99.5% interval, [−0.0697, +0.0023], contains 0.
   - Iter-RetGen T=2 uses 6,816 tokens, or 2.7 times more than LER.
   - At 99.5%, LER is higher than Adaptive-RAG-style, THOR, ICR-Q and OG-RAG (T7).

### 1.1 Claims that the data supports
- "On the same 900 questions, with the same evidence, model and scoring, LER matches the accuracy of HippoRAG 2 (no
  significant difference in F1 or EM). It uses about one eighth of the tokens and one quarter of the time, because it
  builds no graph."
- "With the same reader, LER's selected evidence gives higher F1 than the HippoRAG 2 top-5 passages (secondary
  analysis)."
- "The adapted OG-RAG is much less accurate than LER and than all other baselines in this closed-pool setting."

### 1.2 Claims that the data does not support
- LER is more accurate than HippoRAG 2.
- Any statement about HippoRAG 2 or OG-RAG in their original setting: large corpora, their original models
  (Llama-3.3-70B-Instruct with NV-Embed-v2 for HippoRAG 2, GPT-4-class models for OG-RAG), and an LLM judge (OG-RAG).
- An order between HippoRAG 2 and the other baselines. The protocol tests only the contrasts with LER.
- Run-to-run variation. There is one execution for each new method.
- OG-RAG is a weak method in general. Its result depends on our ontology and on the closed pools of 10–20 passages
  (section 4.3).

---

## 2. Full result tables

All values come from `study/analysis/RESULTS_GO.json`, `READER_VARIANT_FULL_COST.json`, `per_question_go.csv` and
`study/gate/GATE_DECISION.json`. `tables/make_tables.py` generated these tables. To check them, run
`python3 -B tables/make_tables.py --check`.

**Row names:**
- **"common reader":** the secondary variant (section 4.5), in which the same final reader reads each method's
  evidence.
- **The 9 earlier rows** come without change from the 900-question study (`deps/study_900/per_question.csv`).
- **Ranks** cover the 11 primary rows only.

### T1. All methods on the 900 questions (mean ± SD over the 3 cohort macros; cost = mean per question)

| Rank (F1) | Method | F1 | EM | Answered | Query tokens | Indexing tokens (real) | Total tokens | Query calls | Indexing calls | Query time (s) | Indexing time (s) | Total time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Iter-RetGen T=2 | 0.6705 ± 0.0087 | 0.5678 ± 0.0102 | 100.0% | 6,816 | 0 | 6,816 | 2.00 | 0.00 | 9.82 | 0.00 | 9.82 |
| 2 | Iter-RetGen T=3 | 0.6530 ± 0.0128 | 0.5533 ± 0.0088 | 100.0% | 10,166 | 0 | 10,166 | 3.00 | 0.00 | 14.60 | 0.00 | 14.60 |
| 3 | LER | 0.6370 ± 0.0191 | 0.5378 ± 0.0217 | 82.4% | 2,481 | 0 | 2,481 | 1.77 | 0.00 | 9.59 | 0.00 | 9.59 |
| 4 | HippoRAG 2 | 0.6338 ± 0.0126 | 0.5322 ± 0.0126 | 100.0% | 4,928 | 14,402 | 19,330 | 2.00 | 22.42 | 4.97 | 33.90 | 38.86 |
| 5 | Iter-RetGen T=1 | 0.6232 ± 0.0377 | 0.5211 ± 0.0398 | 100.0% | 3,467 | 0 | 3,467 | 1.00 | 0.00 | 5.04 | 0.00 | 5.04 |
| 6 | IRCoT | 0.6166 ± 0.0164 | 0.5189 ± 0.0077 | 79.9% | 4,822 | 0 | 4,822 | 3.88 | 0.00 | 18.26 | 0.00 | 18.26 |
| 7 | Search-o1 | 0.6090 ± 0.0179 | 0.4811 ± 0.0096 | 98.4% | 8,314 | 0 | 8,314 | 5.52 | 0.00 | 9.24 | 0.00 | 9.24 |
| 8 | ICR-Q | 0.6000 ± 0.0330 | 0.5011 ± 0.0395 | 78.0% | 2,574 | 0 | 2,574 | 1.81 | 0.00 | 9.61 | 0.00 | 9.61 |
| 9 | Adaptive-RAG-style | 0.5892 ± 0.0171 | 0.4933 ± 0.0088 | 76.4% | 4,189 | 0 | 4,189 | 3.93 | 0.00 | 17.38 | 0.00 | 17.38 |
| 10 | THOR | 0.5528 ± 0.0084 | 0.4589 ± 0.0019 | 99.0% | 41,588 | 0 | 41,588 | 32.04 | 0.00 | 159.92 | 0.00 | 159.92 |
| 11 | OG-RAG | 0.2262 ± 0.0314 | 0.1600 ± 0.0371 | 98.0% | 1,093 | 9,644 | 10,737 | 1.00 | 1.28 | 5.24 | 51.34 | 56.58 |
| secondary | HippoRAG 2 + common reader | 0.5606 ± 0.0250 | 0.4644 ± 0.0190 | 73.8% | 4,881 | 14,402 | 19,283 | 2.27 | 22.42 | 7.40 | 33.90 | 41.30 |
| secondary | OG-RAG + common reader | 0.1719 ± 0.0203 | 0.1333 ± 0.0267 | 31.1% | 2,183 | 9,644 | 11,827 | 1.72 | 1.28 | 7.60 | 51.34 | 58.94 |

- Common-reader rows: the query cost is the complete cost (retrieval-time model calls + reader), from READER_VARIANT_FULL_COST.json. RESULTS_GO.json gives the reader cost only (HippoRAG 2: 1,791 tokens, 6.53 s).
- 'Answered' counts every answer that is not empty and not NOT_FOUND. Some methods write 'no answer' as free text instead of NOT_FOUND (Iter-RetGen, HippoRAG 2, OG-RAG, THOR, Search-o1; see T14), so their 'Answered' rates are too high and are not comparable with the rates of LER, IRCoT, ICR-Q and Adaptive-RAG-style.

### T2. F1 by dataset (mean over the 3 cohorts)

| Method | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| Iter-RetGen T=2 | 0.7965 | 0.7316 | 0.4835 |
| Iter-RetGen T=3 | 0.7937 | 0.7062 | 0.4591 |
| LER | 0.7496 | 0.7085 | 0.4529 |
| HippoRAG 2 | 0.7683 | 0.6968 | 0.4363 |
| Iter-RetGen T=1 | 0.7680 | 0.6412 | 0.4605 |
| IRCoT | 0.7274 | 0.6902 | 0.4323 |
| Search-o1 | 0.7133 | 0.7062 | 0.4074 |
| ICR-Q | 0.7518 | 0.6149 | 0.4334 |
| Adaptive-RAG-style | 0.6943 | 0.6566 | 0.4168 |
| THOR | 0.6751 | 0.6763 | 0.3071 |
| OG-RAG | 0.3245 | 0.2565 | 0.0975 |
| HippoRAG 2 + common reader | 0.6901 | 0.6007 | 0.3911 |
| OG-RAG + common reader | 0.2542 | 0.2052 | 0.0565 |

### T3. EM by dataset

| Method | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| Iter-RetGen T=2 | 0.6600 | 0.6600 | 0.3833 |
| Iter-RetGen T=3 | 0.6567 | 0.6367 | 0.3667 |
| LER | 0.6100 | 0.6400 | 0.3633 |
| HippoRAG 2 | 0.6233 | 0.6233 | 0.3500 |
| Iter-RetGen T=1 | 0.6300 | 0.5733 | 0.3600 |
| IRCoT | 0.5800 | 0.6167 | 0.3600 |
| Search-o1 | 0.5600 | 0.6033 | 0.2800 |
| ICR-Q | 0.6167 | 0.5433 | 0.3433 |
| Adaptive-RAG-style | 0.5500 | 0.5867 | 0.3433 |
| THOR | 0.5433 | 0.5967 | 0.2367 |
| OG-RAG | 0.2167 | 0.2067 | 0.0567 |
| HippoRAG 2 + common reader | 0.5500 | 0.5333 | 0.3100 |
| OG-RAG + common reader | 0.1933 | 0.1767 | 0.0300 |

### T4. Answer rate by dataset (non-empty, non-NOT_FOUND answers)

| Method | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| Iter-RetGen T=2 | 100.0% | 100.0% | 100.0% |
| Iter-RetGen T=3 | 100.0% | 100.0% | 100.0% |
| LER | 95.7% | 86.3% | 65.3% |
| HippoRAG 2 | 100.0% | 100.0% | 100.0% |
| Iter-RetGen T=1 | 100.0% | 100.0% | 100.0% |
| IRCoT | 92.0% | 83.0% | 64.7% |
| Search-o1 | 98.7% | 98.3% | 98.3% |
| ICR-Q | 95.3% | 77.3% | 61.3% |
| Adaptive-RAG-style | 88.3% | 80.0% | 61.0% |
| THOR | 99.3% | 99.3% | 98.3% |
| OG-RAG | 98.3% | 99.3% | 96.3% |
| HippoRAG 2 + common reader | 89.3% | 73.3% | 58.7% |
| OG-RAG + common reader | 42.3% | 33.7% | 17.3% |

### T5. F1 by cohort (macro over the 3 datasets)

| Method | Cohort 101 | Cohort 102 | Cohort 103 |
|---|---|---|---|
| Iter-RetGen T=2 | 0.6779 | 0.6728 | 0.6609 |
| Iter-RetGen T=3 | 0.6673 | 0.6426 | 0.6490 |
| LER | 0.6558 | 0.6176 | 0.6375 |
| HippoRAG 2 | 0.6480 | 0.6241 | 0.6294 |
| Iter-RetGen T=1 | 0.6564 | 0.5822 | 0.6311 |
| IRCoT | 0.6314 | 0.5990 | 0.6195 |
| Search-o1 | 0.6174 | 0.6211 | 0.5884 |
| ICR-Q | 0.6380 | 0.5791 | 0.5829 |
| Adaptive-RAG-style | 0.6089 | 0.5781 | 0.5805 |
| THOR | 0.5624 | 0.5492 | 0.5470 |
| OG-RAG | 0.1961 | 0.2588 | 0.2236 |
| HippoRAG 2 + common reader | 0.5869 | 0.5579 | 0.5371 |
| OG-RAG + common reader | 0.1561 | 0.1948 | 0.1649 |

### T6. EM by cohort

| Method | Cohort 101 | Cohort 102 | Cohort 103 |
|---|---|---|---|
| Iter-RetGen T=2 | 0.5700 | 0.5767 | 0.5567 |
| Iter-RetGen T=3 | 0.5567 | 0.5433 | 0.5600 |
| LER | 0.5600 | 0.5167 | 0.5367 |
| HippoRAG 2 | 0.5467 | 0.5267 | 0.5233 |
| Iter-RetGen T=1 | 0.5533 | 0.4767 | 0.5333 |
| IRCoT | 0.5233 | 0.5100 | 0.5233 |
| Search-o1 | 0.4700 | 0.4867 | 0.4867 |
| ICR-Q | 0.5467 | 0.4767 | 0.4800 |
| Adaptive-RAG-style | 0.5033 | 0.4867 | 0.4900 |
| THOR | 0.4600 | 0.4567 | 0.4600 |
| OG-RAG | 0.1200 | 0.1933 | 0.1667 |
| HippoRAG 2 + common reader | 0.4800 | 0.4700 | 0.4433 |
| OG-RAG + common reader | 0.1067 | 0.1600 | 0.1333 |

### T7. LER minus each method: family of 10 contrasts (paired stratified bootstrap, 9 strata, 20,000 replicates, seed 20261111; Bonferroni 99.5%)

| Contrast | F1 delta | F1 95% CI | F1 99.5% CI | F1 p (bootstrap, two-sided) | F1 p (Bonferroni) | F1 result at 99.5% | EM delta | EM 95% CI | EM 99.5% CI |
|---|---|---|---|---|---|---|---|---|---|
| LER - IRCoT | +0.0204 | [+0.0024, +0.0386] | [-0.0051, +0.0465] | 0.0269 | 0.2690 | no difference | +0.0189 | [+0.0000, +0.0378] | [-0.0078, +0.0456] |
| LER - Adaptive-RAG-style | +0.0478 | [+0.0279, +0.0680] | [+0.0197, +0.0774] | 0.0000 | 0.0000 | LER higher | +0.0444 | [+0.0244, +0.0644] | [+0.0167, +0.0733] |
| LER - Search-o1 | +0.0280 | [+0.0001, +0.0562] | [-0.0108, +0.0681] | 0.0491 | 0.4910 | no difference | +0.0567 | [+0.0256, +0.0878] | [+0.0122, +0.1011] |
| LER - THOR | +0.0842 | [+0.0552, +0.1129] | [+0.0431, +0.1252] | 0.0000 | 0.0000 | LER higher | +0.0789 | [+0.0489, +0.1089] | [+0.0367, +0.1211] |
| LER - Iter-RetGen T=1 | +0.0138 | [-0.0117, +0.0389] | [-0.0228, +0.0501] | 0.2978 | 1.0000 | no difference | +0.0167 | [-0.0111, +0.0433] | [-0.0222, +0.0556] |
| LER - Iter-RetGen T=2 | -0.0335 | [-0.0589, -0.0089] | [-0.0697, +0.0023] | 0.0088 | 0.0880 | no difference | -0.0300 | [-0.0578, -0.0033] | [-0.0689, +0.0078] |
| LER - Iter-RetGen T=3 | -0.0160 | [-0.0412, +0.0087] | [-0.0519, +0.0202] | 0.2076 | 1.0000 | no difference | -0.0156 | [-0.0433, +0.0111] | [-0.0544, +0.0233] |
| LER - ICR-Q | +0.0370 | [+0.0225, +0.0518] | [+0.0162, +0.0582] | 0.0000 | 0.0000 | LER higher | +0.0367 | [+0.0222, +0.0511] | [+0.0156, +0.0578] |
| LER - HippoRAG 2 | +0.0032 | [-0.0222, +0.0280] | [-0.0332, +0.0384] | 0.8097 | 1.0000 | no difference | +0.0056 | [-0.0211, +0.0322] | [-0.0333, +0.0444] |
| LER - OG-RAG | +0.4108 | [+0.3787, +0.4425] | [+0.3661, +0.4572] | 0.0000 | 0.0000 | LER higher | +0.3778 | [+0.3433, +0.4111] | [+0.3300, +0.4244] |

- The decision rule of the protocol is the 99.5% interval. The p-values are given as data only.

### T8. Secondary contrasts (F1, 95% only, not in the family)

| Contrast | F1 delta | F1 95% CI |
|---|---|---|
| LER - HippoRAG 2 + common reader | +0.0764 | [+0.0525, +0.1004] |
| LER - OG-RAG + common reader | +0.4650 | [+0.4331, +0.4964] |
| HippoRAG 2 + common reader - HippoRAG 2 | -0.0731 | [-0.0963, -0.0509] |
| OG-RAG + common reader - OG-RAG | -0.0542 | [-0.0722, -0.0366] |

### T9. Per-question F1, LER against each method (descriptive)

| Method | LER higher | Equal | LER lower |
|---|---|---|---|
| Iter-RetGen T=2 | 99 | 648 | 153 |
| Iter-RetGen T=3 | 111 | 644 | 145 |
| HippoRAG 2 | 117 | 622 | 161 |
| Iter-RetGen T=1 | 123 | 651 | 126 |
| IRCoT | 66 | 791 | 43 |
| Search-o1 | 180 | 549 | 171 |
| ICR-Q | 47 | 841 | 12 |
| Adaptive-RAG-style | 82 | 783 | 35 |
| THOR | 184 | 611 | 105 |
| OG-RAG | 477 | 367 | 56 |
| HippoRAG 2 + common reader | 129 | 714 | 57 |
| OG-RAG + common reader | 499 | 378 | 23 |

### T10. F1 on the 742 questions that LER answers and on the 158 questions where LER outputs NOT_FOUND (descriptive, post hoc)

| Method | F1 on LER-answered (742) | F1 on LER NOT_FOUND (158) | EM on LER NOT_FOUND (158) |
|---|---|---|---|
| Iter-RetGen T=2 | 0.7627 | 0.2378 | 0.1646 |
| Iter-RetGen T=3 | 0.7449 | 0.2213 | 0.1582 |
| LER | 0.7726 | 0.0000 | 0.0000 |
| HippoRAG 2 | 0.7237 | 0.2117 | 0.1456 |
| Iter-RetGen T=1 | 0.7227 | 0.1561 | 0.0949 |
| IRCoT | 0.7278 | 0.0947 | 0.0696 |
| Search-o1 | 0.6825 | 0.2638 | 0.1835 |
| ICR-Q | 0.7188 | 0.0424 | 0.0316 |
| Adaptive-RAG-style | 0.6999 | 0.0694 | 0.0443 |
| THOR | 0.6348 | 0.1679 | 0.1139 |
| OG-RAG | 0.2636 | 0.0505 | 0.0190 |
| HippoRAG 2 + common reader | 0.6598 | 0.0952 | 0.0633 |
| OG-RAG + common reader | 0.2052 | 0.0158 | 0.0127 |

### T11. Cost detail of the new baselines (mean per question)

| Method | Query tokens | Query calls | Query time (s) | Indexing tokens (real) | Indexing calls (real) | Indexing wall time (s) | Indexing tokens (no sharing) | Indexing calls (no sharing) | Indexing model time, no sharing (s) | Test run wall time, 900 questions (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| HippoRAG 2 | 4,928 | 2.00 | 4.97 | 14,402 | 22.42 | 33.90 | 16,877 | 26.64 | 38.08 | 40,896 |
| OG-RAG | 1,093 | 1.00 | 5.24 | 9,644 | 1.28 | 51.34 | 9,648 | 1.28 | 51.15 | 57,753 |
| LER | 2,481 | 1.77 | 9.59 | 0 | 0 | 0 | 0 | 0 | 0 | — |

- Real indexing cost: each unique extraction prompt once (cache by prompt SHA-256). No sharing: each reuse counted at its first cost.

### T12. Dev gate: reasoning mode, 30 dev questions (rule: higher macro F1; if |difference| < 0.02, fewer total tokens)

| Run | Dev macro F1 | F1 HotpotQA | F1 2WikiMultihopQA | F1 MuSiQue | Total tokens | Chosen |
|---|---|---|---|---|---|---|
| hipporag_N | 0.7677 | 0.8293 | 0.8667 | 0.6071 | 636,700 | True |
| hipporag_T | 0.7535 | 0.8438 | 0.7667 | 0.6500 | 1,141,857 | False |
| ograg_N | 0.2165 | 0.4111 | 0.1883 | 0.0500 | 264,789 | False |
| ograg_T | 0.3568 | 0.4905 | 0.4316 | 0.1482 | 317,231 | True |

### T13. Diagnostics of the new baselines (900 questions)

| Diagnostic | HippoRAG 2 | OG-RAG |
|---|---|---|
| Pipeline errors (safety rule) | 0 | 0 |
| Length stops | 1 | 0 |
| Empty model contents | 0 | 19 |
| Fact filter kept no fact (library fallback), questions | 168 | — |
| OpenIE outputs replaced (Amendments 1-2) | 269 | — |
| Gold-passage recall of the top 5 (mean share of gold groups) | 0.8875 | — |
| Mean num_phrase_nodes | 125.70 | — |
| Mean num_passage_nodes | 13.32 | — |
| Mean num_extracted_triples | 125.82 | — |
| Mean num_synonymy_triples | 17.06 | — |
| Chunks / invalid JSON / no graph | — | 1156 / 1 / 3 |
| Questions with an empty context | — | 2 |
| Null values removed | — | 2685 |
| Mean hypergraph nodes | — | 77.31 |
| Mean hypergraph hyperedges | — | 41.94 |

### T14. Answer form (post hoc, descriptive; does not change any score)

| Method | Empty | NOT_FOUND | Other text that matches a no-answer phrase | Median words | 90th percentile words | Mean words |
|---|---|---|---|---|---|---|
| Iter-RetGen T=2 | 0 | 0 | 144 | 3 | 9 | 4.3 |
| Iter-RetGen T=3 | 0 | 0 | 141 | 3 | 9 | 4.3 |
| LER | 0 | 158 | 0 | 2 | 4 | 2.3 |
| HippoRAG 2 | 0 | 0 | 116 | 2 | 47 | 19.3 |
| Iter-RetGen T=1 | 0 | 0 | 178 | 3 | 10 | 4.7 |
| IRCoT | 0 | 181 | 0 | 2 | 5 | 2.4 |
| Search-o1 | 0 | 14 | 70 | 3 | 29 | 9.0 |
| ICR-Q | 0 | 198 | 0 | 2 | 4 | 2.2 |
| Adaptive-RAG-style | 0 | 212 | 0 | 2 | 4 | 2.3 |
| THOR | 0 | 9 | 126 | 2 | 6 | 3.0 |
| OG-RAG | 18 | 0 | 562 | 7 | 15 | 7.8 |
| HippoRAG 2 + common reader | 0 | 236 | 0 | 2 | 4 | 2.3 |
| OG-RAG + common reader | 0 | 620 | 0 | 1 | 2 | 1.3 |

- No-answer phrase pattern (case-insensitive): not (provided \| mentioned \| specified \| available \| stated \| given \| found \| contain \| include) \| does not \| do not \| no information \| cannot \| can't \| unknown \| insufficient \| none of the \| not enough

---

## 3. The 9 earlier rows (from the 900-question study)

- **Source:** `adapted_baselines_900_v1`. The analysis ran on 2026-11-13, and the replay passed on 2026-12-01.
- **Package:** `LER_ADAPTED_BASELINES_900_2026-11-13.zip`. Its HANDOVER.md describes each adapted baseline (IRCoT,
  Adaptive-RAG-style, Search-o1, THOR, Iter-RetGen T=1/2/3, ICR-Q) and LER.
- **Records:** this package holds only their per-question records and the published results (`deps/study_900/`).
- **Check G1 of the recompute:** it reproduces the 8 published contrasts exactly.
- **Iter-RetGen T=1, 2 and 3:** they come from one execution. For each question, they are the iterations 1, 2 and 3
  of the same run.
- **LER:** conditional repair. It reads the top 4 passages. After a NOT_FOUND, it adds 2 passages that LER selects,
  then reads again.
- **Like-for-like caveat (from the 900-question study):** Search-o1 ran with thinking off, so its output tokens do not
  include hidden reasoning. The other earlier methods used the server default, which has reasoning on.

---

## 4. Study design (protocol v1.2: `study/PROTOCOL_GO.md`)

### 4.1 Common frame (the same as the 900-question study)
- **Questions:**
  - the 900 questions of `manifest_900.csv`;
  - cohorts 101, 102 and 103, with 100 questions from each dataset (HotpotQA, 2WikiMultihopQA, MuSiQue).
- **Evidence:**
  - each question's closed pool, which is the same evidence as for LER and all the other baselines;
  - 11,998 pool passages, of which 10,087 are unique;
  - each method builds one graph for each question, from that pool only. No method sees the passages of another
    question.
- **Model:**
  - `gemma4:latest`, digest `c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb`, on Ollama 0.34.2 with
    `OLLAMA_NUM_PARALLEL=1`;
  - `/api/chat` with temperature 0, `top_p` 1, `top_k` 1, seed 42, `num_ctx` 32,768 and `stream` false;
  - one call at a time, with no SDK retry and no hidden cache.
- **Embedding model:**
  - BGE-M3: the weights of `models/hf/bge-m3-safetensors-complete`, with the tokenizer of
    `bge-m3-safetensors-tokfix`;
  - the dense [CLS] vector, then L2 normalization, with no instruction prefix;
  - a maximum length of 2,048 tokens, float32 on the GPU;
  - both methods use the same wrapper.
- **Gold:** no method sees gold at run time, and the gold arguments of the methods are always `None`. The analysis
  alone uses gold.
- **Scoring:** variant B, which is the project EM/F1 with the 2Wiki alias references (`deps/alias_refs.json`).
  NOT_FOUND and empty answers score 0. The 900-question study uses the same scoring.
- **Extraction cache (indexing only):**
  - An identical indexing prompt gives an identical output at temperature 0. Thus the output is cached by the SHA-256
    of the prompt and used again.
  - Indexing cost is reported two ways: real (each unique prompt once) and with no sharing (each reuse counted at its
    first cost).
  - No query-time call is cached.

### 4.2 HippoRAG 2 (Gutiérrez et al., 2025)
- **Code:**
  - the official repository `OSU-NLP-Group/HippoRAG`, commit `d5c8329422e0a0b834a15874545cb6a74b4f9b26` (2026-10-06),
    MIT license;
  - installed unchanged (`pip install --no-deps -e`) in the separate environment `graphrag`.
- **Version:** this commit is the authors' current code, not the paper release `191f281`. It differs from the paper
  release in three rules:
  - the phrase-seed weights are averaged over facts;
  - there is one edge for each node pair, with `max()` weights;
  - the text normalization uses Unicode casefold.

  The default hyperparameters are the same as in the paper release.
- **Adapter:** `code/hippo_adapter.py` injects the language model and the embedding model through the public
  constructor.
- **Documents:** each pool passage as `title\ntext`, without a cut.
- **Settings:**
  - the repository defaults;
  - the paper's `retrieval_top_k`/`linking_top_k`/`qa_top_k` of 200/5/5;
  - damping 0.5 and passage-node weight 0.05;
  - synonymy edges: `topk` 2,047 and threshold 0.8;
  - `max_qa_steps` 1 (no IRCoT), online OpenIE with 1 worker, and 0 retries;
  - the limits: QA 2,048, NER 2,048, triples 4,096 and filter 512.
- **Calls for each question:**
  - 2 indexing calls for each passage (NER, then triples);
  - then 1 fact-filter call (recognition memory) and 1 QA call;
  - the QA call uses the repository's `rag_qa_musique` template on the top 5 passages, and the answer is the text
    after "Answer:".
- **Failure policy:**
  - If a call gives an error or empty content, the passage adds no entities or triples.
  - A filter failure gives the library's own fallback (dense passage ranking).
  - A question is never skipped.
- **Amendments 1–2:** if the library's own steps cannot read an NER or triple output, the adapter gives an empty
  result for that passage and records the case (269 cases in the test runs).
- **Leakage check (stated in the protocol):** the 10 example questions of the fact filter are not test or dev
  questions, and their key entity names do not occur in a test question.

### 4.3 OG-RAG (Sharma, Kumar and Li, EMNLP 2025)
- **Code:**
  - the official repository `microsoft/ograg2`, commit `768048b92bd74049d2c64627fab7327f6d5ff2bd` (2025-11-04), MIT
    license;
  - three repository files do not parse on Python 3.10, and the package needs llama-index and LangChain;
  - thus the method core is copied verbatim into `code/ograg_core.py`, from 11 segments with file and line
    provenance (`ograg_core_provenance.json`);
  - `make_ograg_core.py --check` compares the copy with the source text, and it passes.
- **Method class:** `OntoHyperGraphQueryEngine` (`ontohypergraph-rag`).
- **Ontology (our necessary adaptation):**
  - `study/ontology/wikidata_general_ontology_jsonld.json` is a JSON-LD context in the format of the repository's farm
    ontology.
  - It has 7 classes: Person, CreativeWork, Organization, Place, Country, Event and Award.
  - Its properties come from the Wikidata relations of 2WikiMultihopQA and from common Wikidata properties.
  - It was written before any test run, without a look at test questions, and it is frozen with the protocol.
- **Document and chunks:**
  - the pool passages, in pool order, as `Title: …\n…`;
  - chunks of 2,048 `cl100k_base` tokens, split at passage boundaries (the repository uses 4,096);
  - one mapping call for each chunk, with `ONTOLOGY_JSONLD_DATA_CREATE_TMPL` verbatim, JSON output and a limit of
    10,000 tokens.
- **Hypergraph:**
  - `flatten_tree` and `from_fact_lists` verbatim, with a deterministic order;
  - `null` values are removed before `flatten_tree`, under JSON-LD semantics;
  - in the plumbing test, the source code turned `null` into the text "None". This gave facts such as "director: None"
    and the answer "None".
- **Retrieval:** `retrieve_context` verbatim, with `top_k` 5 hyperedges and `nodes_top_k` 20.
- **Answer:**
  - `RAG_QUERY_PROMPT` verbatim, with the context of the retrieved fact dictionaries;
  - the question gets the added line "Answer with a short phrase only." for EM/F1 scoring. This is disclosed. The
    paper used an LLM judge.
  - the limit is 1,024 tokens.

### 4.4 Dev gate (reasoning mode)
- **Purpose:** gemma4 has a hidden reasoning mode. Its tokens count against the output limits, and the two methods
  were designed for models that do not reason.
- **Modes:**
  - N: `think: false`, with each method's own limits;
  - T: default reasoning, with each limit raised by 8,192 tokens.
- **Dev set:** 30 dev questions, 10 from each dataset, drawn with `random.Random(20261130)` from the 1,738 unique dev
  questions of seeds 43 and 44. There is no overlap with the test cohorts.
- **Rule:** the mode with the higher dev macro F1; if the difference is smaller than 0.02, the mode with fewer total
  tokens.
- **Decision (T12):**
  - HippoRAG 2 uses mode N, because the F1 difference is 0.014 and mode N uses fewer tokens;
  - OG-RAG uses mode T, because its F1 is higher by 0.140.
- The rule gives each baseline its better mode.

### 4.5 Secondary variant: common final reader
- **What it is:** the same final reader as IRCoT and Adaptive-RAG in the 900-question study (`AnswerAgent`) reads:
  - for HippoRAG 2, its top 5 passages;
  - for OG-RAG, each retrieved fact dictionary as one evidence text.
- **Why:** it separates the effect of the evidence from the effect of each method's answer prompt.
- **Status:** the native pipelines are the primary result.

### 4.6 Analysis (protocol section 8)
- **Rules:** the `analyze_900.py` rules.
  - The dataset means are computed for each cohort, then the cohort macro. The table gives the mean and SD (ddof 1)
    of the 3 cohort macros.
- **Contrasts:**
  - LER minus each method, with a joint paired bootstrap over questions inside the 9 cohort × dataset strata;
  - 20,000 replicates, seed 20261111 (`score_addexp.boot`);
  - a family of 10 (the 8 earlier contrasts plus 2 new ones), with Bonferroni at 99.5%;
  - the common-reader contrasts at 95% only.

---

## 5. Execution record

| Time (UTC) | Event |
|---|---|
| 2026-11-30 09:28 | Protocol v1.0 frozen (`df761e31…`). Dev gate started. |
| 09:35 | Gate stop 1: invalid triple JSON (the library raised `RuntimeError`). **Amendment 1** gives v1.1 (`cc485c2e…`). The 6 rows were set aside. |
| 09:54 | Gate stop 2: an NER list inside a list (the library step `dict.fromkeys` failed). **Amendment 2** gives v1.2 (`79da55ff…`), with the complete step test and the runner safety rule. The 28 rows were set aside. |
| 12:31 | Gate complete under v1.2. Test runs started (`run_test.sh`). |
| 2026-12-01 04:34 | OG-RAG mode T complete: 900/900 in 57,753 s. |
| 15:56 | HippoRAG 2 mode N complete: 900/900 in 40,896 s. |
| 16:00 | Full analysis (`analyze_go.py`): 5/5 checks pass. |
| 16:40 | Cost supplement `reader_variant_full_cost.py` (section 7, item 3). |

- **Run manifests:** each `run_manifest.json` records:
  - the code hashes, protocol v1.2 and the model digest;
  - the external repository commits, both clean;
  - Python 3.10.19, torch 2.5.1 and transformers 5.7.0.
- **Runner refusals:** the runner refuses to start if:
  - the protocol is not frozen;
  - hash randomization is on (the runs use `PYTHONHASHSEED=0`);
  - the mode is not the gate decision;
  - an external repository has a changed or new file (the `pip install -e` folder `src/hipporag.egg-info/` is
    excluded).
- **Infra events:** `study/logs/INFRA_EVENTS.md`.

---

## 6. Cost and comparability
- **Tokens:** prompt tokens plus completion tokens, as Ollama reports them (`prompt_eval_count` + `eval_count`).
  - In reasoning mode (OG-RAG mode T, LER and most earlier baselines), completion tokens include the hidden reasoning.
  - HippoRAG 2 runs in mode N, so it has no reasoning tokens.
- **Time:**
  - GO-v1: the wall time of the query phase and of the indexing phase of each question.
  - The earlier rows: `policy_time_s` of the 900-question study.
  - The GO-v1 runs were on 2026-11-30 and 12-01. The 900-question runs were in November 2026. Both used the same
    server, GPU and Ollama settings.
- **Indexing:**
  - LER and the earlier baselines have no indexing step.
  - HippoRAG 2 and OG-RAG build a new graph for each question. Thus their indexing cost is a cost for each question,
    not a one-time cost.
- **The common-reader rows:** their query cost includes the retrieval-time model calls (section 7, item 3).

---

## 7. Deviations, corrections and notes
1. **The common reader ran inline.**
   - Protocol section 9 lists it as a separate step. It ran in the same pass as each test question, with the same
     evidence and reader.
   - The order changed, but the inputs did not.
2. **The graphs were not kept.**
   - The runner deleted each question's HippoRAG 2 graph folder and OG-RAG ontology files after the question, because
     the runs did not use `--keep-work`. Protocol section 4 names a `save_dir`.
   - Each row keeps the graph summaries: `graph_info`, `hypergraph` and `map_stats`.
3. **The cost of the common-reader rows.**
   - `analyze_go.py` gives these rows the reader cost only. Its code comment says that the retrieval-time calls are
     also kept, but the code does not do this.
   - The supplement `code/analysis_code/reader_variant_full_cost.py` gives the complete cost
     (`READER_VARIANT_FULL_COST.json`). The tables use the complete cost.
   - HippoRAG 2 + common reader: 4,881 tokens and 7.40 s, against 1,791 tokens and 6.53 s for the reader only.
   - OG-RAG: no change, because its retrieval has no model call.
   - No accuracy value changes, and `analyze_go.py` is unchanged.
4. **Answer rates.** Several methods write "no answer" as free text instead of NOT_FOUND (T14). Thus their answer
   rates are too high.
5. **The 8 earlier contrasts.**
   - Their corrected intervals are now at 99.5% (published: 99.375%).
   - Their differences and 95% intervals do not change.
6. **One Ollama error.**
   - One OG-RAG mapping call (question 103/hotpotqa/`5abc095c5542993f40c73c5d`) got HTTP 500.
   - Under the failure policy, the chunk gave no facts.
7. **The OG-RAG empty answers.** 18 OG-RAG answer calls in mode T gave reasoning only, with empty content (2,652–5,584
   characters of reasoning). Their answers are empty and score 0.
8. **The HippoRAG 2 length stop.** One HippoRAG 2 QA call (101/musique/`2hop__43776_162341`) stopped at the
   2,048-token limit and gave a 1,494-word answer.
9. **The gate rows set aside** (6 under v1.0 and 28 under v1.1) are in `study/gate/_stopped_protocol_v1*`. They are
   not used.
10. **Python versions.** Python 3.12 changed the float algorithms of `sum()` and `statistics.stdev`. On Python 3.12 and
    later, 2 values differ in the last bit (section 8).

---

## 8. How to verify

### 8.1 In the package (CPU, standard library, no GPU, no network)

Run these commands from the package root:

```bash
python3 -B recompute/recompute_go_from_export.py     # 19 checks, about 2 minutes
python3 -B tables/make_tables.py --check             # all 15 table files identical
```

| Check | What it tests |
|---|---|
| A1–A3 | The SHA-256 of every package file (except `recompute_outputs/`); the protocol and ontology hashes; the 3 scorer functions, loaded verbatim from `deps/metrics_answer.py`. |
| B1–B3 | 13 rows × the same 900 questions, which are the questions of `manifest_900.csv`. Each run is complete under v1.2, its code files equal its run-manifest hashes, and it has 0 pipeline errors. |
| C1–C2 | The scorer reproduces all 900 published LER scores and all 3,600 GO-v1 scores. |
| D1 | The regenerated `per_question_go.csv` is byte-identical. |
| E1 | All 13 accuracy and cost aggregates. |
| G1 | With m=8, the 8 published contrasts are reproduced exactly. |
| F1 | The 10-contrast F1 and EM families and the 4 secondary contrasts, with all fields. |
| H1 | All diagnostics. |
| I1 | The cost of each row equals the sums of `calls_meta.csv` and `reader_meta.csv`. |
| J1 | The complete query cost of the common-reader rows. |
| K1–K2 | The gate rows are rescored, and the rule gives the recorded decision. |
| R1 | The regenerated `recompute_outputs/` files equal the shipped ones. |

**Python versions:**
- **Python 3.10.19:** all 19 checks pass, and every value is exact.
- **Python 3.13.9:** all 19 checks pass. E1 and K1 use a tolerance of 1e-12, and R1 compares the 2 files that do not
  change.
- Logs: `evidence/`.

### 8.2 Raw data
- **The raw request logs** are in the package:
  - `study/runs/*/calls.jsonl`: each model call, with its full output;
  - `study/runs/*/reader_requests.jsonl`: each common-reader call, with its prompt and output;
  - `study/runs/*/extract_cache.jsonl`;
  - and the same files for the gate and plumbing runs.
- `RAW_FILES.tsv` lists each raw file with its source path, SHA-256 and size.
- The call tables `calls_meta.csv` and `reader_meta.csv` come from these logs. `calls_meta.csv` has no output text,
  but it gives the length and SHA-256 of each output, and the recompute check I1 links them to the rows.

### 8.3 On the server
- `evidence/server_checks.json`: 19 of 19 pass.
  - the protocol hashes;
  - the code hashes against all 6 run manifests;
  - the external repository commits, with no tracked file changed;
  - `make_ograg_core.py --check`;
  - the hashes of the analysis script and its inputs;
  - the gold subsets, each line identical to its source line;
  - the call tables, with one row for each line of the source log;
  - every study file is in the package.
- **Full analysis:**
  `cd C/analysis_code && PYTHONHASHSEED=0 /home/jovyan/anaconda3/envs/graphrag/bin/python analyze_go.py`.
- **Run again from the start (GPU, about 30 h):**
  1. Run `S/run_gate.sh`.
  2. Run `S/run_test.sh`.
  3. Run the analysis.

  These scripts refuse to start if the protocol or the ontology has changed.

---

## 9. Package contents and original locations

| Package path | Original location | Content |
|---|---|---|
| `HANDOVER.md` | also `S/HANDOVER.md` | This report |
| `MANIFEST.sha256` | — | SHA-256 of every file in the package |
| `RAW_FILES.tsv` | — | The raw files: package path, source path, kind, SHA-256 and size |
| `tables/` | — | `make_tables.py`, 14 CSV tables, `TABLES.md` |
| `code/` | `C/` | `go_common.py`, `go_runner.py`, `go_gate.py`, `hippo_adapter.py`, `ograg_adapter.py`, `make_ograg_core.py`, `ograg_core.py`, `ograg_core_provenance.json` |
| `code/analysis_code/` | `C/analysis_code/` | `analyze_go.py`, `reader_variant_full_cost.py` |
| `study/` | `S/` | **The complete study folder:** the protocol v1.2 and its hash file, the ontology, `run_gate.sh`, `run_test.sh`, `logs/`, `plumbing/`, `gate/`, `runs/` and `analysis/` (including the superseded partial analysis of 2026-12-01 08:10 UTC) |
| `study/runs/{ograg_T,hipporag_N}/` | `S/runs/…` | `rows.jsonl` (900 records), `calls.jsonl`, `reader_requests.jsonl`, `extract_cache.jsonl`, `run_manifest.json`, `status.txt`; plus the derived `calls_meta.csv` and `reader_meta.csv` |
| `deps/` | `R/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py`, `R/cessa_phase1/evaluation/metrics_answer.py`, `R/reports/ler_tkde_validation_v1/addexp_v1_oct28/code/score_addexp.py`, `…/alias_sensitivity_v1/mapping/alias_refs.json` | The scorer, its metrics, the bootstrap and the alias references |
| `deps/study_900/` | `R/reports/ler_tkde_validation_v1/adapted_baselines_900_v1/{outputs,manifest}/` | `per_question.csv`, `RESULTS_900.json`, `manifest_900.csv` |
| `deps/gold/` | `R/reports/recover_untouched_test_v1/cohorts/seed{101,102,103}/`, `R/data/benchmarks/full_validation/` | The exact source lines of the 900 test questions and the 30 dev questions |
| `recompute/`, `recompute_outputs/` | — | The recompute script and its outputs on Python 3.10 |
| `evidence/` | — | `server_checks.json`, `COPIED.tsv`, `analyze_go_full.log`, the recompute logs for Python 3.10 and 3.13 |

---

## 10. Facts for the manuscript (do not edit `.tex` files from this package without the author)

**The two baselines:**
- **HippoRAG 2:**
  - B. J. Gutiérrez et al., "From RAG to Memory: Non-Parametric Continual Learning for Large Language Models", 2025.
  - Official code `OSU-NLP-Group/HippoRAG`, commit `d5c8329`.
  - [Verify the citation details before use.]
- **OG-RAG:**
  - K. Sharma, P. Kumar and Y. Li, "OG-RAG: Ontology-Grounded Retrieval-Augmented Generation for Large Language
    Models", EMNLP 2025.
  - Official code `microsoft/ograg2`, commit `768048b`.
  - [Verify the citation details before use.]

**Adaptations that the manuscript must disclose:**
1. **The same frame as for the other baselines:** the closed pool of each question (10–20 passages); gemma4 through
   Ollama with greedy decoding; BGE-M3 dense embeddings; the same EM/F1 scoring.
2. **A graph for each question:** each method builds a new graph or hypergraph for each question, from its pool only.
3. **The reasoning mode:** the dev gate chose it before the test, and each method got its better mode (HippoRAG 2: off;
   OG-RAG: on).
4. **HippoRAG 2:**
   - official code, unchanged, with default hyperparameters and the paper's top-k settings;
   - no IRCoT steps;
   - the replacement of unreadable OpenIE outputs with empty results (269 cases; the test runs made 20,174 extraction
     model calls).
5. **OG-RAG:**
   - our 7-class Wikidata-style ontology, because the datasets have none;
   - chunks of 2,048 tokens;
   - the removal of `null` values;
   - the added short-answer line, because the paper used an LLM judge and we use EM/F1.
6. **Secondary analysis:** the same final reader on each method's evidence.

**Limits stated in advance (protocol section 10):**
1. The ontology is ours.
2. The pools are small, but both methods were designed for larger corpora.
3. The models are not the original ones.
4. OG-RAG has the short-answer line.
5. There is one execution.

**Table input:** use T1 for the main table, T7 for the contrasts and T11 for the cost.

---

## 11. [Missing / Unverified]
- **[Missing]** The HippoRAG 2 graphs and the OG-RAG ontology files of the test questions. The runner deleted them
  after each question (section 7, item 2). Only their summaries exist.
- **[Unverified in the package]** The embedding weights.
  - The protocol gives only a prefix of the SHA-256 of `model.safetensors` (`993b2248…`).
  - The run manifests do not record the weights hash.
- **[Unverified in the package]** The leakage check of the fact-filter examples. The protocol states the result (section
  4.2), but its evidence file is not in the package.
- **[Not estimated]** Run-to-run variation. There is one execution for each new method.
- **[Unverified]** The citation details in section 10.
- **[Not in this package]** The whole-pool study (WP-v1). It is a separate study, still running on 2026-12-02.
