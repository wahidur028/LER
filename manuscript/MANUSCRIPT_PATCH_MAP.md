# Manuscript patch map

Track A = corrections of **historical facts**, applied now on branch `tkde-validation`
(`manuscript/manuscript.tex`, `manuscript/supplementary.tex`). `main` is untouched.
Track B = result-dependent text, finalized only when the cited work package reports. Internal markers
`% PENDING-VALIDATION (AVx)` sit beside every Track B dependency in the LaTeX.

| # | File / section | Original claim | Replacement (gist) | Reason | Evidence | Status | Result-dependent |
|---|---|---|---|---|---|---|---|
| 1 | ms §IV-E, supp S1.3 | "admitted only if that quotation is found in E1 and the answer string is grounded in it"; "never rewrites answer content" | Exact P1 policy: yes/no always admitted; named options by construction (paraphrases snapped to the option); otherwise answer string present in passed evidence; quote logged, not enforced; historical counts 74/622, 221/622 | Code admits on `grounded` only; snapping rewrites content | A4; `READER_CONTRACT.md` | APPLIED | no |
| 2 | ms Fig. 1 caption | "stricter output contract" | "different output contract (a quotation is requested; admission is a lexical check)" | as #1 | A4 | APPLIED | no |
| 3 | ms §III-A | ⊥ "the reader is instructed to emit" | adds: ⊥ is the backbone's final output, from refusal or post-processing guardrails -> "pipeline abstention" | Five post-processing NOT_FOUND paths | N6 | APPLIED | share of raw refusals: yes (AV2) |
| 4 | abstract, Fig. 1, §VII-B | "emitted refusal", "the reader emits" | "pipeline's abstention", "the backbone returns" | as #3 | N6 | APPLIED | no |
| 5 | ms §IV-B, §VII-B, §VII-F | trigger "harmless"; "costs computation and nothing else"; "cannot damage traffic" | cannot lose evidence, but can turn a refusal into a wrong answer (measured by admitted-answer error rate); cannot change committed answers | Unsupported harmlessness guarantee | plan §15 | APPLIED | no |
| 6 | ms §V-C, supp Tab. S1 | "BGE-M3 hybrid", "α = 0.5" | BM25 + BGE-M3 top-20 lists unioned, no score fusion; historically title-deduplicated | α consumed only by a no-rerank baseline | N2 | APPLIED | no |
| 7 | ms §V-D, supp S2 | "official SQuAD-style normalization" | project implementation described; official-scorer re-score: gains move ≤ 0.0007, levels ≤ 0.009 | Not the official function | N3; `AV0_SCORE_COMPARISON.csv` | APPLIED | no |
| 8 | ms §V-B | (no chronology) | follow-up studies reuse the held-out cohorts after the main result: re-evaluations on frozen cohorts | Exposure chronology | plan §3 | APPLIED | no |
| 9 | ms §VI-B | "Evidence coverage never decreased on any of the 1,517 triggers, confirming Prop. 3" | title-level only; passage-level not verifiable on 319 triggers | Title-keyed reconstruction | A3, N1 | APPLIED | passage-level check: yes (AV2) |
| 10 | ms §VI-C, Tab. V, supp Tab. S8/S9 | "oracle", "88.9% / 97.4% of the ceiling" | "gold-prioritized fixed-budget (k=2) reference, not a ceiling"; 464/483 full coverage, 18 need >2; random arm not bit-reproducible | Fixed-k oracle; hash() seeding | A6, N5 | APPLIED | no |
| 11 | ms §VI-C, supp S4 | k replication on cohort 2 presented without run identity | separate execution; identical config/inputs admit 216 vs 222, 53/529 answers differ | Separate-run labels | A10 | APPLIED | no |
| 12 | ms §VI-E, supp S2 open-domain | "same hybrid retriever"; "confirmed prediction", "in proportion" | historical pools were BM25 top-P only; corpus dropped 1,658 distinct MuSiQue passages (212/500 questions lost gold); direction predicted by Prop. 6, magnitudes protocol-specific | Sparse-first truncation; title-dedup corpus | A5; `av1_open_domain.json` | APPLIED | corrected magnitudes: yes (AV4) |
| 13 | abstract, §I, §VII-A, §VIII | "scales with it", "tracking", "law", "three quarters require retrieval" | "falls with it" (historical protocol); heading "Where local repair is the right instrument" | Unjustified proportional law | plan §15 | APPLIED | yes (AV4) |
| 14 | ms §VI-F, supp S8 | "error rate ≈ 5.4% rather than 10.9%"; "the method's genuine errors" | both-direction disagreement reported; no corrected rate; judge inputs defective on 31/184 | One-directional reading; global title map | A7 | APPLIED | human rates: yes (AV5) |
| 15 | supp S2.6 | "141 items prepared ... pending" | first package withdrawn before labels (31 items wrong passage, 8 quote mismatches); rebuilt from logged inputs | Invalid evaluator inputs | A8 | APPLIED | yes (AV5) |
| 16 | ms §VI-G, supp Tab. S-resources | "matched 300-question runs" | 60-question profiling runs (repair on 21 triggers) | Wrong sample size | `exp_e12_resources/cohort` (20+20+20) | APPLIED | no |
| 17 | abstract, §I, §II, §V-E, §VII, §VIII | "re-implementations" | "adapted re-implementations" | Adapted-baseline labels | plan §15 | APPLIED | no |
| 18 | ms §VII-E (new items) | — | passage identity in evaluated code (1,328 hidden passages / 440 pools; 319 triggers; gold by title); reader non-determinism (53/529) | Threats not previously disclosed | N1, A3, A10 | APPLIED | corrected effect: yes (AV2) |
| 19 | ms §VI-B..VI-G main numbers, abstract figures | historical LER-v1 values | **unchanged** until AV2/AV3/AV4 report; then each table gains LER-v2 values with method-version labels | Do not relabel historical results | plan §3, §15 | PENDING | yes |
| 20 | technical report | v2 | new v3 with change log (not an overwrite) | plan §15 | — | PENDING | yes |
