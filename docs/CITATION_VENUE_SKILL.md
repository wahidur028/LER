---
name: citation-venue-check
description: Verify every reference in the attached literature survey against the real papers, find missed related work, and recommend a target journal for the LER manuscript. Produces a single report.md.
---

# Citation verification and venue selection for the LER manuscript

You are given one attached file: `LITERATURE_SURVEY_AND_SOTA.md`, the literature survey for a
manuscript we are preparing. Your job is to check it against the real world using web search and
produce **one file, `report.md`**, in exactly the format of §4 below. Do not rewrite the survey
itself; report on it.

## 1. What the paper is (context for judging fit)

**Local Evidence Repair (LER)** — an empirical NLP/IR systems paper on retrieval-augmented
generation. When a frozen retrieve–rerank–read pipeline abstains (`NOT_FOUND`) on a multi-hop
question, the missing evidence is usually already in the retrieved-but-discarded candidate pool.
LER re-ranks that pool with the same cross-encoder, conditioned on the question plus the evidence
already selected, appends the top 2 documents, and re-reads with the same LLM — zero new retrieval
calls, committed answers never touched. Evaluated on HotpotQA, 2WikiMultihopQA, MuSiQue with
open-weight models (gemma ~8B and qwen3:30b readers, BGE-M3 retriever, bge-reranker-v2-m3);
held-out macro F1 0.497 → 0.614 over 4,500 questions; includes a diagnosis of why long-context
prompting appeared to fail (a pipeline artifact), a measured cost/accuracy trade-off, and negative
results. No component is fine-tuned. Style: measured claims, ablations, reproducibility package on
GitHub.

## 2. Task A — verify every citation

For **each** work cited anywhere in the survey (the §8 reference list and any method named in the
text, e.g. Self-RAG, FLARE, IRCoT, Adaptive-RAG, and the benchmark papers):

1. Web-search the title and authors. Find the authoritative record: ACL Anthology, arXiv,
   OpenReview, IEEE Xplore, ACM DL, or the publisher page.
2. Confirm or correct: full author list, exact title, venue (prefer the published venue over the
   arXiv preprint when both exist), year. Record the URL you used as proof.
3. Spot-check the attribution: does the paper actually say what the survey says it says (its
   mechanism, and any number quoted from it)? One sentence per paper: "attribution accurate" or
   what is off.
4. Write a clean BibTeX entry.

Hard rules: **never invent or "repair" a citation from memory** — if you cannot find the paper,
mark it `UNVERIFIED — likely does not exist as cited` and move on; if you find a similar but
different paper, say so explicitly; every verdict carries a URL.

## 3. Task B — missed related work, and Task C — venue

**B.** Search for 2024–2026 work the survey misses that a reviewer would expect: false abstention /
unanswerability / abstention calibration in RAG; corrective or self-refining RAG; rerank-again or
retrieval-reuse methods; "evidence is already retrieved" observations; long-context vs retrieval
debates. List at most 10, each with one line on why it matters to this paper and where it would be
cited.

**C.** We plan to submit to **IEEE Transactions or another top-10 Q1 journal** (an A* conference is
the fallback). Evaluate realistic homes for an empirical RAG systems paper, at least: IEEE TKDE,
IEEE TASLP, IEEE TNNLS, IEEE TAI; ACM TOIS; Information Processing & Management; Knowledge-Based
Systems; Artificial Intelligence (AIJ); Information Fusion; Expert Systems with Applications; TACL.
For each: current quartile and impact factor (verify by search — do not recall), scope fit for this
specific paper (check that the venue has actually published RAG/LLM-QA papers recently; name one or
two), typical first-decision time, open-access fee if unavoidable, and page/format constraints.
Exclude venues whose scope does not fit, and say why. Recommend **one primary target and one
backup**, each with a two-sentence justification. Note explicitly if any IEEE option is a poor fit,
rather than forcing one.

## 4. Output — `report.md`, exactly this skeleton

```markdown
# Citation verification and venue report — <today's date>

## 1. Verdict summary
- references checked: N · verified correct: N · corrected: N · unverified/suspect: N

## 2. Reference-by-reference table
| # | Citation as given in survey | Verdict (ok / corrected / UNVERIFIED) | Correction | Attribution check | Proof URL |

## 3. Corrected BibTeX (complete, ready to use)
```bibtex
...every verified entry...
```

## 4. Missing related work worth adding
| Paper (authors, venue, year) | Why it matters here | Where to cite | URL |

## 5. Venue assessment
| Venue | Quartile / IF (year of data) | Scope fit for this paper | Recent similar paper(s) | First decision time | Notes |

## 6. Recommendation
Primary: <venue> — <two sentences>.
Backup: <venue> — <two sentences>.
Conference fallback worth considering: <one line>.

## 7. Caveats
<anything you could not verify, paywalls hit, conflicting information>
```

Work through every reference before writing the report; do not stop at the first few. If the chat
runs long, finish the table before polishing prose. The report will be archived in the project
repository and used verbatim to build the manuscript's bibliography, so precision beats speed.
