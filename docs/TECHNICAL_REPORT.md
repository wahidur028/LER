# Local Evidence Repair for False Abstention in Multi-Hop RAG
## Technical report v2 — the source document for the manuscript

**Date:** 2026-09-30 · **Supersedes** v1 (2026-09-28).
**Status:** all planned experiments complete (E1–E12 plus the three-cohort held-out campaign).
**Scope note:** this report presents the finished system and its evidence. The full development
history, including unsuccessful attempts and every bug found and fixed along the way, is in
`PROJECT_HISTORY.md` and is deliberately kept out of this document.

---

## 0. How to use this document

This is the single source of truth for drafting the manuscript. Every number is measured, none are
estimates, and §17 traces each one to the file and command that produced it.

**Naming.** The paper name of the method is **Local Evidence Repair (LER)**. The code and result
directories call it a "cascade"; do not use that word in the paper. On-disk names are kept in §17 so
artifacts remain findable.

**Recommended title**

> **The Missing Evidence Is Already Retrieved: Local Repair of False Abstention in Multi-Hop
> Retrieval-Augmented Generation**

with the scope qualification of §11.2 stated in the abstract (the claim in the title is a property of
high-recall retrieval, quantified in §11).

| Report section | Paper section |
|---|---|
| §1–§2 | Introduction |
| §3–§4 | Problem statement and motivating analysis |
| §5 | System architecture and method |
| §6 | Experimental setup |
| §7–§8 | Main results and ablations |
| §9 | The context-ceiling study (second finding) |
| §10 | Efficiency and resources |
| §11 | Generalization: reader family and open domain |
| §12 | Comparison with published methods |
| §13 | Answer-quality audit |
| §14 | Error analysis |
| §15 | Related work |
| §16 | Claims register — governs what may be written anywhere |
| §17 | Reproducibility trace |

---

## 1. Summary

A strong multi-hop RAG pipeline (BGE-M3 hybrid retrieval → cross-encoder reranking → a 9B reader)
abstains with an explicit `NOT_FOUND` on about a third of HotpotQA, 2WikiMultihopQA and MuSiQue
questions. We show that in the closed-pool setting these abstentions are **never** retrieval
failures: in 34.8% of them every gold document was already in the reader's prompt, and in the
remaining 65.2% the missing document was already in the candidate pool the retriever had fetched and
the reranker had discarded. We propose **Local Evidence Repair**: on abstention only, keep the
selected documents, re-score the discarded pool with a cross-encoder conditioned on the question
*and the evidence in hand*, promote candidates whose title appears verbatim in that evidence, append
the top *k*, and re-read. The repair issues zero retrieval calls and never removes evidence, so
non-abstaining answers are preserved by construction and gold coverage is monotone.

On three disjoint held-out cohorts of 1,500 questions each, drawn from questions never used in
developing the method, LER raises macro F1 from 0.497 to 0.614 (mean **+0.118**, every 95% CI
excluding zero), converts 41% of abstentions into answers of which 75.5% are exactly correct and
85.3% are judged correct by an independent model, and changes zero non-abstaining answers. Under the
same retriever and reader it outperforms re-implemented IRCoT by +0.170 and Adaptive-RAG by +0.139
macro F1 at roughly half their token cost and latency (46–56% of their tokens, 47–50% of their
latency).

A second, unplanned finding emerged and is reported with equal weight. The apparent failure of
long-context prompting in this system — accuracy collapsing when the whole pool is shown to the
reader — is **not** a model limitation. Prompts occupy under 1% of the reader's native context
window; the collapse is caused by the reading pipeline itself (a hard document cap, a sentence
filter, a bounded candidate-answer list). With those constraints removed, simply reranking 16
documents into the prompt matches LER's accuracy. The two strategies then differ on cost, not
accuracy: LER uses 14% fewer tokens and buys each additional correct answer at ~55% of the token
price, while the context-budget strategy is ~50% faster in wall-clock and needs no cross-encoder at
inference. Neither dominates; §10 states the trade-off precisely.

---

## 2. Contributions

**C1 — A measured decomposition of multi-hop abstention** into reader failure (A), selection failure
(B) and retrieval failure (C), on all 1,517 held-out abstentions: pooled A 32.6%, B 67.4%,
C 0% (per cohort 34.8/65.2/0, 34.2/65.8/0, 28.9/71.1/0; recomputed 2026-10-01 by
`supplement_numbers.py`, which reproduces every published macro) in the
closed-pool setting, and A 9–11%, B 8–16%, C 74–83% under open-domain retrieval, scaling with
first-stage recall. This is the paper's empirical core and reframes "retrieval failure" as
predominantly *mis-ranked* retrieval wherever recall is high.

**C2 — Local Evidence Repair**: an abstention-triggered, retrieval-free, monotone repair of the
incumbent evidence set with two separable ranking signals, reaching 88.9% of the oracle ceiling at
k=2. It carries two guarantees a reviewer can verify in the released predictions: zero non-abstaining
answers changed (4,500 questions) and zero coverage regressions (483 triggers).

**C3 — The context-ceiling analysis**: a controlled attribution of long-context failure to the
reading pipeline rather than the model (window sweep, constraint-lifting one at a time, oracle
position test), with the practical corollary that prompt length costs prefill time (144 µs/token)
and host RAM but not GPU memory, which is reserved by the configured window instead.

**C4 — Protocol and artifacts**: an exposure-registry procedure for constructing held-out cohorts on
heavily reused benchmarks, pre-registered configuration with an honest independent replication of a
post-hoc hyperparameter observation (§8.3), and full release of predictions, manifests and scorers.

What is *not* claimed: novelty of any individual component (cross-encoders, title links,
hop-conditioned scoring and refusal-triggered routing all exist), state-of-the-art absolute numbers,
or general superiority over context-budget prompting (§10 is a trade-off, not a win).

---

## 3. Problem formulation

A multi-hop question *q* arrives with a candidate pool **P** (the benchmark's 10–20 paragraphs in
the closed-pool setting; the top-*P* of a retriever in the open-domain setting). A reranker ρ selects
the incumbent set **E**₀ = top-*m* by ρ(*q*, *d*), *m* = 4. A reader *g* returns *a* = *g*(*q*, **E**₀)
∈ 𝒜 ∪ {⊥}, where ⊥ is the literal string `NOT_FOUND`. With gold support **G**(*q*):

| Class | Condition | Meaning | Correct remedy |
|---|---|---|---|
| **A** | **G** ⊆ **E**₀ | reader failure on sufficient evidence | re-read; retrieval wasted |
| **B** | **G** ⊄ **E**₀, **G** ⊆ **P** | fetched but mis-ranked | re-rank **P** \ **E**₀; no retrieval needed |
| **C** | **G** ⊄ **P** | genuinely not retrieved | more or better retrieval |

The central empirical claim: wherever first-stage recall is high, |A| + |B| ≫ |C|, so the standard
remedy — issue new queries — solves the wrong problem. The reason B exists at all is structural: for
a bridge question, the hop-2 document often shares no wording with *q* (the question never names the
bridge entity), so ranking by ρ(*q*, ·) systematically demotes exactly the document that is needed.
In a measured worked example the correct document ranked **last of six** under ρ(*q*, ·) because all
five distractors matched the question's surface wording and it did not.

---

## 4. Motivating analysis (closed pool, held out)

Measured post hoc on the 483 abstentions of held-out cohort seed101; gold is used only in analysis,
never at inference.

| Class | Count | Share |
|---|---:|---:|
| A — every gold document already in the prompt | 168 | **34.8%** |
| B — all gold in the pool, not selected | 315 | **65.2%** |
| C — a gold document missing from the pool | 0 | 0.0% |

The same partition on the other two cohorts (added 2026-10-01, `supplement_numbers.py`):

| Cohort | Triggers | A | B | C | A % | B % |
|---|---:|---:|---:|---:|---:|---:|
| seed101 | 483 | 168 | 315 | 0 | 34.8 | 65.2 |
| seed102 | 529 | 181 | 348 | 0 | 34.2 | 65.8 |
| seed103 | 505 | 146 | 359 | 0 | 28.9 | 71.1 |
| **pooled** | **1,517** | **495** | **1,022** | **0** | **32.6** | **67.4** |

(The scorer's own third bucket, "no gold among the four selected", is 6 / 3 / 3 triggers and is a
sub-case of B, since the closed pool contains the gold by construction.) Coverage after repair:
full 355 / 408 / 391, coverage lost 0 on every cohort.

100% of closed-pool abstentions are recoverable without any retrieval call. (C = 0 is partly by
construction — the benchmark pool contains the gold — which is exactly why §11.2 repeats this
analysis under real retrieval.) Two further measured facts motivate the design: among class B, the
missing document's title appears verbatim inside the text of **E**₀ in the majority of cases (the
structural bridge cue), and a prior global evidence-set search on the same abstentions *destroyed*
already-complete evidence in 25 of 30 class-A cases while spending 231–416 retrieval calls per
question — global search is both expensive and harmful when the defect is local.

---

## 5. System architecture and method

**Figure 1 (manuscript figure F2).** How the system works, end to end. Blue is the frozen backbone;
amber is Local Evidence Repair, entered *only* on the exact abstention sentinel. The repair stage
touches nothing outside the already-retrieved pool **P** — note the absence of any arrow back to
retrieval — and evidence only ever grows (**E**₀ ⊆ **E**₁).

```mermaid
flowchart TD
    Q(["question q"]) --> S["sparse search (BM25), top-20"]
    Q --> D["dense search (BGE-M3 hybrid), top-20"]
    S --> P["pool P: deduplicated candidates (≤20)<br/><i>everything below happens inside P</i>"]
    D --> P
    P --> R["cross-encoder rerank ρ(q, d)<br/>(bge-reranker-v2-m3)"]
    R --> E0["E₀ = top-4 selected evidence"]
    R -.->|"discarded (mean 10.5 docs)"| C["P ∖ E₀ — retrieved, then dropped"]
    E0 --> G["reader g(q, E₀) — gemma4, temp 0"]
    G -->|"a ≠ ⊥ &nbsp; (66.3%)"| A1(["answer a returned <b>unchanged</b><br/>preservation by contract"])
    subgraph REP["Local Evidence Repair — zero retrieval calls"]
        direction TB
        SC["re-score every c ∈ P ∖ E₀ with the <b>same</b> reranker,<br/>new query: ρ(q ⊕ σ(E₀), c)<br/>σ = 220-char snippet of each incumbent doc"]
        SC --> O["order candidates: title mentioned verbatim<br/>in E₀'s text first, then by score"]
        O --> E1["E₁ = E₀ ∪ top-k &nbsp;(k = 2, pre-registered)<br/>monotone: E₀ ⊆ E₁, coverage cannot drop"]
        E1 --> G2["grounded re-read g′(q, E₁) — <b>same gemma4</b>,<br/>called again with stricter rules: verbatim quote<br/>required, string-level grounding check,<br/>one retry, no verify call"]
    end
    G -->|"exact NOT_FOUND ⊥ &nbsp; (33.7%)"| SC
    C --> SC
    G2 --> A2(["answer, or ⊥ kept"])

    classDef backbone fill:#e8eef7,stroke:#7a93b5,color:#1a2b45;
    classDef repair fill:#fff3dc,stroke:#d99a2b,color:#4a3000;
    classDef out fill:#e6f4e8,stroke:#4d9e55,color:#173d1b;
    class Q,S,D,P,R,E0,G,C backbone;
    class SC,O,E1,G2 repair;
    class A1,A2 out;
    style REP fill:#fffdf4,stroke:#d99a2b,stroke-dasharray:4 3;
```

Cost printed on the diagram's amber path, per triggered question: **0 retrieval calls**, mean
**10.5 cross-encoder pairs**, **1–2 generation calls** (≈ 10 s); since only *p*⊥ = 0.337 of
questions trigger, the expected extra cost per question is ≈ 3.4 s (§5.3, §10). The two green
terminals carry the two contracts verified at scale: 0 of 4,500 non-abstaining answers changed, and
0 coverage regressions in 483 triggers.

### 5.1 Components

| Component | Implementation | Parameters | Role |
|---|---|---|---|
| Sparse retrieval | BM25 over the pool | — | lexical first stage |
| Dense retrieval | `BAAI/bge-m3` (hybrid with sparse, α = 0.5) | 568M | semantic first stage |
| Reranker | `BAAI/bge-reranker-v2-m3` cross-encoder, max length 512, batch 8–16 | 568M | selects **E**₀; reused unchanged by LER |
| Reader | `gemma4:latest` = Gemma 4 E4B (8.0B total, ≈4.5B active; Q4_K_M; Ollama id c6eb396dbd59) served by Ollama 0.34.2; temperature 0, top-p 1, top-k 1, seed 42 | 8B total | answers or emits ⊥ |
| LER: hop completion | `hop_completion.py` | none learned | ranks **P** \ **E**₀ |
| LER: grounded reader | `reader.py` | none learned | answers with a quote requirement and a string-level grounding check |

**No component is fine-tuned in this work.** Everything is an off-the-shelf public checkpoint, which
is what makes the release reproducible without custom weights.

Software stack: Python 3.10.19, torch 2.5.1 (CUDA), transformers 5.7.0, Ollama 0.34.2; one NVIDIA
A100-SXM4-40GB; Linux 5.4. GPU residency: dense retriever ≈ 2,434 MiB, reranker ≈ 2,530 MiB, reader
≈ 5,331 MiB at the served 32k window.

### 5.2 The backbone (frozen)

```
q ──► sparse.search(q, 20) ─┐
                            ├─ dedup ─► ρ(q, d) over ≤20 candidates ─► E₀ = top-4 ─► g(q, E₀) ─► a | ⊥
q ──► dense.search(q, 20) ──┘
```

Per question: 2 retrieval calls, ≤20 cross-encoder pairs, 1–2 generation calls, ≈ 6.3 s. The reader's
prompt formatter, candidate-answer extraction and abstention parser are inherited unchanged from the
archived pipeline (`cessa_phase1/agents/answer_agent.py`); §9 studies their constraints explicitly.

### 5.3 Local Evidence Repair

```
if a ≠ ⊥ : return a                        # preservation by contract — repair never sees it
C  ← P \ E₀                                # already retrieved, discarded
s  ← ρ( q ⊕ σ(E₀), c )  for c ∈ C          # evidence-conditioned scoring; σ = 220-char/doc snippet
L  ← { c ∈ C : title(c) ⊂ text(E₀) }       # structural link (verbatim title mention)
order ← [c ∈ L by s] ++ [c ∈ C∖L by s]     # linked candidates first, score order within groups
E₁ ← E₀ ∪ order[1..k]                      # monotone: E₀ ⊆ E₁, k = 2 pre-registered
return g′(q, E₁)                           # grounded reader; ⊥ if still unanswerable
```

The grounded reader *g′* is not a new model: it is the same served gemma4, invoked a second
time on the augmented evidence under a stricter prompting contract. It shows full paragraphs, supplies the heuristic answer type, lists options
named in comparison questions as admissible answers, requires a verbatim supporting quote, and admits
an answer only if the quote is found in the evidence and the answer string is grounded in it (one
retry on ⊥; no LLM verification call — §8 shows it harmful).

**Properties.** (i) Preservation: non-abstaining answers cannot change — verified, 0 of 4,500.
(ii) Monotone coverage: **E**₀ ⊆ **E**₁ — verified, 0 regressions in 483 triggers. (iii) Retrieval-
free: 0 retrieval calls in repair. (iv) Bounded: |**P**|−*m* cross-encoder pairs (mean 10.5) and 1–2
generation calls per trigger. Expected extra cost per question = *p*⊥ · per-trigger cost, with
*p*⊥ = 0.337 measured, ≈ 3.4 s/question.

### 5.4 Configuration (all fixed on development data before the held-out draw)

trigger = exact `NOT_FOUND`; *m* = 4; *k* = 2; ranking = evidence-conditioned CE with link-first;
reader = grounded with retry, without verification; stages = repair only (no separate re-read pass,
which development showed adds cost without accuracy).

---

## 6. Experimental setup

### 6.1 Data and the exposure registry

Datasets: HotpotQA (distractor), 2WikiMultihopQA, MuSiQue-Ans; official dev sets as the question
universe (7,405 / 12,576 / 2,417). Closed-pool setting: each question's own 10/10/20 paragraphs.

Held-out construction: an **exposure registry** scanned every artifact of the work that developed or
evaluated LER (140 files) for benchmark question IDs, each validated against the dataset's true ID
universe; all matches excluded (945 / 972 / 858 questions). Three **disjoint** cohorts of 500 per
dataset per seed were then drawn (pairwise overlap 0, SHA-256-frozen).

**Mandatory disclosure.** A broader scan found 100% of all three dev sets appear somewhere in this
project's history, because a *prior* system's support-unit model was trained on splits carved from
them. LER and its backbone use no component trained on that data (verified: zero references in the
method; the backbone uses the heuristic extractor). The paper must say: *test questions are disjoint
from everything used to develop, tune or evaluate the proposed method; they are not disjoint from
data used to train a component of the prior baseline, which therefore holds a contamination advantage
on these questions.* Never write "untouched by any part of this project".

### 6.2 Metrics and statistics

Official SQuAD-style normalization (`cessa_phase1/evaluation/metrics_answer.py`); MuSiQue scored
best-over-aliases; macro = equal dataset weight. CIs: paired stratified question bootstrap
(resample within dataset, average dataset means), 20,000 replicates, fixed seeds. All predictions are
written to disk before gold is opened; the runners never load gold (the two oracle diagnostics that
do are labelled and gated behind explicit flags).

---

## 7. Main results (held out)

### 7.1 End-to-end conditional QA

| Seed | n | Backbone F1 | **LER F1** | Δ macro F1 [95% CI] | Backbone EM | LER EM | Triggers | Unanswered after | Answers changed |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 101 | 1500 | 0.5068 | **0.6104** | +0.1036 [0.0888, 0.1187] | 0.4160 | 0.5087 | 483 | 299 | 0 |
| 102 | 1500 | 0.4836 | **0.6063** | +0.1228 [0.1071, 0.1390] | 0.4020 | 0.5133 | 529 | 313 | 0 |
| 103 | 1500 | 0.4999 | **0.6261** | +0.1262 [0.1108, 0.1421] | 0.4133 | 0.5267 | 505 | 283 | 0 |
| **mean** | 4500 | 0.4968 | **0.6143** | **+0.1175** | 0.4104 | 0.5162 | 1517 | 895 | **0** |

Abstentions fall 1,517 → 895 (−41%). Development (three dev300 cohorts) had predicted +0.112; the
held-out mean is +0.118 — the estimate replicated out of sample, which is the single most important
sentence in the results section.

### 7.2 Per dataset (mean of three seeds)

| Dataset | Backbone F1 | LER F1 | Δ | Seed range |
|---|---:|---:|---:|---|
| HotpotQA | 0.6877 | 0.7423 | +0.0546 | +0.043 … +0.062 |
| 2WikiMultihopQA | 0.4887 | 0.7097 | **+0.2210** | +0.177 … +0.257 |
| MuSiQue | 0.3139 | 0.3909 | +0.0770 | +0.072 … +0.080 |

The ordering is stable across seeds and tracks the abstention rate and the availability of the
structural link. Always report this table; the macro number alone hides it.

---

## 8. Ablations (seed101, 483 triggers, trigger-subset macro F1)

| Configuration | Answered | Exact | Zero-F1 | **F1** | Gen calls | Latency | Error rate of admitted |
|---|---:|---:|---:|---:|---:|---:|---:|
| *oracle: gold documents added* | 222 | 168 | 28 | *0.4428* | 1.57 | 9.7 s | 0.126 |
| k = 4 | 208 | 157 | 23 | 0.4315 | 1.60 | 10.3 s | 0.111 |
| k = 3 | 203 | 154 | 24 | 0.4219 | 1.61 | 10.1 s | 0.118 |
| **LER (k=2, pre-registered)** | 184 | 139 | 20 | **0.3937** | 1.65 | 10.2 s | 0.109 |
| CE on question + link | 183 | 139 | 18 | 0.3889 | 1.64 | 10.2 s | 0.098 |
| re-read **E**₀ first, then repair | 193 | 140 | 27 | 0.3879 | 3.39 | 19.5 s | 0.140 |
| k = 2, no reader retry | 167 | 134 | 12 | 0.3712 | **1.00** | **6.2 s** | **0.072** |
| CE + evidence, no link | 160 | 122 | 17 | 0.3560 | 1.69 | 10.3 s | 0.106 |
| link only, no cross-encoder | 168 | 125 | 21 | 0.3308 | 1.69 | 10.1 s | 0.125 |
| k = 1 | 150 | 106 | 19 | 0.3236 | 1.71 | 10.3 s | 0.127 |
| prior (non-grounded) reader | 176 | 129 | 20 | 0.3208 | 1.67 | 8.9 s | 0.114 |
| CE on question only (plain reranker) | 135 | 90 | 21 | 0.2683 | 1.74 | 10.7 s | 0.156 |
| + yes/no verification call | 83 | 62 | 7 | 0.2080 | 2.02 | 11.5 s | 0.084 |
| *random k documents* | 85 | 59 | 15 | *0.1885* | 1.83 | 10.8 s | 0.176 |
| re-read only, no repair | 53 | 28 | 16 | 0.1177 | 1.88 | 10.2 s | **0.302** |

All paired deltas vs LER, 20k-replicate bootstrap: significant for random (+0.205), re-read-only
(+0.276), verification (+0.186), plain reranker (+0.125), prior reader (+0.073), k=1 (+0.070),
link-only (+0.063), no-link (+0.038); not significant for no-retry (+0.023), CE-question+link
(+0.005), re-read-then-repair (+0.006), k=3 (−0.028); k=4 better (−0.038, CI excludes 0); oracle
better (−0.049).

### 8.1 Component attribution

Over the plain reranker (0.2683): the link alone adds +0.121, evidence conditioning alone +0.088,
both together +0.125 — **substantially redundant signals identifying overlapping bridge documents**,
each significant on its own. State the sub-additivity explicitly; it pre-empts "why both?". LER sits
at 88.9% of the oracle ceiling at k=2 and 97.4% at k=4, between a behaving floor (random 0.189) and
ceiling (oracle 0.443).

### 8.2 Negative results (report each in one to two sentences)

The yes/no LLM verification call is harmful (0.394 → 0.208): it buys 2.5 points of precision at a
catastrophic recall cost. A separate re-read of **E**₀ before repairing is worthless alone (0.118,
30.2% error rate) and adds nothing significant in front of the repair at double the generation cost.
The reader retry is not statistically justified and *raises* the admitted-answer error rate (10.9%
vs 7.2%); the no-retry variant is the efficiency operating point (1.00 gen calls, 6.2 s). A
label-free adaptive-k rule (add one document per unmet question requirement) underperforms every
fixed k (0.320): it chooses k=1 on 94% of triggers, i.e. the requirement-counting signal is far too
conservative.

### 8.3 The k finding and its independent replication — a pre-registration story to tell

On seed101, k=4 significantly beats the pre-registered k=2 (+0.038, CI excludes zero) at identical
cross-encoder and generation cost. Because this was observed *on the held-out set*, we refused to
promote it and instead re-ran k ∈ {2,3,4} on seed102's 529 triggers, where k had never been selected:
k=2 0.3918, k=3 0.3786, k=4 0.4196 — k=4 − k=2 = **+0.028 [−0.006, +0.063], not significant**. The
direction agrees; the significance does not replicate. The headline therefore stays k=2, the sweep is
reported as suggestive, and the episode itself is worth two sentences in the paper as evidence the
evaluation protocol was followed even when it cost us a better number.

---

## 9. Second finding: the context ceiling is the pipeline, not the model

Motivation: in the efficiency study (§10), accuracy rose with reranked documents, stopped exactly at
K=8, and collapsed to 0.335 when the whole pool was shown. The obvious explanation — "the model
cannot handle long context" — is testable, and it is false here.

**M1, served context window: refuted by sweep.** At fixed K=4, num_ctx ∈ {4,096, 32,768, 131,072}
changes macro F1 by 0.006 (0.5254 / 0.5193 / 0.5193). Prompts average ~955 tokens: 2.9% of the served
window, 0.73% of gemma4's native 131,072.

**M2 + M3, the reading pipeline: confirmed by lifting constraints one at a time** (whole pool in the
prompt, 300 questions):

| Configuration | F1 | Abstention |
|---|---:|---:|
| whole pool, pipeline as shipped | 0.3348 | 0.51 |
| + document cap 8 → 25 | 0.6069 | 0.20 |
| + candidate-span list 45 → 200 | 0.6183 | 0.18 |
| + no sentence filter | 0.5985 | 0.21 |
| + simple prompt (no span list) | 0.6014 | 0.22 |
| + all constraints removed | **0.6267** | 0.18 |

The inherited reader silently truncated its prompt to 8 documents (`max_docs_for_prompt = 8`), which
also explains why K=8 and K=10 had scored *identically to four decimals*. Lifting that one cap
recovers +0.272 of the +0.292 total.

**M4, position: absent.** With oracle placement, gold-first 0.6022 vs gold-last 0.5999 vs random
order 0.5963 — no lost-in-the-middle effect at ~2k-token prompts.

**With a clean pipeline, more context genuinely helps** — K=4 0.5152 → K=8 0.6015 → K=16 **0.6286**
→ whole pool 0.6267 — and §10 shows K=16 then ties LER on accuracy. The manuscript framing: *the
folk claim "long context does not work" was, in this system, an implementation artifact; systems
wrapped around capable models can throttle them in ways that look exactly like model limitations.*
Cost, not capacity, is the real currency of context (§10).

---

## 10. Efficiency and resources: a trade-off, not a victory

### 10.1 The fair comparison (both strategies on the unconstrained reader, same 300 questions)

| Strategy | F1 | Correct | Total tokens | Wall-clock | Gen calls | CE pairs |
|---|---:|---:|---:|---:|---:|---:|
| **LER k=2** | **0.6293** | **163** | **761,493** | 2,752 s | 542 | 4,901 |
| rerank K=16 | 0.6286 | 160 | 885,511 | **1,834 s** | 357 | 3,999 |
| whole pool (no reranker) | 0.6267 | 162 | 967,166 | 1,921 s | 353 | **0** |
| rerank K=4 (reference) | 0.5152 | 131 | 515,084 | 1,733 s | 395 | 3,999 |

Accuracy: a statistical tie (Δ = 0.0007). Tokens: LER −14% vs K=16, −21% vs whole pool, because it
spends extra context only on the 30% of questions that abstain while a uniform budget pays on 100%.
Marginal token cost per *additional* correct answer over the K=4 reference: **LER 8,052–9,236 vs
K=16 14,856 vs whole pool 16,647** — LER buys accuracy at ≈55–60% of the context-budget price.
Wall-clock: LER is ~50% slower (more generation calls, each with fixed overhead). State both; do not
claim general efficiency superiority.

### 10.2 What a longer prompt actually costs (controlled micro-benchmark)

Prefill scales linearly at **144 µs per prompt token** (0.054 s at 159 tokens → 1.443 s at 9,808);
decode time is flat; **GPU memory is constant across prompt lengths** and is instead reserved by the
configured window (4,695 MiB at num_ctx 4k → 7,559 MiB at 131k). Long prompts cost time and server
host RAM (Ollama RSS 2.0 GB when reading 4 documents → 9.6 GB at 16), not GPU.

### 10.3 Provisioning (sampled every 2 s during matched runs)

| Strategy | Peak device GPU | Runner components (torch) | Peak runner RAM | Peak Ollama RAM |
|---|---:|---|---:|---:|
| rerank K=4 / K=16 | 10,941 MiB | retriever 2,434 + reranker 2,530 | ~1.6 GB | 2.0 / 9.6 GB |
| whole pool, no reranker | **8,595 MiB** | retriever only | 1.2 GB | 10.2 GB |
| LER repair step | 8,677 MiB | reranker only | 1.5 GB | 10.2 GB |

Document count does not move peak GPU (K=4 = K=16 exactly). The whole-pool strategy needs no
cross-encoder and therefore ~2.3 GiB less GPU — an honest advantage of the approach we compare
against. Measurement note for the paper: per-process GPU attribution via `nvidia-smi` fails inside
containers (host-namespace PIDs); attribution here uses in-process torch counters plus device totals.

### 10.4 The deployment argument that does survive

LER's prompt needs only *m* + *k* = 6 documents — under the inherited cap of 8 — so it reaches 0.627
inside the system *as shipped*, where the context-budget strategy is capped at 0.569 until someone
finds and lifts an undocumented constant. Summary sentence for the paper: *tie on accuracy; LER wins
on tokens and works under the shipped reader; the context budget wins on latency and GPU footprint;
choose by deployment currency.*

---

## 11. Generalization

### 11.1 Second reader family (qwen3:30b, seed103 cohort, 1,500 questions)

*Model identity (from the citation audit): `qwen3:30b` is Qwen3-30B-A3B, a mixture-of-experts
model — 30.5B total but ≈3.3B active parameters per token (Ollama architecture `qwen3moe`).
The manuscript must say so wherever it stands beside dense readers.*

Backbone 0.5701 → LER **0.6797**, Δ = **+0.1096 [0.0942, 0.1249]** — statistically indistinguishable
from gemma4's **+0.1262 [0.1108, 0.1421]** on the same cohort (seed103; the intervals overlap —
an earlier version of this sentence wrongly quoted seed101's +0.104 here). The abstention rate falls to 21.5% (322 triggers) with the
larger reader, and the gain survives. Zero answers changed. The finding is about the problem, not one
model's quirks.

### 11.2 Open-domain retrieval (union corpus, seed101 cohort) — the scope of the claim

Union-corpus protocol (as in HippoRAG-style evaluation): pool every paragraph of every cohort
question per dataset (4,932 / 3,334 / 5,836 documents), retrieve top-*P* with the same hybrid
retriever, rerank to top-4, read.

| Setting | Backbone F1 | +LER | Δ [95% CI] | Abstain | A | B | C | A+B (locally fixable) |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| closed pool | 0.5068 | 0.6104 | +0.1036 [0.089, 0.119] | 32.2% | 34.8% | 65.2% | 0% | **100%** |
| open, P=20 | 0.3436 | 0.3756 | +0.0320 [0.024, 0.041] | 51.7% | 9.1% | 8.2% | 82.6% | 17.4% |
| open, P=50 | 0.3660 | 0.4149 | +0.0489 [0.039, 0.060] | 49.9% | 10.9% | 15.5% | 73.6% | 26.4% |

The title claim is a property of high-recall retrieval. Under real retrieval most abstentions become
class C and LER's gain shrinks — but it scales exactly as the theory predicts: widening the pool
20 → 50 moves failures from C into B (17.4% → 26.4% locally fixable) and the gain rises +0.032 →
+0.049, still significant, still with zero changed answers. Manuscript framing: *local repair
recovers abstentions in proportion to how often the needed evidence is already retrieved; we
quantify that relationship rather than assert universality.* This is the paper's most important
limitation and its most defensible generalization statement.

### 11.3 Question types (seed101)

Recovery is strongest exactly where the mechanism predicts: 2Wiki bridge-comparison questions abstain
at 69.5% and 65 of 73 are recovered, *all exactly correct*; MuSiQue degrades with hop count
(abstention 44.8% / 52.6% / 68.8% at 2/3/4 hops, recovery falling), since k=2 can close at most a
two-document gap — the natural motivation for future adaptive budgets (the simple rule tried in
§8.2 is insufficient).

---

## 12. Comparison with published methods (same retriever, same reader, same 300 questions)

Re-implementations, run over the identical pool with the identical reader; deviations disclosed:
IRCoT retrieves from the question's pool rather than full Wikipedia; Adaptive-RAG's complexity
classifier is a zero-shot prompt on the same reader rather than the paper's trained T5 (no public
checkpoint). **Correction 2026-10-01:** it did *not* route 100% to iterative retrieval as earlier
versions of this report said; `e4_adaptive_rag/cost_summary.json` records routes A (no retrieval) 7,
B (single-step) 108, C (iterative) 185 of 300 — 2% / 36% / 62% — with mean retrieval calls 0.0 /
2.0 / 6.2 by route.

| System | F1 | EM | Abstain | Tokens/q | Gen/q | Retrieval/q | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| IRCoT | 0.4528 | 0.3867 | 0.37 | 5,218 | 4.18 | 6.19 | 19.0 s |
| Adaptive-RAG | 0.4841 | 0.4133 | 0.35 | 4,317 | 4.08 | 4.55 | 17.8 s |
| backbone (ours) | 0.5284 | 0.4533 | 0.30 | 1,605 | 1.29 | 2.00 | 5.9 s |
| **backbone + LER (ours)** | **0.6230** | **0.5367** | **0.18** | 2,417 | 1.77 | 2.00 | 8.9 s |

Paired deltas: ours − IRCoT **+0.1702 [0.121, 0.221]**; ours − Adaptive-RAG **+0.1390 [0.096, 0.184]**.
Ours is more accurate at 46% / 56% of their tokens (IRCoT / Adaptive-RAG) and 47% / 50% of their
latency — "roughly half", not "less than half": 2,417 / 4,317 = 0.56. A strong
retrieve-rerank-read backbone alone already beats both under matched conditions, which itself is
worth a sentence.

---

## 13. Answer-quality audit beyond EM/F1

All 184 admitted recovery answers (seed101) were judged by an **independent model family**
(qwen3:30b) shown only the question, the answer and the evidence actually used — never the gold:

| Measure | Value |
|---|---:|
| Benchmark exact-match rate | 75.5% |
| Judge: correct | **85.3%** |
| Judge: supported by the cited evidence | 85.9% |
| Benchmark-zero answers judged **correct** | 10 of 20 |
| Benchmark-zero answers judged wrong | 10 of 20 |

Half of the benchmark's "errors" are alias/wording artifacts ("1986 to 2013" vs "from 1986 to
2013"), so the real error rate among admitted answers is ≈5.4%, not 10.9%. Report the judge column
alongside EM. **Outstanding:** the two-annotator human audit — blinded sheets for 141 stratified
items (150 requested; 141 delivered by the stratified draw), instructions and a κ-scoring script are prepared (`reports/experiments/e5_judge/
human_annotation/`) and must be completed by people before submission; the paper reports it as
pending until then.

---

## 14. Error analysis (seed101)

Coverage: full-gold evidence sets rise 168 → 355 of 483 after repair, monotonicity violations 0.
Of 184 admitted answers: 139 exact (75.5%), 25 partial (13.6%), 20 zero-F1 (10.9%; ≈half judged
correct, §13). Residual failure is the reader: after repair, most remaining ⊥ sit on evidence that
now covers all gold — reader failure on sufficient evidence is the frontier this method exposes but
does not solve, consistent with published analyses attributing 33–53% of multi-hop errors to
perfect-recall cases.

---

## 15. Related work positioning

| Family | Representatives | Difference from LER |
|---|---|---|
| Iterative / agentic retrieval | IRCoT, Iter-RetGen, Search-R1, R1-Searcher | always-on; retrieve again each step. LER fires only on ⊥ and never retrieves |
| Adaptive / selective | Adaptive-RAG, FLARE, Self-RAG, DRAGIN, SeaKR | decide before/during generation; LER triggers on an *emitted refusal* |
| Corrective | CRAG, Astute RAG | correct by fetching more (web search); LER corrects by re-ranking what it has |
| Refusal-routed | Self-Route | nearest trigger analogue; routes to long-context reading, no evidence repair |
| Bridge-conditioned retrieval | MDR, Beam Retrieval, FE2H, BridgeRAG | same conditioning idea used *as the retriever*; LER applies it post-abstention over discards |
| Hyperlink-graph retrieval | HGN, PathRetriever, HopRetriever | same structural cue used up front |
| Budgeted evidence editing | SEAL-RAG, AdaGATE | swaps may remove evidence; LER is strictly monotone |
| Abstention / sufficiency | Sufficient Context, ReCoVERR, RefusalBench | ReCoVERR is the nearest ancestor (vision-language, acquires new evidence) |
| Long-context analyses | Lost in the Middle and successors | §9 finds the ceiling in the pipeline, not position or capacity, at this scale |

Gap statement (phrase as a candidate gap from a targeted review, not priority): no located work
combines an emitted abstention as sole trigger, repair restricted to already-retrieved discarded
candidates with zero new retrieval, monotone augmentation with a preservation guarantee, and
trigger-population evaluation against matched controls and an oracle.

---

## 16. Claims register

**Write freely (all held-out, all traceable):**
1. Closed-pool abstentions are 100% recoverable without retrieval (A 34.8% / B 65.2% / C 0%); under
   open-domain retrieval the fixable share is 17.4% (P=20) → 26.4% (P=50), scaling with recall.
2. +0.118 mean macro F1 over three disjoint held-out cohorts, every CI > 0; development predicted
   +0.112.
3. Zero non-abstaining answers changed (4,500); zero coverage regressions (483).
4. 0 retrieval calls, 10.5 CE pairs, 1.65 generation calls, ~10 s per trigger; +3.4 s expected per
   question.
5. 88.9% of the oracle ceiling at the pre-registered k=2 (97.4% at k=4, not significant on the
   replication seed).
6. Beats matched re-implementations of IRCoT (+0.170) and Adaptive-RAG (+0.139) at roughly half
   their tokens (46% / 56%) and latency (47% / 50%). Do not write "less than half" — it is false
   for Adaptive-RAG's tokens.
7. Gain replicates on a second reader family (+0.110 with qwen3:30b).
8. The long-context collapse is a pipeline artifact (+0.292 recovered by removing three
   implementation constraints; window sweep flat; no position effect).
9. At matched accuracy vs context-budget prompting: −14% tokens and ≈55–60% marginal token cost per
   extra correct answer, but +50% wall-clock; prompt length costs prefill time (144 µs/token) and
   server RAM, not GPU memory.
10. 85.3% of admitted answers judged correct by an independent model; half of benchmark-zero answers
    are scoring artifacts.

**State as limitations:** closed-pool headline with the open-domain scoping of §11.2; one primary
reader (replicated once); title-link cue reflects HotpotQA/2Wiki construction (ablated; near-absent
on MuSiQue); MuSiQue weak and degrading with hops; k=4 suggestion not confirmed; human audit pending;
prior-baseline contamination disclosure of §6.1; E4 baselines are disclosed re-implementations.

**Do not write:** "first to recover from abstention" (ReCoVERR); SOTA claims; "novel reranker";
"untouched by any prior experiment"; general superiority over context-budget prompting; correctness
claims beyond §13's audit.

---

## 17. Reproducibility trace — every experiment, its script, its data

Root: `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER`. Package `PKG = RECOVER_ANCHORED_CASCADE_V1/`.
Env: `/home/jovyan/anaconda3/envs/care/bin/python`; Ollama at `~/.local/ollama/bin/ollama serve`
(`OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1`). Every runner is resumable and writes
`run_manifest.json` + `status.txt`; every scorer opens gold only after predictions exist.

| Study | Runner / driver (in PKG) | Predictions & manifests | Scorer → tables |
|---|---|---|---|
| Exposure registry | `build_exposure.py` | `reports/recover_untouched_test_v1/exposure_cascade/` (+`PROVENANCE.md`) | manifest JSON |
| Cohorts (3 × 1500) | `build_test_cohort.py` | `…/cohorts/seed10{1,2,3}/` (+SHA-256 in `cohort_manifest.json`) | — |
| Held-out campaign | `campaign.sh`, `launch_campaign.sh` → `backbone_runner.py`, `cascade_runner.py` | `…/seed10*/backbone/`, `…/seed10*/main_stage2/`, `…/ablations/` (16 runs) | `manuscript_report.py` → `…/analysis/manuscript_tables.{md,json}` (T1–T7) |
| §8 ablations | `cascade_runner.py` flags (`--rank-mode`, `--k-add`, `--stages`, `--reader`, `--no-retry`, `--verify`) | `…/ablations/<name>/cascade_rows.jsonl` | same T3 |
| E1 context-budget & tokens | `exp_e1_efficiency.sh` | `reports/exp_e1_efficiency/{ctx_*,ler_*}/` | `score_e1_efficiency.py` → `e1_efficiency_scores.json` |
| E2 second reader | driver `run_all_experiments.sh` §E2 | `reports/experiments/e2_{backbone,ler}_qwen/` | inline (§11.1 numbers) in `analysis` notes |
| E3 open domain | `opendomain_runner.py`; cascade with `--corpus-file` | `reports/experiments/e3_backbone_P{20,50}/` (+`corpus_*.jsonl`), `e3_ler_P{20,50}/` | §11.2 table script in `PROJECT_HISTORY.md` appendix |
| E4 baselines | `exp_e4_baselines.py` (`--method ircot|adaptive_rag`) | `reports/experiments/e4_*/` | §12 table |
| E5 judge + human pack | `exp_e5_judge.py`, `exp_e5_score_human.py` | `reports/experiments/e5_judge/` (judgements, summary, `human_annotation/`) | `judge_summary.json` |
| E6 k replication | driver §E6 | `reports/experiments/e6_k{2,3,4}_seed102/` | §8.3 |
| E7 adaptive k | `cascade_runner.py --k-adaptive` | `reports/experiments/e7_adaptive_seed101/` | §8.2 |
| E8 cap study | `exp_e8_context_ceiling.sh` | `reports/exp_e8_context_ceiling/` | `score_e8_context_ceiling.py` |
| E9 why context fails | `exp_e9_why_context_fails.sh` (flags: `--num-ctx`, `--max-docs-for-prompt`, `--no-sentence-filter`, `--max-candidate-spans`, `--simple-prompt`, `--doc-order`) | `reports/exp_e9_why_context_fails/{a_*,b*,c*,d_*}/` | `score_e9_why_context_fails.py` → `e9_scores.json` |
| E10 fair comparison | `reports/exp_e10_fair_comparison/run.sh` | `…/bb_k4_unconstrained/`, `…/ler_k{2,4}_unconstrained/` | folded into E11b |
| E11a prompt-cost micro-benchmark | `exp_e11_cost_profile.py` (unique prompts, idle guard) | `reports/exp_e11_cost_profile/e11a_micro_benchmark.json` | self-reporting |
| E11b aggregate cost | `score_e11_aggregate_cost.py` | reads E1/E9/E10 rows | `…/aggregate_cost.txt`, `e11b_aggregate_cost.json` |
| E12 resource profile | `profile_resources.py` via `reports/exp_e12_resources/run.sh` | `reports/exp_e12_resources/*_resources.json` (+2 s sample traces) | §10.3 |
| Supplement recompute (3-cohort taxonomy, open-domain A/B/C counts, per-dataset E2/E3/E4, E6 CIs, E7) | `supplement_numbers.py` | reads the rows above | `reports/supplement_recompute/supplement_numbers.json` (every published macro reproduced to 4 d.p.) |
| Instrumentation | `instrumentation.py` | exact tokens from Ollama's `prompt_eval_count`/`eval_count`; retrieval/CE counters; GPU peaks | used by all runners |
| Development evidence | `RESULTS_DEV300_THREE_SEEDS.md`, `RESULTS_PER_DATASET.md`, `COMPARISON_TABLE.md`; diagnostics in `reports/recover_conditional_false_abstention_final/diagnostics_20260922/` | dev300 cohorts, 302-trigger controls | committed outputs |

Offline re-scoring of any published table needs no GPU: predictions are committed and
`score_cascade.py` / `end_to_end.py` / `manuscript_report.py` rebuild every number from them.

---

## 18. Outstanding before submission

1. **Human half of E5** (two annotators; package ready). 2. Optional but valuable: LER with the
qwen reader on the open-domain setting (one run) to complete the 2×2 of §11. 3. Manuscript figures:
(F1) the A/B/C decomposition across the three settings of §11.2 as grouped bars — the thesis in one
image; (F2) architecture with **E**₀ carried into **E**₁ and zero retrieval arrows — drafted as Figure 1 in §5, needs only re-typesetting; (F3)
accuracy-vs-tokens scatter with the §10.1 frontier — the oracle line first planned here is
dropped, since no oracle run exists on that same 300-question set and figures carry only measured
points; (F4) §9's constraint-lifting waterfall. **F1, F3 and F4 are drafted in `figures/`**
(`make_figures.py` regenerates them; numbers transcribed from §11.2, §10.1 and §9). Tables T1–T4
map from §7, §8, §10.1, §12. 4. **Fold in the citation audit**
(`docs/Citation-verification-and-venue-report.md`, 2026-09-30; verified bibliography in
`docs/references.bib`): ten related-work additions listed in its §4 (SetR is the closest uncited
competitor; Du et al. 2025 is the counter-position the §9 finding must engage), and the venue
**decision (2026-10-01, revised): IEEE Transactions on Knowledge and Data Engineering
(TKDE)** — chosen by the author over ACM TOIS (the audit's first recommendation) and IP&M
(which forbids a public preprint or repository before decision; TKDE does not, so the GitHub
release may stay public). Draft in `IEEEtran` Computer Society journal format, 14 pages
including references. The audit's reservation stands and must be answered in the paper's
framing: TKDE's scope never names NLP or question answering, so the contribution is presented
as a defect in a multi-stage **data system** — a selection stage optimizing a modular surrogate
of a non-modular objective — with formal operator properties and a cost model, rather than as
an NLP result. Draft files: `manuscript/manuscript.tex`, `manuscript/supplementary.tex`,
`manuscript/references.bib`; methodology, results and discussion written 2026-10-01.

## 19. Abstract skeleton (six sentences)

(1) Multi-hop RAG systems abstain on a third of questions. (2) On benchmark pools we show these
abstentions are never retrieval failures: the needed evidence was already fetched, and in a third of
cases already in the prompt. (3) We propose Local Evidence Repair — triggered only by the emitted
refusal, re-ranking the discarded pool conditioned on the evidence in hand, adding two documents,
re-reading; zero new retrieval, evidence only ever added. (4) Across three disjoint held-out cohorts
it adds +0.118 macro F1, removes 41% of abstentions, changes no committed answer, and transfers to a
second reader family; under matched conditions it outperforms IRCoT and Adaptive-RAG at half their
cost. (5) Probing the alternative — more context — we find its apparent failure is an implementation
artifact, and once repaired it matches our accuracy while costing 16% more tokens; we characterize
the full cost frontier. (6) Under open-domain retrieval the locally fixable share of abstentions
falls from 100% to 17–26% and the gain scales with first-stage recall, which precisely bounds where
local repair, and where better retrieval, is the right remedy.
