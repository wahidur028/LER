# Handover for the manuscript revision: Local Evidence Repair (LER), IEEE TKDE

Prepared 2 October 2026, 22:00 UTC; **updated 3 October 2026, 21:45 UTC (read Part 12 first: a retrieval defect changes Part 7 and adds wording fixes) 4 October 2026, 09:00 UTC (Part 13: the corrected open-domain results, which replace Part 7's pending status) 6 October 2026, 23:30 UTC (Part 14: the rerun of every other experiment, which replaces the historical ablations, budget sweep, baselines, judge, context and cost studies, second reader, resource profile and micro-benchmark as the paper's evidence) and 8 October 2026 (Parts 14.13 and 14.13b: two recent matched baselines, Search-o1 from EMNLP 2025 and THOR from ACL 2026; Part 15: step-by-step instructions for working from the GitHub repository)**. **All experiments are complete.** Where Parts differ, the later Part wins: 15, then 14, 13, 12, then 0–11. For the agent that will revise the manuscript. This report is
self-contained: every number you need is written here, and nothing in it asks you to look a number up
elsewhere. Where the manuscript must change, the current wording to search for is quoted.

---

## Part 0. How to use this report

**0.1 What you are editing** (updated 8 October 2026; this replaces the earlier version of 0.1).
- Edit the **4 October 2026 working revision**: `LER_manuscript.tex` and `LER_supplementary.tex`, the revision
  the GPT agent produced. Every text-located edit in Parts 13 and 14 refers to it.
  - It is not in the GitHub repository. If you do not have it, stop and ask the author.
- The repository's `manuscript/manuscript.tex`, `manuscript/supplementary.tex` and `manuscript/references.bib`
  are the older repository version.
  - Use them only to check that the Part 3 corrections are present in your revision, and as the source of
    existing bibliography entries.
  - Do not edit them.
- **Source of truth:** GitHub repository `wahidur028/LER`, branch `main` (identical to `tkde-validation`).
  Part 15 lists the files to use.
- An earlier uploaded copy, `LER_V1(1).tex`, has an abstract error: it pairs 1,517 abstentions with
  34.8% / 65.2%, which are cohort-1 percentages. That pairing must not survive in any copy.

**0.2 What you must deliver.** A revised paper and supplement in which:
1. the corrected rerun (Part 5) supplies the headline results;
2. historical results that were not rerun remain, labelled as historical;
3. the new comparison against a whole-pool re-read (Part 5.8) is reported, and the paper's
   cost–accuracy framing follows from it;
4. all human-annotation text is removed (Part 8);
5. the corrected open-domain results (Part 13) are the paper's open-domain evidence; the historical open-domain results stay, labelled historical (Parts 7.4 and 13.6).
6. the full rerun (Part 14) supplies every other experiment's results; item 2 now applies only to the
   development-phase studies (supplement S12), and each historical table stays in the supplement, labelled
   historical, beside its rerun replacement.
7. the matched baseline comparison has four baselines, all adapted to the same pools, search tool and reader:
   - IRCoT and Adaptive-RAG-style (Part 14.5);
   - Search-o1, EMNLP 2025 (Part 14.13);
   - THOR, ACL 2026 (Part 14.13b), reported with its adaptation caveat.

**0.3 Five rules that override everything else.**
1. Never present a historical number as a corrected one, or a corrected number as historical.
2. Never claim a tie, parity, equivalence or non-inferiority. Report the estimate and its 95% interval.
3. Re-reading the whole pool is *more accurate* than LER. Never imply otherwise. LER's advantage is cost.
4. No human annotation anywhere in the paper or the supplement.
5. Do not invent numbers. If a number is not in this report, it does not exist yet; leave a LaTeX comment
   `% PENDING: <what>` instead.

**0.4 Vocabulary used in this report.**
- **Historical implementation:** the original code and runs the current manuscript reports.
- **Passage-faithful rerun:** the corrected implementation, run on 2 October 2026. Inside the project it
  is called LER-v2.0; the paper should describe it in words.
- **Backbone:** the frozen pipeline: candidate pool → cross-encoder reranker selects m = 4 passages
  (the set E0) → reader LLM answers or outputs the sentinel `NOT_FOUND`.
- **Abstention / trigger:** a question whose backbone final answer is exactly `NOT_FOUND`. Repair runs
  only on these.
- **Whole-pool re-read:** the new comparator. On the same abstention, with the same reader, it reads E0
  plus every other passage in the pool.
- **Cohorts 1, 2, 3:** the three disjoint held-out cohorts of 1,500 questions each (500 per dataset).
- **Project scorer / official scorer:** two answer normalizations (Part 1.6). The paper's primary
  numbers use the project scorer.

---

## Part 1. The paper in brief (what you are revising)

**1.1 Question.** Retrieval-augmented generation (RAG) pipelines for multi-hop question answering
abstain on about a third of questions. The paper asks where the supporting evidence was when the
pipeline abstained, and shows that, in benchmark pools, it was always already retrieved. Either it was
already in the reader's prompt, or the reranker had discarded it.

**1.2 Method: Local Evidence Repair (LER).**
- **Trigger:** only the backbone's abstention (final answer exactly `NOT_FOUND`).
- **Candidates:** every pool passage not in E0.
- **Scoring:** the same cross-encoder re-scores each candidate against a query made of the question
  plus a 220-character snippet of each E0 passage ("conditioned scoring").
- **Ranking:** candidates whose title occurs verbatim in the E0 text come first (the "link prior");
  then conditioned score; then pool order.
- **Repair:** append the top k = 2 to E0, never removing or altering E0, and re-read with a grounded
  reader that asks for a supporting quote and an answer.
- **Cost:** no retrieval call and no trained component.
- **Guarantees, by construction:**
  - Preservation: an answer the backbone committed to is never changed, because repair never sees
    non-abstaining questions.
  - Monotone coverage: the repaired evidence always contains E0.
- k = 2 and m = 4 were fixed on development data before the held-out cohorts were drawn
  (pre-registration).

**1.3 Evidence classes.** For an abstention:
- **Class A:** every gold passage is already in E0 (reader failure).
- **Class B:** some gold passage is missing from E0 but present in the pool (selection failure, locally
  repairable).
- **Class C:** some gold passage is missing from the pool (retrieval failure).

Local repairability is ψ = (A + B) / all abstentions. ψ_k is the share of abstentions whose pool
contains all gold passages and which miss at most k of them from E0.

**1.4 Data.**
- Datasets: development sets of HotpotQA (distractor), 2WikiMultihopQA and MuSiQue-Ans.
- Closed pools: 10, 10 and 20 paragraphs per question.
- Held-out cohorts: three pairwise-disjoint cohorts of 1,500 questions (500 per dataset; 4,500 in
  all), drawn after an exposure registry removed every question that appeared in any development
  artifact (945, 972 and 858 excluded), and frozen by SHA-256 before any run.
- Disclosure, which must accompany every held-out claim: the test questions are disjoint from
  everything used to develop, tune or evaluate LER, but not from data used to train a component of an
  earlier system in the same project. LER itself uses no component trained on benchmark data.

**1.5 Models.**
- Retrieval: BM25 and BGE-M3 dense.
- Cross-encoder: bge-reranker-v2-m3.
- Reader: Gemma 4 E4B (8.0 B total parameters), served by Ollama.
- Second reader family (historical only): Qwen3-30B-A3B, a mixture-of-experts model with about 3.3 B
  active parameters.
- Nothing is fine-tuned.

**1.6 Metrics and statistics.**
- Exact match (EM) and token F1, macro-averaged with equal weight per dataset; MuSiQue is scored as
  the best over its answer aliases.
- The project scorer replaces punctuation with spaces. The official SQuAD/HotpotQA function deletes
  punctuation and gives yes/no answers no partial credit.
- Intervals: paired stratified question bootstrap (resample questions within each dataset, average
  the dataset means), 20,000 replicates, seed 20261002.

**1.7 Framing for TKDE.**
- Present the work as a multi-stage data-system problem: a selection stage that ranks candidates by a
  modular (pointwise) score cannot express the complementarity of multi-hop evidence. LER is a
  conditional, monotone, retrieval-free repair operator with a cost model.
- Do not present it as an NLP leaderboard result.
- Regular papers are limited to 14 pages including references.

**1.8 Current manuscript structure.**
- Abstract.
- I Introduction, with contributions C1–C4.
- II Related work, with Table I (families by trigger and evidence source).
- III Problem formulation: pipeline abstention, classes A/B/C, ψ, and the bridge-term gap
  (non-modularity).
- IV Method: Figure 1 (TikZ block diagram), Algorithm 1, and propositions on preservation, monotone
  coverage, cost and the repair ceiling; a remark on conditional vs uniform context budgets; a
  corollary that abstention-as-zero scoring guarantees a non-negative gain.
- V Setup:
  - A datasets;
  - B held-out construction and exposure disclosure;
  - C models;
  - D metrics, statistics and pre-registration;
  - E baselines.
- VI Results:
  - A where abstentions come from;
  - B held-out effectiveness (main table and per-dataset table);
  - C ablation and diagnostic references (ablation table);
  - D comparison with published policies (baselines table);
  - E generalization (second reader; open-domain table);
  - F are the admitted answers correct (model judge);
  - G what it costs, and the context ceiling (cost table).
- VII Discussion:
  - A where local repair is the right instrument;
  - B refusal as a control signal;
  - C engineering artifacts that imitate model limitations;
  - D where the remaining errors are;
  - E threats to validity;
  - F practical guidance.
- VIII Conclusion.
- Supplement:
  - S1 implementation;
  - S2 protocol detail;
  - S3 held-out campaign in full;
  - S4 repair budget;
  - S5 matched baselines;
  - S6 second reader;
  - S7 open domain;
  - S8 independent correctness audit;
  - S9 context-ceiling study;
  - S10 cost;
  - S11 resource provisioning;
  - S12 development-phase evidence;
  - S13 artifact-to-table trace.
- The main text cites supplement sections by hard-coded number (S2–S12); the supplement cites
  main-text tables and equations by hard-coded number.

---

## Part 2. What was wrong in the historical implementation (all verified from the raw records)

An external audit raised these points. Each was re-derived from the project's own raw prediction
records before anything changed. All hold. None shows that the method fails; they show that the
evaluated code and some reported statements did not match the method as described.

**2.1 Titles were used as passage identity** (the main defect). Four places:

**(a) Backbone deduplication.**
- Candidates were deduplicated by lower-cased title, keeping one passage per title.
- In the pools of the 1,517 historical abstentions, 1,328 passages (in 440 pools) were therefore never
  scored by the cross-encoder.
- 243 of those abstentions had a gold passage inside such a hidden group.

**(b) Repair rebuilt E0 from titles,** keeping the last passage with each normalized title.
- On 319 of the 1,517 abstentions the pool held several passages under one title (MuSiQue 307,
  2WikiMultihopQA 12, HotpotQA 0).
- A deterministic CPU replay of the backbone's candidate stage reproduces the recorded selection on all
  319. It shows:
  - On 89 (all MuSiQue) the rebuilt E0 matched what the backbone read.
  - On 230 (MuSiQue 218, 2WikiMultihopQA 12; 74, 75 and 81 in cohorts 1–3) the repair read at least one
    different passage under the same title (269 substitutions).
  - The substitution replaced a gold passage with a non-gold one on 72 abstentions, and did the
    reverse on 36. 43 of the 230 were answered by the historical repair.
  - Example: the backbone read the gold passage "Shrek!"; the repair rebuilt "Shrek", a non-gold
    passage with the same normalized title, and abstained.
- Every substitution was decided by BM25 scores, which are deterministic, so the replay is exact.
- Upper bound on how much of the historical gain the gold-gaining substitutions could have produced:
  treat those repaired answers as abstentions, and the gain moves from +0.1036 to +0.1001 (cohort 1),
  +0.1228 to +0.1214 (cohort 2) and +0.1262 to +0.1236 (cohort 3). At most 0.0035 per cohort.

**(c) Repair candidates.** The same 319 abstentions had same-title passages excluded from the repair's
candidates.

**(d) Gold coverage was computed by title.** 244 abstentions had a gold title shared with a non-gold
passage in the pool.

**2.2 Reader admission policy, as actually run ("permissive policy P1").**
- The grounded reader asks for a supporting quote but does not enforce it.
- It always admits yes/no answers.
- It admits an answer equal to an option named in the question ("X or Y?") by construction, and snaps
  a paraphrase of a named option to that option.
- It admits any other answer if the answer string occurs in the evidence passed to it (full passage
  text, before display clipping).
- Retry: if the cleaned first answer is `NOT_FOUND`, the reader is called once more with an added
  instruction to re-read every passage and combine facts. An answer rejected by the admission check is
  not retried.
- In the historical runs, 74 of 622 admitted answers had no matching quote (56 span answers, 18
  named-option answers), and 221 of 622 admissions were named-option answers.
- The quote check joins passages with single spaces and also accepts a match of the quote's first 60
  characters, so a quote spanning two adjacent passages can match.

**2.3 Pipeline abstention.**
- The historical backbone reader can produce `NOT_FOUND` through five post-processing paths besides
  the model's own refusal, and raw outputs were not logged.
- The paper therefore calls the trigger a *pipeline abstention*. In the passage-faithful rerun every
  abstention was a raw model refusal (Part 5.14).

**2.4 No-call shortcut.** 110 of the 4,500 historical backbone answers (25, 48 and 37 by cohort) came
from a deterministic candidate shortcut with no model call.

**2.5 Execution-to-execution variation.**
- Two nominally identical executions of the cohort-2 repair, on identical inputs, differ on 53 of 529
  final answers and on 337 of 529 raw responses, admitting 216 and 222 answers.
- The historical records pin neither the model digest nor the serving configuration, so serving
  variation cannot be separated from configuration drift.

**2.6 Scoring.**
- The project's answer normalization is SQuAD-style but not the official function.
- Under the official SQuAD/HotpotQA function the historical gains are +0.1030, +0.1221 and +0.1258,
  against +0.1036, +0.1228 and +0.1262 under the project scorer.
- No gain moves by more than 0.0007, and absolute levels move by up to 0.009.
- All 79 historical headline numbers reproduce from the raw files.

**2.7 Retrieval wording.**
- The historical backbone did not fuse scores. BM25 top-20 and BGE-M3 dense top-20 lists were unioned
  (in closed pools the union is the whole pool), then deduplicated by title.
- The "α = 0.5 hybrid" setting was used only by a no-rerank baseline.

**2.8 Historical open-domain protocol.**
- **Pools:** the candidate pools were the BM25 top-P alone. The dense list was appended after the
  sparse list and the result truncated to P, so on all 1,500 cohort-1 questions, at both P = 20 and
  P = 50, the dense list contributed nothing.
- **Corpus:** the union corpus kept only the first passage per title.
  - Of 4,970, 5,000 and 9,998 local passage occurrences (HotpotQA, 2Wiki, MuSiQue), it dropped 38,
    1,666 and 4,162.
  - Of those, 1, 7 and 1,658 occurrences carried text different from the kept passage. That is 1, 7
    and **1,061 unique** passages missing from the corpora.
  - Historical corpus sizes were 4,932, 3,334 and 5,836, against 4,933, 3,341 and 6,897 when passages
    are identified by text.
  - 1, 4 and 212 questions lost a gold passage at corpus construction.
- **Class C:** of the historical class-C abstentions, 162 of 641 at P = 20 and 154 of 551 at P = 50 had
  a gold passage missing from the corpus itself. The rest were genuine retrieval misses.

**2.9 Ablation diagnostics.**
- The "oracle" arm appends exactly k = 2 passages (missing gold first, then non-gold filler). It is a
  gold-prioritized fixed-budget reference, not a ceiling: full title-level coverage on 464 of 483
  abstentions, and 18 abstentions miss more than two gold titles.
- The random arm is seeded through Python's process-randomized string hash, so it is not
  reproducible bit for bit.

**2.10 Model judge (historical).**
- Cohort 1, 184 admitted answers. The judge (Qwen3-30B-A3B, shown question, answer and evidence, never
  gold) called 85.3% correct and 14.7% incorrect.
- The benchmark scored the same answers 75.5% exact, 13.6% partial and 10.9% zero-overlap.
- Disagreement runs both ways:
  - 10 zero-overlap answers were judged correct (some format or granularity differences, some
    arguable judge errors);
  - 15 exact and 2 partial answers were judged incorrect;
  - 10 answers failed both.
- The judge's inputs were defective: passages were looked up by title across the whole cohort, so 31
  of 184 items showed a different passage than the reader had read, and the judge saw 1,200 characters
  per passage where the reader saw 1,800.
- Status: historical and inconclusive. No corrected error rate may be drawn from it.

**2.11 Withdrawn annotation package.** The first human-annotation package (141 items) was withdrawn
before any labels were collected: 31 items showed the wrong passage and 8 had unfindable quotes. Human
annotation is now out of scope (Part 8).

**2.12 Historical cost study (300 questions, reading constraints lifted).**

| Policy | Macro F1 | Exact answers | Tokens | Summed request latency |
|---|---|---|---|---|
| LER | 0.6293 | 163 | 761,493 | 2,752 s |
| Rerank K = 16 | 0.6286 | 160 | 885,511 | 1,834 s |
| Uniform whole pool | 0.6267 | 162 | 967,166 | 1,921 s |
| Rerank K = 4 (reference) | 0.5152 | 131 | 515,084 | 1,733 s |

- Marginal tokens per additional exact answer over the K = 4 reference: LER 7,700, K = 16 12,773,
  whole pool 14,583. LER therefore pays 53–60% of the uniform policies' price.
- The readers differ: the uniform rows use the inherited backbone reader, LER the grounded reader.
- The latency figure is a sum of per-question request latencies, not a measured job time.
- Exact counts under the official scorer: 161, 158, 162 and 129.
- The separate resource-profiling runs used 60 questions, not 300.

**2.13 Historical four-arm ranking contrasts.** Cohort-1 abstentions, trigger-level macro F1:

| Ranking rule | Trigger macro F1 |
|---|---|
| Plain reranker on the question | 0.2683 |
| Plus link prior | 0.3889 |
| Conditioned scoring without link | 0.3560 |
| LER (both) | 0.3937 |

| Contrast | Estimate [95% CI] |
|---|---|
| Link alone | +0.1205 [+0.0862, +0.1555] |
| Conditioning alone | +0.0877 [+0.0395, +0.1365] |
| Conditioning given the link | +0.0048 [−0.0366, +0.0464] (not significant) |
| Link given conditioning | +0.0377 [+0.0127, +0.0627] |
| Both | +0.1254 [+0.0774, +0.1729] |

**2.14 Stage-2-only chronology.** The repair-only variant was chosen on development evidence before
the held-out cohorts were drawn: generation calls fell from 3.35 to 1.56 and latency from 17.3 s to
8.6 s per abstention, at a cost of about 0.004 end-to-end macro F1, and it was never less precise. The
held-out ablation later checked that choice.

---

## Part 3. Corrections already in the repository manuscript (verify; apply if your copy lacks them)

These describe historical facts only. Section labels refer to the manuscript structure in Part 1.8.

1. **§IV reader paragraph and supplement S1:** the admission policy is P1 exactly as in Part 2.2, with
   the 74/622 and 221/622 counts. It no longer says "admitted only if that quotation is found".
2. **Figure 1 caption:** "different output contract (a quotation is requested; admission is a lexical
   check)", not "stricter output contract".
3. **§III-A:** ⊥ is the backbone's *final* output, from a model refusal or a post-processing guardrail,
   and is called a *pipeline abstention*.
4. **Abstract, Figure 1, §VII-B:** "the pipeline's abstention" and "the backbone returns", not
   "emitted refusal" or "the reader emits".
5. **§IV, §VII-B, §VII-F:** no "harmless". Repair cannot lose evidence, but it can turn a refusal into
   a wrong answer (measured by the admitted-answer error rate); it cannot change committed answers.
6. **§V-C and supplement:** "BM25 and BGE-M3 top-20 lists unioned, no score fusion; historically
   deduplicated by title", not "BGE-M3 hybrid, α = 0.5".
7. **§V-D and supplement S2:** the normalization is described as the project's implementation, with
   the official-scorer re-score (gains move by at most 0.0007, levels by up to 0.009).
8. **§V-B:** follow-up studies reused the held-out cohorts after the main result: re-evaluations on
   frozen cohorts, not fresh held-out tests.
9. **§VI-B:** the coverage statement says title-level, extended by item 33.
10. **§VI-C, ablation table, supplement:** "gold-prioritized fixed-budget (k = 2) reference, not a
    ceiling", with 464/483 and 18 more than two; the random arm is not bit-reproducible.
11. **§VI-C and supplement S4:** the cohort-2 k replication is a separate execution (216 vs 222
    admissions; 53/529 answers differ).
12. **§VI-E and supplement:** historical open-domain pools were BM25-only and the corpus was
    title-deduplicated; the direction was predicted, the magnitudes are protocol-specific. (A precision
    fix remains, see Part 9, §VI-E.)
13. **Abstract, §I, §VII-A, §VIII:** no "scales with", "tracking", "law" or "three quarters require
    retrieval"; instead "the gain falls with it" (historical protocol).
14. **§VI-F and supplement S8:** judge disagreement in both directions; no corrected error rate; judge
    inputs defective on 31/184.
15. **Supplement S2:** the first annotation package was withdrawn. This text must now be deleted
    entirely (Part 8).
16. **§VI-G and supplement:** the profiling runs used 60 questions (repair on 21 abstentions), not 300.
17. **Everywhere:** "adapted re-implementations" of IRCoT and Adaptive-RAG.
18. **§VII-E:** threats now cover passage identity in the evaluated code and execution variation.
19. *(Pending; Part 9.)*
20. *(Pending; Part 9.)*
21. **Marginal cost over one reference** (unconstrained K = 4: 131 exact, 515,084 tokens):
    - main cost table: 7.7k / 12.8k / 14.6k;
    - the supplement's ten-row table: 7,700 / 12,773 / 6,590 / 14,583 / 9,042 / 9,252 / 9,890 / — /
      — / —;
    - the ratio is "53–60%", and the column is headed "Exact" rather than "Correct".
22. **Latency:** "Σ latency" (sum of per-question request latencies); "about 50% more request latency
    (2,752 s against 1,834 s)"; complete-job time was not measured.
23. **§VI-G:** "Comparison with the constraints lifted" is a comparison of system policies, and the
    readers differ.
24. **Judge examples:** the "1986 to 2013" example is removed. The text now says "some plausibly
    granularity or format differences, others arguably judge errors (supplement S8 lists all ten)",
    and the supplement names two likely judge errors ("New York City", "Occitan").
25. **Supplement S8:** the judge saw the first 1,200 characters per passage; the reader saw 1,800.
26. **Gold handling:** "the loaders read benchmark files that contain gold fields, but no gold field
    is passed to selection or reading; gold is used by the scorers and by flagged diagnostics", not
    "the runners never load gold".
27. **Supplement:** stage-2-only was chosen on development evidence (Part 2.14) and later checked by
    the held-out ablation.
28. **Ranking signals:** conditioning without the link +0.088 [+0.039, +0.136]; with the link present,
    +0.005 [−0.037, +0.046], not significant.
29. **§III:** non-modularity is a statement about what a pointwise objective can express, not a claim
    that every pointwise ranker fails on every bridge question.
30. **Variation:** "execution-to-execution variation", 53/529 final answers and 337/529 raw responses;
    serving variation cannot be separated from configuration drift.
31. **§IV reader:** the retry is described exactly (Part 2.2).
32. **§III-A:** 110 of 4,500 answered by a deterministic candidate shortcut with no model call.
33. **§VI-B and §VII-E:** the replay result (89 matched, 230 substituted; gold lost on 72, gained on
    36).
34. **Leftovers fixed:**
    - LER's trigger is "pipeline abstention" in Table I, §II, §IV and §VIII;
    - "taken only where the pipeline has already abstained";
    - "a signal it already produces at no cost, marking the subpopulation on which repair acts";
    - "how far it is from a gold-prioritized reference", and §VI-C is titled "Ablation and diagnostic
      references";
    - the conclusion states title-level coverage plus the 230 substitutions, and "the realized gain
      falls with it";
    - the supplement's development table reads "BM25 + BGE-M3 union + rerank".

---

## Part 4. The passage-faithful rerun: design

**4.1 What changed.**
- **Identity.** Every passage is identified by a question-scoped identifier (dataset, question,
  index) plus a hash of its text. Titles are only a feature, used for the link prior.
- **Backbone.** The cross-encoder scores every pool passage (no title deduplication) and selects the
  top 4 by score, ties broken by pool order. In closed pools this is the union of the BM25 and dense
  top-20 lists without deduplication.
- **Repair input.** E0 is carried into the repair as the exact passages the reader saw. Candidates are
  the pool minus E0, by identifier.
- **Gold coverage.** Measured per passage:
  - MuSiQue: the paragraphs marked as supporting.
  - HotpotQA and 2WikiMultihopQA: supporting-fact titles mapped to the pool's passages. In these
    cohorts no supporting title was carried by more than one passage.

**4.2 What did not change.** The backbone reader and its prompts; the grounded reader, its P1
admission policy and its single retry; the LER ranking rule and k = 2; m = 4; the cohorts; the metrics.

**4.3 Serving, now pinned and logged.**
- Gemma 4 E4B (Ollama model "gemma4:latest", digest beginning c6eb396dbd59), Ollama 0.34.2.
- Temperature 0, top-p 1, top-k 1, seed 42, context window 32,768 tokens, one request at a time.
- Every prompt, raw response, finish reason and token count is logged.

**4.4 Two repair arms on every abstention,** sharing the same reader instance:
- **LER:** E0 plus the top 2 by LER's ranking, 6 passages in all.
- **Whole-pool re-read:** E0 plus every other pool passage in the backbone's cross-encoder order, with
  no extra ranking: 10 passages for HotpotQA and 2WikiMultihopQA, 20 for MuSiQue.
- Both arms: every passage displayed up to 1,800 characters, no cap on the number of passages, P1
  admission, one retry, no verification call.
- The order of the two arms alternates from one abstention to the next.
- Determinism probe: the first 20 abstentions in each cohort repeat the LER request once. The repeat
  is never scored.

**4.5 Frozen protocol** (fixed on 2 October 2026 before any inference).
- Primary contrast 1: end-to-end macro F1 of LER minus the corrected backbone, on cohort 1 (all 1,500
  questions).
- Primary contrast 2: LER minus the whole-pool re-read, on cohort 1.
- Cohorts 2 and 3: replications run afterwards without any change.
- No equivalence or non-inferiority claim. Secondary analyses are exploratory.

**4.6 Execution.**
- Finish times on 2 October 2026 (UTC): cohort 1 at 08:19, cohort 2 at 14:12, cohort 3 at 20:05.
  Each ran in a single attempt with the configuration fingerprint unchanged.
- Job time: about 5.9 hours per cohort (21,126 s, 21,162 s and 21,164 s).

**4.7 Gold.** No gold field reaches selection or reading; only the scorer reads gold.

---

## Part 5. Results of the passage-faithful rerun (every number)

Unless stated otherwise: macro F1 with the project scorer, intervals as [lower, upper] at 95%. The
cohorts are reported in the order 1, 2, 3.

**5.1 Health checks** (all passed in every cohort).
- Every abstention was repaired by both arms.
- E0 was preserved in both arms on every abstention (identical passage identifiers and text hashes).
- Every appended passage came from the question's own pool, with no duplicates and zero retrieval
  calls during repair.
- Model requests: 3,508, 3,549 and 3,541. Every one finished normally, with 0 errors and no risk of
  exceeding the context window. The largest prompt was 5,129 tokens.

**5.2 Abstentions.**
- The corrected backbone abstained on 473, 496 and 493 questions: 1,462 of 4,500 (32.5%).
- The historical backbone abstained on 483, 529 and 505 (1,517).
- By dataset, pooled over cohorts: HotpotQA 189 of 1,500 (12.6%), 2WikiMultihopQA 556 (37.1%), MuSiQue
  717 (47.8%).

**5.3 End-to-end results per cohort.**

Macro F1:

| Cohort | Corrected backbone | LER | Whole pool |
|---|---|---|---|
| 1 | 0.5098 | 0.6219 | 0.6342 |
| 2 | 0.4936 | 0.6189 | 0.6364 |
| 3 | 0.5065 | 0.6394 | 0.6513 |

Macro EM:

| Cohort | Corrected backbone | LER | Whole pool |
|---|---|---|---|
| 1 | 0.4173 | 0.5187 | 0.5280 |
| 2 | 0.4060 | 0.5173 | 0.5313 |
| 3 | 0.4213 | 0.5393 | 0.5533 |

Macro F1 under the official scorer:

| Cohort | Corrected backbone | LER | Whole pool |
|---|---|---|---|
| 1 | 0.5054 | 0.6164 | 0.6282 |
| 2 | 0.4898 | 0.6142 | 0.6318 |
| 3 | 0.5033 | 0.6351 | 0.6468 |

Abstentions remaining after repair:

| Cohort | LER | Whole pool |
|---|---|---|
| 1 | 281 | 243 |
| 2 | 269 | 236 |
| 3 | 254 | 236 |

Per-dataset F1, as backbone / LER / whole pool:

| Cohort | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| 1 | 0.6865 / 0.7462 / 0.7469 | 0.4906 / 0.6723 / 0.6872 | 0.3524 / 0.4473 / 0.4686 |
| 2 | 0.6681 / 0.7310 / 0.7263 | 0.4719 / 0.7034 / 0.7093 | 0.3406 / 0.4223 / 0.4735 |
| 3 | 0.7028 / 0.7559 / 0.7587 | 0.4925 / 0.7465 / 0.7564 | 0.3242 / 0.4159 / 0.4389 |

Per-dataset EM, as backbone / LER / whole pool:

| Cohort | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| 1 | 0.5600 / 0.6000 / 0.6000 | 0.4100 / 0.5860 / 0.6000 | 0.2820 / 0.3700 / 0.3840 |
| 2 | 0.5360 / 0.5840 / 0.5780 | 0.4120 / 0.6300 / 0.6320 | 0.2700 / 0.3380 / 0.3840 |
| 3 | 0.5780 / 0.6200 / 0.6220 | 0.4280 / 0.6640 / 0.6780 | 0.2580 / 0.3340 / 0.3600 |

**5.4 Contrasts with intervals** (each cohort has n = 1,500).

LER minus corrected backbone:

| Cohort | F1 | EM | Official F1 |
|---|---|---|---|
| 1 | +0.1121 [+0.0971, +0.1277] | +0.1013 [+0.0867, +0.1167] | +0.1110 [+0.0961, +0.1267] |
| 2 | +0.1253 [+0.1099, +0.1413] | +0.1113 [+0.0967, +0.1267] | +0.1244 [+0.1090, +0.1404] |
| 3 | +0.1330 [+0.1169, +0.1494] | +0.1180 [+0.1027, +0.1340] | +0.1319 [+0.1159, +0.1483] |

LER minus whole-pool re-read:

| Cohort | F1 | EM | Official F1 |
|---|---|---|---|
| 1 | −0.0123 [−0.0223, −0.0023] | −0.0093 [−0.0187, +0.0000] (not significant) | −0.0118 [−0.0217, −0.0019] |
| 2 | −0.0175 [−0.0274, −0.0076] | −0.0140 [−0.0233, −0.0047] | −0.0177 [−0.0276, −0.0078] |
| 3 | −0.0119 [−0.0212, −0.0028] | −0.0140 [−0.0233, −0.0047] | −0.0116 [−0.0210, −0.0026] |

The EM intervals for cohorts 2 and 3 coincide. This was checked: their per-question disagreement
counts differ, but both net to −0.0140, and EM intervals fall on a grid of 1/1,500.

Whole-pool re-read minus corrected backbone:

| Cohort | F1 | EM | Official F1 |
|---|---|---|---|
| 1 | +0.1244 [+0.1088, +0.1407] | +0.1107 [+0.0953, +0.1267] | +0.1228 [+0.1073, +0.1390] |
| 2 | +0.1428 [+0.1262, +0.1597] | +0.1253 [+0.1093, +0.1420] | +0.1421 [+0.1255, +0.1589] |
| 3 | +0.1448 [+0.1279, +0.1618] | +0.1320 [+0.1153, +0.1487] | +0.1435 [+0.1267, +0.1604] |

**5.5 Means over the three cohorts.**

| | Corrected backbone | LER | Whole pool |
|---|---|---|---|
| Macro F1 | 0.5033 | 0.6268 | 0.6406 |
| Macro EM | 0.4149 | 0.5251 | 0.5376 |
| Official F1 | 0.4995 | 0.6219 | 0.6356 |
| Abstentions | 1,462 | 804 | 715 |

- LER resolves 45.0% of abstentions; the whole pool resolves 51.1%.
- Mean contrasts:
  - LER minus backbone: F1 +0.1235, EM +0.1102, official F1 +0.1224.
  - LER minus whole pool: F1 −0.0139, EM −0.0124, official F1 −0.0137.
  - Whole pool minus backbone: F1 +0.1373.
- **Rounding warning.** At three decimals the mean F1 gain is +0.123 (0.12346 before rounding), even
  though 0.627 − 0.503 = 0.124. Do not write "+0.124". Prefer quoting the three cohort gains (+0.112,
  +0.125, +0.133), or use four decimals throughout (0.5033 → 0.6268, +0.1235).
- Historical counterparts: mean backbone 0.4968, LER 0.6143, gain +0.1175 (+0.118); EM 0.410 → 0.516;
  abstentions 1,517 → 895 (41%).

**5.6 Per dataset, mean of the three cohorts.**

| Dataset | Backbone | LER | Gain (range across cohorts) | Whole pool | LER − whole pool per cohort |
|---|---|---|---|---|---|
| HotpotQA | 0.6858 | 0.7444 | +0.0585 (+0.053 to +0.063) | 0.7440 | −0.0007, +0.0047, −0.0028 |
| 2WikiMultihopQA | 0.4850 | 0.7074 | +0.2224 (+0.182 to +0.254) | 0.7176 | −0.0149, −0.0059, −0.0099 |
| MuSiQue | 0.3391 | 0.4285 | +0.0895 (+0.082 to +0.095) | 0.4603 | −0.0213, −0.0512, −0.0230 |

- Historical counterparts: HotpotQA 0.6877 → 0.7423 (+0.0546; +0.043 to +0.062); 2WikiMultihopQA
  0.4887 → 0.7097 (+0.2210; +0.177 to +0.257); MuSiQue 0.3139 → 0.3909 (+0.0770; +0.072 to +0.080).
- The ordering of the gains (2WikiMultihopQA > MuSiQue > HotpotQA) is unchanged and stable across
  cohorts.

**5.7 Evidence classes, at passage level, in the rerun.**

| Cohort | Class A | Class B | Class C |
|---|---|---|---|
| 1 | 139 (29.4%) | 334 (70.6%) | 0 |
| 2 | 145 (29.2%) | 351 (70.8%) | 0 |
| 3 | 122 (24.7%) | 371 (75.3%) | 0 |
| Pooled | 406 (27.8%) | 1,056 (72.2%) | 0 |

- By dataset, pooled (A / B): HotpotQA 113 / 76 (class A 59.8%); 2WikiMultihopQA 145 / 411 (26.1%);
  MuSiQue 148 / 569 (20.6%).

| Cohort | ψ | ψ_2 | ψ_1 |
|---|---|---|---|
| 1 | 1.0 | 0.964 | 0.797 |
| 2 | 1.0 | 0.964 | 0.800 |
| 3 | 1.0 | 0.951 | 0.795 |

- So 3.6–4.9% of abstentions miss more than two gold passages from E0, all of them MuSiQue-type
  multi-hop chains.
- The historical title-level split was 168 / 315 / 0, 181 / 348 / 0 and 146 / 359 / 0; pooled
  495 / 1,022 / 0 (32.6% / 67.4% / 0%).
- C = 0 is partly by construction: benchmark pools are built to contain the gold.

**5.8 The new comparison: LER versus the whole-pool re-read** (same abstention, same reader, same
display rules; only the appended evidence differs).

- **Accuracy.** The whole-pool re-read is more accurate on every cohort: LER − whole pool =
  −0.0123 [−0.0223, −0.0023], −0.0175 [−0.0274, −0.0076] and −0.0119 [−0.0212, −0.0028]. The mean is
  −0.0139, and every interval excludes zero.
- **Share of the gain.** LER recovers 90.1%, 87.8% and 91.8% of the whole-pool gain over the backbone
  (89.9% of the mean gain).
- **Where the difference lies.** Almost entirely in MuSiQue (−0.021, −0.051, −0.023), somewhat in
  2WikiMultihopQA (−0.015, −0.006, −0.010), and essentially none in HotpotQA (−0.001, +0.005, −0.003).
  MuSiQue questions chain up to four hops, and the k = 2 budget cannot add every missing passage when
  more than two are missing (Part 5.7).
- **By evidence class** (pooled):
  - Class A (406 abstentions; every gold passage already in E0): LER answers 143, 83 exactly; the
    whole pool answers 140, 71 exactly. Adding the whole pool to complete evidence costs exact answers.
  - Class B (1,056): LER answers 515, 413 exactly; the whole pool answers 607, 481 exactly.
- **Precision** (share of admitted answers with zero F1):
  - LER 7.8%, 11.0% and 10.0%; whole pool 13.5%, 10.8% and 11.3%.
  - Pooled: LER 64 of 658 (9.7%), whole pool 88 of 747 (11.8%).
  - The cohort-1 gap did not replicate. **Do not claim LER is more precise.**
- **Cost per abstention**, pooled (by cohort in Part 5.13):

| | LER | Whole pool | Ratio |
|---|---|---|---|
| Prompt tokens | 1,596 | 3,229 | 49% |
| Total tokens | 2,723 | 4,436 | 61% |
| Generation calls | 1.58 | 1.52 | |
| Summed request latency | 10.6 s | 11.5 s | about 8% less for LER |
| Cross-encoder pairs | about 11 | 0 | |

- **Cost per extra exact answer** over the backbone:

| Cohort | LER | Whole pool |
|---|---|---|
| 1 | 8,643 | 12,931 |
| 2 | 8,074 | 11,499 |
| 3 | 7,454 | 10,998 |

  LER pays about 67–70% of the whole pool's price per extra exact answer.
- **Structural point** (an argument, not a measurement beyond these pools): LER's reading cost is
  fixed at m + k = 6 passages, while the whole-pool re-read's grows with the pool. These pools hold 10
  or 20 passages.

**5.9 Admitted answers at the abstention level.**

LER:

| Cohort | Admitted | Exact / partial / zero F1 | Zero-F1 share | Trigger macro F1 | Trigger macro EM |
|---|---|---|---|---|---|
| 1 | 192 of 473 | 152 / 25 / 15 | 7.8% | 0.408 | 0.344 |
| 2 | 227 of 496 | 167 / 35 / 25 | 11.0% | 0.407 | 0.349 |
| 3 | 239 of 493 | 177 / 38 / 24 | 10.0% | 0.436 | 0.379 |

- Pooled: 658 admitted; 496 exact (75.4%), 98 partial (14.9%), 64 zero (9.7%); mean trigger macro F1
  0.417.
- Historical cohort 1 (184 admitted): 75.5% exact, 13.6% partial, 10.9% zero.
- Reader outcomes for LER: model abstained 259, 253 and 232 times; the admission check rejected 22, 16
  and 22 answers.

Whole pool:

| Cohort | Admitted | Exact / partial / zero F1 | Zero-F1 share | Trigger macro F1 | Trigger macro EM |
|---|---|---|---|---|---|
| 1 | 230 | 166 / 33 / 31 | 13.5% | 0.439 | 0.367 |
| 2 | 260 | 188 / 44 / 28 | 10.8% | 0.438 | 0.369 |
| 3 | 257 | 198 / 30 / 29 | 11.3% | 0.468 | 0.414 |

- Pooled: 747 admitted, 552 exact, 88 zero (11.8%); mean trigger macro F1 0.448.

Strict-visible retrospective filter (P2):

| Cohort | LER admissions kept | Trigger F1 under P2 | Whole-pool admissions kept | Trigger F1 under P2 |
|---|---|---|---|---|
| 1 | 174 | 0.368 | 213 | 0.408 |
| 2 | 211 | 0.378 | 238 | 0.400 |
| 3 | 213 | 0.378 | 236 | 0.424 |

- P2 keeps an admission only if the quote and the answer appear in the text actually displayed to the
  reader. It is a filter applied after the fact, not a simulated run.
- Admitted answers without a matching quote: LER 18, 16 and 26; whole pool 17, 22 and 21.

**5.10 Outcomes by evidence class, per cohort**, as answered / exact out of the class size:

| Cohort | LER, class A | LER, class B | Whole pool, class A | Whole pool, class B |
|---|---|---|---|---|
| 1 | 46 / 32 of 139 | 146 / 120 of 334 | 44 / 25 | 186 / 141 |
| 2 | 53 / 26 of 145 | 174 / 141 of 351 | 55 / 24 | 205 / 164 |
| 3 | 44 / 25 of 122 | 195 / 152 of 371 | 41 / 22 | 216 / 176 |

**5.11 What reached the reader (visibility ladder).** Counts out of 473, 496 and 493 abstentions:

| Level | LER | Whole pool |
|---|---|---|
| L1: every gold passage in the pool | all | all |
| L2: every gold passage in the evidence after repair | 329, 359, 364 (pooled 1,052 of 1,462, 72.0%) | all |
| L3: L2 and every supporting sentence visible in the displayed prompt | 319, 352, 360 (pooled 1,031) | 463, 489, 486 (pooled 1,438) |
| L4: every request fit the context window and finished normally | all | all |

- Evidence covering every gold passage therefore rises with LER from 139 → 329, 145 → 359 and
  122 → 364 (406 → 1,052 pooled). The historical title-level counts were 168 → 355, 181 → 408 and
  146 → 391.
- Even with every gold passage in the prompt (the whole pool), 715 of the 1,462 abstentions remain
  unanswered.

**5.12 Ranking mechanism at the selection level.**
- Population: class-B abstentions, 334, 351 and 371 (1,056 pooled).
- Each rule picks the top 2 discarded candidates. The measure is the share that adds every missing
  gold passage, with the share that adds at least one in parentheses:

| Ranking rule | Adds every missing gold passage | Adds at least one |
|---|---|---|
| Plain reranker on the question | 343 (32.5%) | 481 (45.5%) |
| Question plus link prior | 591 (56.0%) | 703 (66.6%) |
| Conditioned scoring without link | 516 (48.9%) | 653 (61.8%) |
| LER: conditioned plus link | 646 (61.2%) | 763 (72.3%) |

Per cohort, "every / at least one":

| Ranking rule | Cohort 1 | Cohort 2 | Cohort 3 |
|---|---|---|---|
| Plain | 111 / 161 | 112 / 157 | 120 / 163 |
| Link | 183 / 221 | 196 / 236 | 212 / 246 |
| Conditioned | 152 / 195 | 168 / 216 | 196 / 242 |
| LER | 190 / 227 | 214 / 255 | 242 / 281 |

- Reading: both signals help, the link prior helps more, and they overlap; combined they are best.
  This agrees with the historical F1-level contrasts in Part 2.13.

**5.13 Costs in full, per cohort.**

Per abstention:

| Cohort | Prompt tokens, LER / whole | Total tokens, LER / whole | Summed latency, LER / whole |
|---|---|---|---|
| 1 | 1,633 / 3,321 | 2,778 / 4,538 | 10.9 s / 11.8 s |
| 2 | 1,591 / 3,146 | 2,719 / 4,358 | 10.4 s / 11.4 s |
| 3 | 1,565 / 3,225 | 2,676 / 4,417 | 10.5 s / 11.5 s |

| Cohort | Generation calls per abstention, LER / whole | Cross-encoder pairs for LER |
|---|---|---|
| 1 | 1.62 / 1.54 | 5,276 (about 11 per abstention) |
| 2 | 1.57 / 1.52 | 5,225 |
| 3 | 1.56 / 1.50 | 5,424 |

Whole cohort:

| Cohort | Backbone tokens per question | Backbone calls per question | Extra tokens per question, LER / whole | Exact answers, backbone / LER / whole |
|---|---|---|---|---|
| 1 | 1,722 | 1.32 | 876 / 1,431 | 626 / 778 / 792 |
| 2 | 1,735 | 1.33 | 899 / 1,441 | 609 / 776 / 797 |
| 3 | 1,730 | 1.34 | 880 / 1,452 | 632 / 809 / 830 |

| Cohort | Total tokens: backbone / backbone+LER / backbone+whole pool |
|---|---|
| 1 | 2,582,649 / 3,896,426 / 4,729,140 |
| 2 | 2,601,911 / 3,950,337 / 4,763,678 |
| 3 | 2,594,889 / 3,914,271 / 4,772,491 |

**5.14 Where abstentions come from, and determinism.**
- All 1,462 abstentions in the rerun were refusals emitted by the model itself. None came from a
  post-processing rejection, and none from the no-call shortcut.
- Determinism probe: repeating an identical LER request returned the same answer in 19 of 20, 20 of 20
  and 18 of 20 cases (57 of 60).

**5.15 Historical versus corrected, question by question.**

| Cohort | Questions with E0 identical / changed | Backbone answers unchanged (identical E0) | Backbone answers unchanged (changed E0) |
|---|---|---|---|
| 1 | 1,342 / 158 | 89.6% | 65.8% |
| 2 | 1,329 / 171 | 90.4% | 58.5% |
| 3 | 1,335 / 165 | 89.2% | 65.5% |

- The changed-E0 questions are mostly MuSiQue plus a few 2WikiMultihopQA.
- The identical-E0 agreement is the serving variation between the historical and the new runs.

| Cohort | Abstention sets: historical / corrected / both | Repair answers unchanged on shared abstentions, unambiguous / same-title |
|---|---|---|
| 1 | 483 / 473 / 432 | 327 of 356 / 58 of 76 |
| 2 | 529 / 496 / 459 | 354 of 382 / 67 of 77 |
| 3 | 505 / 493 / 452 | 339 of 374 / 60 of 78 |

| Cohort | Backbone F1, historical → corrected | LER F1, historical → corrected | Gain, historical → corrected |
|---|---|---|---|
| 1 | 0.5068 → 0.5098 | 0.6104 → 0.6219 | +0.1036 → +0.1121 |
| 2 | 0.4836 → 0.4936 | 0.6063 → 0.6189 | +0.1228 → +0.1253 |
| 3 | 0.4999 → 0.5065 | 0.6261 → 0.6394 | +0.1262 → +0.1330 |

Per dataset, historical → corrected:

| Dataset | Cohort | Backbone | LER |
|---|---|---|---|
| HotpotQA | 1 | 0.6932 → 0.6865 | 0.7552 → 0.7462 |
| HotpotQA | 2 | 0.6698 → 0.6681 | 0.7290 → 0.7310 |
| HotpotQA | 3 | 0.7001 → 0.7028 | 0.7426 → 0.7559 |
| 2WikiMultihopQA | 1 | 0.5007 → 0.4906 | 0.6772 → 0.6723 |
| 2WikiMultihopQA | 2 | 0.4656 → 0.4719 | 0.6950 → 0.7034 |
| 2WikiMultihopQA | 3 | 0.4997 → 0.4925 | 0.7568 → 0.7465 |
| MuSiQue | 1 | 0.3265 → 0.3524 | 0.3987 → 0.4473 |
| MuSiQue | 2 | 0.3153 → 0.3406 | 0.3951 → 0.4223 |
| MuSiQue | 3 | 0.2999 → 0.3242 | 0.3790 → 0.4159 |

- Reading: HotpotQA has no same-title pools, so its changes (within about ±0.013) are serving
  variation. MuSiQue, where same-title passages occur, improves in every cohort for both the backbone
  and LER.

---

## Part 6. What the results mean (use this to set the paper's claims)

1. **The main effect survives the correction.** It is slightly larger on every cohort: +0.112, +0.125
   and +0.133 (mean +0.1235), against +0.104, +0.123 and +0.126 historically. The official scorer
   gives +0.111, +0.124 and +0.132. The preservation and monotone-coverage guarantees held at passage
   level on every abstention. The 3,038 committed answers were never touched.
2. **The diagnosis survives, with a smaller class A.** Every abstention in benchmark pools is locally
   repairable (C = 0). At passage level, 27.8% occur with complete evidence already in the prompt
   (class A) and 72.2% with a needed passage retrieved but discarded (class B). The old title-level
   figures were 32.6% / 67.4%.
3. **The honest comparison.** Reading the entire pool on each abstention, with the same reader, is
   more accurate than LER by 0.012–0.018 macro F1 on every cohort. LER captures about 90% of that gain
   while sending half the prompt tokens per abstention, and pays about two thirds of the whole pool's
   price per extra exact answer. LER is the cheap repair, not the most accurate one. Its precision is
   not reliably higher.
4. **Why the whole pool wins, and where it loses.** The whole pool wins on MuSiQue, where chains
   exceed the two-passage budget. On complete evidence (class A), adding the whole pool *lowers* exact
   answers (71 vs 83 pooled), so more context is not free.
5. **Mechanism.** The selection-level analysis shows conditioning and the link prior each add missing
   gold passages that the plain reranker misses, with the link prior stronger and the two partly
   redundant. LER adds every missing gold passage on 61.2% of class-B abstentions, against 32.5% for
   the plain reranker.
6. **Where the remaining errors are.** Reading, not evidence: with every gold passage present (whole
   pool), 715 of 1,462 abstentions remain unanswered.
7. **Abstentions are model refusals.** All 1,462 abstentions in the rerun were genuine model refusals,
   so the "refusal as a control signal" argument is supported for this pipeline.

---

## Part 7. Still running: the corrected open-domain rerun (do not invent its numbers)

**7.1 Design** (cohort 1, 1,500 questions).
- **Corpus:** one per dataset, from every passage of every cohort-1 question. A passage is merged with
  another only if title and text are byte-identical: 4,933, 3,341 and 6,897 passages, with no gold
  passage lost.
- **Retrieval:** BM25 top-P and BGE-M3 dense top-P over passage text; their union, with each score
  min-max normalized over the union (missing score = 0); fused score = 0.5 × dense + 0.5 × sparse;
  pool = top P by fused score. Fusion happens before truncation.
- **Pipeline:** cross-encoder → E0 = top 4 → backbone reader. On abstention, LER (k = 2) with the same
  reader configuration as Part 4.
- Pool sizes: P = 20 and P = 50.

**7.2 Status: superseded by Parts 12 and 13.** The run described here finished on 3 October but is invalid (Part 12.1).
A corrected rerun started at 21:31 UTC on 3 October.

**7.3 What to do now (superseded by Part 13 on 4 October: the corrected results are in).**
- Keep §VI-E's open-domain table and text as historical, clearly labelled, with the disclosure of
  Part 2.8. Keep the LaTeX comment markers `% PENDING-VALIDATION (AV4)` where they are.
- In the abstract and the introduction, either keep the historical figures explicitly labelled as
  coming from the historical protocol, or state the direction without numbers ("falls sharply under
  open-domain retrieval") until the corrected values arrive.
- Do not describe the corrected protocol's results.
- You may already describe its design (7.1) in supplement S7, marked as the corrected protocol whose
  results follow.

**7.4 Historical open-domain figures** (protocol of Part 2.8; cohort 1; columns Base, LER, Δ [CI], A,
B, C, ψ):

| Setting | Base | LER | Δ [CI] | A | B | C | ψ |
|---|---|---|---|---|---|---|---|
| Closed pool | 0.5068 | 0.6104 | +0.104 [0.089, 0.119] | 34.8 | 65.2 | 0.0 | 100% |
| Open, P = 20 | 0.3436 | 0.3756 | +0.032 [0.024, 0.041] | 9.1 | 8.2 | 82.6 | 17.4% |
| Open, P = 50 | 0.3660 | 0.4149 | +0.049 [0.039, 0.060] | 10.9 | 15.5 | 73.6 | 26.4% |

- When this table is updated, its closed-pool row should take the rerun's cohort-1 values:
  0.5098 → 0.6219, +0.1121 [+0.0971, +0.1277], A 29.4%, B 70.6%, C 0, ψ 100%. Label rows by
  protocol.

---

## Part 8. Human annotation: remove it (author decision)

The author decided that this manuscript includes **no human annotation** unless a reviewer asks for
it. Remove every trace:

1. **§VI-F.** Replace "A two-annotator human audit, rebuilt from the reader's logged inputs, is
   pending; we report it as such rather than substituting the model judgement for it." (and the
   following `% PENDING-VALIDATION (AV5)` line) with: "We draw no corrected error rate from it; the
   admitted-answer error rate under the benchmark scorer remains the operative risk measure." Then add
   the rerun's admitted-answer figures from Part 5.9.
2. **§VII-E, "Metric" paragraph.** Replace "…the admitted-answer error rate and the independent audit
   are the measures that carry the actual risk information, and the human audit is still outstanding."
   with "…the admitted-answer error rate is the measure that carries the actual risk information; the
   model-judge audit is historical and inconclusive."
3. **Acknowledgments comment.** "add funding, compute and annotators" becomes "add funding and
   compute".
4. **Supplement S2.** Delete the whole subsection "Human audit (pending)", including its
   `% PENDING-VALIDATION (AV5)` line. No cross-reference depends on it.
5. **Supplement S8.** "…reported as historical and inconclusive; adjudication is the purpose of the
   pending human audit." becomes "…reported as historical and inconclusive."

Afterwards, searching both files for "human" and "annotat" must find nothing.

---

## Part 9. Section-by-section edits

**Presentation (default, recommended).**
- The passage-faithful rerun supplies the primary results wherever the paper states the main effect:
  the abstract, §I, §III, §VI-A, §VI-B, §VI-G (new comparison), §VII and §VIII.
- Results that were not rerun stay where they are, labelled "historical implementation": the ablation
  (§VI-C), the published-policy baselines (§VI-D), the second reader (§VI-E), the open domain (§VI-E,
  until Part 7 reports), the context and cost study (§VI-G), and the model judge (§VI-F).
- Collect Part 2 and Part 5.15 in a new final supplement section (see the supplement list below).
- Describe the two implementations in words, for example "the historical implementation" and "the
  passage-faithful rerun"; internal codes are unnecessary.
- If the author prefers the historical numbers to stay primary, invert the labels, but never mix them
  unlabelled.

**Abstract.**
- Current claims to replace: "1,517 held-out abstentions", "32.6%", "67.4%", "0.497 to 0.614
  (+0.118 …)", "41% of abstentions", "2,983 committed answers".
- New values: 1,462 abstentions; 27.8% with every gold passage already in the prompt and 72.2% with a
  needed passage retrieved but discarded (say "passage"); gains +0.112, +0.125 and +0.133 (or mean
  +0.1235 with four-decimal levels 0.5033 → 0.6268); 45% of abstentions resolved; none of the 3,038
  committed answers changed.
- Add one sentence for Part 6.3, for example: "Re-reading the entire candidate pool on the same
  abstentions is more accurate still (by 0.014 macro F1) but sends twice the prompt tokens; LER
  recovers about 90% of that gain at half the reading cost."
- "transfers to a second reader family" is historical: drop it from the abstract, or qualify it as
  "in the historical implementation".
- The IRCoT (+0.170) and Adaptive-RAG (+0.139) comparison is historical: qualify it the same way, or
  move it to the body. Recommended: qualify it if space allows.
- The long-context sentence currently says a 16-document context "matches" LER, which is equivalence
  wording. Write instead that, once the reading-stage constraints were removed, a uniform 16-document
  context came within 0.001 macro F1 of LER while sending 16% more tokens (historical study, different
  readers).
- Open-domain sentence: see Part 7.3.
- Keep within the IEEE TKDE abstract length limit; check the current author guidelines.

**§I Introduction.** Same replacements as the abstract wherever they recur:
- "Measuring all 1,517 … 32.6% … 67.4%" becomes the passage-level values above.
- "raises macro F1 from 0.497 to 0.614 … +0.118 … 41% … 2,983" becomes the rerun's values.
- "The effect replicates out of sample: the estimate formed on development data before the cohorts
  were drawn was +0.112" is still true. The development estimate came from the historical
  implementation, and the held-out rerun gives +0.112 to +0.133.
- Add the whole-pool comparison to the second-finding paragraph, near the long-context finding.
- Contribution C1 (the measured decomposition) takes the new class split.
- Labelled historical claims stay: IRCoT and Adaptive-RAG, the long-context artifact, the open domain.
- Remove any "matches" or "tie" wording.

**§III-A.**
- After the definition of the pipeline abstention, replace the comment line
  `% PENDING-VALIDATION (AV2): share of raw refusals …` with a sentence such as: "In the
  passage-faithful rerun every one of the 1,462 abstentions was a refusal emitted by the model itself;
  none came from a post-processing rejection or from the shortcut."
- Keep the general definition, because the historical pipeline did have five post-processing paths.

**§IV Method.**
- State passage identity explicitly where the pool, E0 and the candidates are defined: passages are
  identified by question-scoped identifiers, never by title; E0 enters the repair as the exact passages
  the reader saw; candidates are the pool minus E0 by identifier.
- Algorithm 1 needs no change if it operates on passage sets.
- After the propositions on preservation and monotone coverage, add: "Both properties were verified
  at passage level in the rerun: no committed answer changed (3,038 questions), and on all 1,462
  abstentions both repair arms kept E0 intact and appended only pool passages."

**§V Setup.**
- **§V-C:** add the rerun's selection rule (cross-encoder over every pool passage, top 4, ties by pool
  order, no title deduplication) and the pinned serving configuration (Part 4.3). State that the second
  reader was evaluated only in the historical implementation.
- **§V-D:** add the frozen protocol (Part 4.5): both primary contrasts on cohort 1, replications on
  cohorts 2 and 3, the bootstrap, both scorers, and no equivalence claims.
- **§V-E:** add the conditional whole-pool re-read as a comparator: same trigger and same reader;
  E0 plus every remaining pool passage in backbone order. It is the natural "just read more on
  abstention" alternative, and it isolates evidence selection from reader differences.

**§VI-A.**
- Replace the 1,517 / 168 / 315 / 181 / 348 / 146 / 359 / 495 / 1,022 / 32.6% / 67.4% passage with
  Part 5.7: 1,462 of 4,500 (32.5%); 139 / 334 / 0, 145 / 351 / 0, 122 / 371 / 0; pooled
  406 / 1,056 / 0 (27.8% / 72.2% / 0%); ψ = 1.0; ψ_2 = 0.951–0.964.
- Optionally add the per-dataset class-A shares (HotpotQA 59.8%, 2WikiMultihopQA 26.1%, MuSiQue
  20.6%) and the abstention rates (12.6%, 37.1%, 47.8%).
- "a third of them occur on evidence that was already sufficient" becomes "more than a quarter".

**§VI-B.** Replace the main table's body with the rerun:
```
1 & 0.5098 & 0.6219 & $+0.1121$ [0.097, 0.128] & 473 & 281 & 0\\
2 & 0.4936 & 0.6189 & $+0.1253$ [0.110, 0.141] & 496 & 269 & 0\\
3 & 0.5065 & 0.6394 & $+0.1330$ [0.117, 0.149] & 493 & 254 & 0\\
Mean & 0.5033 & \textbf{0.6268} & $\mathbf{+0.1235}$ & 1462 & 804 & \textbf{0}\\
```
- Optionally add a "Whole pool" F1 column: 0.6342, 0.6364, 0.6513; mean 0.6406.
- State in the caption that these are passage-faithful rerun results.
- **Text:**
  - EM rises from 0.415 to 0.525.
  - Abstentions fall from 1,462 to 804 (45.0%).
  - Official-scorer gains: +0.111, +0.124, +0.132.
  - The development estimate was +0.112 (historical development runs).
  - Invariants: 3,038 committed answers unchanged; E0 intact at passage level on all 1,462;
    evidence covering every gold passage rises 139 → 329, 145 → 359, 122 → 364.
  - One sentence comparing with the historical implementation (Part 5.15): gains +0.104, +0.123,
    +0.126 historically; the correction raised MuSiQue (LER F1 0.399 → 0.447, 0.395 → 0.422,
    0.379 → 0.416) and left HotpotQA within run-to-run variation.
  - Move the detailed replay paragraph (89 / 230, gold lost 72 / gained 36) to §VII-E and the new
    supplement section, keeping at most one sentence here.
  - Remove the comment `% PENDING-VALIDATION (AV2): passage-level check …`.
- **Per-dataset table:**
```
HotpotQA & 0.6858 & 0.7444 & $+0.0585$ & $+0.053 \ldots +0.063$\\
2WikiMultihopQA & 0.4850 & 0.7074 & $\mathbf{+0.2224}$ & $+0.182 \ldots +0.254$\\
MuSiQue & 0.3391 & 0.4285 & $+0.0895$ & $+0.082 \ldots +0.095$\\
```
  Optionally add whole-pool F1: 0.7440, 0.7176, 0.4603. The "ordering" paragraph remains valid.

**§VI-C.**
- Label the ablation table and text "historical implementation, 483 cohort-1 abstentions".
- Keep the historical numbers, including the four-arm contrasts as already corrected (Part 3,
  item 28).
- Add the rerun's selection-level mechanism (Part 5.12) as corroboration under passage identity: LER's
  rule adds every missing gold passage on 61.2% of class-B abstentions; link only 56.0%; conditioning
  only 48.9%; plain reranker 32.5%.

**§VI-D.** Label the baselines as "historical implementation". The baselines' own code paths did not
use the title-keyed repair, but the shared backbone deduplicated by title.

**§VI-E.**
- **Second reader:** historical, cohort 3. Qwen +0.1096 [+0.0942, +0.1249] against Gemma's historical
  +0.1262 [+0.1108, +0.1421] on the same cohort. Write "comparable", not "indistinguishable".
- **Open domain:** historical (Part 7). Fix one precision error: "dropping 1,658 distinct MuSiQue
  passages" becomes "dropping 1,658 MuSiQue passage occurrences whose text differed from the kept
  passage (1,061 unique passages)". The rest of the disclosure stands: 212 of 500 MuSiQue questions lost
  a gold passage from the corpus.
- You may add that about a quarter of historical class-C abstentions were caused by that corpus defect
  rather than by retrieval (162 of 641 at P = 20; 154 of 551 at P = 50).

**§VI-F.**
- Remove the human audit (Part 8).
- Keep the judge paragraph as historical and inconclusive.
- Add the rerun's admitted-answer quality: LER admitted 658 answers across the three cohorts, 75.4%
  exact, 14.9% partial, 9.7% zero-F1 (per cohort 7.8%, 11.0%, 10.0%). The strict-visible
  retrospective filter keeps 598 of the 658.

**§VI-G.** Add the new comparison as the main cost result, before or alongside the historical
uniform-budget study.
- **Why it matters:** this comparison isolates evidence selection: same trigger, same reader, same
  display, only the appended passages differ.
- **Numbers:** Part 5.8.
- **Suggested new table** (rerun; per abstention, pooled where noted):

| | LER | Whole-pool re-read |
|---|---|---|
| Mean F1 | 0.6268 | 0.6406 |
| Difference per cohort (LER − whole pool) | −0.0123, −0.0175, −0.0119 | |
| Prompt tokens per abstention | 1,596 | 3,229 |
| Total tokens per abstention | 2,723 | 4,436 |
| Summed latency per abstention | 10.6 s | 11.5 s |
| Marginal tokens per extra exact answer | 8,643 / 8,074 / 7,454 | 12,931 / 11,499 / 10,998 |

- **Historical study:** keep the context-ceiling result and the uniform-budget table, labelled
  historical with different readers. Replace "On accuracy the two policies tie (Δ = 0.0007)" with
  "On accuracy the two policies differ by 0.0007 macro F1" (no equivalence wording).
- Remove the comment `% PENDING-VALIDATION (AV3) …`.
- **Framing:**
  - Within conditional policies, how much evidence to add is a cost–accuracy choice. LER is the
    low-cost point (6 passages); the whole pool is the high-accuracy point (10–20 passages).
  - Against uniform policies, the historical study's conclusion stands: a trade-off in which resource
    is spent, not a win.

**§VII-A.** Keep. Its open-domain numbers are historical (Part 7); update them only when the corrected
values arrive.

**§VII-B.**
- "a third of our triggers (class A) fire on evidence that was already sufficient" becomes "more than
  a quarter (27.8%)".
- Add that every abstention in the rerun was a model refusal.

**§VII-C.** Replace "the correct comparison — a tie on accuracy at 14% more tokens, not a defeat for
long context —" with wording without "tie": the uniform 16-document context came within 0.0007 macro F1
of LER while sending 16% more tokens.

**§VII-D.** Update with Part 5.11:
- After LER, evidence covers every gold passage on 1,052 of 1,462 abstentions; with the whole pool,
  on all of them.
- Yet 715 remain unanswered even with every gold passage present, so the frontier is reading failure
  on sufficient evidence.
- On class A, extra passages lower exact answers (whole pool 71 vs LER 83).

**§VII-E (threats).** Rewrite three paragraphs:
1. **Passage identity:** the historical implementation keyed passages by title (Part 2.1). The
   passage-faithful rerun removes this. The corrected gains are close to the historical ones
   (mean +0.1235 vs +0.1175). Results that were not rerun carry the caveat.
2. **Execution variation:** in the rerun an identical request returned the same answer in 57 of 60
   repeats. Between the historical and new runs, backbone answers on identical evidence differ on about
   10% of questions. Every comparison in the paper is made within one execution, and the two repair
   arms ran interleaved in the same execution.
3. **Budget:** k = 2 limits LER on chains needing more than two added passages (3.6–4.9% of
   abstentions), which is where the whole-pool re-read gains most.

Keep the metric threat (rewritten per Part 8) and the contamination disclosure.

**§VII-F (practical guidance).** Add the rule that follows from Part 6.3:
- If accuracy on abstentions matters more than reading cost and pools are small, re-read the whole pool.
- If reading cost matters, or pools are large, LER recovers about 90% of that gain at half the prompt
  tokens.

**§VIII Conclusion.**
- "+0.118 macro F1, removes 41% of abstentions" becomes "+0.112 to +0.133 macro F1, resolves 45% of
  abstentions".
- Add the whole-pool trade-off in one sentence.
- Keep "no committed answer changed". Coverage is now verified at passage level in the rerun, so the
  sentence about the 230 historical substitutions may move to §VII-E.
- Qualify the second-reader and published-baseline claims as historical.
- Open-domain clause: Part 7.3.

**Supplement.**
- **S1:** add the rerun's implementation notes (identity, logging, pinned digest, no document cap,
  1,800-character display).
- **S2:**
  - add the rerun protocol (Part 4);
  - delete the human-audit subsection (Part 8);
  - correct the open-domain "1,658" wording as in §VI-E;
  - describe the corrected open-domain protocol's design (Part 7.1), results to follow.
- **S3:** add the rerun's per-cohort, per-dataset F1 and EM for all three policies, all contrasts
  (project and official, F1 and EM), the class split by dataset, ψ values, admitted-answer breakdowns,
  outcomes by class, and the ladder (Parts 5.3–5.11). Keep the historical tables, labelled.
- **S8:** remove the human-audit sentence (Part 8). The judge stays historical.
- **S10:** add the rerun's cost per cohort (Part 5.13).
- **S13 (artifact trace):** add the rerun's scripts: `ler_v2_runner.py` (runner), `score_v2.py`
  (scorer), `hist_vs_revised.py` (historical comparison), `av1_replay_ambiguous.py` (replay),
  `av0_rescore.py` (historical re-score), `av6_historical_rescore.py` (four-arm contrasts, cost
  reference, substitution bound) and `opendomain_v2_runner.py` (open-domain rerun, results pending).
- **New final section, "Historical runs and what changed":**
  - add it *after* S13, so that no existing section number changes;
  - contents: Part 2 and Part 5.15;
  - the main text may cite it once from §VII-E.

---

## Part 10. Claims register: what may and may not be written

**May be written:**
- LER raises macro F1 by +0.112, +0.125 and +0.133 over the passage-faithful backbone on three
  disjoint held-out cohorts, every interval excluding zero.
- In benchmark pools every abstention is locally repairable: 27.8% occur with complete evidence and
  72.2% with a discarded needed passage.
- Re-reading the whole pool on the same abstentions is more accurate, by 0.012–0.018. LER recovers
  about 90% of that gain at about half the prompt tokens per abstention.
- All abstentions in the rerun were model refusals.
- Committed answers are never changed, and E0 is preserved at passage level.

**Must not be written:**
- LER ties, matches or equals the whole-pool re-read, or any other policy.
- LER is more precise than the whole-pool re-read.
- LER is the most accurate repair, or state of the art.
- "First" to repair abstentions.
- General efficiency superiority over long-context prompting.
- The second-reader transfer, or the published-baseline margins, as rerun results.
- Corrected open-domain numbers (not available yet).
- That the model or serving is deterministic.
- Anything about human annotation.
- "The runners never load gold" (use the precise wording of Part 3, item 26).
- A fused "hybrid" score for the historical backbone.

**Always:**
- The exposure disclosure accompanies held-out claims.
- k = 2 is the pre-registered configuration; k = 4 appears only as a historical ablation.
- Intervals are written as [lower, upper].
- F1 values take four decimals in tables and three in text, except where the rounding warning of
  Part 5.5 applies.

---

## Part 11. Before you finish

1. **Compile on Overleaf with IEEEtran.** The repository also offers a stub-class syntax check that
   runs without IEEEtran: `python manuscript/stub_compile_check.py`.
2. **Length:** 14 pages including references. The draft was already estimated at 15–16 pages before
   these additions. Trim in this order:
   1. Table I (its prose already says the same);
   2. merge two paragraphs of §I;
   3. shorten §VII-F;
   4. move the ablation table's diagnostic rows to the supplement, keeping their numbers in the prose;
   5. only then move whole result subsections to the supplement.

   Never cut the exposure disclosure, the negative results, the admitted-answer error figures or the
   open-domain table.
3. **Cross-references:**
   - recheck every hard-coded "supplement S…" citation in the main text, and every main-text table or
     equation number cited in the supplement;
   - adding the new supplement section at the end changes no existing number;
   - adding a main-text table renumbers the later tables, so update the supplement's references to them.
4. **Leftover markers:**
   - every `% PENDING-VALIDATION (AV2)`, `(AV3)` and `(AV5)` comment must be gone;
   - the `(AV4)` comments stay until the open-domain rerun reports;
   - nothing may match "human" or "annotat".
5. **Consistency:** the abstract, §I, §VI and §VIII must quote the same numbers. Check especially
   1,462; 27.8 / 72.2; +0.112 / +0.125 / +0.133; 45%; 3,038; and −0.012 to −0.018.
6. **Labels:** every number from the historical implementation is labelled as such wherever it sits
   next to rerun numbers.

---

## Part 12. Update of 3 October 2026: the dense retriever never worked (read before Parts 7 and 9)

**12.1 The defect.**
- The model directory used by every historical run for BGE-M3 dense retrieval contains the model weights
  but no tokenizer files.
- The tokenizer loader did not fail. It silently built a vocabulary of 5 special tokens, so every word
  became an unknown token, and every text reached the model as "start, unknown, unknown, …, end".
- The dense "embeddings" therefore encoded only text length. Dense scores were uninformative everywhere:
  a question and an unrelated passage of similar length scored a cosine of 1.0000.
- Example: for "What was the population of the city where Penobscot Marine Museum is located?" the broken
  retriever scored two unrelated passages 1.0 and the answer-bearing passage (Searsport, Maine) last
  (0.988). With the real tokenizer it ranks the museum passage (0.79) and the Searsport passage (0.70)
  first.

**12.2 What it affected.**
- **Closed-pool results**, historical and the passage-faithful rerun (Parts 5 and 6): **no effect.** The
  candidate set is the whole pool (the union of the BM25 and dense top-20 lists covers all 10 or 20
  passages), the rerun scores every pool passage with the cross-encoder, and no same-title choice was
  decided by a dense score.
- **Historical open-domain results** (Part 7.4): **no effect in practice.** Their pools were the BM25
  top-P, because the dense list was appended after BM25's and cut off. The dense list was also
  meaningless in itself.
- **Published-policy baselines** (IRCoT, Adaptive-RAG; historical): **no effect in practice.** Each of
  their retrieval steps took BM25's top-k within the question's pool, with dense hits appended after and
  cut off. Any statement that they used "the identical retriever" must say this.
- **The first corrected open-domain run** (2–3 October): **invalid.**
  - The fused pools were 95% random dense-only passages.
  - The backbone abstained on 1,156 and 1,151 of 1,500 questions (77%), against 52% in the historical
    BM25-only protocol; that implausible rate exposed the defect.
  - The run is archived and was never scored. Do not cite it.

**12.3 The fix.**
- The official BGE-M3 tokenizer (vocabulary 250,002 entries; its sentencepiece model is byte-identical to
  the reranker's) was placed beside the same weights.
- The open-domain runner now refuses any tokenizer with fewer than 1,000 entries and refuses degenerate
  dense scores. Eight of eight regression tests pass, including one that reproduces the defect on the
  historical directory.
- In the smoke run of the fixed pipeline:
  - every query's dense scores are spread out (a median of 20 distinct values among the top 20, against 1
    before);
  - pools mix BM25 and dense hits;
  - the example question above is now answered.

**12.4 The corrected open-domain rerun (finished 4 October, 08:08 UTC; results in Part 13).**
- Design: unchanged from Part 7.1, apart from the tokenizer.
- P = 20 started at 21:31 UTC on 3 October and should take about 6 hours (until about 03:30 UTC on
  4 October).
- P = 50 follows, about 6.5 hours (until about 10:00 UTC on 4 October).
- Its scorer was written, tested only on the smoke run, and committed before it touches the results.
- Until the results arrive, **Part 7.3 still governs** the open-domain text: keep the historical figures,
  labelled, or state the direction without numbers.
- A final handover with the corrected open-domain numbers will follow.

**12.5 Wording changes to apply now** (historical facts):
1. **§V-C (Models).** The paragraph beginning "All components are public and frozen: BM25 and BGE-M3 dense
   retrieval, whose top-20 lists are unioned…" must add a sentence such as: "In the historical runs the
   dense retriever was loaded without its tokenizer and returned uninformative scores. This did not change
   any closed-pool candidate set, which is the whole pool, nor the historical open-domain pools, which were
   BM25-only (Section VI-E). The corrected open-domain rerun uses the official tokenizer."
2. **§VI-E**, historical open-domain paragraph. After "…on all 1,500 questions at both pool sizes the
   dense list contributed nothing", add "; its scores were in any case uninformative, because the dense
   retriever's tokenizer was missing".
3. **Supplement S1, model table**, "Dense retrieval & BAAI/bge-m3; top-20 unioned with BM25's, no
   fusion": add "historical runs: tokenizer missing, scores uninformative".
4. **Supplement S2 / S7**, the open-domain protocol sentences about sparse-first truncation: add the same
   tokenizer fact. Describe the corrected rerun's retrieval as BM25 plus BGE-M3 with the official
   tokenizer, min-max fused (α = 0.5) before truncation.
5. **Supplement S5.** "run over the identical 300-question cohort, pool, retriever and reader" becomes
   "run over the identical 300-question cohort, pool and reader; each retrieval step took BM25's top-k
   within the question's pool (the dense list was appended after it and never entered)".
6. **Supplement S12, development table.** Optionally footnote that the near-equality of "BM25 + BGE-M3
   union + rerank" (0.505) and "BM25 + rerank" (0.502) is what a non-functional dense retriever predicts.
7. **§VII-C** (engineering artifacts that imitate model limitations). If space allows, add this as a second
   instance of the paper's methodological point: a silently missing tokenizer made a component look
   merely unhelpful ("the dense list contributed nothing") when it was not running at all. It was found
   only by auditing an implausible downstream rate.
8. **Claims register (Part 10), additions:**
   - never describe BM25 plus BGE-M3 hybrid retrieval as a functioning component of the historical
     system;
   - never say the published-policy baselines used dense retrieval.

---

## Part 13. Update of 4 October 2026: the corrected open-domain results (supersedes Parts 7.2, 7.3 and 12.4)

**13.0 What changes.**
- The corrected open-domain rerun finished on 4 October 2026, 08:08 UTC, and is valid at both pool
  sizes.
- Its results replace the historical open-domain results as the paper's open-domain evidence.
- The historical results stay in the supplement, labelled historical, with the disclosures of Parts 2.8
  and 12.
- You may now remove every `% PENDING-VALIDATION (AV4)` comment, once you have put the corrected
  statement in its place (13.8).
- Everything else in this report is unchanged.

**13.1 What was run.**
- **Questions:** cohort 1, 1,500 questions (500 per dataset). These are the same questions as the
  closed-pool cohort-1 rows of Part 5.
- **Corpus:** one per dataset, built from every passage of every cohort-1 question.
  - Two passages are merged only if title and text are byte-identical.
  - Sizes: 4,933 (HotpotQA), 3,341 (2WikiMultihopQA) and 6,897 (MuSiQue) passages.
  - Every gold passage of every question is in the corpus: 0 of the 1,000, 1,210 and 1,325 gold passage
    groups is missing.
  - **Consequence:** in this protocol, a class-C abstention always means that retrieval missed a gold
    passage that the corpus contains.
- **Retrieval:**
  - BM25 top-P and BGE-M3 dense top-P over passage text. The dense model now uses its official tokenizer
    (vocabulary 250,002).
  - The union is min–max normalized per backend, with a missing score counted as 0, and fused at equal
    weight (0.5 dense + 0.5 sparse). The pool is the top P by fused score, so fusion happens before
    truncation.
  - Pools mix both retrievers but are mostly dense. At P = 20, of 30,000 pool slots, 8,438 passages came
    from both lists, 20,905 from the dense list only and 657 from BM25 only. At P = 50, of 75,000 slots:
    17,790, 56,615 and 595.
  - Dense scores are informative: a median of 20 distinct dense scores per query at P = 20 and 46 at
    P = 50.
- **Pipeline:**
  - As in the closed-pool rerun: the cross-encoder ranks the pool, E0 = the top 4, the same backbone
    reader answers.
  - On a backbone abstention, LER adds k = 2 passages from the same pool, read by the same grounded
    reader with the same admission policy P1.
  - The repair makes no retrieval call.
- **Pool sizes:** P = 20 and P = 50.

**13.2 Validity checks (all pass at both pool sizes).**
- Repair rows exist exactly for the abstentions: 711 at P = 20, 707 at P = 50.
- E0 is preserved byte for byte on every abstention. Every appended passage comes from the question's
  own pool, and no passage is duplicated.
- No committed backbone answer changes, because repair runs only on abstentions.
- Reader requests: 3,566 at P = 20 and 3,513 at P = 50. All finished normally, with 0 errors, 0
  context-overflow risk, and a longest prompt of 1,686 and 1,683 tokens.
- The scorer was written and committed before it saw these runs. It is the same scorer for both pool
  sizes.

**13.3 Main result: closed versus corrected open pools** (cohort 1; project scorer; end-to-end macro F1;
classes and ψ are passage level).

| Setting | Backbone | LER | Δ [95% CI] | A | B | C | ψ |
|---|---|---|---|---|---|---|---|
| Closed pool (passage-faithful rerun) | 0.5098 | 0.6219 | +0.1121 [+0.0971, +0.1277] | 29.4% | 70.6% | 0.0% | 100% |
| Open, P = 20 (corrected) | 0.3782 | 0.4129 | +0.0347 [+0.0262, +0.0439] | 8.4% | 11.7% | 79.9% | 20.1% |
| Open, P = 50 (corrected) | 0.3802 | 0.4331 | +0.0529 [+0.0423, +0.0639] | 9.6% | 22.8% | 67.6% | 32.4% |

- **Class definitions (passage level, among abstentions):**
  - A: every gold passage is already in E0;
  - B: some gold passage is missing from E0 but present in the pool;
  - C: some gold passage is absent from the pool.
- **ψ** = the share of abstentions whose pool contains every gold passage (A or B).
- **ψ₂** = the share that a two-passage addition can complete. It equals ψ at both open pool sizes (0.201
  and 0.324): whenever the pool held every gold passage, at most two were missing from E0. In the closed
  pool, ψ₂ = 0.964.
- **Counts behind the percentages:** closed pool 139 / 334 / 0 of 473 abstentions; P = 20, 60 / 83 / 568
  of 711; P = 50, 68 / 161 / 478 of 707.
- **Official scorer, Δ [95% CI]:** closed +0.1110 [+0.0961, +0.1267]; P = 20 +0.0345 [+0.0260, +0.0437];
  P = 50 +0.0523 [+0.0418, +0.0634].
- **Macro EM, backbone → LER:** P = 20 0.3133 → 0.3407; P = 50 0.3147 → 0.3547.
- **Abstentions, backbone → after repair:** P = 20 711 → 632; P = 50 707 → 591.
- **Gold in the pool and in E0** (all 500 questions per dataset):

  | Pool size | Dataset | Pool contains every gold passage | E0 contains every gold passage |
  |---|---|---|---|
  | P = 20 | HotpotQA | 83.8% | 76.8% |
  | P = 20 | 2WikiMultihopQA | 39.4% | 33.6% |
  | P = 20 | MuSiQue | 32.6% | 21.4% |
  | P = 50 | HotpotQA | 90.0% | 80.6% |
  | P = 50 | 2WikiMultihopQA | 45.6% | 34.0% |
  | P = 50 | MuSiQue | 46.6% | 23.8% |

**13.4 Per dataset** (macro F1, 500 questions per row; abstentions before → after repair; only the macro
rows have intervals, so give none for the dataset rows).

| P | Dataset | Backbone | LER | Δ | Abstentions |
|---|---|---|---|---|---|
| 20 | HotpotQA | 0.6082 | 0.6600 | +0.0518 | 108 → 76 |
| 20 | 2WikiMultihopQA | 0.2995 | 0.3295 | +0.0300 | 298 → 275 |
| 20 | MuSiQue | 0.2270 | 0.2493 | +0.0223 | 305 → 281 |
| 20 | Macro | 0.3782 | 0.4129 | +0.0347 [+0.0262, +0.0439] | 711 → 632 |
| 50 | HotpotQA | 0.6233 | 0.6822 | +0.0589 | 96 → 57 |
| 50 | 2WikiMultihopQA | 0.2927 | 0.3513 | +0.0587 | 302 → 259 |
| 50 | MuSiQue | 0.2246 | 0.2658 | +0.0411 | 309 → 275 |
| 50 | Macro | 0.3802 | 0.4331 | +0.0529 [+0.0423, +0.0639] | 707 → 591 |

Classes per dataset (A / B / C):

| P | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| 20 | 31 / 20 / 57 | 11 / 24 / 263 | 18 / 39 / 248 |
| 50 | 31 / 29 / 36 | 15 / 52 / 235 | 22 / 80 / 207 |

Corpus sizes are the same at both pool sizes: 4,933 / 3,341 / 6,897.

**13.5 What the repair did on the abstentions.**

| | P = 20 (711 abstentions) | P = 50 (707 abstentions) |
|---|---|---|
| Answered (admitted) | 79 (11.1%) | 116 (16.4%) |
| Exact / partial / zero-F1 | 41 / 17 / 21 | 60 / 31 / 25 |
| Zero-F1 share of answered | 26.6% | 21.6% |
| Model abstained again | 590 | 547 |
| Answer rejected as ungrounded | 42 | 44 |
| Trigger-subset macro F1 / EM | 0.1089 / 0.0850 | 0.1568 / 0.1179 |
| Strict-visible P2 would keep | 69 (trigger F1 0.1009) | 98 (trigger F1 0.1394) |

- **Answered (exact) by class:**
  - P = 20: A 23 (12) of 60; B 42 (28) of 83; C 14 (1) of 568.
  - P = 50: A 25 (11) of 68; B 78 (48) of 161; C 13 (1) of 478.
- **Closed-pool cohort 1, for comparison:** 192 of 473 abstentions answered (40.6%): 152 exact, 25
  partial, 15 zero-F1 (7.8% of answered); trigger-subset macro F1 0.4081.
- **Repair cost per abstention:**

  | | P = 20 | P = 50 |
  |---|---|---|
  | Generation calls | 1.89 | 1.84 |
  | Cross-encoder pairs (the P − 4 pool passages outside E0) | 16 | 46 |
  | Summed request time | 11.1 s | 11.4 s |
  | Prompt tokens | 1,767 | 1,794 |
  | Total tokens | 2,995 | 3,009 |
  | Retrieval calls | 0 | 0 |

**13.6 Historical versus corrected open-domain results** (keep both, each labelled with its protocol).
- **Historical protocol** (Parts 2.8 and 12): BM25-only final pools, a title-deduplicated corpus,
  title-proxy classes.
  - P = 20: +0.032 [0.024, 0.041], 776 abstentions, ψ̂ = 17.4%.
  - P = 50: +0.049 [0.039, 0.060], 749 abstentions, ψ̂ = 26.4%.
- **Corrected protocol:** +0.0347 and +0.0529, 711 and 707 abstentions, ψ = 20.1% and 32.4%
  (passage level).
- **How to describe the relation:**
  - The two protocols differ in corpus, retrieval, class definition and abstention sets.
  - Do not say the corrected run "confirms", "matches" or "is equivalent to" the historical one.
  - You may say that both protocols give small positive gains that grow with the pool size.
  - Do not compare the historical title-proxy percentages with the passage-level percentages as if they
    measured the same thing.

**13.7 What the results mean (claims).**

Allowed:
1. On the same 1,500 cohort-1 questions, LER improves end-to-end macro F1 under corrected open-domain
   retrieval at both pool sizes, and both intervals exclude zero.
2. The open-domain gains are less than half the closed-pool gain on the same questions: +0.0347
   (P = 20) and +0.0529 (P = 50), against +0.1121.
3. The class split shows the limit, which follows from the paper's completeness bound (§IV):
   - most open-domain abstentions are class C (79.9% at P = 20, 67.6% at P = 50);
   - their pool lacks a gold passage that the corpus contains, and a pool-confined repair cannot add it;
   - LER answered only 14 and 13 class-C abstentions, one of them exactly in each setting.
4. The larger pool makes more abstentions completable (ψ from 20.1% to 32.4%; class B from 83 to 161),
   and the gain is larger at P = 50. The difference between the two gains was not tested. Do not call it
   significant, and do not state a proportional law.
5. Among admitted repairs, the zero-F1 share is higher in open pools (26.6% and 21.6%) than in the
   closed pool (7.8% on cohort 1). This is an observation; no test was run.
6. The backbone itself is much weaker in open pools (0.3782 and 0.3802 against 0.5098). This is consistent
   with the pool often lacking gold support (13.3), but that attribution was not tested; do not state it
   as the cause.
7. Local repair and further retrieval are complementary. When a gold passage is outside the pool, only
   retrieval can supply it. This supports the paper's framing of ψ as an upper bound on what
   pool-confined repair can complete.

Not allowed:
- that LER's closed-pool effect size carries over to open-domain retrieval;
- that P = 50 is significantly better than P = 20;
- that the corrected open-domain pools are BM25-only (that was the historical protocol), or that the
  dense retriever was non-functional in this run (it works; 13.1);
- any use of the invalid first run of 2–3 October (Part 12.2).

**13.8 Edits to the working revision.** The working revision is the 4 October draft,
`LER_manuscript.tex` and `LER_supplementary.tex`. Search for the quoted text.

**Main paper**

1. **File-header comment**, "Corrected AV4 results and final AV6 reconciliation are not supplied": keep
   only the AV6 part.
2. **Abstract**, "Historical ablations and context audits are retained separately; corrected
   open-retrieval results remain pending."
   - Replace the second clause with a sentence such as: "Under corrected open-domain retrieval on the
     first cohort, the gain falls to +0.035 (P = 20) and +0.053 (P = 50), because most abstentions then
     lack a gold passage in the retrieved pool."
   - Use three decimals in the abstract, four in tables.
3. **"Working-draft evidence status" paragraph**, "Corrected open retrieval and final claim
   reconciliation remain pending": keep only the reconciliation (AV6) part.
4. **Introduction**, from "The historical open-retrieval study also used a title-deduplicated corpus…"
   to "…while the corrected open-domain evaluation is pending."
   - Replace with the corrected scope, for example: "A corrected open-domain evaluation on the first
     cohort keeps every passage of a union corpus, fuses BM25 and dense retrieval before truncation, and
     finds smaller gains (+0.035 and +0.053 at pool sizes 20 and 50), because most abstentions then lack
     a gold passage in the retrieved pool. The historical open-domain study (BM25-only pools,
     title-deduplicated corpus) is reported separately."
5. **§IV, after "The passage-level rerun measures ψ₂ = 0.964, 0.964 and 0.951 across cohorts…"**: add
   "Under corrected open-domain retrieval, ψ = ψ₂ = 0.201 at P = 20 and 0.324 at P = 50." Then remove
   the AV4 comment.
6. **§VI-E**, the paragraph "Historical open retrieval. Table … replaces each benchmark-provided pool…",
   the open-domain table and the paragraph after it ("The historical title-proxy pool-completeness
   fractions are 17.4% and 26.4%…").
   - Rename the paragraph "Open retrieval".
   - Describe the corrected protocol in two sentences (13.1).
   - Replace the table with the three rows of 13.3, with this caption: "Closed-pool and corrected
     open-domain settings on cohort 1 (1,500 questions). Classes and ψ are passage level. Open pools fuse
     BM25 and BGE-M3 scores before truncation, over a passage-preserving corpus that contains every gold
     passage."
   - Replace the paragraph after the table with claims 2 to 5 of 13.7.
   - Then add one sentence pointing to the historical open-domain study in the supplement, labelled with
     its protocol defects (13.6).
   - Move the historical table rows to the supplement (item 13 below).
7. **§VII discussion**, "The historical open-retrieval gains are smaller, but the BM25-only pools and
   corpus-construction losses limit their interpretation. Corrected open-domain results remain
   pending."
   - Replace with the corrected result (claims 2, 3 and 7 of 13.7).
   - Keep the following sentences on complementarity with acquisition.
8. **Conclusion**, "The corrected open-retrieval experiment and final reconciliation must complete the
   scope assessment; their pending outcomes are not assumed here."
   - Replace the open-retrieval part with one sentence giving the corrected open-domain gains and the
     class-C explanation.
   - Keep the reconciliation (AV6) part.

**Supplement**

9. **File-header comment**, "AV4/AV6 remain pending": keep only AV6.
10. **S2**, "Its results are not available in this revision; no corrected open-domain accuracy, class
    fraction or interval is inserted.": replace with "Its results are reported in Section S7."
11. **S7, subsection "Corrected design: results pending"**:
    - Rename it "Corrected protocol and results".
    - Keep the design paragraph, and add the pool composition and dense-score check of 13.1 and the
      validity checks of 13.2.
    - Replace "These are protocol details only. Corrected scores, intervals, class fractions, request
      health and passage-preservation summaries have not been supplied." with two tables and a
      paragraph:
      - the class table (rows: P = 20 with 711 / 60 / 83 / 568 / 20.1% / 4,933 / 3,341 / 6,897; P = 50
        with 707 / 68 / 161 / 478 / 32.4% / same corpus);
      - the per-dataset table of 13.4;
      - the repair-outcome paragraph of 13.5, including costs.
12. **S7, the two AV4 comments**: delete them. Keep any AV6 comment that is still open.
13. **S7, "Historical protocol and outcomes"**: keep it, with its tables and paragraphs, as the
    historical record.
    - Add the historical rows moved from the main table (closed historical 0.5068 → 0.6104, open P = 20,
      open P = 50; Part 7.4) as a small historical table.
    - Give the historical tables labels distinct from the new ones, for example `tab:e3tax-hist` and
      `tab:e3ds-hist`, and update references.
14. **Artifact/trace table**, the row "Corrected open retrieval … scores pending": change "scores
    pending" to "scored; all validity checks pass".
15. **S14**, the paragraph "AV4 pending. Retain the historical open-domain table until…":
    - replace it with "AV4 complete." and the validity facts of 13.2;
    - delete its AV4 comment.

**13.9 Claims register additions (Part 10).**
- **Allowed:** "Under corrected open-domain retrieval (cohort 1), LER adds +0.0347 [+0.0262, +0.0439]
  macro F1 at P = 20 and +0.0529 [+0.0423, +0.0639] at P = 50."
- **Allowed:** "Most open-domain abstentions (79.9% and 67.6%) lack a gold passage in the retrieved pool;
  the corpus itself contains every gold passage."
- **Not allowed:** open-domain gains described as comparable to closed-pool gains; any significance
  claim for P = 50 versus P = 20; any number from the invalid first open-domain run.

## Part 14. Update of 6 October 2026: the full rerun of every other experiment

**14.0 What changes.**
- The rerun of every experiment the paper reports, other than the main evaluation (Part 5) and the
  open-domain study (Part 13), finished on 6 October 2026, 14:27 UTC. It was run on the passage-faithful
  pipeline (LER-v2.0).
- Its results replace these historical results as the paper's evidence:
  - ablations;
  - the budget sweep;
  - the IRCoT / Adaptive-RAG comparison;
  - the model-judge audit;
  - the context-ceiling and cost studies;
  - the second reader;
  - the resource profile;
  - the micro-benchmark.
- Part 0.2 item 2 ("historical results that were not rerun remain") now applies only to the
  development-phase studies (supplement S12). They were not rerun because they document how the design was
  chosen.
- **How to present each study.**
  - The rerun table is the study's table.
  - The historical table stays in the supplement, under a "Historical" subsection with a distinct label,
    for example `tab:ablfull-hist`.
  - Never compare a historical and a rerun number as if one execution validated the other (Part 0.3
    rule 1).
- Every number below comes from score files and is collected in
  `results/ler_tkde_validation_v1/FULL_V2/RESULTS_SUMMARY.md`. Use them as given:
  - four decimals in tables, three in the abstract;
  - a difference counts as established only when its 95% interval excludes zero.
- Line numbers ("M L…", "S L…") refer to the 4 October working revision: `LER_manuscript.tex` (M) and
  `LER_supplementary.tex` (S). Always find the place by the quoted text, because earlier edits shift the
  lines.
- The Search-o1 (14.13) and THOR (14.13b) baselines finished after this Part was first written; both
  sections now give their numbers.

**14.1 What was run (common to every study).**
- **Pipeline.** The same LER-v2.0 pipeline as Part 5.
  - Passages are identified by position and text hash (`ds:qid:index` + sha).
  - The cross-encoder (bge-reranker-v2-m3) ranks the question's own closed pool. The backbone reads the
    top 4.
  - On an abstention, LER appends k = 2 passages, and the grounded reader reads them under admission
    policy P1.
  - No dense model is loaded anywhere in the closed-pool pipeline.
- **Readers.**
  - Gemma (gemma4:latest, digest c6eb396d…) for every study except the second reader and the judge.
  - Qwen3-30B-A3B (qwen3:30b, digest ad815644…) for the second reader (14.8) and the judge (14.6).
  - Serving: Ollama 0.34.2, greedy (temperature 0, top-k 1, seed 42), 32,768-token window, one request
    at a time.
- **Statistics.** As in Part 5: paired stratified bootstrap with 20,000 replicates and seed 20261002, and
  macro scores weight the three datasets equally.
  - Each contrast is bootstrapped directly in the direction named, for example "LER minus arm".
  - Never negate an interval to reverse a contrast: the percentiles are taken by index, so the negated
    interval is not exact.
- **Design.**
  - All arms of an ablation or sweep are interleaved in one execution, and each reports its own
    within-run LER k = 2 reference.
  - Compare arms only with that within-run reference. The reference differs slightly from the Part 5
    value because the two are different executions (14.11).
- **Validity.**
  - Across all rerun reader runs (Search-o1 excluded): 29,732 requests and 0 errors.
  - Exactly one request did not finish normally. It is in the whole-pool "as shipped" context run
    (2WikiMultihopQA question 08ef7412…). Its prompt had 2,150 tokens; it generated 30,618 tokens until the
    window filled, and was scored as given.
  - 36 stages completed, with 0 failed stages and 0 scoring failures.
- **Pre-registration.** `k = 2` stays the method's configuration. No setting was changed after seeing these
  results.

**14.2 General edits (statements that call these studies "historical" or "not rerun").**
1. **M L44–45, file-header comments.** Say that the FULL_V2 rerun results (6 October 2026) are incorporated.
2. **M L72–73, abstract.** Replace "Historical ablations and context audits are retained separately" with a
   sentence such as: "Ablations, a second reader, matched baselines and context audits were rerun on the
   corrected pipeline."
   - You may add the baseline result in one clause (claim B1 of 14.14). Keep the abstract within the
     venue's length limit.
3. **M L81–84, "Working-draft evidence status".** Replace "Unrerun studies are explicitly historical"
   with: "Every reported experiment except the development-phase studies was rerun on the
   passage-faithful pipeline; historical results are retained in the supplement under explicit labels."
4. **M L154–157, introduction.**
   - Replace "Historical experiments provide complementary evidence without being relabelled as corrected
     runs. These include the component ablations, transfer to a second reader family, adapted IRCoT and
     Adaptive-RAG comparisons, and a context audit that exposed an inherited eight-document formatter cap"
     with a sentence saying that these studies were rerun on the corrected pipeline.
   - Keep the clause on the eight-document formatter cap: it is reproduced (14.7).
5. **M L969–972, Results introduction.** Replace "Historical component, adapted-system, second-reader,
   open-retrieval, judge and context studies are labelled individually and retained for comparison, not
   merged with the new outputs" with: "Each study reports the passage-faithful rerun; the historical
   version is kept in the supplement for comparison and is not merged with it."
6. **M L922–924, §V-C Models.** Replace "appears only in the historical transfer study" with "is the second
   reader (Section VI-E) and the judge (Section VI-F)".
7. **M §VI-C heading**, "Ranking analysis and historical ablations": change it to "Ranking analysis and
   ablations".
8. **M L1386–1388, threats.** Replace "Unrerun ablations, adapted baselines, second-reader results and the
   model judge retain their historical limitations (supplement S14)" with: "Ablations, baselines, the
   second reader and the judge were rerun; their historical versions keep the limitations listed in
   supplement S14. The judge is itself an unvalidated model."
9. **M L1436, conclusion.** Replace "Historical ablations, transfer and context audits remain explicitly
   distinct" with the conclusion sentences of 14.14 (C1–C3).
10. **Supplement front matter.**
    - **S L48–53.** Replace "retains unrerun studies under explicit historical labels" with "reports the
      rerun of every study and keeps the historical versions under explicit labels". Delete "Corrected
      open-retrieval results and final claim reconciliation remain pending; their outcomes are not
      assumed", which Part 13 already resolves; keep only an AV6 reference if one is still open (14.15).
    - **S L55–64, reading guide.** Relabel S3–S11 as rerun first, historical second.
11. **Supplement section titles.** Drop "Historical" from the titles of S4, S5, S6, S8, S9, S10.2–S10.4 and
    S11.
    - In each section, put the rerun subsection first, then a subsection titled "Historical
      implementation" holding the old table(s) with relabelled `-hist` labels.
    - S12 (development) keeps its title.
12. **S L1669–1671, S14.2.** Replace "The original second-reader, adapted baselines, context studies and
    answer-level ablations are not rerun and remain historical" with "These studies were rerun (Sections
    S3–S11); their historical versions remain for comparison."
13. **Hard-coded cross-file numbers.** These will break: S L542 ("Table~3"), S L654 ("Table~5"), and
    S L1530, L1533, L1535 ("Tab.~5/6/7"). The same applies to the "supplement S#" pointers in M (L84, 542,
    623, 837, 884, 933, 972, 986, 1023, 1057, 1068, 1073–1074, 1079, 1114, 1168, 1214, 1230, 1239, 1277,
    1296, 1301, 1388). Check each one after restructuring.
14. **S13 trace table `tab:v2-trace`.** Add one row per rerun study.
    - Code (relative to `anchored_cascade/tkde_validation/`): `uniform_v2_runner.py`,
      `arms_v2_runner.py`, `e4_v2_runner.py`, `judge_v2.py`, `score_full_v2.py`, `run_full_v2.sh`,
      `finalize_full_v2.sh` and `full_v2_summary.py`.
    - Evidence: `FULL_V2/<study>/scores_*.json` and `FULL_V2/RESULTS_SUMMARY.md`.
    - Keep `tab:trace` as the historical trace.

**14.3 Ablations (replaces tab:ablation, tab:ablfull, tab:abldeltas, tab:historical-factorial).**
- **What was run.** Cohort 1's 473 backbone abstentions (Part 5 has the same 473), 17 arms in one
  execution.
  - The 16 historical arms are all present.
  - The adaptive budget (K_ADAPTIVE: k from the historical requirement-counting rule, 1–4) is now an arm.
  - The random arm is seeded and reproducible; the historical one used a process-dependent hash.
  - The gold-prioritized arm (ORACLE) reads gold labels and is a diagnostic only.
  - 13,798 requests, all finished normally, 0 errors, largest prompt 3,039 tokens.
- **Main-paper table `tab:ablation`.** Rows (Admitted, F1, Gen., Zero):

  | Configuration | Admitted | F1 | Gen. | Zero |
  |---|---|---|---|---|
  | LER (k = 2) | 194 | 0.4147 | 1.62 | 0.077 |
  | Question-only + link | 178 | 0.3745 | 1.64 | 0.084 |
  | Conditioned, no link | 162 | 0.3536 | 1.68 | 0.105 |
  | Plain question-only | 131 | 0.2751 | 1.74 | 0.122 |
  | Legacy reader contract | 177 | 0.3084 | 1.66 | 0.119 |
  | With yes/no verification | 91 | 0.2197 | 2.03 | 0.055 |
  | Re-read only | 59 | 0.1299 | 1.88 | 0.237 |

  - Caption: "Selected ablations on cohort 1's 473 triggers (passage-faithful rerun; all arms interleaved in
    one execution with the same reader and admission policy). ``Zero'' is the zero-F1 share among
    admissions, not a semantic error rate. All 17 arms with intervals are in supplement S3."
  - The text (M L1071–1072) mentions paired deltas, but the table has none. Add a column "LER − arm [95%
    CI]" from the next table.
- **Supplement `tab:ablfull`, all arms** (answered / exact / partial / zero / trigger F1 / trigger EM / CE
  pairs per trigger / generations per trigger / summed latency per trigger / zero rate / end-to-end F1):

  | Arm | Answ. | Exact | Partial | Zero | Trig. F1 | Trig. EM | CE | Gen. | Lat. | Zero rate | E2E F1 |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | *gold-prioritized k = 2 (diagnostic)* | 238 | 183 | 34 | 21 | 0.4711 | 0.4042 | 0.0 | 1.55 | 9.6 s | 0.088 | 0.6455 |
  | k = 4 | 212 | 169 | 27 | 16 | 0.4453 | 0.3728 | 11.2 | 1.58 | 9.8 s | 0.075 | 0.6346 |
  | k = 3 | 201 | 161 | 26 | 14 | 0.4274 | 0.3606 | 11.2 | 1.59 | 9.8 s | 0.070 | 0.6282 |
  | re-read E0 first, then repair | 207 | 150 | 31 | 26 | 0.4180 | 0.3407 | 9.9 | 3.33 | 18.8 s | 0.126 | 0.6233 |
  | **LER (k = 2, reference)** | 194 | 150 | 29 | 15 | 0.4147 | 0.3359 | 11.2 | 1.62 | 9.8 s | 0.077 | 0.6224 |
  | k = 2, no reader retry | 174 | 143 | 23 | 8 | 0.3877 | 0.3292 | 11.2 | 1.00 | 5.9 s | 0.046 | 0.6150 |
  | k = 4, no reader retry | 189 | 149 | 25 | 15 | 0.3859 | 0.3165 | 11.2 | 1.00 | 6.1 s | 0.079 | 0.6204 |
  | link only, no scorer | 178 | 136 | 27 | 15 | 0.3779 | 0.3150 | 0.0 | 1.66 | 9.9 s | 0.084 | 0.6123 |
  | question-only + link | 178 | 142 | 21 | 15 | 0.3745 | 0.3180 | 0.0 | 1.64 | 9.9 s | 0.084 | 0.6139 |
  | conditioned, no link | 162 | 120 | 25 | 17 | 0.3536 | 0.2892 | 11.2 | 1.68 | 10.2 s | 0.105 | 0.6003 |
  | adaptive k (1–4) | 151 | 114 | 22 | 15 | 0.3339 | 0.2795 | 11.2 | 1.70 | 10.1 s | 0.099 | 0.5952 |
  | k = 1 | 148 | 110 | 22 | 16 | 0.3186 | 0.2630 | 11.2 | 1.71 | 10.1 s | 0.108 | 0.5930 |
  | legacy reader contract | 177 | 127 | 29 | 21 | 0.3084 | 0.2604 | 11.2 | 1.66 | 8.6 s | 0.119 | 0.6062 |
  | plain reranker, ρ(q,·) | 131 | 97 | 18 | 16 | 0.2751 | 0.2233 | 0.0 | 1.74 | 10.4 s | 0.122 | 0.5822 |
  | + yes/no verification call | 91 | 69 | 17 | 5 | 0.2197 | 0.1737 | 11.2 | 2.03 | 11.0 s | 0.055 | 0.5636 |
  | *random k = 2 (seeded)* | 95 | 60 | 14 | 21 | 0.2062 | 0.1607 | 0.0 | 1.82 | 10.7 s | 0.221 | 0.5568 |
  | re-read only, no repair | 59 | 32 | 13 | 14 | 0.1299 | 0.0972 | 0.0 | 1.88 | 10.3 s | 0.237 | 0.5370 |

  - The CE column is 0.0 for arms that order candidates without the conditioned scorer: question-only CE
    scores are reused from the backbone's ranking, so they cost no new pairs.
  - Backbone end-to-end macro F1 on cohort 1: 0.5098.
- **Supplement `tab:abldeltas`, LER k = 2 minus each arm** (trigger F1; "excl. 0" means the interval
  excludes zero):

  | LER minus | Δ | 95% CI | |
  |---|---|---|---|
  | re-read only | +0.2848 | [+0.2374, +0.3320] | excl. 0 |
  | random k = 2 | +0.2085 | [+0.1605, +0.2576] | excl. 0 |
  | verification call | +0.1950 | [+0.1546, +0.2365] | excl. 0 |
  | plain reranker | +0.1396 | [+0.0974, +0.1828] | excl. 0 |
  | legacy reader contract | +0.1063 | [+0.0657, +0.1477] | excl. 0 |
  | k = 1 | +0.0961 | [+0.0624, +0.1312] | excl. 0 |
  | adaptive k | +0.0808 | [+0.0497, +0.1129] | excl. 0 |
  | conditioned, no link | +0.0611 | [+0.0311, +0.0918] | excl. 0 |
  | question-only + link | +0.0402 | [+0.0086, +0.0741] | excl. 0 |
  | link only, no scorer | +0.0368 | [−0.0016, +0.0758] | includes 0 |
  | k = 4, no retry | +0.0288 | [+0.0006, +0.0586] | excl. 0 |
  | no reader retry | +0.0270 | [+0.0020, +0.0529] | excl. 0 |
  | re-read then repair | −0.0033 | [−0.0294, +0.0226] | includes 0 |
  | k = 3 | −0.0127 | [−0.0444, +0.0199] | includes 0 |
  | k = 4 | −0.0306 | [−0.0592, −0.0023] | excl. 0 (arm higher) |
  | gold-prioritized (diagnostic) | −0.0565 | [−0.0908, −0.0230] | excl. 0 (arm higher) |

- **Supplement `tab:historical-factorial` → rerun four-arm contrasts** (trigger F1). Rename it, for
  example `tab:factorial`, and keep the historical one as `tab:factorial-hist`.

  | Contrast | Estimate | 95% interval |
  |---|---|---|
  | Link alone (question-only + link − plain) | +0.0994 | [+0.0648, +0.1346] |
  | Conditioning alone (conditioned, no link − plain) | +0.0785 | [+0.0330, +0.1252] |
  | Conditioning given link (LER − question-only + link) | +0.0402 | [+0.0086, +0.0741] |
  | Link given conditioning (LER − conditioned, no link) | +0.0611 | [+0.0311, +0.0918] |
  | Both (LER − plain) | +0.1396 | [+0.0974, +0.1828] |

- **What the results mean (claims; see also 14.14).**
  1. Both ranking signals contribute. Each signal alone improves on question-only ranking, and each adds
     to the other: all four intervals exclude zero.
     - Historically, conditioning given the link was +0.0048 [−0.0366, +0.0464], which was inconclusive.
       In the rerun, the interval excludes zero.
     - Report both, each labelled with its version. Do not say the rerun "confirms" or "overturns" the
       historical value: the versions differ in passage identity and execution.
  2. The joint gain (+0.1396) is smaller than the sum of the two single-signal gains (+0.0994 + 0.0785 =
     +0.1779). This is consistent with partly overlapping signals; no interaction test was run.
  3. Link-first ordering with no cross-encoder at all ("link only") is 0.0368 below LER, with an interval
     that includes zero [−0.0016, +0.0758]. Do not claim LER beats it, and do not claim the two are equal.
     The historical contrast was +0.0629 [+0.017, +0.110].
  4. The reader retry helps: no retry is +0.0270 [+0.0020, +0.0529] below LER (historical +0.0225,
     interval included zero). Without retry, the zero-F1 share of admissions is lower (0.046 against
     0.077), and each trigger costs 1.00 generation call and 5.9 s instead of 1.62 calls and 9.8 s.
  5. Re-reading E0 before the repair adds nothing measurable: −0.0033 [−0.0294, +0.0226]. It doubles the
     generation calls (3.33 against 1.62 per trigger) and raises the zero-F1 share to 0.126. This supports
     the stage-2-only design on cost; the design was chosen on development data (supplement S12).
  6. Verification call, legacy reader, random selection and re-read-only are all below LER, with intervals
     excluding zero (table above).
  7. **Budget.** k = 4 scores higher than k = 2 on cohort 1 (LER − k4 = −0.0306 [−0.0592, −0.0023]). k = 3
     is not distinguishable (−0.0127 [−0.0444, +0.0199]). The adaptive rule scores below fixed k = 2
     (+0.0808 [+0.0497, +0.1129]). k = 2 stays the pre-registered setting (14.4).
  8. The gold-prioritized diagnostic scores 0.4711. It reads gold labels and is not a deployable policy or
     a full-gold ceiling.
- **Edits.**
  - **M §VI-C, L1070–1074.** Replace "Table~\ref{tab:ablation} instead retains the historical
    implementation with 483 cohort-1 triggers…" with the rerun description (473 triggers, 17 arms, one
    execution).
  - **M L1098–1107.** Replace the archived point estimates (0.2683 / 0.3560 / 0.3889 / 0.3937) and the
    +0.0877 / +0.0377 / +0.0048 sentences with the rerun estimates and claims 1–2.
    - The rerun point estimates are question-only 0.2751, conditioned without link 0.3536, question-only
      with link 0.3745, and both 0.4147.
    - Keep one sentence that gives the historical four-arm result, labelled historical, pointing to the
      supplement.
  - **M L1109–1123.** Rewrite with claims 3–8. Replace the retry sentence (+0.0225 …) with claim 4, and
    the adaptive sentence ("scores 0.3197 after choosing k=1 on 93.8%") with "The adaptive budget scores
    0.3339, below fixed k = 2 (+0.0808 [+0.0497, +0.1129])".
    - The share of triggers on which the adaptive rule chose each k is not in the rerun score files. Do
      not give one for the rerun; the 93.8% stays only in the historical supplement text.
    - Replace the gold-prioritized sentence ("0.4428; 464/483 contexts…") with claim 8. The rerun has no
      title-coverage count; do not carry 464/483 over.
    - Delete "The random control uses a process-dependent hash and is not bit-reproducible" for the rerun.
      Keep it in the historical subsection.
  - **M L1397–1401, threats.**
    - Replace "The new selection diagnostic favors the combined rule descriptively, but does not replace
      answer-level ablations under the corrected implementation" with "Answer-level ablations under the
      corrected implementation agree with the selection diagnostic: the combined rule scores above each
      single-signal arm (claim 1)."
    - Replace "Historically, conditioning without the link helps, while its incremental gain with the link
      is inconclusive" with claim 1.
  - **M L311–312 and L373–374.** Keep them; they remain true.
  - **S S3.6 (L651–748).** Put the rerun tables first. Keep the historical tables after them under
    "Historical implementation" (labels `tab:ablfull-hist`, `tab:abldeltas-hist`, `tab:factorial-hist`),
    with their text (L740–748).
  - **S S4.2 (L827–837), the failed adaptive budget.** Add the rerun result (0.3339; +0.0808 [+0.0497,
    +0.1129]) before the historical paragraph.

**14.4 Budget sweep on cohort 2 (replaces tab:ksweep; supplement S4.1).**
- **What was run.** Cohort 2's 496 abstentions, with k = 2, 3 and 4 interleaved in one execution. There
  were 2,305 requests, all of which finished normally, with 0 errors.

  | k | Answ. | Exact | Partial | Zero | Trig. F1 | Zero rate | Tokens/trigger | Δ vs k = 2 [95% CI] |
  |---|---|---|---|---|---|---|---|---|
  | 2 | 214 | 164 | 37 | 13 | 0.4033 | 0.061 | 2,760 | — |
  | 3 | 233 | 172 | 36 | 25 | 0.4117 | 0.107 | 2,850 | +0.0084 [−0.0238, +0.0409] |
  | 4 | 235 | 176 | 37 | 22 | 0.4288 | 0.094 | 2,992 | +0.0254 [−0.0059, +0.0582] |

  - Caption: "Budget sweep on cohort 2's 496 triggers (passage-faithful rerun; k = 2, 3, 4 interleaved in
    one execution). Δ is arm minus k = 2 on trigger F1; intervals compare arms within this execution."
  - End-to-end macro F1 (backbone 0.4936):
    - k = 2: 0.6170;
    - k = 3: 0.6220, +0.0051 [−0.0019, +0.0123] over k = 2;
    - k = 4: 0.6253, +0.0083 [+0.0006, +0.0162] over k = 2.
- **Claims.**
  1. A larger budget scores higher. On cohort 2, the trigger-level difference k = 4 − k = 2 has an interval
     that includes zero; the end-to-end difference (+0.0083) has an interval that excludes zero. On cohort
     1, the trigger-level difference excludes zero (14.3, claim 7).
     - State this as a measured accuracy–cost option: k = 4 costs 232 more tokens per trigger on cohort 2
       (2,992 against 2,760), and its zero-F1 share is higher (0.094 against 0.061).
  2. k = 2 remains the pre-registered configuration. Nothing is re-selected from these results.
- **Edits.**
  - **S S4.1 (L795–825).**
    - Replace the table with the one above.
    - Replace "On cohort~1, the archived k=4 arm exceeds the development-fixed k=2 by +0.0378 with a
      reported interval excluding zero" with the rerun cohort-1 result: LER − k4 = −0.0306 [−0.0592,
      −0.0023].
    - Replace L796–801 (the "53 final answer strings" provenance paragraph) with 14.11.
    - Keep the historical sweep under "Historical implementation" (`tab:ksweep-hist`).
  - **M L1118–1121.** Replace "The historical k=4 advantage is positive but inconclusive in the separate
    cohort-2 replication. That sweep's k=2 run admits 222 rather than the original 216 answers; 53 final
    answers differ despite matching recorded ranking inputs. The executions remain separate" with claim 1
    and one sentence from 14.11.

**14.5 Matched comparison with IRCoT and Adaptive-RAG (replaces tab:baselines, tab:e4ds, tab:e4cost; the recent baselines Search-o1 and THOR are added to the same tables in 14.13 and 14.13b).**
- **What was run.** The same 300 questions (100 per dataset) and pools as the historical comparison.
  - **One search tool for every system:** the backbone cross-encoder ranks the question's own pool. The
    historical adaptations searched with BM25 inside the pool (Part 12).
  - **Shared reader:** the same Gemma reader at the pinned digest.
  - **Baseline prompts and output contracts:** each baseline keeps its historical prompts and output
    contract.
  - **Ours** = the CE top-4 backbone, plus LER k = 2 on its 91 abstentions.
  - **Request health:** IRCoT 1,139 requests and Adaptive-RAG-style 1,162, all finished normally, with 0
    errors and a largest prompt of 1,814 tokens.
- **Main-paper `tab:baselines`.** "Retr./q" counts calls to the search tool. Our closed-pool backbone makes
  none: it ranks the pool once, which is counted under CE pairs. The historical table counted 2.00 BM25 and
  dense calls for the backbone. Add a CE pairs/q column.

  | System | F1 | EM | Abst. | Tok./q | Gen./q | Retr./q | CE pairs/q | Lat. |
  |---|---|---|---|---|---|---|---|---|
  | IRCoT (pool adaptation) | 0.5943 | 0.5033 | 0.22 | 4,590 | 3.80 | 2.80 | 39.1 | 17.2 s |
  | Adaptive-RAG-style (zero-shot) | 0.5735 | 0.4800 | 0.25 | 3,970 | 3.87 | 2.13 | 30.3 | 16.3 s |
  | Backbone (ours) | 0.5161 | 0.4200 | 0.30 | 1,618 | 1.29 | 0.00 | 13.3 | 5.8 s |
  | **Backbone + LER** | **0.6058** | **0.5000** | **0.19** | 2,474 | 1.78 | 0.00 | 16.5 | 8.8 s |

  - Caption: "Matched comparison on 300 common questions and pools (passage-faithful rerun). Every system
    searches only the question's pool with the same cross-encoder and answers with the same reader;
    baselines keep their published-adaptation prompts and output contracts."
  - Official-scorer F1: IRCoT 0.5901, Adaptive-RAG-style 0.5694, backbone 0.5124, backbone + LER 0.5989.
  - Abstentions out of 300: IRCoT 65, Adaptive-RAG-style 76, backbone 91, backbone + LER 58.
  - Adaptive-RAG-style routes (no retrieval / single-step / iterative): 9 / 107 / 184 (historical 7 / 108 /
    185).
- **Paired differences** (ours minus each system, end-to-end macro F1):
  - IRCoT: +0.0116 [−0.0177, +0.0410] (interval includes zero).
  - Adaptive-RAG-style: +0.0323 [+0.0031, +0.0627].
  - Backbone alone: +0.0897 [+0.0597, +0.1215].
- **Costs, totals over the 300 questions:**

  | System | Tokens | Generation calls | Summed latency |
  |---|---|---|---|
  | Ours | 742,300 | 535 | 2,638.9 s |
  | IRCoT | 1,376,886 | 1,139 | 5,150.1 s |
  | Adaptive-RAG-style | 1,191,093 | 1,162 | 4,902.4 s |

  - Ours relative to IRCoT: 53.9% of the tokens, 47.0% of the generation calls, 51.2% of the summed
    latency.
  - Ours relative to Adaptive-RAG-style: 62.3%, 46.0% and 53.8%.
- **Supplement `tab:e4ds`** (F1, abstention rate in parentheses; no per-dataset intervals):

  | System | HotpotQA | 2WikiMultihopQA | MuSiQue |
  |---|---|---|---|
  | IRCoT (pool adaptation) | 0.7210 (0.10) | 0.6227 (0.23) | 0.4390 (0.32) |
  | Adaptive-RAG-style | 0.6915 (0.15) | 0.5999 (0.26) | 0.4293 (0.35) |
  | Backbone | 0.6910 (0.10) | 0.4699 (0.40) | 0.3875 (0.41) |
  | **Backbone + LER** | **0.7243** (0.06) | **0.6399** (0.23) | **0.4533** (0.29) |

- **Supplement `tab:e4cost`** (means per question; the repair row is per trigger):

  | System | Prompt tok. | Compl. tok. | Total tok. | Gen. | Retr. | CE pairs | Latency |
  |---|---|---|---|---|---|---|---|
  | IRCoT | 2,635 | 1,955 | 4,590 | 3.80 | 2.80 | 39.1 | 17.2 s |
  | Adaptive-RAG-style | 2,061 | 1,909 | 3,970 | 3.87 | 2.13 | 30.3 | 16.3 s |
  | Backbone | 960 | 658 | 1,618 | 1.29 | 0.00 | 13.3 | 5.8 s |
  | Backbone + LER | 1,475 | 999 | 2,474 | 1.78 | 0.00 | 16.5 | 8.8 s |
  | repair step alone, per trigger (91) | 1,699 | 1,124 | 2,823 | 1.64 | 0.00 | 10.5 | 9.7 s |

- **What the results mean.** This is the most important change in this Part.
  1. Against the IRCoT adaptation, no accuracy difference is established: +0.0116 [−0.0177, +0.0410]. Do
     not write that LER outperforms IRCoT. Do not write that it matches, equals or is comparable to IRCoT
     either.
  2. LER reaches its accuracy with about half of IRCoT's tokens, generation calls and summed latency.
     Present the IRCoT comparison as a cost comparison at an accuracy difference that was not
     established.
  3. Against the Adaptive-RAG-style adaptation, ours is higher: +0.0323 [+0.0031, +0.0627]. It also uses
     62.3% of its tokens.
  4. The historical sentence "The backbone itself also exceeds both adaptations" (M L1155–1156) is false in
     the rerun: backbone 0.5161 against 0.5943 and 0.5735. Delete it.
  5. **Historical against rerun.**
     - The adaptations' scores rose: IRCoT from 0.4528 to 0.5943, Adaptive-RAG-style from 0.4841 to
       0.5735.
     - The rerun changes the search tool (BM25 to the shared cross-encoder), passage identity and the
       execution. Do not attribute the rise to any single factor.
     - The historical "+0.1702 / +0.1390" differences were not a matched comparison of search quality.
       Keep them only in the historical supplement subsection, with that disclosure.
  6. These are adaptations inside closed pools. They do not show how the original systems behave over a
     full corpus (keep M L1156–1158 and L296–297).
- **Edits.**
  - **M §V-E, L956–963.** Rewrite:
    - matched comparison;
    - every system searches only the question's pool with the shared cross-encoder;
    - routes 9 / 107 / 184.
    - Replace "Uniform top-K and whole-pool context policies are also historical" with "Uniform top-K and
      whole-pool context policies are rerun on a separate 300-question set (Section VI-G)."
  - **M §VI-D, L1127–1158.**
    - Replace "Table~\ref{tab:baselines} reports the historical implementation's 300-question comparison…"
      with the rerun description.
    - Replace the paired differences (+0.1702 / +0.1390) with claims 1 and 3, and the cost sentence
      ("46% and 56% … 47% and 50%") with claim 2's percentages.
    - Delete L1155–1156 (claim 4).
  - **M L188–190, Related Work.** Replace "explicitly labelled historical adaptations" with "matched
    adaptations".
  - **S S5 (L839–891).** Put the rerun tables and text first. Keep the historical tables under "Historical
    implementation" (`tab:e4ds-hist`, `tab:e4cost-hist`), together with:
    - its paired differences;
    - the disclosure that the historical adaptations searched with BM25.
  - **S S6 L900–902.** The "655 completion tokens per question with Gemma" refers to the historical
    backbone. The rerun's value is 658 (above), and Qwen's is 3,273 (14.8).
  - Add the Search-o1 row to these tables (14.13).

**14.6 Model-judge audit of admitted answers (replaces tab:judgematrix, tab:judgefn).**
- **What was run.**
  - **Items:** the 192 answers LER admitted on cohort 1's 473 abstentions in the main evaluation (Part 5).
    By the benchmark metric, they are 152 exact, 25 partial and 15 zero-F1.
  - **Judge:** Qwen3-30B-A3B (different model family from the reader).
  - **Judge input:**
    - the question;
    - the admitted answer;
    - the verbatim evidence block of the reader's own request, that is, the same text the reader saw (no
      reconstruction, no title lookup);
    - never the gold answer.
  - **Verdicts:** "correct" and "supported", each yes / no / unclear, with a one-line rationale.

  | Benchmark ↓ / Judge → | Correct | Incorrect | Unclear | Total |
  |---|---|---|---|---|
  | Exact match | 145 | 7 | 0 | 152 |
  | Partial overlap | 23 | 2 | 0 | 25 |
  | Zero overlap | 9 | 5 | 1 | 15 |
  | Total | 177 (92.2%) | 14 | 1 | 192 |

  - "Supported": 178 yes, 14 no (92.7%).
  - 5 answers are zero overlap and judged incorrect: both the metric and the judge reject them.
- **Zero-overlap answers judged correct** (`tab:judgefn`). Add a Gold column. Quote the rows verbatim from
  `RESULTS_SUMMARY.md`, section "Zero-overlap answers judged correct": nine rows, four HotpotQA and five
  MuSiQue.
  - Four are numerals against number words: "2" against "two Grammy awards", "5" against "five", "2"
    against "two", "16" against "sixteen".
  - The other five name a different entity or period than the gold answer, and the judge accepted them
    from the evidence: Jeep Cherokee years; Chief Judge; theological interpretation; Gulf of Mexico; James
    Conkling.
- **Exact answers judged incorrect.** Seven, all MuSiQue; list them in the supplement from the same
  file, section "Exact answers judged incorrect".
- **Claims.**
  1. "An independent model judge, shown the reader's exact evidence and no gold answer, labels 177 of 192
     admitted answers correct (92.2%) and 178 supported (92.7%)." These are the judge's verdicts.
     - They are not a validated semantic error rate.
     - No human adjudication was done (Part 8).
  2. Four of the nine zero-overlap answers the judge accepted differ from gold only as numeral against
     number word. This shows that token F1 can score a correct answer as zero. Do not relabel these
     answers or rescore the benchmark metric.
  3. The judge rejects 7 benchmark-exact answers. The judge and the benchmark disagree; neither is treated
     as ground truth.
  4. **Historical.** 157/184 correct (85.3%), with evidence reconstructed through the global title
     dictionary: substituted text on 31/184 items, and 1,200-character excerpts.
     - Keep it in the supplement as historical and inconclusive.
     - Do not present 92.2% as an "improvement" over 85.3%: the evidence input and the admission set both
       changed.
- **Edits.**
  - **M §VI-F, L1234–1239.** Replace the historical judge sentences (184, 157/27, "Ten zero-overlap…",
    "substituted passage text on 31 items") with claims 1–3. Then add one sentence pointing to the
    historical audit in the supplement.
  - **M L713–717.** Change "the historical model-judge outputs and their input limitations" to "the
    model-judge outputs".
  - **M L1406–1407, threats.** Replace "The historical judge has defective evidence inputs and supplies no
    corrected error estimate" with "The judge is a single model whose verdicts are not adjudicated; it
    supplies no validated error rate."
  - **S S2.6 (L251–257).** Retitle the subsection "Model-judge protocol". Describe the rerun protocol
    first, then keep the historical protocol paragraph.
  - **S S8 (L1018–1079).** Put the rerun matrix, the zero-overlap table and the exact-but-rejected list
    first. Keep the historical matrix and table under "Historical implementation"
    (`tab:judgematrix-hist`, `tab:judgefn-hist`) with their text.
  - **S tab:components, L72–73 caption.** Replace "Qwen is used only in the historical transfer/judge
    studies" with "Qwen is the second reader and the judge."

**14.7 Context ceiling and cost on the 300-question set (replaces tab:e1, tab:window, tab:constraints,
tab:position, tab:ksweepclean, tab:aggregate).**
- **What was run.**
  - **Questions:** the same 300 questions as the historical context studies. They are a different set
    from the 300 of 14.5.
  - **Runs:** 20 uniform runs and LER on two K = 4 backbones, each a separate execution.
  - **Reader settings:**
    - "Shipped" is the inherited reader: document cap 8, sentence filter, 45 candidate spans, span-list
      prompt.
    - "Unconstrained" is cap 25, no sentence filter, 200 spans, simple prompt.
  - **Whole-pool runs:** they keep the benchmark pool order and use no cross-encoder.
- **`tab:e1` (uniform budget, reader as shipped; per-question means).**

  | Arm | F1 | EM | Abst. | Tokens | Gen. | CE | Latency |
  |---|---|---|---|---|---|---|---|
  | Whole pool, pool order, no reranking | 0.3602 | 0.2933 | 0.477 | 2,656 | 1.47 | 0.0 | 8.1 s |
  | Rerank K = 2 | 0.4101 | 0.3467 | 0.437 | 1,286 | 1.43 | 13.3 | 5.3 s |
  | Rerank K = 4 (backbone) | 0.5163 | 0.4200 | 0.303 | 1,618 | 1.29 | 13.3 | 5.7 s |
  | Rerank K = 6 | 0.5515 | 0.4733 | 0.283 | 1,965 | 1.27 | 13.3 | 6.2 s |
  | Rerank K = 8 | 0.5845 | 0.5033 | 0.213 | 2,113 | 1.19 | 13.3 | 6.0 s |
  | Rerank K = 10 | 0.5845 | 0.5033 | 0.213 | 2,113 | 1.19 | 13.3 | 6.0 s |
  | **LER k = 2** (on the K = 4 backbone) | **0.6039** | 0.5000 | 0.190 | 2,467 | 1.78 | 16.5 | 8.6 s |
  | LER k = 4 | 0.6221 | 0.5200 | 0.177 | 2,517 | 1.76 | 16.5 | 8.6 s |

  - LER over its backbone: k = 2 +0.0876 [+0.0581, +0.1191]; k = 4 +0.1058 [+0.0730, +0.1398].
  - In the historical table, LER k = 2 was the best row. In the rerun, LER k = 4 scores higher than LER
    k = 2 (0.6221 against 0.6039). No paired test was run between these two rows here.
- **`tab:window` (served window at K = 4, as shipped).**

  | num_ctx | F1 | EM | Abst. | Prompt tok. |
  |---|---|---|---|---|
  | 4,096 | 0.5151 | 0.4233 | 0.293 | 955 |
  | 32,768 (default) | 0.5163 | 0.4200 | 0.303 | 960 |
  | 131,072 | 0.5136 | 0.4267 | 0.297 | 957 |

  - The longest prompt is 1,484 tokens in all three runs, so every window holds every prompt; 0
    overflow risk.
  - The three F1 values lie within 0.0027 of each other. Do not test or claim equality.
- **`tab:constraints` (whole pool in the prompt, pool order).**

  | Configuration | F1 | EM | Abst. | Prompt tok. |
  |---|---|---|---|---|
  | As shipped (cap 8) | 0.3602 | 0.2933 | 0.477 | 1,722 |
  | Document cap 8 → 25 | 0.6093 | 0.5133 | 0.203 | 2,146 |
  | + no sentence filter | 0.5995 | 0.5167 | 0.213 | 2,284 |
  | + candidate spans 45 → 200 | 0.6094 | 0.4967 | 0.173 | 2,444 |
  | + simple prompt (no span list) | 0.6014 | 0.5167 | 0.220 | 2,179 |
  | All constraints removed | **0.6267** | 0.5400 | 0.180 | 2,529 |

  - Lifting the cap changes F1 by +0.2491; lifting all tested restrictions changes it by +0.2665 (the
    historical values were +0.2721 and +0.2919).
  - The "all constraints removed" row is identical to the historical row in F1, EM, abstention and prompt
    tokens. This run has no cross-encoder and reads the pool in pool order. Report it as an observation,
    not as validation of other rows.
- **`tab:position` (whole pool, cap 25).** The reference row is the **pool order**; the historical caption
  said "reranked order", which is wrong for this run. Gold-first and gold-last read gold labels and are
  diagnostics.

  | Order | F1 | EM | Abst. |
  |---|---|---|---|
  | Pool order (reference) | 0.6093 | 0.5133 | 0.203 |
  | Gold documents first | 0.6069 | 0.5133 | 0.200 |
  | Gold documents last | 0.5994 | 0.5100 | 0.200 |
  | Random order (seeded) | 0.5986 | 0.5067 | 0.207 |

  - Scores span 0.5986–0.6093. As before, similar point estimates do not show the absence of a position
    effect.
- **`tab:ksweepclean` (reranked K with the reader unconstrained, and shipped reference points).**

  | Configuration | F1 | EM | Abst. | Prompt tok. |
  |---|---|---|---|---|
  | K = 4, unconstrained | 0.5115 | 0.4300 | 0.307 | 1,082 |
  | K = 8, unconstrained | 0.6216 | 0.5333 | 0.203 | 1,760 |
  | K = 16, unconstrained | **0.6267** | 0.5400 | 0.183 | 2,382 |
  | Whole pool, unconstrained | 0.6267 | 0.5400 | 0.180 | 2,529 |
  | K = 10, document cap 25 (otherwise shipped) | 0.5827 | 0.5000 | 0.210 | 1,697 |
  | K = 4 as shipped | 0.5163 | 0.4200 | 0.303 | 960 |
  | K = 8 as shipped | 0.5845 | 0.5033 | 0.213 | 1,434 |

- **`tab:aggregate` (totals over the same 300 question keys).**
  - "Tok./extra exact" = (T − T_ref) / (X − X_ref) against the reference, CE top-4 with the reader
    unconstrained: 129 exact answers, 509,547 tokens.
  - Give it only for policies with the unconstrained reader. Shipped-reader policies get "—" because their
    reader contract differs from the reference's.

  | Policy | F1 | EM | Exact | Tokens | Gen. | CE | Lat. | Tok./exact | Tok./extra exact |
  |---|---|---|---|---|---|---|---|---|---|
  | Whole pool, unconstrained | 0.6267 | 0.5400 | 162 | 967,262 | 353 | 0 | 1,877.7 s | 5,971 | 13,870 |
  | K = 16, unconstrained | 0.6267 | 0.5400 | 162 | 908,753 | 355 | 3,999 | 1,795.0 s | 5,610 | 12,097 |
  | LER k = 4, unconstrained backbone | 0.6219 | 0.5333 | 160 | 788,943 | 538 | 4,981 | 2,521.5 s | 4,931 | 9,013 |
  | K = 8, unconstrained | 0.6216 | 0.5333 | 160 | 721,938 | 367 | 3,999 | 1,753.4 s | 4,512 | 6,851 |
  | **LER k = 2, unconstrained backbone** | 0.6118 | 0.5233 | 157 | 768,138 | 544 | 4,981 | 2,504.1 s | 4,893 | 9,235 |
  | LER k = 2, shipped backbone | 0.6039 | 0.5000 | 150 | 740,083 | 534 | 4,955 | 2,586.1 s | 4,934 | — |
  | K = 8, shipped | 0.5845 | 0.5033 | 151 | 633,989 | 358 | 3,999 | 1,814.1 s | 4,199 | — |
  | K = 4, shipped | 0.5163 | 0.4200 | 126 | 485,414 | 386 | 3,999 | 1,721.9 s | 3,852 | — |
  | K = 4, unconstrained (ref.) | 0.5115 | 0.4300 | 129 | 509,547 | 393 | 3,999 | 1,637.1 s | 3,950 | — |
  | Whole pool, shipped | 0.3602 | 0.2933 | 88 | 796,887 | 441 | 0 | 2,424.7 s | 9,056 | — |

  - LER k = 2 on the unconstrained backbone, over that backbone: +0.1003 [+0.0687, +0.1343]. LER k = 4:
    +0.1104 [+0.0769, +0.1458].
- **What the results mean.**
  1. **The eight-document cap is reproduced.** As shipped, K = 8 and K = 10 give identical results
     (0.5845).
     - With the reranker, lifting the cap at K = 10 does not raise F1 (0.5827).
     - The cap matters when the whole pool is read in pool order: 0.3602 with the cap, 0.6093 without it.
       Gold passages there can lie beyond the first eight documents.
  2. **The served window does not matter at K = 4** in this setup: every prompt fits.
  3. **The new uniform-versus-conditional result.**
     - The historical sentence "Cleaned K = 16 scores 0.6286 versus historical LER's 0.6293" no longer
       describes the evidence. In the rerun, uniform K = 16 and whole-pool reading with the unconstrained
       reader both score 0.6267, and LER k = 2 on the matching backbone scores 0.6118.
     - LER k = 2 uses 15.5% fewer tokens than K = 16 and 20.6% fewer than whole-pool reading. Its summed
       latency is 39.5% and 33.4% higher, because it makes more generation calls (544 against 355 and 353).
     - No paired test between these policies was pre-registered or run. Give the point estimates without
       a significance claim.
  4. **Uniform K = 8 with the unconstrained reader** scores 0.6216 with 721,938 tokens and 1,753.4 s.
     - LER k = 2 on the matching backbone scores 0.6118 with 768,138 tokens and 2,504.1 s.
     - On this question set, LER's point estimate is therefore lower and its tokens and latency higher than
       this uniform policy's (point estimates, untested).
     - The paper's token advantage for LER is established against whole-pool re-reading on the same
       abstentions (Part 5, AV3), and on this set against K = 16 and whole-pool reading. It is not
       established against uniform K = 8. State this plainly; it bounds the practical-guidance claim.
  5. The whole-pool trigger-level comparison of Part 5 (AV3) is unchanged and stays the paper's primary
     cost–accuracy comparison.
- **Edits.**
  - **M §VI-G, L1287–1301.** Rewrite the "Historical context audit" paragraph as "Context audit", using
    claims 1–4.
    - Replace "Its eight-document formatter cap gives identical F1 at K=8 and K=10 (0.5690)" with 0.5845.
    - Replace "Whole-pool F1 rises from 0.3348 to 0.6069 … and to 0.6267" with 0.3602 → 0.6093 → 0.6267.
    - Replace "Cleaned K=16 scores 0.6286 versus historical LER's 0.6293; the 0.0007 point difference…"
      and "Historical LER uses 14.0% fewer tokens but 50.0% more summed latency…" with claims 3–4.
  - **M L761–763 (remark)** and **M L961.** Replace "historical" with "separate uniform-context" for the
    uniform study.
  - **M §VII-C, L1339–1348.**
    - Keep the cap sentence.
    - Replace "The historical uniform K=16 and repair policies differ by 0.0007 macro F1 but use distinct
      reader contracts" with claim 3.
    - Keep "The new same-reader conditional comparison instead shows a whole-pool advantage of
      0.012–0.018".
    - Replace "These are different experiments, not contradictory estimates of one contrast" with a
      sentence noting that both studies now point the same way: fuller reading is more accurate, LER is
      cheaper in tokens than whole-pool or K = 16 reading, and uniform K = 8 is cheaper still on the
      300-question set.
  - **M §VII-F, L1412–1417, practical guidance.** Add after "Bounded selection is the lower-token option…":
    "On a separate 300-question set, uniform reading of the top eight reranked passages with an
    unconstrained reader scored higher than the repair at fewer total tokens, so the repair's token
    advantage is relative to whole-pool and long-context reading, not to every uniform budget."
  - **M L359–362, Related Work §II-E.** Keep, but replace "Our historical formatter audit" with "Our
    formatter audit".
  - **S S9 and S10.2–S10.3.**
    - Put each rerun table first, with the captions corrected as above: "pool order" as the position
      reference; the "Shipped" definition from S L1085–1086.
    - Keep the historical tables under "Historical implementation" (`tab:window-hist`,
      `tab:constraints-hist`, `tab:position-hist`, `tab:ksweepclean-hist`, `tab:e1-hist`,
      `tab:aggregate-hist`) with their text.
    - Replace the S10.3 marginal-cost definition (T_{K=4} = 515,084, C_{K=4} = 131) with the rerun
      reference (509,547 tokens, 129 exact). Keep the historical one in the historical subsection.

**14.8 Second reader family on cohort 3 (replaces tab:qwends).**
- **What was run.** Qwen3-30B-A3B as both readers (backbone and grounded reader), cohort 3, 1,500
  questions: backbone K = 4, then LER k = 2 on its 311 abstentions.
  - Backbone: 1,885 requests, 0 errors.
  - Repair: 436 requests, all finished normally, 0 errors.

  | Dataset | Backbone | LER | Δ | Abstentions |
  |---|---|---|---|---|
  | HotpotQA | 0.7094 | 0.7536 | +0.0442 | 36 → 10 |
  | 2WikiMultihopQA | 0.5833 | 0.7960 | +0.2127 | 128 → 17 |
  | MuSiQue | 0.4349 | 0.5079 | +0.0730 | 147 → 97 |
  | Macro | 0.5759 | 0.6858 | +0.1100 [+0.0952, +0.1250] | 311 → 124 |

  - Caption: "Second reader (Qwen3-30B-A3B), cohort 3, end-to-end macro F1 and abstentions before → after
    repair (passage-faithful rerun)." Per-dataset rows have no intervals.
  - Macro EM: 0.4847 → 0.5847.
  - Official scorer: 0.5737 → 0.6827.
  - On the 311 triggers: 187 answered (150 exact, 22 partial, 15 zero-F1; zero share 0.080); trigger macro
    F1 0.5643.
- **Costs.**
  - Qwen backbone, per question: 4,207 tokens, of which 3,273 are completion tokens (a long reasoning
    trace); 1.26 generation calls; 21.1 s.
  - Repair, per trigger: 5,304 tokens, 1.40 generation calls, 10.7 CE pairs, 25.1 s, 0 retrieval calls.
  - Whole policy, per question: 5,307 tokens, 1.55 generation calls, 26.3 s.
- **Gemma on the same questions** (Part 5): 0.5065 → 0.6394, +0.1330 [+0.1169, +0.1494].
- **Claims.**
  1. LER's gain carries over to the second tested reader family: +0.1100 [+0.0952, +0.1250] with Qwen,
     against +0.1330 [+0.1169, +0.1494] with Gemma on the same questions.
     - The two gains were not compared statistically. Do not say that they are equal, or that one is
       larger.
     - Two readers do not establish generality across models.
  2. No committed backbone answer changes; repair runs only on abstentions.
- **Edits.**
  - **M §VI-E, L1162–1168.** Replace the historical sentences (0.5701 / 0.6797 / +0.1096, the Gemma
    +0.1262, 322 → 135, "Its title-proxy classification is 69 / 253 / 0") with the rerun numbers and
    claim 1.
    - The rerun score files hold no passage-level class split for the Qwen run. Do not give A / B / C for
      it, and do not carry the title-proxy split over.
  - **S S6 (L894–930).**
    - Replace "This is not a transfer evaluation of the passage-faithful rerun" with the rerun description.
    - Put the rerun table and paragraph first.
    - Keep the historical table and text (EM 0.4840 → 0.5840, 322 triggers, A / B / C 69 / 253 / 0,
      costs) under "Historical implementation" (`tab:qwends-hist`).

**14.9 Resource profile (replaces tab:resources).**
- **What was run.** `profile_resources.py` sampled every 2 s.
  - Uniform policies: 60 questions each (20 per dataset).
  - LER repair: the 22 abstentions of the K = 4 profiling run.
  - Device memory before each run (only the reader loaded): 5,333 MiB.

  | Policy | Peak device GPU | Above baseline | Runner RSS | Ollama RSS | Elapsed | Scorer model |
  |---|---|---|---|---|---|---|
  | Rerank K = 4, as shipped | 8,579 MiB | 3,246 MiB | 1.45 GB | 11.19 GB | 363.0 s | cross-encoder |
  | Rerank K = 16, unconstrained | 8,579 MiB | 3,246 MiB | 1.45 GB | 11.66 GB | 388.3 s | cross-encoder |
  | Whole pool, unconstrained | **5,333 MiB** | 0 MiB | 0.04 GB | 11.77 GB | 354.4 s | none |
  | LER repair step (22 triggers) | 8,683 MiB | 3,350 MiB | 1.44 GB | 11.55 GB | 247.1 s | cross-encoder |

- **Claims.**
  1. The cross-encoder is the only scorer model in the closed-pool pipeline. It adds about 3.2–3.4 GB of
     device memory above the loaded reader; whole-pool reading adds none.
  2. The historical profile (peak 10,941 MiB for reranking) included a retriever process with BM25 and a
     dense model. The rerun loads no dense model in the closed pool. Do not compare the two profiles as one
     pipeline.
  3. Ollama RSS is the serving process's host memory. Do not attribute its differences between runs to
     document count.
  4. Profiling runs are short workloads, not the accuracy runs.
- **Edits.**
  - **S S11 (L1371–1401).** Put the rerun table first.
    - Replace the allocator paragraph (2,434 / 2,530 / 4,601 MiB) with claims 1–3.
    - Keep the historical table and text under "Historical implementation" (`tab:resources-hist`).
  - **S S1.1, L98–102.** Keep the historical-environment sentences labelled historical. Add the rerun
    figures: reader 5,333 MiB at idle; cross-encoder +3,246 MiB.
  - **M L1299.** Replace "Resource profiling uses 60 questions per uniform policy and 21 repair triggers"
    with "60 questions per uniform policy and 22 repair triggers".

**14.10 Prompt-length and context-window micro-benchmark (replaces tab:microlen, tab:microctx).**
- **What was run.** The same script and procedure as the historical benchmark (`exp_e11_cost_profile.py`):
  idle GPU, only the pinned Gemma loaded, uniquely generated prompts.

  | Prompt tok. | Prefill | Decode | Wall | Device MiB |
  |---|---|---|---|---|
  | 159 | 0.054 s | 0.126 s | 0.202 s | 5,333 |
  | 526 | 0.111 s | 0.124 s | 0.284 s | 5,333 |
  | 1,267 | 0.233 s | 0.127 s | 0.460 s | 5,333 |
  | 2,489 | 0.411 s | 0.128 s | 0.676 s | 5,333 |
  | 4,927 | 0.749 s | 0.131 s | 1.142 s | 5,333 |
  | 9,808 | 1.450 s | 0.131 s | 2.035 s | 5,333 |

  | num_ctx | Prompt tok. | Prefill | Device MiB | Δ vs 4K |
  |---|---|---|---|---|
  | 4,096 | 1,204 | 0.229 s | 4,695 | — |
  | 8,192 | 1,203 | 0.219 s | 4,897 | +202 |
  | 32,768 | 1,210 | 0.219 s | 5,329 | +634 |
  | 131,072 | 1,194 | 0.210 s | 7,559 | +2,864 |

- **Claims.**
  1. Prefill grows by 1.396 s over 9,649 tokens, about 145 µs per token (historical about 144 µs).
  2. Decode time and device memory are flat across prompt lengths under this configuration, and the served
     window sets the allocated memory.
  3. These are configuration-specific measurements, not a general memory law.
- **Edits.**
  - **S S10.4.** Replace the tables. Change "1.389 seconds over 9,649 tokens, or approximately 144 µs per
    token" to "1.396 seconds over 9,649 tokens, or approximately 145 µs per token". Keep the historical
    tables (`tab:microlen-hist`, `tab:microctx-hist`).
  - **M L1297–1298.** Replace "about 144 µs" with "about 145 µs".

**14.11 Serving variation of one configuration (EXPLORATORY; replaces the "53/529 … provenance does not
isolate the cause" statements).**
- **What was measured.** The same LER k = 2 configuration was executed twice on the same cohort: in the
  main evaluation (Part 5) and as the within-run reference of a later study. In both executions:
  - the model digest, decoding options and code were pinned;
  - the appended passages were identical for every trigger;
  - the first prompts were byte-identical for every trigger.

  | Cohort | Triggers | Identical prompts | Identical raw output | Final answer differs | Answered → abstained | Abstained → answered | Both answered, differently | E2E F1 (first / second) |
  |---|---|---|---|---|---|---|---|---|
  | 2 | 496 | 496 | 196 | 46 | 22 | 9 | 15 | 0.6189 / 0.6170 |
  | 1 | 473 | 473 | 215 | 31 | 10 | 12 | 9 | 0.6219 / 0.6224 |

  - Within one execution, duplicate-prompt probes returned identical raw output on 51 of 84 requests, and
    the same final answer on 57 of 60 questions.
- **Claims (exploratory; no gold, no test).**
  1. On this server, greedy decoding with a pinned model does not make outputs repeatable. With
     byte-identical prompts, 9.3% (cohort 2) and 6.6% (cohort 1) of final answers differed between
     executions, and end-to-end macro F1 moved by 0.0019 and 0.0005.
  2. Differences between executions of this size can therefore arise from serving alone.
     - The historical 53/529 difference is of the same order.
     - The historical records cannot show that their prompts were identical, so do not attribute that
       difference to a single cause.
  3. This is why every ablation and sweep compares arms only within one execution (14.1).
- **Edits.**
  - **S S4.1, L796–801.** Replace with claims 1–2.
  - **S S14.1, L1609–1612.** Replace "their missing fingerprints prevent isolation of ordinary serving
    variation from configuration drift" with claim 2.
  - **M L1119–1121.** See 14.4.
  - **M L1390–1394, threats.** Keep "The pinned rerun's repeat probe returns the same answer in 57 of 60
    repeated requests", and add claim 1.

**14.12 Post-queue analyses of the main evaluation (Part 5 runs; descriptive; answers two AV6 items).**
- **(a) Support visibility × final outcome** (all three cohorts, 1,462 triggers).
  - Visibility level L3 means that every gold supporting text appears in the rendered prompt:
    - for HotpotQA and 2WikiMultihopQA, each supporting sentence;
    - for MuSiQue, each supporting paragraph in full. A paragraph longer than the 1,800-character display
      clip therefore fails L3 even when its passage is present.

  | Policy | Final outcome | Support visible (L3) | Not visible | Total |
  |---|---|---|---|---|
  | Whole-pool re-read | Exact | 549 | 3 | 552 |
  | Whole-pool re-read | Answered, not exact | 193 | 2 | 195 |
  | Whole-pool re-read | Unanswered | 696 | 19 | 715 |
  | LER | Exact | 486 | 10 | 496 |
  | LER | Answered, not exact | 145 | 17 | 162 |
  | LER | Unanswered | 400 | 404 | 804 |

  - Whole-pool reading has 24 not-visible triggers: 18 2WikiMultihopQA and 6 MuSiQue. These are the "24
    whole-pool L3 exceptions" of S14.3.
  - **Claim.** Of whole-pool reading's 715 final abstentions, 696 had every gold supporting text displayed.
    So most remaining abstentions occur with the support on screen. This is a reader-side outcome (refusal
    or rejected answer), not missing evidence.
    - Do not call them "reasoning failures": the analysis does not separate reasoning from other reader
      behaviour.
    - For LER, half of its 804 final abstentions (404) lacked complete visible support, consistent with its
      two-passage budget.
  - **Edits.**
    - **M §VII-D, L1357–1361.** Replace "Although 715 triggers remain unanswered after whole-pool reading,
      the supplied aggregates do not cross-tabulate those refusals…" with this claim and the numbers.
    - Delete the AV6 comment at **M L1362–1363** and at **S L430–431**.
    - Add the table to supplement S3.2.
- **(b) LER minus whole-pool re-read, per cohort and dataset** (end-to-end F1, 500 questions each;
  exploratory; 9 intervals with no multiplicity correction):

  | Cohort | HotpotQA | 2WikiMultihopQA | MuSiQue |
  |---|---|---|---|
  | 1 | −0.0007 [−0.0127, +0.0112] | −0.0149 [−0.0300, 0.0000] | −0.0213 [−0.0445, +0.0016] |
  | 2 | +0.0047 [−0.0080, +0.0173] | −0.0059 [−0.0189, +0.0064] | −0.0512 [−0.0753, −0.0284] |
  | 3 | −0.0028 [−0.0136, +0.0079] | −0.0099 [−0.0242, +0.0038] | −0.0230 [−0.0440, −0.0024] |

  - **Claim.** The whole-pool advantage is concentrated in MuSiQue: its interval excludes zero on cohorts 2
    and 3. HotpotQA and 2WikiMultihopQA intervals include zero; cohort 1 2WikiMultihopQA has an upper limit
    of exactly 0.0000. This supports the draft's "especially on MuSiQue" (M L150–151) as a descriptive
    statement.
- **(c) Question types** (all three cohorts, 4,500 questions; Part 5 runs; replaces the historical cohort-1
  `tab:qtype` as the primary table; keep that one as `tab:qtype-hist`):

  | Dataset | Type | Questions | Abst. | LER answered (exact) | Whole pool answered (exact) | Mean F1: backbone / LER / whole pool |
  |---|---|---|---|---|---|---|
  | 2Wiki | bridge-comparison | 329 | 234 | 219 (216) | 229 (229) | 0.1976 / 0.8551 / 0.8936 |
  | 2Wiki | comparison | 373 | 4 | 1 (1) | 2 (2) | 0.9149 / 0.9176 / 0.9202 |
  | 2Wiki | compositional | 620 | 223 | 84 (57) | 86 (58) | 0.4128 / 0.5239 / 0.5249 |
  | 2Wiki | inference | 178 | 95 | 52 (41) | 55 (41) | 0.3673 / 0.6332 / 0.6388 |
  | HotpotQA | bridge | 1,212 | 171 | 109 (63) | 115 (61) | 0.6684 / 0.7392 / 0.7384 |
  | HotpotQA | comparison | 288 | 18 | 7 (2) | 8 (2) | 0.7593 / 0.7662 / 0.7676 |
  | MuSiQue | 2-hop | 716 | 296 | 82 (54) | 114 (73) | 0.3872 / 0.4714 / 0.5072 |
  | MuSiQue | 3-hop (type 1) | 388 | 196 | 51 (35) | 60 (38) | 0.3241 / 0.4222 / 0.4251 |
  | MuSiQue | 3-hop (type 2) | 132 | 46 | 17 (8) | 14 (10) | 0.4083 / 0.4929 / 0.4927 |
  | MuSiQue | 4-hop (type 1) | 156 | 108 | 21 (13) | 40 (26) | 0.2030 / 0.3032 / 0.3929 |
  | MuSiQue | 4-hop (type 2) | 37 | 21 | 2 (1) | 7 (3) | 0.2456 / 0.2835 / 0.3465 |
  | MuSiQue | 4-hop (type 3) | 71 | 50 | 13 (5) | 17 (9) | 0.1537 / 0.2617 / 0.3274 |

  - MuSiQue types are the dataset's question-id prefixes (2hop, 3hop1, 3hop2, 4hop1, 4hop2, 4hop3).
  - **Claims (descriptive).**
    - 2WikiMultihopQA bridge-comparison questions abstain most often (234 of 329). LER answers 216 of them
      exactly; whole-pool reading answers 229 exactly.
    - On 4-hop MuSiQue questions, whole-pool reading answers many more abstentions than LER (for example 40
      against 21 of 108 for type 1). This is consistent with a two-passage budget that cannot complete
      longer chains; it is not isolated from difficulty.
    - Do not carry over the historical "admission fractions decrease with hop count": in the rerun, LER's
      admission share is not monotone in hop count.
  - **Edits.** **M §VI-E, L1211–1216.** Replace the archived cohort-1 sentences ("65 of 73 … bridge-comparison
    …") with the first claim and the 4-hop observation.

**14.13 Recent baseline: Search-o1 (EMNLP 2025). Complete (updated 7 October 2026, 00:45 UTC).**
- **What was run.** The author asked for one 2025 and one 2026 baseline from a Q1 journal or a CORE A*
  venue. The 2025 one is Search-o1 (Li et al., EMNLP 2025 main conference). It was pre-registered in
  RERUN_SCOPE amendment 3 before any output existed.
  - The official prompts are copied verbatim from the authors' repository (commit c76a700, MIT licence).
  - The official multi-hop settings are kept: up to 10 searches and 15 turns, 10 documents per search,
    3,000 characters per document, and 8,192 tokens per generation. Each search result is condensed by
    the official Reason-in-Documents step.
  - The design is matched with 14.5: the same 300 questions and pools, the shared cross-encoder as the
    only search tool, the same Gemma reader, and the method's own boxed final answer. A missing box counts
    as an abstention.
- **The one pre-registered live choice** was how the reasoning continues after a search, together with the
  reader's thinking mode. The rule was recorded before the smoke tests ran, and accuracy was not read.
  - With thinking on, Gemma wrote its plan in a separate thinking channel and emitted no search tag on
    most questions, so neither continuation passed the gate.
  - With thinking off, both continuations passed.
  - As the rule specifies, the run continues the same assistant text (prefill), which is closest to the
    official implementation.
- **Validity.**
  - 300 of 300 questions; 1,594 requests (962 reasoning, 632 Reason-in-Documents); all finished
    normally, with 0 errors and 0 overflow risk; largest prompt 8,113 tokens; no thinking output.
  - 298 of 300 questions issued at least one search. 32 repeated queries were refused with the official
    message. Two questions reached the 15-turn limit.
  - Gemma's channel marker `<channel|>` appears in the middle of 32 of the 962 reasoning generations (30
    questions), after which the model kept writing. The text is kept as generated: queries were still
    parsed and answers boxed. Disclose this in the supplement.
- **Rows to add** (the same columns as 14.5):

  | System | F1 | EM | Abst. | Tok./q | Gen./q | Retr./q | CE pairs/q | Lat. |
  |---|---|---|---|---|---|---|---|---|
  | Search-o1 (pool adaptation) | 0.6098 | 0.4767 | 0.01 | 7,829 | 5.31 | 2.11 | 29.1 | 8.4 s |

  - Official-scorer F1: 0.5996.
  - Abstentions: 4 of 300 (HotpotQA 0, 2WikiMultihopQA 1, MuSiQue 3).
  - `tab:e4ds` row: 0.7705 (0.00), 0.6707 (0.01), 0.3882 (0.03).
  - `tab:e4cost` row (means per question): prompt 7,002; completion 827; total 7,829 tokens; 5.31
    generation calls; 2.11 searches; 29.1 CE pairs; 8.4 s.
  - Totals over the 300 questions: 2,348,748 tokens, 1,594 generation calls, 2,526.5 s summed latency.
- **Paired difference** (ours minus Search-o1, end-to-end macro F1): −0.0040 [−0.0499, +0.0418]. The
  interval includes zero.
- **What the results mean.**
  1. Against Search-o1, no accuracy difference is established in either direction. Do not write that LER
     outperforms, matches, or is comparable to Search-o1.
  2. LER uses 31.6% of Search-o1's tokens (742,300 against 2,348,748) and 33.6% of its generation calls
     (535 against 1,594).
  3. Summed latency is not lower for LER: 2,638.9 s against 2,526.5 s.
     - Search-o1 re-sends its growing reasoning prefix on every turn. The token counts include the whole
       prompt.
     - The fast prompt processing of its later turns (around 0.1 s per 1,000 tokens, against about 0.18 s
       in the micro-benchmark with unique prompts) is consistent with the server reusing its prompt cache.
       That is a property of this serving setup.
     - Do not claim a latency advantage for either method.
  4. Search-o1 almost always answers (4 abstentions, against 58 for ours). Its macro EM is lower (0.4767
     against 0.5000), because its boxed answers are often longer phrases. These are descriptive
     observations; neither difference was tested.
  5. Read this together with THOR in 14.13b, whose summary gives the four-baseline picture.
- **Edits.**
  - Add the Search-o1 row to `tab:baselines`, `tab:e4ds` and `tab:e4cost`, with `\cite` for Search-o1
    (Li et al., EMNLP 2025).
  - Add one sentence to §V-E describing the adaptation: official prompts and settings; search restricted
    to the pool through the shared cross-encoder; thinking off and prefill continuation, chosen by a
    pre-registered execution check.
  - Add claims 1–3 to §VI-D.
  - In the supplement S5, add the validity paragraph above, including the channel-marker disclosure and the
    smoke-test record.
  - Related work already cites learned and iterative search; check whether Search-o1 is in the bibliography
    and add it if missing.
**14.13b Recent baseline: THOR (ACL 2026). Complete (updated 8 October 2026).**
- **Choice.** RERUN_SCOPE amendment 3, part 2 records the choice before any THOR code or output existed.
  - FutureMind (ICLR 2026) was excluded: it has no public code, its paper was unreachable, and it uses
    distillation from a teacher LLM.
  - S2G-RAG (ACL 2026) was excluded because its judge is fine-tuned.
  - THOR is "THOR: A Theta–Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop QA" (Ling, Xu,
    Sun). It is listed under ACL 2026 Accepted Main Conference Papers.
  - It is training-free: a planner decomposes the question into subquestions. For each subquestion, it
    retrieves the top 3 passages and calls an answer step that returns JSON. Rule-based checks then decide
    continue, retry, repair or replan, and a final call integrates the answer.
- **Adaptation** (matched with 14.5):
  - THOR's own control loop, prompts, JSON parsing and rule checks run unchanged. They come from the official
    repository at commit d9ea2f2, imported but not copied, since the repository has no licence. Settings:
    max 4 steps, 3 retries.
  - Search is the shared cross-encoder over the pool: a title pass, then a title + text pass, top 3. THOR's
    dense pre-selection is dropped.
  - Every call uses the same Gemma reader, greedy, in its default thinking mode. The official code uses
    o3-mini for planning and GPT-3.5 for answering.
  - Four deviations, each recorded before the run it affects:
    1. a 30-call budget per question, after which the controller continues, because the released loop has
       no global cap;
    2. a markdown code fence around a whole reply is removed. Smoke 1 showed that Gemma's fenced JSON made
       THOR's parser discard every plan;
    3. nested fact-index lists are flattened. The first full-run attempt crashed in THOR's code on one;
    4. crashes inside THOR's code are recorded as abstentions. There were none.
  - The smoke gate (execution only) passed: 6 of 6 rows, every call parsed, 6 of 6 plans from the model.
- **Validity.**
  - 300 of 300 questions; 9,305 requests, all finished normally, 0 errors, 0 overflow risk; largest prompt
    5,309 tokens.
  - Every call parsed; 300 of 300 plans came from the model; 0 crashes; nested indices were flattened on
    2 questions.
- **Disclose this prominently.** THOR's rule checks rarely accepted the reader's sub-answers. Over the 300
  questions there were 586 replans and 233 repairs, and the call budget ended the loop on 223 questions
  (74%). A mean of 31.0 LLM calls per question, up to 120.
- **Rows to add** (the same columns as 14.5):

  | System | F1 | EM | Abst. | Tok./q | Gen./q | Retr./q | CE pairs/q | Lat. |
  |---|---|---|---|---|---|---|---|---|
  | THOR (pool adaptation) | 0.5420 | 0.4533 | 0.01 | 39,957 | 31.02 | 21.06 | 282.1 | 153.7 s |

  - Official-scorer F1: 0.5439.
  - Abstentions: 3 of 300 (HotpotQA 0, 2WikiMultihopQA 1, MuSiQue 2).
  - `tab:e4ds` row: 0.6885 (0.00), 0.6055 (0.01), 0.3319 (0.02).
  - `tab:e4cost` row (per question): prompt 21,541; completion 18,416; total 39,957 tokens; 31.02
    generations; 21.06 searches; 282.1 CE pairs; 153.7 s.
  - Totals: 11,986,976 tokens, 9,305 generation calls, 46,102.7 s summed latency.
- **Paired difference** (ours minus THOR, end-to-end macro F1): +0.0639 [+0.0157, +0.1138]. The interval
  excludes zero.
- **What the results mean.**
  1. In this matched closed-pool adaptation, LER scores above THOR: +0.0639 [+0.0157, +0.1138]. It uses 6.2%
     of THOR's tokens, 5.7% of its generation calls and 5.7% of its summed latency.
  2. The comparison is between adaptations: one 8B reader in place of THOR's o3-mini planner and GPT-3.5
     answerer, the shared cross-encoder in place of its dense and reranker search, and a call budget that
     bound on 74% of questions. Say so next to the result.
     - Do not write that LER outperforms THOR as published, or THOR with its original models.
     - Do not attribute THOR's score to any single one of these factors; none was tested.
  3. THOR answers nearly every question (3 abstentions).
- **Edits.**
  - Add the THOR row to `tab:baselines`, `tab:e4ds` and `tab:e4cost`, with a citation to Ling et al., ACL
    2026.
  - Add one sentence to §V-E: official control loop and prompts; pool search through the shared
    cross-encoder; single reader; call budget.
  - Add claims 1–2 to §VI-D.
  - In supplement S5, add the validity paragraph, the budget and repair/replan counts, the four deviations
    and the smoke record.
- **Summary of the four matched baselines.** LER's accuracy is higher than Adaptive-RAG-style (+0.0323
  [+0.0031, +0.0627]) and THOR (+0.0639 [+0.0157, +0.1138]). Against IRCoT (+0.0116 [−0.0177, +0.0410]) and
  Search-o1 (−0.0040 [−0.0499, +0.0418]) no difference is established. LER uses fewer tokens and generation
  calls than all four, and has no latency advantage over Search-o1.

**14.14 Claims register additions (Part 10).**
- **Allowed:**
  - A1. "Both ranking signals contribute: link alone +0.0994 [+0.0648, +0.1346], conditioning alone +0.0785
    [+0.0330, +0.1252], conditioning given the link +0.0402 [+0.0086, +0.0741], link given conditioning
    +0.0611 [+0.0311, +0.0918] (cohort 1, trigger F1)."
  - A2. "The reader retry adds +0.0270 [+0.0020, +0.0529]; re-reading E0 first adds −0.0033 [−0.0294,
    +0.0226] at twice the generation calls."
  - A3. "A larger budget k = 4 scores higher than the pre-registered k = 2 (cohort 1, trigger F1: k = 2
    minus k = 4 = −0.0306 [−0.0592, −0.0023]); k = 2 was kept as pre-registered."
  - B1. "Against a matched IRCoT adaptation, the accuracy difference is not established (+0.0116 [−0.0177,
    +0.0410]); LER uses 54% of IRCoT's tokens and 51% of its summed latency."
  - B2. "LER exceeds a matched Adaptive-RAG-style adaptation by +0.0323 [+0.0031, +0.0627] at 62% of its
    tokens."
  - B3. "Against a matched Search-o1 adaptation, the accuracy difference is not established (−0.0040
    [−0.0499, +0.0418]); LER uses 32% of its tokens and 34% of its generation calls."
  - B4. "Against a matched adaptation of THOR (ACL 2026) with the same reader and pool search, LER scores
    +0.0639 [+0.0157, +0.1138] higher at about 6% of its tokens." Always add the adaptation caveat (14.13b,
    claim 2).
  - J1. "An independent model judge, shown the reader's exact evidence and no gold answer, labels 177 of 192
    admitted answers correct (92.2%)." This is model output, not a validated error rate.
  - Q1. "With a second reader family (Qwen3-30B-A3B), LER adds +0.1100 [+0.0952, +0.1250] on cohort 3."
  - X1. "Uniform K = 16 and whole-pool reading with an unconstrained reader score 0.6267 on the
    300-question context set; LER k = 2 scores 0.6118 with 15.5% and 20.6% fewer tokens but higher summed
    latency."
  - X2. "Uniform K = 8 with an unconstrained reader scored 0.6216 with fewer tokens than LER on that set."
  - S1 (exploratory). "With byte-identical prompts and a pinned model, 6.6–9.3% of final answers differed
    between two executions."
  - C1–C3 (conclusion). One sentence each:
    - C1: the ablations (A1);
    - C2: the second reader (Q1);
    - C3: the matched baselines (B1–B4): higher than Adaptive-RAG-style and THOR, no established
      difference from IRCoT and Search-o1, and fewer tokens than all four.
- **Not allowed:**
  - "LER outperforms IRCoT", or any parity wording ("matches", "comparable to", "on par with") for IRCoT;
  - "the backbone exceeds both adaptations";
  - any statement that LER is the lowest-token policy among uniform budgets;
  - comparing the judge's 92.2% with the historical 85.3% as an improvement;
  - equal or different Qwen and Gemma gains;
  - "admission falls with hop count" for the rerun;
  - "LER outperforms Search-o1", parity wording for Search-o1, or a latency advantage over Search-o1;
  - "LER outperforms THOR" without the adaptation caveat, or any claim about THOR with its original models;
  - any number not in this Part, Part 5 or Part 13.

**14.15 What remains open (AV6).**
- These items remain open, and their PENDING comments stay until the final validation report:
  - the normalization edge cases (S L950–951);
  - the policy-cost accounting of duplicate-prompt probes (S L1206–1207);
  - the final artifact manifest and source/weight/input hashes (S L1577–1578, S L1693, the `tab:v2-trace`
    row "AV6 final report pending").
- **Comments you may delete:**
  - the visibility cross-tab comments (M L1362–1363, S L430–431), since 14.12 supplies the cross-tab;
  - M L86 and M L1440 ("finalize abstract … after reconciliation"), once the abstract, contributions and
    conclusion follow Parts 13 and 14. The open AV6 items above do not change any headline result.

## Part 15. Working from the GitHub repository: instructions for the revising agent (8 October 2026)

**15.0 Status.**
- Every experiment is complete. No result in this report is pending, apart from the AV6 bookkeeping items of
  14.15, which change no headline number.
- Parts 13 and 14 give every number and every text-located edit. This Part says where things are and in what
  order to work.

**15.1 Where things are** (repository `github.com/wahidur028/LER`, branch `main`; `wahidur028/RECOVER` `main`
is a mirror).

| Need | File |
|---|---|
| Your instructions (this report) | `manuscript_handover_for_gpt.md` |
| Every rerun number, by draft table | `results/ler_tkde_validation_v1/FULL_V2/RESULTS_SUMMARY.md` (each section names the draft tables it replaces) |
| The same, machine-readable | `results/ler_tkde_validation_v1/FULL_V2/results_summary.json` |
| Main three-cohort evaluation (Part 5) | `results/ler_tkde_validation_v1/AV2_AV3/REPORT_THREE_COHORTS.md` and `AV2_AV3/cohort10{1,2,3}/scores/scores.json` |
| Open-domain results (Part 13) | `results/ler_tkde_validation_v1/AV4/P20/scores/scores.json`, `AV4/P50/scores/scores.json` |
| Matched baselines, all four, with ours-minus-each intervals | `results/ler_tkde_validation_v1/FULL_V2/e4/ircot/scores_e4.json` |
| Protocols, pre-registrations, baseline choices, smoke gates, deviations | `results/ler_tkde_validation_v1/RERUN_SCOPE.md` (amendment 3 covers Search-o1 and THOR) |
| Baseline adaptation details, in the code's own words | docstrings of `anchored_cascade/tkde_validation/searcho1_v2_runner.py` and `thor_v2_runner.py` |
| Smoke-gate records | `results/ler_tkde_validation_v1/FULL_V2/logs/search_o1_gate.json`, `search_o1_gate_nothink.json`, `thor_gate_default.json` |
| Post-queue analyses (14.12) | `results/ler_tkde_validation_v1/AV6/post_queue/*.json` |
| Project status (background only) | `agent_handover_report.md` |

- **Not in the repository:** the raw per-request records (`*.jsonl`) stay on the author's server, and so does
  your 4 October revision.
- **Do not use as results:** archived or invalid runs (`AV4_invalid_missing_tokenizer/`, any `*_failed_*`
  directory) and smoke tests.

**15.2 Order of work.**
1. Read Part 0, Part 13, Part 14 (including 14.13 and 14.13b), and this Part.
2. Check every number you will use against `RESULTS_SUMMARY.md`. A disagreement goes into deliverable (c)
   (15.6); never resolve it silently.
3. Main paper, front to back:
   - the abstract and evidence-status paragraph (13.8, 14.2);
   - the introduction (14.2);
   - related work (15.4);
   - §IV (13.8);
   - §V Setup (14.2, 14.5, 15.3);
   - §VI Results (14.3–14.13b, 13.8);
   - §VII Discussion (14.7, 14.11, 14.12);
   - the conclusion (14.14 C1–C3, 13.8).
4. Supplement: S1–S14 per 13.8 and 14.2–14.13b. Put each rerun table first and keep each historical table
   under a "Historical implementation" subsection with a `-hist` label.
5. Global consistency:
   - every cross-reference and hard-coded table or section number (14.2 item 13);
   - every claim against the claims registers (Part 10, 13.9, 14.14);
   - the PENDING comments (14.15).
6. Compile until there are no errors and no undefined references or citations.

**15.3 The matched baseline comparison (main-paper Table 6 = `tab:baselines`)**

The rows below come from 14.5, 14.13 and 14.13b. Use four decimals.

| System | F1 | EM | Abst. | Tok./q | Gen./q | Retr./q | CE pairs/q | Lat./q | Ours − system [95% CI] |
|---|---|---|---|---|---|---|---|---|---|
| IRCoT (pool adaptation) | 0.5943 | 0.5033 | 0.22 | 4,590 | 3.80 | 2.80 | 39.1 | 17.2 s | +0.0116 [−0.0177, +0.0410] |
| Adaptive-RAG-style (zero-shot) | 0.5735 | 0.4800 | 0.25 | 3,970 | 3.87 | 2.13 | 30.3 | 16.3 s | +0.0323 [+0.0031, +0.0627] |
| Search-o1 (pool adaptation) | 0.6098 | 0.4767 | 0.01 | 7,829 | 5.31 | 2.11 | 29.1 | 8.4 s | −0.0040 [−0.0499, +0.0418] |
| THOR (pool adaptation) | 0.5420 | 0.4533 | 0.01 | 39,957 | 31.02 | 21.06 | 282.1 | 153.7 s | +0.0639 [+0.0157, +0.1138] |
| Backbone (ours) | 0.5161 | 0.4200 | 0.30 | 1,618 | 1.29 | 0.00 | 13.3 | 5.8 s | +0.0897 [+0.0597, +0.1215] |
| **Backbone + LER** | **0.6058** | **0.5000** | **0.19** | 2,474 | 1.78 | 0.00 | 16.5 | 8.8 s | — |

- **Caption:**
  > Matched comparison on 300 common questions and pools (passage-faithful rerun). Every system searches only
  > the question's pool with the same cross-encoder and answers with the same reader (Gemma at a pinned
  > digest, greedy). Baselines keep their published prompts and control logic; adaptations are listed in
  > Section V-E and supplement S5. The last column is a paired bootstrap of end-to-end macro F1 (20,000
  > replicates).
- **Per-dataset and cost rows** for the supplement tables (`tab:e4ds`, `tab:e4cost`) are in 14.5, 14.13 and
  14.13b.
- **§V-E Baselines.** Describe the four adaptations in one or two sentences each (14.5, 14.13, 14.13b).
  - **Search-o1:** official prompts and settings. The reader's thinking mode was off and the continuation was
    prefill; both were chosen by a pre-registered execution check.
  - **THOR:** official control loop and prompts; one reader instead of o3-mini plus GPT-3.5; shared
    cross-encoder search; a 30-call budget per question; JSON fence normalization and flattening of nested
    fact indices.
  - **The rule for all four:** they are adaptations, not replications of the original systems.
- **§VI-D Results paragraph.** A template; adapt the wording but keep the numbers and the logic.
  > Table 6 compares LER with four published multi-hop policies adapted to the same pools, search tool and
  > reader. LER's macro F1 is higher than the Adaptive-RAG-style adaptation's (+0.0323 [+0.0031, +0.0627]) and
  > the THOR adaptation's (+0.0639 [+0.0157, +0.1138]). Against IRCoT (+0.0116 [−0.0177, +0.0410]) and
  > Search-o1 (−0.0040 [−0.0499, +0.0418]) no difference is established. LER uses 53.9%, 62.3%, 31.6% and 6.2%
  > of the tokens of IRCoT, Adaptive-RAG-style, Search-o1 and THOR, and fewer generation calls than each. Its
  > summed latency is about half that of IRCoT and Adaptive-RAG-style, and not lower than Search-o1's (8.8 s
  > against 8.4 s per question). The THOR comparison concerns our single-reader adaptation, in which THOR's
  > rule checks rarely accepted the reader's sub-answers and its call budget ended the loop on 223 of 300
  > questions; it does not measure THOR with its original models.
- **Delete** the historical sentences "The archived paired differences are +0.1702 … +0.1390" and "The
  backbone itself also exceeds both adaptations". Keep the historical table only in supplement S5,
  labelled.
- **Abstract** (optional, three decimals, if space allows): "Against four matched adaptations of published
  multi-hop policies, LER is more accurate than two, shows no established difference from the other two, and
  uses fewer tokens than all four."
- **Conclusion:** claim C3 of 14.14.

**15.4 Related work and bibliography.**
- In §II-A ("Iterative and learned retrieval"), add one sentence naming Search-o1 and THOR as recent
  training-free iterative methods, and cite both. Do not characterize their published results.
- **Search-o1.** Authors and arXiv id are from the official repository README; the venue comes from the
  EMNLP 2025 main-conference programme.

  ```bibtex
  @inproceedings{li2025searcho1,
    author    = {Xiaoxi Li and Guanting Dong and Jiajie Jin and Yuyao Zhang and Yujia Zhou and
                 Yutao Zhu and Peitian Zhang and Zhicheng Dou},
    title     = {Search-o1: Agentic Search-Enhanced Large Reasoning Models},
    booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
    year      = {2025},
    note      = {arXiv:2501.05366}
  }
  ```

- **THOR.** Title and authors are as listed on the official ACL 2026 accepted main-conference list.

  ```bibtex
  @inproceedings{ling2026thor,
    author    = {Ziyang Ling and Ronald Xu and Mingzhai Sun},
    title     = {{THOR}: A Theta--Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop {QA}},
    booktitle = {Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics
                 (Volume 1: Long Papers)},
    year      = {2026}
  }
  ```

- Before finalizing, look up pages, DOI and full author initials in the ACL Anthology. Search results give
  `2026.acl-long.935` for THOR; this has not been verified. If you cannot verify a field, leave it out rather
  than guess.
- **Optional supplement note, labelled as protocol.** You may state how the recent baselines were chosen:
  - one 2025 and one 2026 method from a CORE A* venue or Q1 journal;
  - training-free, with official prompts;
  - chosen before any output existed.

  You may also note the exclusions: FutureMind (ICLR 2026), because it has no public code; S2G-RAG (ACL 2026),
  because its judge is fine-tuned.
- Do not mention any other candidate method.

**15.5 Do not.**
- Do not commit or push to the repository. Send your files to the author.
- Do not compute new statistics, re-run anything, or take numbers from logs, `*.jsonl`, or any file not listed
  in 15.1.
- Do not mention any further 2026 baseline, larger-sample baseline comparison, or IRCoT+LER experiment. None
  was run.
- Do not add human annotation, and do not describe a planned human study.
- Do not describe THOR's or Search-o1's original-paper results as comparable to ours.

**15.6 Deliverables** (unchanged from Part 0.2, made concrete).
- (a) The revised `LER_manuscript.tex` and `LER_supplementary.tex`, plus `references.bib`. They must compile
  with no undefined references or citations.
- (b) A change log: one line per edit, keyed to this report's item (for example "14.5 Edits, bullet 2" or
  "15.3 Table 6").
- (c) A list of any item you could not apply, any conflict between this report and the draft or results, and
  any bibliography field you could not verify.
- (d) The PENDING comments that remain. Only the AV6 items of 14.15 may remain.

**15.7 Final check before you return.**
- [ ] Whole-pool re-reading is reported as more accurate than LER, and LER's advantage as cost (Part 0.3).
- [ ] No tie, parity or equivalence wording anywhere, including for IRCoT and Search-o1.
- [ ] THOR is never described without its adaptation caveat.
- [ ] Rerun tables are primary. Historical tables carry `-hist` labels and "historical implementation"
      captions.
- [ ] Every number in the text matches a table, this report, or `RESULTS_SUMMARY.md`. Tables use four
      decimals and the abstract three.
- [ ] The open-domain section uses Part 13, with no historical numbers presented as corrected.
- [ ] No human-annotation text remains.
- [ ] Search-o1 and THOR are cited, with only verified bibliography fields.
