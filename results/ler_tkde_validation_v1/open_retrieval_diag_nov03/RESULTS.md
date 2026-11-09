# Open-retrieval diagnostic: why LER gains little, and conditioned re-retrieval

Date: 2026-11-03.

* **Data:** AV4, cohort 1, open retrieval at P = 20 and P = 50.
* **What ran:** retrieval and selection only (`code/diag_conditioned_retrieval.py`). No reader, no LLM, no accuracy.
* **Status:** exploratory. Cohort 1 has been examined before.
* **Check:** the script reproduced the recorded LER selection on 1,418 of 1,418 abstentions.

## Why the gain is low

LER can only re-select from the retrieved pool, and in open retrieval the pool usually lacks a supporting passage (Class C).

| Budget | Abstentions | Class C | LER answers in Class C | LER answers in Class B |
|---|---:|---:|---:|---:|
| P = 20 | 711 | 568 (80 %) | 14 (2.5 %), 1 exact | 42 / 83 (51 %) |
| P = 50 | 707 | 478 (68 %) | 13 (2.7 %), 1 exact | 78 / 161 (48 %) |

In closed pools, LER answers 515 of 1,056 Class-B abstentions (49 %). So it works as well as before where it can work; open
retrieval mostly hands it cases it cannot fix.

## Conditioned re-retrieval

On abstention, retrieve R more passages from the corpus with LER's own query (question + "Already known:" E0 snippets),
using the same BM25 + BGE-M3 fusion. Then run the unchanged LER selection (k = 2) over pool + new passages.

The control adds the same number of passages from a question-only pool of size P + R.

**Outcome: all annotated support among E0 + the 2 added passages.**

| Abstentions | n | LER now | + 10 conditioned | + 10 question-only | + 20 conditioned | + 20 question-only |
|---|---:|---:|---:|---:|---:|---:|
| P = 20, all | 711 | 110 | **251** | 139 | 272 | 153 |
| P = 20, Class C | 568 | 0 | **145** | 32 | 168 | 46 |
| P = 20, Class B | 83 | 50 | 46 | 47 | 44 | 47 |
| P = 50, all | 707 | 160 | **283** | 179 | 298 | 189 |
| P = 50, Class C | 478 | 0 | **131** | 20 | 148 | 32 |
| P = 50, Class B | 161 | 92 | 84 | 91 | 82 | 89 |

Class C by dataset, + 10 conditioned versus + 10 question-only:

| Dataset | P = 20 | P = 50 |
|---|---|---|
| 2Wiki | 97 vs 12 of 263 | 96 vs 10 of 235 |
| HotpotQA | 22 vs 11 of 57 | 18 vs 5 of 36 |
| MuSiQue | 26 vs 9 of 248 | 17 vs 5 of 207 |

For MuSiQue at P = 20, the support is among the candidates in 50 of 248 cases, but the k = 2 budget completes it in only 26.

## Reading

* **Conditioning is what helps, not merely more passages.** The E0 snippets name the bridge entity that the question lacks.
* **Small cost in Class B:** new passages sometimes displace a needed pool passage, −4 at P = 20 and −8 at P = 50.
* **MuSiQue is limited by the two-passage budget and by its three- and four-hop questions.**
* **Not yet shown:**
  * Support completeness is not accuracy. In closed pools, about half of repairs with complete visible support became exact answers.
  * The effect on F1, EM and wrong answers needs a reader run.
  * The corpora are cohort-derived (3,341–6,897 passages), not full Wikipedia.
