# Citation verification and venue report — 2026-09-30

## 1. Verdict summary
- references checked: 105 · verified correct: 59 · corrected: 46 · unverified/suspect: 0
- **Nothing is fabricated.** Every arXiv ID, ACL Anthology ID and OJS article number in the survey resolves to the work it is attached to.
- **The 46 corrections** are 23 entries in the survey's §8 whose citation is wrong or incomplete, the 5 works §8 lists as "unresolved", and 18 works named with no reference (13 in the survey text, 5 components from the paper description). Of the 23: 15 omit a published venue, 2 carry a wrong venue label (Probing-RAG, TARG), and 6 are cited through a repo, model card, personal PDF or unidentified secondary source.
- **Attribution** (does the paper say what the survey says it says): 57 accurate · 32 partly accurate · 1 inaccurate · 15 with no claim to check or not confirmable.
- **Fixes that matter most:**
  1. The Adaptive-RAG and Self-RAG numbers in §2.3 and §3.2 are single-hop results (NQ / TriviaQA / SQuAD), not HotpotQA / 2Wiki / MuSiQue (rows 23, 24, 37).
  2. R1-Searcher's 75.0 / 65.0 / 31.4 are LLM-judge scores, not Cover-EM (row 5).
  3. Sufficient Context: the dataset percentages are paired wrongly, and the 25.4% and 1.6–11.1% figures come from a different evaluation set (row 45).
  4. 2WikiMultihopQA is built from Wikidata triples, not hyperlinks, and the "bias of dataset design" quote is about HotpotQA only (rows 74, 76). The §5 sentence on the title-link prior needs rewording.
  5. "REPAIR 2026" is a real paper, published at ACL 2026 (row 87).
  6. The "ICR / RankGPT" numbers are a RankGPT baseline row inside the ICR paper, ICLR 2025 (rows 69, 92).
  7. Model naming: no 9B Gemma 4 exists, and `qwen3:30b` is a mixture-of-experts model with about 3B active parameters (rows 103, 104).

## 2. Reference-by-reference table
Verdict covers the citation's identity: does the ID or URL resolve to the named work, and are venue and year right. Whether the survey reports the paper correctly is in the Attribution column. "corrected" includes works named without a reference, for which one is supplied.

| # | Citation as given in survey | Verdict (ok / corrected / UNVERIFIED) | Correction | Attribution check | Proof URL |
|---|---|---|---|---|---|
| | **Iterative / agentic retrieval** | | | | |
| 1 | IRCoT (ACL 2023) · arXiv 2212.10509 + repo | ok | None to identity. Cite the ACL 2023 proceedings record (pp. 10014–10037), not the arXiv link. | Accurate: HotpotQA F1 60.7 and +13.2 F1 on 2Wiki confirmed; OneR 53.6 is only in a figure (consistent with 60.7 − 7.1). The '~3.2 LLM calls' is not an IRCoT number — see IndexRAG. | https://aclanthology.org/2023.acl-long.557/ |
| 2 | Iter-RetGen (EMNLP-F 2023) · arXiv 2305.15294 | ok | None. Cite Findings of EMNLP 2023, pp. 9248–9274. | Accurate: T=2 means 2 LLM calls and 10 paragraphs; 'fewer overheads' is in the abstract. | https://aclanthology.org/2023.findings-emnlp.620/ |
| 3 | Search-R1 (COLM 2025) · arXiv 2503.09516; numbers via 'AFM Table 6' | ok | None to venue (COLM 2025 confirmed on the accepted-papers page). Cite the paper's own Table 2 for the EM numbers, not AFM. | Partly: EM 43.3 / 38.2 / 19.6 (Qwen2.5-7B-base) matches the paper's own table. '~2.45 searches, 2.4 on multi-hop' and '5.2M pages' were not found in the paper. | https://colmweb.org/2025/AcceptedPapers.html |
| 4 | 'AFM Table 6' · project-page PDF, no title or authors | corrected | Identify as Li et al., 'Chain-of-Agents: End-to-End Agent Foundation Models via Multi-Agent Distillation and Agentic RL', arXiv 2508.13167 (2025, 30 authors). Better: drop it and cite Search-R1 directly. | Partly: Table 6 does list 43.3 / 38.2 / 19.6 for Search-R1, but AFM scores that table by LLM-as-judge accuracy, not EM. The EM label is supported only by Search-R1's own table. | https://arxiv.org/abs/2508.13167 |
| 5 | R1-Searcher (2025) · GitHub repo only | corrected | Cite the paper: Song et al., arXiv 2503.05592 (2025). No published venue found. | Partly — wrong metric: 75.0 / 65.0 / 31.4 are LLM-as-judge scores (GPT-4o-mini), not Cover-EM; Cover-EM is 65.4 / 63.6 / 28.2. This also breaks 'Cover-EM 31.4 on KILT-500' in §3.2. | https://arxiv.org/abs/2503.05592 |
| 6 | ReSearch (NeurIPS 2025) · arXiv 2503.19470 | ok | None. NeurIPS 2025 confirmed. Page numbers disagree between the NeurIPS site and Crossref, so the BibTeX omits them. | Accurate: EM 43.5 / 47.6 / 22.3 (Qwen2.5-7B-Instruct) matches. | https://papers.neurips.cc/paper_files/paper/2025/hash/7b3a0d3a0864b66f229c0a9c84f9e950-Abstract-Conference.html |
| 7 | Search-o1 (EMNLP 2025) · personal-site PDF | corrected | Label is right; replace the personal-site PDF with ACL Anthology 2025.emnlp-main.276 (pp. 5420–5438; arXiv 2501.05366). | Partly: all six EM/F1 values match (backbone is printed as QwQ-32B-Preview). 'Up to 5 searches' not confirmed — the paper shows only a MAX_SEARCH_LIMIT placeholder. | https://aclanthology.org/2025.emnlp-main.276/ |
| 8 | CoRAG-8B (NeurIPS 2025) · Hugging Face model card only | corrected | Cite the paper, not the model card: Wang et al., 'Chain-of-Retrieval Augmented Generation', NeurIPS 2025 (arXiv 2501.14342). | Accurate: all EM/F1 values (L=6) and the 3-shot Llama-3.1-8B baseline 46.6 / 39.9 / 15.4 match. | https://arxiv.org/abs/2501.14342 |
| 9 | STEC (2026) · arXiv 2607.10795 | ok | None. arXiv-only; title 'STEC: Evidence Compression for Deep Search in Open-domain Multi-Hop QA'. | Accurate: EM 0.438 / 0.300 / 0.193 and 8 trajectories match. Its own Search-R1 baseline row is 0.389 / 0.230 / 0.162, so 'as Search-R1' is only approximately true. | https://arxiv.org/html/2607.10795v1 |
| 10 | STRIDE (SIGIR 2026) · arXiv 2604.17405 | ok | None. Cite SIGIR '26 proceedings, pp. 202–212, doi 10.1145/3805712.3809703 (pages and DOI from Crossref; ACM DL not readable). | Accurate: MuSiQue EM 0.33 / F1 0.467 (GPT-4o-mini). The setting the survey marks 'not recovered' is in the paper: Contriever + FAISS, 1,000 questions per dataset, at most 5 iterations. | https://arxiv.org/html/2604.17405v1 |
| 11 | FlashRAG · GitHub repo only | corrected | Cite Jin et al., Companion Proceedings of the ACM on Web Conference 2025, pp. 737–740, doi 10.1145/3701716.3715313. Keep the repo URL as the source of the re-evaluation table. | Partly: Standard RAG 35.3 / 21.0 and FLARE 28.0 / 33.9 match the README. 'Re-evaluation shifts numbers by 5–15 points' is the survey's own inference, not a FlashRAG statement. | https://api.crossref.org/works/10.1145/3701716.3715313 |
| 12 | 'Dissecting Agentic RAG' (2026) · arXiv 2606.21553 | ok | None. arXiv-only, single author; full title adds ': A Component Ablation for Multi-Hop QA with a Local 7B Model'. | Accurate: 5,000 questions, F1 54.0 / 61.6, EM 43.1 / 53.2 and the '95% of the gains of five' quote are verbatim. The paper's fixed-hybrid variant scores higher (EM 55.0 / F1 63.5) than the 61.6 'full pipeline'. | https://arxiv.org/html/2606.21553v1 |
| 13 | IndexRAG · arXiv 2603.16415 (cited in §2.1 only; missing from §8) | ok | ID is right; add it to the reference list (Bao and Shi, arXiv-only, 2026). | Partly: 3.2 LLM calls is the figure for 'IRCoT + IndexRAG' on MuSiQue (Table 5), not for plain IRCoT. No table gives a calls figure for stand-alone IRCoT. | https://arxiv.org/abs/2603.16415 |
| | **Graph / index retrieval** | | | | |
| 14 | HippoRAG (NeurIPS 2024) · arXiv 2405.14831 | ok | None. Cite NeurIPS 37, pp. 59532–59569. | Partly: EM/F1 41.8/55.0 and 19.2/29.8 match, but 2Wiki F1 is 59.5, not 59.2. The published abstract says '10-20 times cheaper' (the arXiv listing says 10-30). Corpus sizes in this paper are HotpotQA 9,221 / 2Wiki 6,119 / MuSiQue 11,656; the survey's 'MuSiQue ~21k' is wrong. | https://proceedings.neurips.cc/paper_files/paper/2024/hash/6ddc001d07ca4f319af96a3024f6dbd1-Abstract-Conference.html |
| 15 | HippoRAG 2 (ICML 2025) · arXiv 2502.14802 + repo + HF page | ok | None. Real title: 'From RAG to Memory: Non-Parametric Continual Learning for Large Language Models', PMLR 267, pp. 21497–21515. | Partly: F1 75.5 / 71.0 / 48.6 and R@5 96.3 / 90.4 / 74.7 confirmed, so the '~71 [M]' is exactly 71.0. The 'conflicting' 69.7 / 71.1 / 49.3 triple is this paper's own GPT-4o-mini appendix table (order 2Wiki / HotpotQA / MuSiQue), not a conflict. MuSiQue corpus is 11,656 passages, not ~21k. | https://proceedings.mlr.press/v267/gutierrez25a.html |
| 16 | PropRAG (EMNLP 2025) · arXiv 2504.18070 | ok | None. Cite EMNLP 2025 main, pp. 6212–6227; the arXiv versions carry older numbers. | Accurate: F1 76.1 / 53.9 and R@5 97.4 / 94.1 / 78.3 match the EMNLP PDF. The 2Wiki F1 the survey leaves blank is 75.3. | https://aclanthology.org/2025.emnlp-main.317/ |
| 17 | BridgeRAG (2026) · arXiv 2604.03384 + repo | ok | None. arXiv-only, single author. | Accurate: R@5 0.9875 / 0.9527 / 0.8146, no QA score, 3 LLM calls / 6 ANN passes / ~4–5 s, and the +1.56 / +5.28 pp judge ablation (v2, Table 3) are confirmed. | https://arxiv.org/html/2604.03384v1 |
| 18 | SentGraph (2026) · arXiv 2601.03014 | ok | None. arXiv-only. | Partly: EM 57.60 / 55.40 are for the largest reader only (Qwen2.5-32B-Instruct); the 8B main-table setting gives 48.80 / 42.00 / 26.80. MuSiQue is reported (38.80 EM / 52.01 F1), so the survey's '–' is wrong. | https://arxiv.org/html/2601.03014v1 |
| 19 | Hi-Q (2026) · arXiv 2608.30468 | ok | None. arXiv-only. | Partly: 57.9 EM / 69.3 F1 and +5.6 EM over PropRAG are correct for the restricted setting (the primary full-corpus setting is 52.3 / 64.0). 'LLM unstated' should read GPT-4o-mini, which the paper body states. | https://huggingface.co/papers/2608.30468 |
| 20 | 'Commercial Tax' audit · arXiv 2608.16096 | ok | None. arXiv-only; title 'The Commercial Tax: Rent-vs-Own Blind Spots in Multi-Hop Retrieval Benchmarks'. | Accurate: both claims are verbatim in the abstract. | https://huggingface.co/papers/2608.16096 |
| 21 | 'Graph-RAG bottleneck' · arXiv 2603.14045 | ok | None. arXiv-only ('under review'); title 'The Reasoning Bottleneck in Graph-RAG: Structured Prompting and Context Compression for Multi-Hop QA'. | Accurate, with a scope limit: 77–91% and 35–78% are measured on one system (KET-RAG) with a Llama-3.3-70B baseline. Write 'on KET-RAG', not 'on graph-RAG pools'. | https://arxiv.org/abs/2603.14045 |
| 22 | LongBench · GitHub README only | corrected | Cite Bai et al., ACL 2024, pp. 3119–3137 (2024.acl-long.172). The ChatGLM3-6B-32k row exists only in the README, so that row still needs the README as its source. | Partly: all nine numbers match the README and 200 per task is confirmed, but the ACL paper itself reports ChatGLM2-6B-32k (45.1 / 34.0 / 21.9), not ChatGLM3. | https://aclanthology.org/2024.acl-long.172/ |
| | **Adaptive / selective retrieval, cascades** | | | | |
| 23 | Adaptive-RAG (NAACL 2024) · arXiv 2403.14403 + Anthology | ok | None to identity (NAACL 2024, pp. 7036–7050). | Partly — wrong datasets: F1 47.30 / 60.70 / 38.30 are FLAN-T5-XL results on the single-hop sets NQ / TriviaQA / SQuAD, not HotpotQA / 2Wiki / MuSiQue as the §3.2 columns imply. The multi-hop F1s are HotpotQA 53.82, 2Wiki 49.75, MuSiQue 31.80. Steps 2.17 vs 4.69 and 0.35 / 3.08 / 27.18 s match. | https://aclanthology.org/2024.naacl-long.389/ |
| 24 | Self-RAG (ICLR 2024) · arXiv 2310.11511 | ok | None to identity (ICLR 2024). | Partly — numbers are not from Self-RAG: F1 39.0 / 29.3 / 11.2 are the 'Self-RAG*' row of Adaptive-RAG's Table 2 on NQ / TriviaQA / SQuAD. The multi-hop values in that row are HotpotQA 17.53, 2Wiki 19.59, MuSiQue 8.10. The 0.2 threshold is confirmed; the 0.59 step bound was not found. | https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html |
| 25 | FLARE (EMNLP 2023) · arXiv 2305.06983 | ok | None. Cite EMNLP 2023, pp. 7969–7992; real title 'Active Retrieval Augmented Generation'. | Accurate: the FlashRAG README confirms F1 28.0 / 33.9 (Llama3-8B-instruct), correctly labelled as a re-evaluation. | https://aclanthology.org/2023.emnlp-main.495/ |
| 26 | DRAGIN (ACL 2024 oral) · arXiv 2403.10081 | ok | None to venue (ACL 2024, pp. 12991–13013). Drop 'oral' from the bibliography; only the authors' README says so. The published title adds 'Real-time'. | Accurate: fewer retrieval calls than the fixed-interval baselines (though not fewer than FLARE). | https://aclanthology.org/2024.acl-long.702/ |
| 27 | Probing-RAG (NAACL 2025) · arXiv 2410.13339 | corrected | Venue is Findings of NAACL 2025 (2025.findings-naacl.181, pp. 3287–3304), not the NAACL main conference. | Partly: '~50% fewer retrievals' matches. The prober fires after a closed-book first attempt, so 'after a RAG attempt' is imprecise. | https://aclanthology.org/2025.findings-naacl.181.bib |
| 28 | SR-RAG (2025) · arXiv 2504.01018 | ok | None. arXiv-only; title 'Self-Routing RAG: Binding Selective Retrieval with Knowledge Verbalization'. Cite v3 — v1 reported different numbers. | Accurate: +8.5 / 2.1 / 4.7% and 26 / 40 / 21% match the v3 abstract. | https://arxiv.org/abs/2504.01018 |
| 29 | TARG (TMLR 2025) · arXiv 2511.09803 | corrected | TMLR 2026, not 2025. Published title: 'Retrieval as a Decision: Training-Free Adaptive Gating for Efficient RAG' (the 'TARG: …' title is arXiv v1). | Accurate: no-context draft, entropy/margin trigger, 70–90% fewer retrievals. | https://jmlr.org/tmlr/papers/bib/L8gYtUZfVU.bib |
| 30 | Self-Route (Li et al., EMNLP 2024 Industry) · arXiv 2407.16833 + Anthology + HF page | ok | None (EMNLP 2024 Industry Track, pp. 881–893). Cite the paper for the numbers, not the HF aggregator page. | Accurate: −2.2% vs long-context (Gemini-1.5-Pro), 65% / 39% cost reduction and 82% staying on RAG all match. The 82% is Gemini-only (GPT-4o: 57%). | https://aclanthology.org/2024.emnlp-industry.66/ |
| 31 | Pre-Route (2026) · arXiv 2605.10235 | ok | None. arXiv-only; title 'Route Before Retrieve: Activating Latent Routing Abilities of LLMs for RAG vs. Long-Context Selection'. | Accurate: 'passive, inefficient' is verbatim from the abstract. | https://arxiv.org/html/2605.10235v1 |
| 32 | Know Before You Fetch (2026) · arXiv 2606.29959 + repo | ok | None. arXiv-only; the README's 'WSDM 2027' label is unconfirmed — do not cite it. | Partly: AUROC 0.795 / 0.812 appears only in the README (Qwen3-8B / Qwen3-32B); the paper's Table 1 gives 0.790 / 0.810. '+27% latency' is implied by the paper (107.5 → 136.1 ms) but the README as read says '+47%'. Re-check by hand before quoting. | https://arxiv.org/html/2606.29959v1 |
| 33 | 'Is Escalation Worth It?' (2026) · arXiv 2605.06350 | ok | None. arXiv-only, single author (also an ICML 2026 workshop poster). | Accurate: the 'structural cost' sentence is verbatim in the abstract. | https://arxiv.org/pdf/2605.06350 |
| 34 | 'Budget-Aware Active RAG' (2026) · arXiv 2607.24010 | ok | ID is right; the label is shorthand. Real title: 'When Should Active RAG Retrieve? A Budget-Aware Evaluation of Utility, Calibration, and Cost' (arXiv-only). | Accurate: 28.6% and 65.7% confirmed; the unit is 'selected router–split combinations' at a nominal 50% budget with Qwen2.5-1.5B, not simply 'splits'. | https://arxiv.org/pdf/2607.24010 |
| 35 | Moskvoretskii et al. (ACL 2025) · Anthology 2025.acl-long.319 | ok | None. Title 'Adaptive Retrieval Without Self-Knowledge? Bringing Uncertainty Back Home', pp. 6355–6384. | Accurate: 35 methods (8 recent approaches + 27 uncertainty estimators). The quote continues '…efficiency and self-knowledge'; 'simple' is the survey's gloss. | https://aclanthology.org/2025.acl-long.319/ |
| 36 | FrugalRAG (ICLR 2026) · arXiv 2507.07634 | ok | None. ICLR 2026 confirmed; current title 'FrugalRAG: Less is More in RL Finetuning for Multi-hop Question Answering'. | Accurate: '~1,000 examples', 'state-of-the-art efficiency-accuracy tradeoffs' and 'cutting retrieval cost nearly in half' are in the abstract. | https://iclr.cc/virtual/2026/poster/10006897 |
| 37 | MBA-RAG · arXiv 2412.01572 (no venue) | corrected | Published: COLING 2025, pp. 3248–3254 (2025.coling-main.218). | Partly: it reprints the Adaptive-RAG row 47.30 / 60.70 / 38.30 (single-hop sets, FLAN-T5-XL) and 2.17 steps; 4.69 is not in MBA-RAG — it is in Adaptive-RAG's own Table 1. | https://aclanthology.org/2025.coling-main.218/ |
| 38 | AutoMix · arXiv 2310.12963 (no venue) | corrected | Published: NeurIPS 2024 (NeurIPS 37, pp. 131000–131034). The NeurIPS author order starts with Aggarwal. | No claim to check (listed in §8 only). | https://proceedings.neurips.cc/paper_files/paper/2024/hash/ecda225cb187b40ea8edc1f46b03ffda-Abstract-Conference.html |
| 39 | FrugalGPT · arXiv 2305.05176 (no venue) | corrected | Published: Transactions on Machine Learning Research, 2024. | No claim to check (listed in §8 only). | https://mlanthology.org/tmlr/2024/chen2024tmlr-frugalgpt |
| | **Corrective retrieval** | | | | |
| 40 | CRAG (2024) · arXiv 2401.15884 + repo | ok | None. arXiv-only as far as found (the authors' README still cites the preprint). DBLP was not reachable — one manual check advised. | Accurate: T5-large evaluator before generation; Correct / Incorrect / Ambiguous actions as described. | https://arxiv.org/html/2401.15884v3 |
| 41 | Astute RAG (ACL 2025) · arXiv 2410.07176 | ok | None. Cite ACL 2025 long papers, pp. 30553–30571 (2025.acl-long.1476). | Accurate. | https://aclanthology.org/2025.acl-long.1476 |
| 42 | CoV-RAG (Findings EMNLP 2024) · Anthology 2024.findings-emnlp.607 | ok | None. Real title: 'Retrieving, Rethinking and Revising: The Chain-of-Verification Can Improve Retrieval Augmented Generation', pp. 10371–10393. | Accurate. | https://aclanthology.org/2024.findings-emnlp.607/ |
| 43 | FAIR-RAG (2025) · arXiv 2510.22344 | ok | None. arXiv-only. | Accurate: HotpotQA F1 0.453, +8.3 over the strongest iterative baseline (Iter-RetGen 0.370). | https://arxiv.org/html/2510.22344 |
| 44 | Doctor-RAG (2026 / Apr 2026) · arXiv 2604.00865 | ok | ID is right. Title and author list changed in v2 (June 2026, 9 authors); the BibTeX follows v2. | Partly: the survey row mixes versions. The 'distilled diagnosis model' exists only in v2; the token-reduction claim is from v1 (26.8% fewer tokens than rerun in one setting). | https://arxiv.org/html/2604.00865v2 |
| | **Abstention / sufficiency / failure analysis** | | | | |
| 45 | Sufficient Context · arXiv 2411.06037 + HF page + Google blog (no venue) | corrected | Add the venue: ICLR 2025. Cite the blog separately (Rashtchian and Juan, Google Research, 14 May 2025). | Partly — four problems. (1) Percentages paired wrongly: the paper's Figure 1 caption gives MuSiQue 55.4% insufficient, i.e. 44.6% sufficient; HotpotQA is 46.2% (read from figure panels — confirm by eye). (2) Gemma 27B 25.4% and abstention 1.6–11.1% come from Table 4(a), a curated human-annotated set, not HotpotQA/MuSiQue. (3) The quoted phrase is from the paper abstract, not the blog. (4) None of these numbers is on the HF page cited. | https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html |
| 46 | ReCoVERR (Findings ACL 2024) · Anthology 2024.findings-acl.767 | ok | None. Real title: 'Selective "Selective Prediction": Reducing Unnecessary Abstention in Vision-Language Reasoning', pp. 12935–12948. | Accurate: three VLMs, up to 20% more questions, NLI check, never changes the answer. | https://aclanthology.org/2024.findings-acl.767/ |
| 47 | BCEA (2026) · arXiv 2606.16667 | ok | ID is right; arXiv-only. Title: 'Look Again Before You Abstain: Budgeted Conformal Evidence Acquisition for Reliable Vision-Language Models' (the arXiv listing prints '…Model'). The current version (v4, July 2026) has five authors; the BibTeX follows v4. | Accurate: three-way answer / abstain / acquire decision with a conformal guarantee under a budget. Its acquisition step is image re-examination, not sub-questions. | https://arxiv.org/html/2606.16667v1 |
| 48 | AbstentionBench · arXiv 2506.09038 (no venue) | corrected | Published: NeurIPS 2025, Datasets and Benchmarks Track. | Accurate: the abstract says 'scaling models is of little use'. | https://proceedings.neurips.cc/paper_files/paper/2025/hash/fb122bfc3f0127a94ded048b5b03496f-Abstract-Datasets_and_Benchmarks_Track.html |
| 49 | LIT-RAGBench · arXiv 2603.06198 via HF page (no venue) | corrected | Published: LREC 2026, pp. 5482–5493, doi 10.63317/3ep7jffajytv (Anthology 2026.lrec-1.427). | Accurate: 21.3% (Llama-3.1-8B) and 25.9% (Claude-Sonnet-4) match Table 3; both are Japanese/English averages. | https://aclanthology.org/2026.lrec-main.427.bib |
| 50 | GRAB-RAG · arXiv 2608.22228 | ok | ID is right; the label is the benchmark name. Title: 'Prompt-Based Abstention Fails Under Misleading Context: A Controlled Study of Small Frozen RAG Models' (arXiv-only, single author). | Partly: 41.6% is verbatim, but the three models span 3.8B–8B (Phi-4-mini included), so 'frozen 7–8B models' is wrong. | https://arxiv.org/html/2608.22228v1 |
| 51 | RefusalBench · arXiv 2510.10390 via HF page (no venue) | corrected | Published: EACL 2026 long papers, pp. 6811–6856 (2026.eacl-long.321). | No claim to check (listed in §8 only). | https://aclanthology.org/2026.eacl-long.321.bib |
| 52 | 'RALM over-refusal' (AAAI 2026) · OJS article 40822 | ok | None. Title: 'Do Retrieval Augmented Language Models Know When They Don't Know?', AAAI-26, 40(41), pp. 35158–35166. | Partly: the paper says over-refusal is 'mitigated by In-context fine-tuning, but magnified by R-tuning', so 'refusal tuning raises over-refusal' holds for R-tuning only. | https://ojs.aaai.org/index.php/AAAI/article/view/40822 |
| 53 | PRISM · arXiv 2510.14278 via HF page | ok | None. arXiv-only; title 'PRISM: Agentic Retrieval with LLMs for Multi-Hop Question Answering'. | Accurate: 37.11 / 32.68 / 53.59 in Table 12 (the paper's text says 'about 53%'). | https://arxiv.org/html/2510.14278v1 |
| 54 | Fact-Grounding Gap · arXiv 2609.17043 | ok | None. arXiv-only; title 'Diagnosing the Fact-Grounding Gap in Multi-Hop Question Answering'. | Partly: 30.7% and 27.3% are shares of all 6,401 hops on MuSiQue dev (42.0% are fine), not shares of the deficiencies and not pooled over three benchmarks. The quoted phrase is not verbatim ('remain unresolved by every retrieval intervention we test'). | https://arxiv.org/html/2609.17043v1 |
| 55 | Weakest Link (ACL 2026) · Anthology 2026.acl-long.1937 | ok | None. Title: 'Failure Modes in Multi-Hop QA: The Weakest Link Effect and the Recognition Bottleneck', pp. 41823–41846. | Accurate. The paper measures accuracy by evidence position, not abstention — do not imply it reports false-abstention rates. | https://aclanthology.org/2026.acl-long.1937/ |
| 56 | MiniCheck · arXiv 2404.10774 (no venue) | corrected | Published: EMNLP 2024, pp. 8818–8847 (2024.emnlp-main.499). | Accurate: 'GPT-4-level performance but for 400x lower cost' is in the abstract. | https://aclanthology.org/2024.emnlp-main.499.bib |
| 57 | Attribution–Compression Frontier · arXiv 2609.14245 | ok | None. arXiv-only, single author; title 'The Attribution-Compression Frontier in Retrieval-Augmented Generation'. | Accurate: 'verify against source spans' (0.86 citation precision against summaries vs 0.12 against sources). The abstract cautions the estimates are evaluator-dependent. | https://arxiv.org/html/2609.14245v1 |
| 58 | Hop, Skip, and Overthink · arXiv 2508.04699 | ok | None. arXiv-only (no venue found). Spellings of the last three authors differ between the arXiv metadata and the paper HTML — check the PDF. | No claim to check (listed in §8 only). | https://huggingface.co/papers/2508.04699 |
| | **Bridge / link / repair, benchmarks** | | | | |
| 59 | HGN (EMNLP 2020) · Anthology 2020.emnlp-main.710 | ok | None. Title: 'Hierarchical Graph Network for Multi-hop Question Answering', pp. 8823–8838. | Accurate: hyperlinks in first-hop paragraphs find second-hop paragraphs; distractor + fullwiki. 'Title-link ordering' is the survey's shorthand, not HGN's term. | https://aclanthology.org/2020.emnlp-main.710/ |
| 60 | HopRetriever (AAAI 2021) · arXiv 2012.15534 | ok | None. Cite AAAI 35(15), pp. 13279–13287. | Partly: hop unit, fullwiki and beam size 8 confirmed. The paper never compares against MDR, so 'beats PathRetriever/MDR-era' must not read as beating MDR. | https://ojs.aaai.org/index.php/AAAI/article/view/17568 |
| 61 | MDR (ICLR 2021) · arXiv 2009.12756 | ok | None. Title: 'Answering Complex Open-Domain Questions with Multi-Hop Dense Retrieval'. | Accurate: 65.9 / 77.5 / 80.2 (the paper's header is R@k, not PR@k) and 81.2 SP-EM after ELECTRA-large reranking. MDR's core is a dense bi-encoder; 'the question-plus-hop-1 cross-encoder is MDR's' is loose. | https://iclr.cc/virtual/2021/poster/2806 |
| 62 | FE2H (2022) · arXiv 2205.11729 (no venue) | corrected | Published: IEEE ICASSP 2023 (year 2023, not 2022), pp. 1–5, doi 10.1109/ICASSP49357.2023.10096119 (from Crossref; IEEE Xplore itself was unreadable). | Accurate: question + first-selected document selects the second; HotpotQA distractor; two stages. | https://rc.signalprocessingsociety.org/conferences/icassp-2023/spsicassp23vid0109 |
| 63 | Beam Retrieval (NAACL 2024) · arXiv 2308.08973 + Anthology | ok | None. Published title: 'End-to-End Beam Retrieval for Multi-Hop Question Answering', pp. 1718–1731. | Accurate: 97.52 (HotpotQA, beam 2) / 99.93 (2Wiki, beam 1) / 79.31 (MuSiQue-Ans, beam 2), dev-set retrieval EM. | https://aclanthology.org/2024.naacl-long.96/ |
| 64 | ChainRAG (ACL 2025) · Anthology 2025.acl-long.1089 | ok | None. Title: 'Mitigating Lost-in-Retrieval Problems in Retrieval Augmented Multi-Hop Question Answering', pp. 22362–22375. | Partly: the Recall@2 numbers match Table 2 (order MuSiQue / 2Wiki / HotpotQA). Entity completion is an LLM rewrite from earlier sub-questions and answers, and the paper follows the LongBench setting, so the survey's 'open' label is unsupported. | https://aclanthology.org/2025.acl-long.1089/ |
| 65 | Regime-Conditional (2026) · arXiv 2604.09019 | ok | None. arXiv-only, single author; title 'Regime-Conditional Retrieval: Theory and a Transferable Router for Two-Hop QA'. | Partly: five features and +5.6 / +5.3 / +1.1 (n.s.) pp match. 'No embeddings at inference' overstates it — only the routing decision is surface-text; the bridge path still embeds. | https://arxiv.org/html/2604.09019v1 |
| 66 | Per-Query Gating (Sep 2026) · arXiv 2609.22880 | ok | None. arXiv-only, single author; title 'Per-Query Gating of LLM Rerankers for Multi-Hop Retrieval'. | Accurate: all numbers match the abstract. +34.8 pp is the reranker's gain; 51% / 1.2 pp are averages over nine cells. | https://arxiv.org/html/2609.22880v1 |
| 67 | EviReform · arXiv 2608.13006 | ok | None. arXiv-only; title 'EviReform: Evidence-Guided Query Reformulation for Multi-Hop Graph Retrieval'. | No claim to check (listed in §8 only). | https://arxiv.org/abs/2608.13006 |
| 68 | DualView (2026) · arXiv 2605.18767 | ok | None for now. The paper's own ACM block names CIKM '26 but no independent record confirms it — re-check ACM DL before camera-ready. | Accurate: 11M parameters, 99.4% / 97.8% at 4 ms, 249 QPS. The 7.4–9.3 point gap over 600M cross-encoders is on MuSiQue only. | https://arxiv.org/html/2605.18767v1 |
| 69 | 'ICR / RankGPT multi-hop' · arXiv 2410.02642 (no title, authors or venue) | corrected | Identify as Chen, Jiménez Gutiérrez and Su, 'Attention in Large Language Models Yields Efficient Zero-Shot Re-Rankers', ICLR 2025. Drop the 'ICR / RankGPT' label; RankGPT is a separate paper (see RankGPT row). | Partly — right numbers, wrong owner: 20.8 / 46.7 / 71.2 are the RankGPT (Llama-3.1 8B) baseline row of this paper's Table 3. ICR itself scores 23.5 / 44.6 / 75.7. | https://iclr.cc/virtual/2025/poster/27696 |
| 70 | SEAL-RAG 'Replace, Don't Expand' (Dec 2025) · arXiv 2512.10787 | ok | None. Still a preprint. The authors' README points to a differently titled IEEE SDS 2026 conference paper; that record was not confirmed. | Accurate: +3–13 pp at HotpotQA k=3 (over Self-RAG), 96% vs 22% CRAG at 2Wiki k=5, McNemar + Holm-Bonferroni. | https://arxiv.org/html/2512.10787v1 |
| 71 | AdaGATE (May 2026) · arXiv 2605.05245 | ok | None to identity. Note: the first page states it is an NYU course project (Spring 2026) — not peer reviewed. | Accurate: 62.3% / 71.2% evidence F1 and 2.6x fewer tokens than Adaptive-k (HotpotQA distractor). | https://arxiv.org/html/2605.05245v1 |
| 72 | StepGap (May 2026) · arXiv 2605.24733 | ok | None. arXiv-only. | Accurate: three gap labels incl. Missing Bridge; sF1 72.0 (on 82 questions); +3.3 EM (32.1 → 35.4). | https://arxiv.org/pdf/2605.24733 |
| 73 | AAR (2026) · arXiv 2604.20850 | ok | None. arXiv-only, single author; title 'Association Is Not Similarity: Learning Corpus-Specific Associations for Multi-Hop Retrieval'. | Accurate: R@5 0.831 → 0.916, +28.5 on hard questions, 4.2M MLP, no inductive transfer. | https://arxiv.org/pdf/2604.20850 |
| 74 | Mavi et al. survey ('the FnT-IR survey') · arXiv 2204.09140v2 | corrected | Cite the published monograph: 'Multi-hop Question Answering', Foundations and Trends in Information Retrieval 17(5):457–586, 2024, doi 10.1561/1500000102 (the arXiv title differs). | Partly: 'a bias of dataset design' is verbatim (arXiv v2, §4.1.1) but is said about HotpotQA only, not 2Wiki. | https://nowpublishers.com/article/DownloadSummary/INR-102 |
| 75 | HotpotQA · arXiv 1809.09600 (no venue) | corrected | Add the venue: EMNLP 2018, pp. 2369–2380 (D18-1259). | Accurate for bridge questions (built on the hyperlink graph); comparison questions come from curated entity lists. | https://aclanthology.org/D18-1259.bib |
| 76 | 2WikiMultihopQA · arXiv 2011.01060 (no venue) | corrected | Add the venue: COLING 2020, pp. 6609–6625 (2020.coling-main.580). | Inaccurate: 2Wiki does not build hop-2 from hyperlinks. Hops come from Wikidata triples and logical rules, with the requirement that the first paragraph mention the bridge entity; the word 'hyperlink' does not occur in the paper. | https://aclanthology.org/2020.coling-main.580.bib |
| | **Evaluation norms** | | | | |
| 77 | NeurIPS Paper Checklist · neurips.cc/public/guides/PaperChecklist | ok | None (page is live). Soften 'require'. | Partly: item 7 asks for error bars or significance 'at least for the experiments that support the main claims' and item 8 for compute, but the page says answering 'no' 'is not grounds for rejection'. | https://neurips.cc/public/guides/PaperChecklist |
| 78 | ARR Reviewer Guidelines · aclrollingreview.org/reviewerguidelines | ok | None (page is live). Soften 'explicitly forbids' and 'require'. | Partly: 'H7. This method is too simple' is listed among problematic review heuristics that authors may report — the page never says 'forbidden'. Error bars are 'ideally' expected (R5), not required. | https://aclrollingreview.org/reviewerguidelines |
| 79 | KG2RAG (NAACL 2025) · Anthology 2025.naacl-long.449 | ok | None. Title: 'Knowledge Graph-Guided Retrieval Augmented Generation', pp. 8912–8924. | Accurate: reports HotpotQA-Dist and HotpotQA-Full. Its 'fullwiki' is a 66,581-document corpus, not the 5M-abstract one. | https://aclanthology.org/2025.naacl-long.449.bib |
| 80 | s3 · arXiv 2505.14146 (no venue) | corrected | Published: EMNLP 2025 main, pp. 21599–21617 (2025.emnlp-main.1095). | Accurate: 96.4% (the appendix words it as 96.4% of human-judged-correct answers; EM reaches 15.8%). | https://aclanthology.org/2025.emnlp-main.1095.bib |
| 81 | ReSCORE · arXiv 2505.21250 (no venue) | corrected | Published: ACL 2025 long papers, pp. 341–359 (2025.acl-long.16). | No claim to check — listed in §8 but never cited in the body. Use it or drop it. | https://aclanthology.org/2025.acl-long.16.bib |
| 82 | Fixed-Budget Cluster-Aware Standard · arXiv 2605.27789 | ok | None. arXiv-only; title 'A Fixed-Budget, Cluster-Aware Standard for LLM-as-a-Judge Evaluation: A Multi-Hop RAG Stress Test'. | Accurate: fixes an answer cap (300 tokens) and names answer length as a judge confound. Its experiments use CS/ML and materials-science questions, not the three benchmarks. | https://arxiv.org/html/2605.27789 |
| | **Flagged 'unresolved' in the survey's §8** | | | | |
| 83 | BeamAggR · named only | corrected | Reference to add: Chu et al., ACL 2024, pp. 1229–1248 (2024.acl-long.67). | Named only; no claim to check. | https://aclanthology.org/2024.acl-long.67/ |
| 84 | KiRAG · named only | corrected | Reference to add: Fang, Meng and MacDonald, ACL 2025, pp. 18969–18985 (2025.acl-long.929). | Named only; no claim to check. | https://aclanthology.org/2025.acl-long.929/ |
| 85 | EfficientRAG · named only | corrected | Reference to add: Zhuang et al., EMNLP 2024, pp. 3392–3411 (2024.emnlp-main.199). | Named only; no claim to check. | https://aclanthology.org/2024.emnlp-main.199/ |
| 86 | DeepRAG · named only | corrected | Reference to add: Guan et al., 'DeepRAG: Thinking to Retrieve Step by Step for Large Language Models', ICLR 2026 (arXiv 2502.01142). A different paper shares the name (arXiv 2503.08213, Hindi embeddings). | Named only; no claim to check. | https://proceedings.iclr.cc/paper_files/paper/2026/hash/bdff657cb9351656c025da8e1dc538a4-Abstract-Conference.html |
| 87 | 'REPAIR 2026' · arXiv 2601.04618, described as withdrawn and unverifiable | corrected | Not unverifiable. The ID is Kim et al., 'Adaptive Retrieval for Reasoning-Intensive Retrieval' (framework named REPAIR). It was later published at ACL 2026 as 'Adaptive Retrieval for Reasoning', pp. 37366–37381 (2026.acl-long.1734). Cite the ACL version. | Partly: 'withdrawn' is right for the arXiv record (v2 withdrawn 14 Apr 2026 per alphaXiv; not readable on arxiv.org itself); 'unverifiable' is wrong. | https://aclanthology.org/2026.acl-long.1734.bib |
| | **Named in the survey text with no reference** | | | | |
| 88 | MuSiQue · benchmark used throughout; no entry in §8 | corrected | Reference to add: Trivedi et al., TACL 10:539–554, 2022 (2022.tacl-1.31). | No claim about the MuSiQue paper itself. | https://aclanthology.org/2022.tacl-1.31.bib |
| 89 | Rowen · §5 ('CRAG and Rowen trigger on other signals') | corrected | Reference to add: Ding et al., 'Rowen: Adaptive Retrieval-Augmented Generation for Hallucination Mitigation in LLMs', SIGIR-AP 2025, pp. 12–21, doi 10.1145/3767695.3769500 (arXiv 2402.10612; pages from Crossref). | Accurate: retrieval is triggered by cross-language / cross-model inconsistency, not by reader abstention. | https://arxiv.org/pdf/2402.10612v3 |
| 90 | R3-RAG · §6 item 7 | corrected | Reference to add: Li et al., Findings of EMNLP 2025, pp. 10491–10507 (2025.findings-emnlp.554). | Accurate: it reports an LLM-judged accuracy alongside EM and F1. | https://aclanthology.org/2025.findings-emnlp.554.bib |
| 91 | PathRetriever · §2.6 (HopRetriever row) | corrected | Reference to add: Asai et al., 'Learning to Retrieve Reasoning Paths over Wikipedia Graph for Question Answering', ICLR 2020. | Named only; no claim to check. | https://iclr.cc/virtual_2020/poster_SJgVHkrYDH.html |
| 92 | RankGPT · §8 label 'ICR / RankGPT multi-hop' pointing to arXiv 2410.02642 | corrected | Reference to add: Sun et al., 'Is ChatGPT Good at Search? Investigating Large Language Models as Re-Ranking Agents', EMNLP 2023, pp. 14918–14937. The ID the survey attaches is the ICR paper, not RankGPT. | No claim about the RankGPT paper itself (its numbers in the survey come from the ICR paper). | https://aclanthology.org/2023.emnlp-main.923/ |
| 93 | Adaptive-k · §2.7 (AdaGATE row) | corrected | Reference to add: Taguchi, Maekawa and Bhutani, 'Efficient Context Selection for Long-Context QA: No Tuning, No Iteration, Just Adaptive-k', EMNLP 2025, pp. 20105–20130. | Accurate: AdaGATE's abstract says '2.6x fewer input tokens than Adaptive-k' and cites this paper. | https://aclanthology.org/2025.emnlp-main.1017.bib |
| 94 | KILT · corpus of R1-Searcher and CoRAG | corrected | Reference to add: Petroni et al., NAACL 2021, pp. 2523–2544. | Consistent: KILT uses the 2019/08/01 Wikipedia snapshot. | https://aclanthology.org/2021.naacl-main.200/ |
| 95 | E5 · retriever of Search-R1, CoRAG, FlashRAG | corrected | Reference to add: Wang et al., 'Text Embeddings by Weakly-Supervised Contrastive Pre-training', arXiv 2212.03533 (no published venue found). | Named only; which E5 variant each system used was not re-checked. | https://arxiv.org/abs/2212.03533 |
| 96 | Contriever · HippoRAG's retriever | corrected | Reference to add: Izacard et al., 'Unsupervised Dense Information Retrieval with Contrastive Learning', TMLR 2022. | Consistent: HippoRAG names 'Contriever or ColBERTv2 as our retriever'. | https://arxiv.org/pdf/2112.09118 |
| 97 | ColBERTv2 · HippoRAG's retriever | corrected | Reference to add: Santhanam et al., NAACL 2022, pp. 3715–3734. | Consistent (same HippoRAG sentence). | https://aclanthology.org/2022.naacl-main.272/ |
| 98 | NV-Embed-v2 · 'non-commercial' embedder of HippoRAG 2 etc. | corrected | Reference to add: Lee et al., 'NV-Embed: Improved Techniques for Training LLMs as Generalist Embedding Models', ICLR 2025. | Accurate: the model card is CC-BY-NC-4.0 and says it 'should not be used for any commercial purpose'. | https://arxiv.org/abs/2405.17428 |
| 99 | Qwen2.5 · reader/policy of several compared systems | corrected | Reference to add: Qwen Team, 'Qwen2.5 Technical Report', arXiv 2412.15115. | Consistent: 7B and 32B are real Qwen2.5 sizes. | https://arxiv.org/abs/2412.15115 |
| 100 | Llama 3.1 / 3.3 · readers of compared systems | corrected | Reference to add: Llama Team, 'The Llama 3 Herd of Models', arXiv 2407.21783. Llama 3.3-70B post-dates the paper and has only a model card. | Partly: the paper covers Llama 3.1 (8B/70B/405B) but not Llama 3.3. | https://arxiv.org/abs/2407.21783v3 |
| | **Manuscript's own components (from the paper description)** | | | | |
| 101 | BGE-M3 · the manuscript's retriever | corrected | Reference to add: Chen et al., Findings of ACL 2024, pp. 2318–2335. Published title is 'M3-Embedding: Multi-Linguality, …' (the 'BGE M3-Embedding: Multi-Lingual, …' title is the early arXiv one). | Consistent: the model card supports dense + sparse + multi-vector 'hybrid retrieval'. State which combination and weights were used. | https://aclanthology.org/2024.findings-acl.137/ |
| 102 | bge-reranker-v2-m3 · the manuscript's cross-encoder | corrected | No dedicated paper exists. Cite the Hugging Face model card (BAAI, 2024) plus the BGE-M3 paper; do not invent a reranker paper. | Consistent: a lightweight multilingual cross-encoder built on bge-m3, Apache-2.0. | https://huggingface.co/BAAI/bge-reranker-v2-m3 |
| 103 | Gemma · 'gemma4 ~9B' in the survey, 'gemma ~8B' in the paper description | corrected | Reference to add: Gemma Team, 'Gemma 4 Technical Report', arXiv 2607.02770 (2026). State the exact model and tag. | Partly: no 9B Gemma 4 exists. Official sizes are E2B, E4B (4.5B effective / 8B total), 12B, 26B-A4B and 31B. Ollama's gemma4:latest is gemma4:e4b, a 9.6 GB file — '~9B' is probably the file size; '~8B' fits E4B's total parameters. | https://arxiv.org/abs/2607.02770 |
| 104 | Qwen3 · 'qwen3:30b' (not mentioned in the survey) | corrected | Reference to add: Qwen Team, 'Qwen3 Technical Report', arXiv 2505.09388 (2025). | Partly: qwen3:30b is Qwen3-30B-A3B, a mixture-of-experts model (30.5B total, about 3.3B active per token), not a dense 30B model. Say so when it is set beside dense 7–9B or 70B readers. | https://arxiv.org/abs/2505.09388v1 |
| 105 | Ollama · implied by the model tags (not mentioned in the survey) | corrected | If the models were served through Ollama, add a software entry with the version and exact tags; otherwise name the actual runtime. | Not confirmed: use is inferred from the tag style only. | https://ollama.com/ |

## 3. Corrected BibTeX (complete, ready to use)
```bibtex
% ---------- Iterative / agentic retrieval ----------

@inproceedings{trivedi2023ircot,
  author    = {Trivedi, Harsh and Balasubramanian, Niranjan and Khot, Tushar and Sabharwal, Ashish},
  title     = {Interleaving Retrieval with {Chain-of-Thought} Reasoning for Knowledge-Intensive Multi-Step Questions},
  booktitle = {Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2023},
  address   = {Toronto, Canada},
  publisher = {Association for Computational Linguistics},
  pages     = {10014--10037},
  doi       = {10.18653/v1/2023.acl-long.557},
  url       = {https://aclanthology.org/2023.acl-long.557/}
}

@inproceedings{shao2023iterretgen,
  author    = {Shao, Zhihong and Gong, Yeyun and Shen, Yelong and Huang, Minlie and Duan, Nan and Chen, Weizhu},
  title     = {Enhancing Retrieval-Augmented Large Language Models with Iterative Retrieval-Generation Synergy},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2023},
  month     = dec,
  year      = {2023},
  address   = {Singapore},
  publisher = {Association for Computational Linguistics},
  pages     = {9248--9274},
  doi       = {10.18653/v1/2023.findings-emnlp.620},
  url       = {https://aclanthology.org/2023.findings-emnlp.620/}
}

@inproceedings{jin2025searchr1,
  author    = {Jin, Bowen and Zeng, Hansi and Yue, Zhenrui and Yoon, Jinsung and Ar{\i}k, Sercan {\"O}. and Wang, Dong and Zamani, Hamed and Han, Jiawei},
  title     = {{Search-R1}: Training {LLMs} to Reason and Leverage Search Engines with Reinforcement Learning},
  booktitle = {Conference on Language Modeling ({COLM})},
  year      = {2025},
  address   = {Montreal, Canada},
  url       = {https://openreview.net/forum?id=Rwhi91ideu},
  note      = {arXiv:2503.09516}
}

@misc{li2025chainofagents,
  author        = {Li, Weizhen and Lin, Jianbo and Jiang, Zhuosong and Cao, Jingyi and Liu, Xinpeng and Zhang, Jiayu and Huang, Zhenqiang and Chen, Qianben and Sun, Weichen and Wang, Qiexiang and Lu, Hongxuan and Qin, Tianrui and Zhu, Chenghao and Yao, Yi and Fan, Shuying and Li, Xiaowan and Wang, Tiannan and Liu, Pai and Zhu, King and Zhu, He and Shi, Dingfeng and Wang, Piaohong and Guan, Yeyi and Tang, Xiangru and Liu, Minghao and Jiang, Yuchen Eleanor and Yang, Jian and Liu, Jiaheng and Zhang, Ge and Zhou, Wangchunshu},
  title         = {Chain-of-Agents: End-to-End Agent Foundation Models via Multi-Agent Distillation and Agentic {RL}},
  year          = {2025},
  eprint        = {2508.13167},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url           = {https://arxiv.org/abs/2508.13167}
}

@misc{song2025r1searcher,
  author        = {Song, Huatong and Jiang, Jinhao and Min, Yingqian and Chen, Jie and Chen, Zhipeng and Zhao, Wayne Xin and Fang, Lei and Wen, Ji-Rong},
  title         = {{R1-Searcher}: Incentivizing the Search Capability in {LLMs} via Reinforcement Learning},
  year          = {2025},
  eprint        = {2503.05592},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url           = {https://arxiv.org/abs/2503.05592}
}

@inproceedings{chen2025research,
  author    = {Chen, Mingyang and Sun, Linzhuang and Li, Tianpeng and Sun, Haoze and Zhou, Yijie and Zhu, Chenzheng and Wang, Haofen and Pan, Jeff Z. and Zhang, Wen and Chen, Huajun and Yang, Fan and Zhou, Zenan and Chen, Weipeng},
  title     = {{ReSearch}: Learning to Reason with Search for {LLMs} via Reinforcement Learning},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {38},
  year      = {2025},
  doi       = {10.52202/085713-2858},
  url       = {https://papers.neurips.cc/paper_files/paper/2025/hash/7b3a0d3a0864b66f229c0a9c84f9e950-Abstract-Conference.html}
}

@inproceedings{li2025searcho1,
  author    = {Li, Xiaoxi and Dong, Guanting and Jin, Jiajie and Zhang, Yuyao and Zhou, Yujia and Zhu, Yutao and Zhang, Peitian and Dou, Zhicheng},
  title     = {{Search-o1}: Agentic Search-Enhanced Large Reasoning Models},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {5420--5438},
  doi       = {10.18653/v1/2025.emnlp-main.276},
  url       = {https://aclanthology.org/2025.emnlp-main.276/}
}

@inproceedings{wang2025corag,
  author    = {Wang, Liang and Chen, Haonan and Yang, Nan and Huang, Xiaolong and Dou, Zhicheng and Wei, Furu},
  title     = {Chain-of-Retrieval Augmented Generation},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {38},
  year      = {2025},
  doi       = {10.52202/085713-2003},
  url       = {https://openreview.net/forum?id=gUPGGCM4WH}
}

@misc{li2026stec,
  author        = {Li, Xinkang and Jiang, Rong and Song, Xin and Wang, Ye and Han, Yue and Li, Changjian},
  title         = {{STEC}: Evidence Compression for Deep Search in Open-domain Multi-Hop {QA}},
  year          = {2026},
  eprint        = {2607.10795},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2607.10795}
}

@inproceedings{chen2026stride,
  author    = {Chen, Wei and Zhao, Lili and Zheng, Zhi and Hou, Huijun and Xu, Tong},
  title     = {{STRIDE}: Strategic Iterative Decision-Making for Retrieval-Augmented Multi-Hop Question Answering},
  booktitle = {Proceedings of the 49th International ACM SIGIR Conference on Research and Development in Information Retrieval},
  year      = {2026},
  pages     = {202--212},
  publisher = {ACM},
  address   = {Melbourne, VIC, Australia},
  doi       = {10.1145/3805712.3809703},
  url       = {https://doi.org/10.1145/3805712.3809703}
}

@inproceedings{jin2025flashrag,
  author    = {Jin, Jiajie and Zhu, Yutao and Dou, Zhicheng and Dong, Guanting and Yang, Xinyu and Zhang, Chenghao and Zhao, Tong and Yang, Zhao and Wen, Ji-Rong},
  title     = {{FlashRAG}: A Modular Toolkit for Efficient Retrieval-Augmented Generation Research},
  booktitle = {Companion Proceedings of the {ACM} on Web Conference 2025},
  year      = {2025},
  pages     = {737--740},
  publisher = {ACM},
  address   = {Sydney, NSW, Australia},
  doi       = {10.1145/3701716.3715313},
  url       = {https://doi.org/10.1145/3701716.3715313}
}

@misc{shaikh2026dissecting,
  author        = {Shaikh, Sheroz},
  title         = {Dissecting Agentic {RAG}: A Component Ablation for Multi-Hop {QA} with a Local {7B} Model},
  year          = {2026},
  eprint        = {2606.21553},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2606.21553}
}

@misc{bao2026indexrag,
  author        = {Bao, Zhenghua and Shi, Yi},
  title         = {{IndexRAG}: Bridging Facts for Cross-Document Reasoning at Index Time},
  year          = {2026},
  eprint        = {2603.16415},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2603.16415}
}

% ---------- Graph / index retrieval ----------

@inproceedings{gutierrez2024hipporag,
  author    = {Guti{\'e}rrez, Bernal Jim{\'e}nez and Shu, Yiheng and Gu, Yu and Yasunaga, Michihiro and Su, Yu},
  title     = {{HippoRAG}: Neurobiologically Inspired Long-Term Memory for Large Language Models},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {37},
  pages     = {59532--59569},
  year      = {2024},
  doi       = {10.52202/079017-1902},
  url       = {https://proceedings.neurips.cc/paper_files/paper/2024/hash/6ddc001d07ca4f319af96a3024f6dbd1-Abstract-Conference.html}
}

@inproceedings{gutierrez2025hipporag2,
  author    = {Guti{\'e}rrez, Bernal Jim{\'e}nez and Shu, Yiheng and Qi, Weijian and Zhou, Sizhe and Su, Yu},
  title     = {From {RAG} to Memory: Non-Parametric Continual Learning for Large Language Models},
  booktitle = {Proceedings of the 42nd International Conference on Machine Learning},
  pages     = {21497--21515},
  year      = {2025},
  volume    = {267},
  publisher = {PMLR},
  url       = {https://proceedings.mlr.press/v267/gutierrez25a.html}
}

@inproceedings{wang2025proprag,
  title     = {{P}rop{RAG}: Guiding Retrieval with Beam Search over Proposition Paths},
  author    = {Wang, Jingjin and Han, Jiawei},
  editor    = {Christodoulopoulos, Christos and Chakraborty, Tanmoy and Rose, Carolyn and Peng, Violet},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  url       = {https://aclanthology.org/2025.emnlp-main.317/},
  doi       = {10.18653/v1/2025.emnlp-main.317},
  pages     = {6212--6227}
}

@misc{bacellar2026bridgerag,
  author        = {Bacellar, Andre},
  title         = {{BridgeRAG}: Training-Free Bridge-Conditioned Retrieval for Multi-Hop Question Answering},
  year          = {2026},
  eprint        = {2604.03384},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2604.03384}
}

@misc{liang2026sentgraph,
  author        = {Liang, Junli and Zhou, Pengfei and Zhou, Wangqiu and Qing, Wenjie and Zhao, Qi and Wang, Ziwen and Song, Qi and Li, Xiangyang},
  title         = {{SentGraph}: Hierarchical Sentence Graph for Multi-hop Retrieval-Augmented Question Answering},
  year          = {2026},
  eprint        = {2601.03014},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2601.03014}
}

@misc{kim2026hiq,
  author        = {Kim, Jueun and Park, Sungho and Han, Wook-Shin},
  title         = {{Hi-Q}: Hierarchical Evidence-guided Query Refinement for Multi-Hop Question Answering},
  year          = {2026},
  eprint        = {2608.30468},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2608.30468}
}

@misc{sanchez2026commercialtax,
  author        = {Sanchez, Luis M. and Dehnad, Kosrow},
  title         = {The Commercial Tax: Rent-vs-Own Blind Spots in Multi-Hop Retrieval Benchmarks},
  year          = {2026},
  eprint        = {2608.16096},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2608.16096}
}

@misc{zarrinkia2026reasoningbottleneck,
  author        = {Zarrinkia, Yasaman and Srinivasan, Venkatesh and Thomo, Alex},
  title         = {The Reasoning Bottleneck in {Graph-RAG}: Structured Prompting and Context Compression for Multi-Hop {QA}},
  year          = {2026},
  eprint        = {2603.14045},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2603.14045}
}

@inproceedings{bai2024longbench,
  title     = {{L}ong{B}ench: A Bilingual, Multitask Benchmark for Long Context Understanding},
  author    = {Bai, Yushi and Lv, Xin and Zhang, Jiajie and Lyu, Hongchang and Tang, Jiankai and Huang, Zhidian and Du, Zhengxiao and Liu, Xiao and Zeng, Aohan and Hou, Lei and Dong, Yuxiao and Tang, Jie and Li, Juanzi},
  editor    = {Ku, Lun-Wei and Martins, Andre and Srikumar, Vivek},
  booktitle = {Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = aug,
  year      = {2024},
  address   = {Bangkok, Thailand},
  publisher = {Association for Computational Linguistics},
  url       = {https://aclanthology.org/2024.acl-long.172/},
  doi       = {10.18653/v1/2024.acl-long.172},
  pages     = {3119--3137}
}

% ---------- Adaptive / selective retrieval, cascades ----------

@inproceedings{jeong2024adaptiverag,
  author    = {Jeong, Soyeong and Baek, Jinheon and Cho, Sukmin and Hwang, Sung Ju and Park, Jong C.},
  title     = {Adaptive-{RAG}: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity},
  booktitle = {Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)},
  month     = jun,
  year      = {2024},
  address   = {Mexico City, Mexico},
  publisher = {Association for Computational Linguistics},
  pages     = {7036--7050},
  doi       = {10.18653/v1/2024.naacl-long.389},
  url       = {https://aclanthology.org/2024.naacl-long.389/}
}

@inproceedings{asai2024selfrag,
  author    = {Asai, Akari and Wu, Zeqiu and Wang, Yizhong and Sil, Avirup and Hajishirzi, Hannaneh},
  title     = {Self-{RAG}: Learning to Retrieve, Generate, and Critique through Self-Reflection},
  booktitle = {International Conference on Learning Representations},
  year      = {2024},
  url       = {https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html}
}

@inproceedings{jiang2023flare,
  author    = {Jiang, Zhengbao and Xu, Frank F. and Gao, Luyu and Sun, Zhiqing and Liu, Qian and Dwivedi-Yu, Jane and Yang, Yiming and Callan, Jamie and Neubig, Graham},
  title     = {Active Retrieval Augmented Generation},
  booktitle = {Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing},
  month     = dec,
  year      = {2023},
  address   = {Singapore},
  publisher = {Association for Computational Linguistics},
  pages     = {7969--7992},
  doi       = {10.18653/v1/2023.emnlp-main.495},
  url       = {https://aclanthology.org/2023.emnlp-main.495/}
}

@inproceedings{su2024dragin,
  author    = {Su, Weihang and Tang, Yichen and Ai, Qingyao and Wu, Zhijing and Liu, Yiqun},
  title     = {{DRAGIN}: Dynamic Retrieval Augmented Generation based on the Real-time Information Needs of Large Language Models},
  booktitle = {Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = aug,
  year      = {2024},
  address   = {Bangkok, Thailand},
  publisher = {Association for Computational Linguistics},
  pages     = {12991--13013},
  doi       = {10.18653/v1/2024.acl-long.702},
  url       = {https://aclanthology.org/2024.acl-long.702/}
}

@inproceedings{baek2025probingrag,
  author    = {Baek, Ingeol and Chang, Hwan and Kim, ByeongJeong and Lee, Jimin and Lee, Hwanhee},
  title     = {Probing-{RAG}: Self-Probing to Guide Language Models in Selective Document Retrieval},
  booktitle = {Findings of the Association for Computational Linguistics: NAACL 2025},
  month     = apr,
  year      = {2025},
  address   = {Albuquerque, New Mexico},
  publisher = {Association for Computational Linguistics},
  pages     = {3287--3304},
  doi       = {10.18653/v1/2025.findings-naacl.181},
  url       = {https://aclanthology.org/2025.findings-naacl.181/}
}

@misc{wu2025srrag,
  author        = {Wu, Di and Gu, Jia-Chen and Chang, Kai-Wei and Peng, Nanyun},
  title         = {Self-Routing {RAG}: Binding Selective Retrieval with Knowledge Verbalization},
  year          = {2025},
  eprint        = {2504.01018},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2504.01018}
}

@article{wang2026targ,
  author  = {Wang, Yufeng and Wei, Lu and Ling, Haibin},
  title   = {Retrieval as a Decision: Training-Free Adaptive Gating for Efficient {RAG}},
  journal = {Transactions on Machine Learning Research},
  issn    = {2835-8856},
  year    = {2026},
  url     = {https://openreview.net/forum?id=L8gYtUZfVU}
}

@inproceedings{li2024selfroute,
  author    = {Li, Zhuowan and Li, Cheng and Zhang, Mingyang and Mei, Qiaozhu and Bendersky, Michael},
  title     = {Retrieval Augmented Generation or Long-Context {LLM}s? A Comprehensive Study and Hybrid Approach},
  booktitle = {Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing: Industry Track},
  month     = nov,
  year      = {2024},
  address   = {Miami, Florida, US},
  publisher = {Association for Computational Linguistics},
  pages     = {881--893},
  doi       = {10.18653/v1/2024.emnlp-industry.66},
  url       = {https://aclanthology.org/2024.emnlp-industry.66/}
}

@misc{chen2026preroute,
  author        = {Chen, Yiwen and Li, Kuan and Zhuang, Fuzhen and Wang, Deqing and Zhang, Zhao and Zhang, Liwen and Jiang, Yong and Wang, Shuai and Cheng, Minhao},
  title         = {Route Before Retrieve: Activating Latent Routing Abilities of {LLM}s for {RAG} vs. Long-Context Selection},
  year          = {2026},
  eprint        = {2605.10235},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2605.10235}
}

@misc{dong2026knowbeforeyoufetch,
  author        = {Dong, Zhe and Qin, Fang and Shah, Manish and Wang, Yicheng},
  title         = {Know Before You Fetch: Calibrated Retrieval-Budget Allocation for Retrieval-Augmented Generation},
  year          = {2026},
  eprint        = {2606.29959},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2606.29959}
}

@misc{bouchard2026escalation,
  author        = {Bouchard, Dylan},
  title         = {Is Escalation Worth It? {A} Decision-Theoretic Characterization of {LLM} Cascades},
  year          = {2026},
  eprint        = {2605.06350},
  archivePrefix = {arXiv},
  primaryClass  = {cs.LG},
  url           = {https://arxiv.org/abs/2605.06350}
}

@misc{qian2026budgetaware,
  author        = {Qian, Pin and Wang, Su and Peng, Chong and You, Junxian and Liu, Lifei and Yu, Haoran and Chen, Yihang and Jiang, Xiaochong},
  title         = {When Should Active {RAG} Retrieve? {A} Budget-Aware Evaluation of Utility, Calibration, and Cost},
  year          = {2026},
  eprint        = {2607.24010},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2607.24010}
}

@inproceedings{moskvoretskii2025adaptive,
  author    = {Moskvoretskii, Viktor and Marina, Maria and Salnikov, Mikhail and Ivanov, Nikolay and Pletenev, Sergey and Galimzianova, Daria and Krayko, Nikita and Konovalov, Vasily and Nikishina, Irina and Panchenko, Alexander},
  title     = {Adaptive Retrieval Without Self-Knowledge? {B}ringing Uncertainty Back Home},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {6355--6384},
  doi       = {10.18653/v1/2025.acl-long.319},
  url       = {https://aclanthology.org/2025.acl-long.319/}
}

@inproceedings{java2026frugalrag,
  author    = {Java, Abhinav and Koundinyan, Srivathsan and Natarajan, Nagarajan and Sharma, Amit},
  title     = {{FrugalRAG}: Less is More in {RL} Finetuning for Multi-hop Question Answering},
  booktitle = {International Conference on Learning Representations},
  year      = {2026},
  url       = {https://openreview.net/forum?id=uQKtwdJN0o}
}

@inproceedings{tang2025mbarag,
  author    = {Tang, Xiaqiang and Gao, Qiang and Li, Jian and Du, Nan and Li, Qi and Xie, Sihong},
  title     = {{MBA}-{RAG}: a Bandit Approach for Adaptive Retrieval-Augmented Generation through Question Complexity},
  booktitle = {Proceedings of the 31st International Conference on Computational Linguistics},
  month     = jan,
  year      = {2025},
  address   = {Abu Dhabi, UAE},
  publisher = {Association for Computational Linguistics},
  pages     = {3248--3254},
  url       = {https://aclanthology.org/2025.coling-main.218/}
}

@inproceedings{aggarwal2024automix,
  author    = {Aggarwal, Pranjal and Madaan, Aman and Anand, Ankit and Potharaju, Srividya Pranavi and Mishra, Swaroop and Zhou, Pei and Gupta, Aditya and Rajagopal, Dheeraj and Kappaganthu, Karthik and Yang, Yiming and Upadhyay, Shyam and Faruqui, Manaal and {Mausam}},
  title     = {{AutoMix}: Automatically Mixing Language Models},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {37},
  pages     = {131000--131034},
  year      = {2024},
  doi       = {10.52202/079017-4164},
  url       = {https://proceedings.neurips.cc/paper_files/paper/2024/hash/ecda225cb187b40ea8edc1f46b03ffda-Abstract-Conference.html}
}

@article{chen2024frugalgpt,
  author  = {Chen, Lingjiao and Zaharia, Matei and Zou, James},
  title   = {{FrugalGPT}: How to Use Large Language Models While Reducing Cost and Improving Performance},
  journal = {Transactions on Machine Learning Research},
  year    = {2024},
  url     = {https://mlanthology.org/tmlr/2024/chen2024tmlr-frugalgpt/}
}

% ---------- Corrective retrieval ----------

@misc{yan2024crag,
  author        = {Yan, Shi-Qi and Gu, Jia-Chen and Zhu, Yun and Ling, Zhen-Hua},
  title         = {Corrective Retrieval Augmented Generation},
  year          = {2024},
  eprint        = {2401.15884},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2401.15884}
}

@inproceedings{wang2025astuterag,
  author    = {Wang, Fei and Wan, Xingchen and Sun, Ruoxi and Chen, Jiefeng and Arik, Sercan O},
  title     = {Astute {RAG}: Overcoming Imperfect Retrieval Augmentation and Knowledge Conflicts for Large Language Models},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {30553--30571},
  doi       = {10.18653/v1/2025.acl-long.1476},
  url       = {https://aclanthology.org/2025.acl-long.1476/}
}

@inproceedings{he2024covrag,
  author    = {He, Bolei and Chen, Nuo and He, Xinran and Yan, Lingyong and Wei, Zhenkai and Luo, Jinchang and Ling, Zhen-Hua},
  title     = {Retrieving, Rethinking and Revising: The Chain-of-Verification Can Improve Retrieval Augmented Generation},
  editor    = {Al-Onaizan, Yaser and Bansal, Mohit and Chen, Yun-Nung},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2024},
  month     = nov,
  year      = {2024},
  address   = {Miami, Florida, USA},
  publisher = {Association for Computational Linguistics},
  pages     = {10371--10393},
  doi       = {10.18653/v1/2024.findings-emnlp.607},
  url       = {https://aclanthology.org/2024.findings-emnlp.607/}
}

@misc{aghajaniasl2025fairrag,
  author        = {Aghajani Asl, Mohammad and Asgari-Bidhendi, Majid and Minaei-Bidgoli, Behrooz},
  title         = {{FAIR-RAG}: Faithful Adaptive Iterative Refinement for Retrieval-Augmented Generation},
  year          = {2025},
  eprint        = {2510.22344},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2510.22344}
}

@misc{jiao2026doctorrag,
  author        = {Jiao, Shuguang and Huang, Chengkai and Qi, Shuhan and Wang, Xuan and Li, Yifan and Weng, Quanchi and Liu, Lingchuan and Cai, Xunliang and Yao, Lina},
  title         = {{Doctor-RAG}: A Failure-Aware Repair Framework for Agentic Retrieval-Augmented Generation},
  year          = {2026},
  eprint        = {2604.00865},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2604.00865}
}

% ---------- Abstention / sufficiency / failure analysis ----------

@inproceedings{joren2025sufficientcontext,
  author        = {Joren, Hailey and Zhang, Jianyi and Ferng, Chun-Sung and Juan, Da-Cheng and Taly, Ankur and Rashtchian, Cyrus},
  title         = {Sufficient Context: A New Lens on Retrieval Augmented Generation Systems},
  booktitle     = {International Conference on Learning Representations},
  year          = {2025},
  url           = {https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html},
  eprint        = {2411.06037},
  archivePrefix = {arXiv}
}

@misc{rashtchian2025sufficientblog,
  author       = {Rashtchian, Cyrus and Juan, Da-Cheng},
  title        = {Deeper insights into retrieval augmented generation: The role of sufficient context},
  year         = {2025},
  howpublished = {Google Research Blog},
  url          = {https://research.google/blog/deeper-insights-into-retrieval-augmented-generation-the-role-of-sufficient-context/},
  note         = {Accessed 2026-09-30}
}

@inproceedings{srinivasan2024recoverr,
  author    = {Srinivasan, Tejas and Hessel, Jack and Gupta, Tanmay and Lin, Bill Yuchen and Choi, Yejin and Thomason, Jesse and Chandu, Khyathi},
  title     = {Selective ``Selective Prediction'': Reducing Unnecessary Abstention in Vision-Language Reasoning},
  editor    = {Ku, Lun-Wei and Martins, Andre and Srikumar, Vivek},
  booktitle = {Findings of the Association for Computational Linguistics: ACL 2024},
  month     = aug,
  year      = {2024},
  address   = {Bangkok, Thailand},
  publisher = {Association for Computational Linguistics},
  pages     = {12935--12948},
  doi       = {10.18653/v1/2024.findings-acl.767},
  url       = {https://aclanthology.org/2024.findings-acl.767/}
}

@misc{xu2026bcea,
  author        = {Xu, Jian and Wu, Yanning and Zeng, Delu and Paisley, John and Zhao, Qibin},
  title         = {Look Again Before You Abstain: Budgeted Conformal Evidence Acquisition for Reliable Vision-Language Models},
  year          = {2026},
  eprint        = {2606.16667},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CV},
  url           = {https://arxiv.org/abs/2606.16667}
}

@inproceedings{kirichenko2025abstentionbench,
  author    = {Kirichenko, Polina and Ibrahim, Mark and Chaudhuri, Kamalika and Bell, Samuel J.},
  title     = {{AbstentionBench}: Reasoning {LLMs} Fail on Unanswerable Questions},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {38},
  note      = {Datasets and Benchmarks Track},
  year      = {2025},
  doi       = {10.52202/085713-5729},
  url       = {https://proceedings.neurips.cc/paper_files/paper/2025/hash/fb122bfc3f0127a94ded048b5b03496f-Abstract-Datasets_and_Benchmarks_Track.html}
}

@inproceedings{itai2026litragbench,
  author    = {Itai, Koki and Hasegawa, Shunichi and Yamamoto, Yuta and Minegishi, Gouki and Otsuki, Masaki},
  title     = {{LIT-RAGBench}: Benchmarking Generator Capabilities of Large Language Models in Retrieval-Augmented Generation},
  booktitle = {Proceedings of the Fifteenth Language Resources and Evaluation Conference},
  month     = may,
  year      = {2026},
  address   = {Palma de Mallorca, Spain},
  publisher = {ELRA Language Resource Association},
  pages     = {5482--5493},
  doi       = {10.63317/3ep7jffajytv},
  url       = {https://aclanthology.org/2026.lrec-1.427/}
}

@misc{setiawan2026grabrag,
  author        = {Setiawan, Yohanes Andre},
  title         = {Prompt-Based Abstention Fails Under Misleading Context: A Controlled Study of Small Frozen {RAG} Models},
  year          = {2026},
  eprint        = {2608.22228},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2608.22228}
}

@inproceedings{muhamed2026refusalbench,
  author    = {Muhamed, Aashiq and Ribeiro, Leonardo F. R. and Dreyer, Markus and Smith, Virginia and Diab, Mona T.},
  title     = {{RefusalBench}: Generative Evaluation of Selective Refusal in Grounded Language Models},
  booktitle = {Proceedings of the 19th Conference of the {European} Chapter of the {Association} for {Computational} {Linguistics} (Volume 1: Long Papers)},
  month     = mar,
  year      = {2026},
  address   = {Rabat, Morocco},
  publisher = {Association for Computational Linguistics},
  pages     = {6811--6856},
  doi       = {10.18653/v1/2026.eacl-long.321},
  url       = {https://aclanthology.org/2026.eacl-long.321/}
}

@article{zhou2026ralmsknow,
  author    = {Zhou, Youchao and Huang, Heyan and Liu, Yicheng and Dai, Rui and Wang, Xinglin and Zhang, Xingchen and Shi, Shumin and Deng, Yang},
  title     = {Do Retrieval Augmented Language Models Know When They Don't Know?},
  journal   = {Proceedings of the {AAAI} Conference on Artificial Intelligence},
  volume    = {40},
  number    = {41},
  pages     = {35158--35166},
  year      = {2026},
  doi       = {10.1609/aaai.v40i41.40822},
  url       = {https://ojs.aaai.org/index.php/AAAI/article/view/40822}
}

@misc{nahid2025prism,
  author        = {Nahid, Md Mahadi Hasan and Rafiei, Davood},
  title         = {{PRISM}: Agentic Retrieval with {LLMs} for Multi-Hop Question Answering},
  year          = {2025},
  eprint        = {2510.14278},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2510.14278}
}

@misc{mo2026factgrounding,
  author        = {Mo, Kevin and Mo, Nathan and Zhu, Richard},
  title         = {Diagnosing the Fact-Grounding Gap in Multi-Hop Question Answering},
  year          = {2026},
  eprint        = {2609.17043},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2609.17043}
}

@inproceedings{zhang2026weakestlink,
  author    = {Zhang, Meiru and Meng, Zaiqiao and Collier, Nigel},
  title     = {Failure Modes in Multi-Hop {QA}: The Weakest Link Effect and the Recognition Bottleneck},
  booktitle = {Proceedings of the 64th Annual Meeting of the {Association} for {Computational} {Linguistics} (Volume 1: Long Papers)},
  month     = jul,
  year      = {2026},
  address   = {San Diego, California, United States},
  publisher = {Association for Computational Linguistics},
  pages     = {41823--41846},
  doi       = {10.18653/v1/2026.acl-long.1937},
  url       = {https://aclanthology.org/2026.acl-long.1937/}
}

@inproceedings{tang2024minicheck,
  author    = {Tang, Liyan and Laban, Philippe and Durrett, Greg},
  title     = {{MiniCheck}: Efficient Fact-Checking of {LLMs} on Grounding Documents},
  booktitle = {Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2024},
  address   = {Miami, Florida, USA},
  publisher = {Association for Computational Linguistics},
  pages     = {8818--8847},
  doi       = {10.18653/v1/2024.emnlp-main.499},
  url       = {https://aclanthology.org/2024.emnlp-main.499/}
}

@misc{mody2026attributioncompression,
  author        = {Mody, Deepanshu},
  title         = {The Attribution-Compression Frontier in Retrieval-Augmented Generation},
  year          = {2026},
  eprint        = {2609.14245},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2609.14245}
}

@misc{yadav2025hopskip,
  author        = {Yadav, Anushka and Nalawade, Isha and Pillarichety, Srujana and Babu, Yashwanth and Ghosh, Reshmi and Basu, Samyadeep and Zhao, Wenlong and Nasaeh, Ali and Balasubramanian, Sriram and Srinivasan, Soundararajan},
  title         = {Hop, Skip, and Overthink: Diagnosing Why Reasoning Models Fumble during Multi-Hop Analysis},
  year          = {2025},
  eprint        = {2508.04699},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2508.04699}
}

% ---------- Bridge / link / repair, benchmarks ----------

@inproceedings{fang2020hgn,
  author    = {Fang, Yuwei and Sun, Siqi and Gan, Zhe and Pillai, Rohit and Wang, Shuohang and Liu, Jingjing},
  title     = {Hierarchical Graph Network for Multi-hop Question Answering},
  booktitle = {Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP)},
  month     = nov,
  year      = {2020},
  address   = {Online},
  publisher = {Association for Computational Linguistics},
  pages     = {8823--8838},
  doi       = {10.18653/v1/2020.emnlp-main.710},
  url       = {https://aclanthology.org/2020.emnlp-main.710/}
}

@article{li2021hopretriever,
  author    = {Li, Shaobo and Li, Xiaoguang and Shang, Lifeng and Jiang, Xin and Liu, Qun and Sun, Chengjie and Ji, Zhenzhou and Liu, Bingquan},
  title     = {{HopRetriever}: Retrieve Hops over {Wikipedia} to Answer Complex Questions},
  journal   = {Proceedings of the {AAAI} Conference on Artificial Intelligence},
  volume    = {35},
  number    = {15},
  pages     = {13279--13287},
  year      = {2021},
  doi       = {10.1609/aaai.v35i15.17568},
  url       = {https://ojs.aaai.org/index.php/AAAI/article/view/17568}
}

@inproceedings{xiong2021mdr,
  author    = {Xiong, Wenhan and Li, Xiang Lorraine and Iyer, Srini and Du, Jingfei and Lewis, Patrick and Wang, William Yang and Mehdad, Yashar and Yih, Wen-tau and Riedel, Sebastian and Kiela, Douwe and O{\u{g}}uz, Barlas},
  title     = {Answering Complex Open-Domain Questions with Multi-Hop Dense Retrieval},
  booktitle = {International Conference on Learning Representations},
  year      = {2021},
  url       = {https://openreview.net/forum?id=EMHoBG0avc1}
}

@inproceedings{li2023fe2h,
  author        = {Li, Xin-Yi and Lei, Wei-Jun and Yang, Yu-Bin},
  title         = {From Easy to Hard: Two-stage Selector and Reader for Multi-hop Question Answering},
  booktitle     = {{ICASSP} 2023 - 2023 {IEEE} International Conference on Acoustics, Speech and Signal Processing ({ICASSP})},
  pages         = {1--5},
  year          = {2023},
  address       = {Rhodes Island, Greece},
  doi           = {10.1109/ICASSP49357.2023.10096119},
  url           = {https://ieeexplore.ieee.org/document/10096119},
  eprint        = {2205.11729},
  archivePrefix = {arXiv}
}

@inproceedings{zhang2024beamretrieval,
  author    = {Zhang, Jiahao and Zhang, Haiyang and Zhang, Dongmei and Liu, Yong and Huang, Shen},
  title     = {End-to-End Beam Retrieval for Multi-Hop Question Answering},
  booktitle = {Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)},
  month     = jun,
  year      = {2024},
  address   = {Mexico City, Mexico},
  publisher = {Association for Computational Linguistics},
  pages     = {1718--1731},
  doi       = {10.18653/v1/2024.naacl-long.96},
  url       = {https://aclanthology.org/2024.naacl-long.96/}
}

@inproceedings{zhu2025chainrag,
  author    = {Zhu, Rongzhi and Liu, Xiangyu and Sun, Zequn and Wang, Yiwei and Hu, Wei},
  title     = {Mitigating Lost-in-Retrieval Problems in Retrieval Augmented Multi-Hop Question Answering},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {22362--22375},
  doi       = {10.18653/v1/2025.acl-long.1089},
  url       = {https://aclanthology.org/2025.acl-long.1089/}
}

@misc{bacellar2026regimeconditional,
  author        = {Bacellar, Andre},
  title         = {Regime-Conditional Retrieval: Theory and a Transferable Router for Two-Hop {QA}},
  year          = {2026},
  eprint        = {2604.09019},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2604.09019}
}

@misc{bacellar2026perquerygating,
  author        = {Bacellar, Andre},
  title         = {Per-Query Gating of {LLM} Rerankers for Multi-Hop Retrieval},
  year          = {2026},
  eprint        = {2609.22880},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2609.22880}
}

@misc{xu2026evireform,
  author        = {Xu, Xinlong and Li, Yoshua Y.},
  title         = {{EviReform}: Evidence-Guided Query Reformulation for Multi-Hop Graph Retrieval},
  year          = {2026},
  eprint        = {2608.13006},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2608.13006}
}

@misc{zhang2026dualview,
  author        = {Zhang, Litong and Li, Jiaxin and Zhao, Kuo},
  title         = {{DualView}: Adaptive Local-Global Fusion for Multi-Hop Document Reranking},
  year          = {2026},
  eprint        = {2605.18767},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2605.18767}
}

@inproceedings{chen2025icr,
  author    = {Chen, Shijie and Guti{\'e}rrez, Bernal Jim{\'e}nez and Su, Yu},
  title     = {Attention in Large Language Models Yields Efficient Zero-Shot Re-Rankers},
  booktitle = {International Conference on Learning Representations},
  year      = {2025},
  url       = {https://openreview.net/forum?id=yzloNYH3QN}
}

@misc{lahmy2025sealrag,
  author        = {Lahmy, Moshe and Yozevitch, Roi},
  title         = {Replace, Don't Expand: Mitigating Context Dilution in Multi-Hop {RAG} via Fixed-Budget Evidence Assembly},
  year          = {2025},
  eprint        = {2512.10787},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url           = {https://arxiv.org/abs/2512.10787}
}

@misc{guo2026adagate,
  author        = {Guo, Yilin and Wang, Yinshan and Wang, Yixuan},
  title         = {{AdaGATE}: Adaptive Gap-Aware Token-Efficient Evidence Assembly for Multi-Hop Retrieval-Augmented Generation},
  year          = {2026},
  eprint        = {2605.05245},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2605.05245}
}

@misc{ji2026stepgap,
  author        = {Ji, Yuelyu and Li, Zhuochun and Ji, Hui and He, Daqing},
  title         = {{StepGap}: A Hybrid {NLI}-{LLM} Checker for Step-Level Evidence-Gap Detection in Multi-Hop Question Answering},
  year          = {2026},
  eprint        = {2605.24733},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2605.24733}
}

@misc{dury2026aar,
  author        = {Dury, Jason},
  title         = {Association Is Not Similarity: Learning Corpus-Specific Associations for Multi-Hop Retrieval},
  year          = {2026},
  eprint        = {2604.20850},
  archivePrefix = {arXiv},
  primaryClass  = {cs.IR},
  url           = {https://arxiv.org/abs/2604.20850}
}

@article{mavi2024multihop,
  author  = {Mavi, Vaibhav and Jangra, Anubhav and Jatowt, Adam},
  title   = {Multi-hop Question Answering},
  journal = {Foundations and Trends\textregistered{} in Information Retrieval},
  volume  = {17},
  number  = {5},
  pages   = {457--586},
  year    = {2024},
  doi     = {10.1561/1500000102}
}

@inproceedings{yang2018hotpotqa,
  author    = {Yang, Zhilin and Qi, Peng and Zhang, Saizheng and Bengio, Yoshua and Cohen, William and Salakhutdinov, Ruslan and Manning, Christopher D.},
  title     = {{HotpotQA}: A Dataset for Diverse, Explainable Multi-hop Question Answering},
  booktitle = {Proceedings of the 2018 Conference on Empirical Methods in Natural Language Processing},
  month     = oct # "-" # nov,
  year      = {2018},
  address   = {Brussels, Belgium},
  publisher = {Association for Computational Linguistics},
  pages     = {2369--2380},
  doi       = {10.18653/v1/D18-1259},
  url       = {https://aclanthology.org/D18-1259/}
}

@inproceedings{ho2020twowikimultihopqa,
  author    = {Ho, Xanh and Duong Nguyen, Anh-Khoa and Sugawara, Saku and Aizawa, Akiko},
  title     = {Constructing A Multi-hop {QA} Dataset for Comprehensive Evaluation of Reasoning Steps},
  booktitle = {Proceedings of the 28th International Conference on Computational Linguistics},
  month     = dec,
  year      = {2020},
  address   = {Barcelona, Spain (Online)},
  publisher = {International Committee on Computational Linguistics},
  pages     = {6609--6625},
  doi       = {10.18653/v1/2020.coling-main.580},
  url       = {https://aclanthology.org/2020.coling-main.580/}
}

% ---------- Evaluation norms ----------

@misc{neurips2026paperchecklist,
  author       = {{NeurIPS}},
  title        = {{NeurIPS} Paper Checklist Guidelines},
  howpublished = {Web page},
  url          = {https://neurips.cc/public/guides/PaperChecklist},
  year         = {2026},
  note         = {Undated web page; accessed 2026-09-30}
}

@misc{arr2026reviewerguidelines,
  author       = {{ACL Rolling Review}},
  title        = {{ARR} Reviewer Guidelines},
  howpublished = {Web page},
  url          = {https://aclrollingreview.org/reviewerguidelines},
  year         = {2026},
  note         = {Undated web page; accessed 2026-09-30}
}

@inproceedings{zhu2025kg2rag,
  author    = {Zhu, Xiangrong and Xie, Yuexiang and Liu, Yi and Li, Yaliang and Hu, Wei},
  title     = {Knowledge Graph-Guided Retrieval Augmented Generation},
  booktitle = {Proceedings of the 2025 Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers)},
  month     = apr,
  year      = {2025},
  address   = {Albuquerque, New Mexico},
  publisher = {Association for Computational Linguistics},
  pages     = {8912--8924},
  doi       = {10.18653/v1/2025.naacl-long.449},
  url       = {https://aclanthology.org/2025.naacl-long.449/}
}

@inproceedings{jiang2025s3,
  author    = {Jiang, Pengcheng and Xu, Xueqiang and Lin, Jiacheng and Xiao, Jinfeng and Wang, Zifeng and Sun, Jimeng and Han, Jiawei},
  title     = {{s3}: You Don't Need That Much Data to Train a Search Agent via {RL}},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {21599--21617},
  doi       = {10.18653/v1/2025.emnlp-main.1095},
  url       = {https://aclanthology.org/2025.emnlp-main.1095/}
}

@inproceedings{lee2025rescore,
  author    = {Lee, Dosung and Oh, Wonjun and Kim, Boyoung and Kim, Minyoung and Park, Joonsuk and Seo, Paul Hongsuck},
  title     = {{ReSCORE}: Label-free Iterative Retriever Training for Multi-hop Question Answering with Relevance-Consistency Supervision},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {341--359},
  doi       = {10.18653/v1/2025.acl-long.16},
  url       = {https://aclanthology.org/2025.acl-long.16/}
}

@misc{chacon2026fixedbudget,
  author        = {Chac{\'o}n Sartori, Camilo and Garc{\'i}a, Jos{\'e} H.},
  title         = {A Fixed-Budget, Cluster-Aware Standard for {LLM}-as-a-Judge Evaluation: A Multi-Hop {RAG} Stress Test},
  year          = {2026},
  eprint        = {2605.27789},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2605.27789}
}

% ---------- Flagged 'unresolved' in the survey's section 8 ----------

@inproceedings{chu2024beamaggr,
  author    = {Chu, Zheng and Chen, Jingchang and Chen, Qianglong and Wang, Haotian and Zhu, Kun and Du, Xiyuan and Yu, Weijiang and Liu, Ming and Qin, Bing},
  title     = {{BeamAggR}: Beam Aggregation Reasoning over Multi-source Knowledge for Multi-hop Question Answering},
  booktitle = {Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = aug,
  year      = {2024},
  address   = {Bangkok, Thailand},
  publisher = {Association for Computational Linguistics},
  pages     = {1229--1248},
  doi       = {10.18653/v1/2024.acl-long.67},
  url       = {https://aclanthology.org/2024.acl-long.67/}
}

@inproceedings{fang2025kirag,
  author    = {Fang, Jinyuan and Meng, Zaiqiao and MacDonald, Craig},
  title     = {{KiRAG}: Knowledge-Driven Iterative Retriever for Enhancing Retrieval-Augmented Generation},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {18969--18985},
  doi       = {10.18653/v1/2025.acl-long.929},
  url       = {https://aclanthology.org/2025.acl-long.929/}
}

@inproceedings{zhuang2024efficientrag,
  author    = {Zhuang, Ziyuan and Zhang, Zhiyang and Cheng, Sitao and Yang, Fangkai and Liu, Jia and Huang, Shujian and Lin, Qingwei and Rajmohan, Saravan and Zhang, Dongmei and Zhang, Qi},
  title     = {{EfficientRAG}: Efficient Retriever for Multi-Hop Question Answering},
  booktitle = {Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2024},
  address   = {Miami, Florida, USA},
  publisher = {Association for Computational Linguistics},
  pages     = {3392--3411},
  doi       = {10.18653/v1/2024.emnlp-main.199},
  url       = {https://aclanthology.org/2024.emnlp-main.199/}
}

@inproceedings{guan2026deeprag,
  author        = {Guan, Xinyan and Zeng, Jiali and Meng, Fandong and Xin, Chunlei and Lu, Yaojie and Lin, Hongyu and Han, Xianpei and Sun, Le and Zhou, Jie},
  title         = {{DeepRAG}: Thinking to Retrieve Step by Step for Large Language Models},
  booktitle     = {International Conference on Learning Representations},
  year          = {2026},
  url           = {https://proceedings.iclr.cc/paper_files/paper/2026/hash/bdff657cb9351656c025da8e1dc538a4-Abstract-Conference.html},
  eprint        = {2502.01142},
  archivePrefix = {arXiv}
}

@inproceedings{kim2026repair,
  author    = {Kim, Jongho and Kim, Jaeyoung and Kim, Jihyuk and Kim, Yu Jin and Hwang, Seung-won and Lee, Moontae},
  title     = {Adaptive Retrieval for Reasoning},
  booktitle = {Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2026},
  address   = {San Diego, California, United States},
  publisher = {Association for Computational Linguistics},
  pages     = {37366--37381},
  doi       = {10.18653/v1/2026.acl-long.1734},
  url       = {https://aclanthology.org/2026.acl-long.1734/}
}

% ---------- Named in the survey text with no reference ----------

@article{trivedi2022musique,
  author    = {Trivedi, Harsh and Balasubramanian, Niranjan and Khot, Tushar and Sabharwal, Ashish},
  title     = {{MuSiQue}: Multihop Questions via Single-hop Question Composition},
  journal   = {Transactions of the Association for Computational Linguistics},
  volume    = {10},
  year      = {2022},
  pages     = {539--554},
  publisher = {MIT Press},
  address   = {Cambridge, MA},
  doi       = {10.1162/tacl_a_00475},
  url       = {https://aclanthology.org/2022.tacl-1.31/}
}

@inproceedings{ding2025rowen,
  author    = {Ding, Hanxing and Pang, Liang and Wei, Zihao and Shen, Huawei and Cheng, Xueqi},
  title     = {Rowen: Adaptive Retrieval-Augmented Generation for Hallucination Mitigation in {LLMs}},
  booktitle = {Proceedings of the 2025 Annual International ACM SIGIR Conference on Research and Development in Information Retrieval in the Asia Pacific Region},
  series    = {SIGIR-AP 2025},
  year      = {2025},
  pages     = {12--21},
  publisher = {ACM},
  address   = {New York, NY, USA},
  isbn      = {979-8-4007-2218-9},
  doi       = {10.1145/3767695.3769500},
  url       = {https://doi.org/10.1145/3767695.3769500}
}

@inproceedings{li2025r3rag,
  author    = {Li, Yuan and Luo, Qi and Li, Xiaonan and Li, Bufan and Cheng, Qinyuan and Wang, Bo and Zheng, Yining and Wang, Yuxin and Yin, Zhangyue and Qiu, Xipeng},
  title     = {{R3-RAG}: Learning Step-by-Step Reasoning and Retrieval for {LLM}s via Reinforcement Learning},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2025},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {10491--10507},
  doi       = {10.18653/v1/2025.findings-emnlp.554},
  url       = {https://aclanthology.org/2025.findings-emnlp.554/}
}

@inproceedings{asai2020pathretriever,
  author    = {Asai, Akari and Hashimoto, Kazuma and Hajishirzi, Hannaneh and Socher, Richard and Xiong, Caiming},
  title     = {Learning to Retrieve Reasoning Paths over {Wikipedia} Graph for Question Answering},
  booktitle = {International Conference on Learning Representations},
  year      = {2020},
  url       = {https://openreview.net/forum?id=SJgVHkrYDH}
}

@inproceedings{sun2023rankgpt,
  author    = {Sun, Weiwei and Yan, Lingyong and Ma, Xinyu and Wang, Shuaiqiang and Ren, Pengjie and Chen, Zhumin and Yin, Dawei and Ren, Zhaochun},
  title     = {Is {ChatGPT} Good at Search? Investigating Large Language Models as Re-Ranking Agents},
  booktitle = {Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing},
  month     = dec,
  year      = {2023},
  address   = {Singapore},
  publisher = {Association for Computational Linguistics},
  pages     = {14918--14937},
  doi       = {10.18653/v1/2023.emnlp-main.923},
  url       = {https://aclanthology.org/2023.emnlp-main.923/}
}

@inproceedings{taguchi2025adaptivek,
  author    = {Taguchi, Chihiro and Maekawa, Seiji and Bhutani, Nikita},
  title     = {Efficient Context Selection for Long-Context {QA}: No Tuning, No Iteration, Just {Adaptive}{-}$k$},
  booktitle = {Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {20105--20130},
  doi       = {10.18653/v1/2025.emnlp-main.1017},
  url       = {https://aclanthology.org/2025.emnlp-main.1017/}
}

@inproceedings{petroni2021kilt,
  author    = {Petroni, Fabio and Piktus, Aleksandra and Fan, Angela and Lewis, Patrick and Yazdani, Majid and De Cao, Nicola and Thorne, James and Jernite, Yacine and Karpukhin, Vladimir and Maillard, Jean and Plachouras, Vassilis and Rockt{\"a}schel, Tim and Riedel, Sebastian},
  title     = {{KILT}: a Benchmark for Knowledge Intensive Language Tasks},
  booktitle = {Proceedings of the 2021 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies},
  month     = jun,
  year      = {2021},
  address   = {Online},
  publisher = {Association for Computational Linguistics},
  pages     = {2523--2544},
  doi       = {10.18653/v1/2021.naacl-main.200},
  url       = {https://aclanthology.org/2021.naacl-main.200/}
}

@misc{wang2022e5,
  author        = {Wang, Liang and Yang, Nan and Huang, Xiaolong and Jiao, Binxing and Yang, Linjun and Jiang, Daxin and Majumder, Rangan and Wei, Furu},
  title         = {Text Embeddings by Weakly-Supervised Contrastive Pre-training},
  year          = {2022},
  eprint        = {2212.03533},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2212.03533}
}

@article{izacard2022contriever,
  author  = {Izacard, Gautier and Caron, Mathilde and Hosseini, Lucas and Riedel, Sebastian and Bojanowski, Piotr and Joulin, Armand and Grave, Edouard},
  title   = {Unsupervised Dense Information Retrieval with Contrastive Learning},
  journal = {Transactions on Machine Learning Research},
  month   = aug,
  year    = {2022},
  url     = {https://openreview.net/forum?id=jKN1pXi7b0}
}

@inproceedings{santhanam2022colbertv2,
  author    = {Santhanam, Keshav and Khattab, Omar and Saad-Falcon, Jon and Potts, Christopher and Zaharia, Matei},
  title     = {{ColBERTv2}: Effective and Efficient Retrieval via Lightweight Late Interaction},
  booktitle = {Proceedings of the 2022 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies},
  month     = jul,
  year      = {2022},
  address   = {Seattle, United States},
  publisher = {Association for Computational Linguistics},
  pages     = {3715--3734},
  doi       = {10.18653/v1/2022.naacl-main.272},
  url       = {https://aclanthology.org/2022.naacl-main.272/}
}

@inproceedings{lee2025nvembed,
  author    = {Lee, Chankyu and Roy, Rajarshi and Xu, Mengyao and Raiman, Jonathan and Shoeybi, Mohammad and Catanzaro, Bryan and Ping, Wei},
  title     = {{NV-Embed}: Improved Techniques for Training {LLMs} as Generalist Embedding Models},
  booktitle = {International Conference on Learning Representations},
  year      = {2025},
  url       = {https://arxiv.org/abs/2405.17428}
}

@misc{qwenteam2024qwen25,
  author        = {{Qwen Team}},
  title         = {{Qwen2.5} Technical Report},
  year          = {2024},
  eprint        = {2412.15115},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2412.15115}
}

@misc{llamateam2024llama3herd,
  author        = {{Llama Team}},
  title         = {The {Llama} 3 Herd of Models},
  year          = {2024},
  eprint        = {2407.21783},
  archivePrefix = {arXiv},
  primaryClass  = {cs.AI},
  url           = {https://arxiv.org/abs/2407.21783}
}

@misc{meta2024llama33,
  author       = {{Meta}},
  title        = {{Llama-3.3-70B-Instruct}},
  year         = {2024},
  howpublished = {Hugging Face model card},
  url          = {https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct},
  note         = {Accessed 2026-09-30}
}

% ---------- Manuscript's own components (from the paper description) ----------

@inproceedings{chen2024bgem3,
  author    = {Chen, Jianlyu and Xiao, Shitao and Zhang, Peitian and Luo, Kun and Lian, Defu and Liu, Zheng},
  title     = {{M3-Embedding}: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation},
  booktitle = {Findings of the Association for Computational Linguistics: {ACL} 2024},
  month     = aug,
  year      = {2024},
  address   = {Bangkok, Thailand},
  publisher = {Association for Computational Linguistics},
  pages     = {2318--2335},
  doi       = {10.18653/v1/2024.findings-acl.137},
  url       = {https://aclanthology.org/2024.findings-acl.137/}
}

@misc{baai2024bgererankerv2m3,
  author       = {{BAAI}},
  title        = {{bge-reranker-v2-m3}},
  year         = {2024},
  howpublished = {Hugging Face model card},
  url          = {https://huggingface.co/BAAI/bge-reranker-v2-m3},
  note         = {Accessed 2026-09-30}
}

@misc{gemmateam2026gemma4,
  author        = {{Gemma Team}},
  title         = {{Gemma} 4 Technical Report},
  year          = {2026},
  eprint        = {2607.02770},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2607.02770}
}

@misc{qwenteam2025qwen3,
  author        = {{Qwen Team}},
  title         = {{Qwen3} Technical Report},
  year          = {2025},
  eprint        = {2505.09388},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CL},
  url           = {https://arxiv.org/abs/2505.09388}
}

@misc{ollama2026software,
  author       = {{Ollama}},
  title        = {Ollama},
  year         = {2026},
  howpublished = {Software; source code at https://github.com/ollama/ollama},
  url          = {https://ollama.com},
  note         = {Accessed 2026-09-30}
}

% ---------- Missing related work (section 4) ----------
@inproceedings{lee2025setr,
  author    = {Lee, Dahyun and Jo, Yongrae and Park, Haeju and Lee, Moontae},
  title     = {Shifting from Ranking to Set Selection for Retrieval Augmented Generation},
  booktitle = {Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2025},
  address   = {Vienna, Austria},
  publisher = {Association for Computational Linguistics},
  pages     = {17606--17619},
  doi       = {10.18653/v1/2025.acl-long.861},
  url       = {https://aclanthology.org/2025.acl-long.861/}
}
@inproceedings{jin2025longcontextrag,
  author    = {Jin, Bowen and Yoon, Jinsung and Han, Jiawei and Arik, Sercan O.},
  title     = {Long-Context {LLMs} Meet {RAG}: Overcoming Challenges for Long Inputs in {RAG}},
  booktitle = {International Conference on Learning Representations},
  year      = {2025},
  url       = {https://iclr.cc/virtual/2025/poster/28355}
}
@inproceedings{du2025contextlength,
  author    = {Du, Yufeng and Tian, Minyang and Ronanki, Srikanth and Rongali, Subendhu and Bodapati, Sravan Babu and Galstyan, Aram and Wells, Azton and Schwartz, Roy and Huerta, Eliu A and Peng, Hao},
  title     = {Context Length Alone Hurts {LLM} Performance Despite Perfect Retrieval},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2025},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {23281--23298},
  doi       = {10.18653/v1/2025.findings-emnlp.1264},
  url       = {https://aclanthology.org/2025.findings-emnlp.1264/}
}
@article{wen2025knowyourlimits,
  author    = {Wen, Bingbing and Yao, Jihan and Feng, Shangbin and Xu, Chenjun and Tsvetkov, Yulia and Howe, Bill and Wang, Lucy Lu},
  title     = {Know Your Limits: A Survey of Abstention in Large Language Models},
  journal   = {Transactions of the Association for Computational Linguistics},
  volume    = {13},
  year      = {2025},
  pages     = {529--556},
  publisher = {MIT Press},
  address   = {Cambridge, MA},
  doi       = {10.1162/tacl_a_00754},
  url       = {https://aclanthology.org/2025.tacl-1.26/}
}
@inproceedings{leung2026ragerrors,
  author    = {Leung, Kin Kwan and Belbahri, Mouloud and Sui, Yi and Labach, Alex and Zhang, Xueying and Rose, Stephen Anthony and Cresswell, Jesse C.},
  title     = {Classifying and Addressing the Diversity of Errors in Retrieval-Augmented Generation Systems},
  booktitle = {Proceedings of the 19th Conference of the European Chapter of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = mar,
  year      = {2026},
  address   = {Rabat, Morocco},
  publisher = {Association for Computational Linguistics},
  pages     = {3185--3207},
  doi       = {10.18653/v1/2026.eacl-long.147},
  url       = {https://aclanthology.org/2026.eacl-long.147/}
}
@inproceedings{li2026s2grag,
  author    = {Li, Minghan and Zou, Junjie and Lv, Xinxuan and Zhang, Chao and Zhou, Guodong},
  title     = {{S2G-RAG}: Structured Sufficiency and Gap Judging for Iterative Retrieval-Augmented {QA}},
  booktitle = {Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)},
  month     = jul,
  year      = {2026},
  address   = {San Diego, California, United States},
  publisher = {Association for Computational Linguistics},
  pages     = {25846--25862},
  doi       = {10.18653/v1/2026.acl-long.1185},
  url       = {https://aclanthology.org/2026.acl-long.1185/}
}
@inproceedings{song2025trustalign,
  author    = {Song, Maojia and Sim, Shang Hong and Bhardwaj, Rishabh and Chieu, Hai Leong and Majumder, Navonil and Poria, Soujanya},
  title     = {Measuring and Enhancing Trustworthiness of {LLMs} in {RAG} through Grounded Attributions and Learning to Refuse},
  booktitle = {International Conference on Learning Representations},
  year      = {2025},
  url       = {https://proceedings.iclr.cc/paper_files/paper/2025/hash/4c88827decab6c046b881a2c3a99c76f-Abstract-Conference.html}
}
@inproceedings{wang2025deepnote,
  author    = {Wang, Ruobing and Zhao, Qingfei and Yan, Yukun and Zha, Daren and Chen, Yuxuan and Yu, Shi and Liu, Zhenghao and Wang, Yixuan and Wang, Shuo and Han, Xu and Liu, Zhiyuan and Sun, Maosong},
  title     = {{DeepNote}: Note-Centric Deep Retrieval-Augmented Generation},
  booktitle = {Findings of the Association for Computational Linguistics: EMNLP 2025},
  month     = nov,
  year      = {2025},
  address   = {Suzhou, China},
  publisher = {Association for Computational Linguistics},
  pages     = {19688--19715},
  doi       = {10.18653/v1/2025.findings-emnlp.1073},
  url       = {https://aclanthology.org/2025.findings-emnlp.1073/}
}
@inproceedings{barnett2024sevenfailure,
  author    = {Barnett, Scott and Kurniawan, Stefanus and Thudumu, Srikanth and Brannelly, Zach and Abdelrazek, Mohamed},
  title     = {Seven Failure Points When Engineering a Retrieval Augmented Generation System},
  booktitle = {3rd International Conference on {AI} Engineering -- Software Engineering for {AI}},
  month     = apr,
  year      = {2024},
  address   = {Lisbon, Portugal},
  note      = {arXiv:2401.05856},
  url       = {https://arxiv.org/abs/2401.05856}
}
@inproceedings{sun2025dynamicrag,
  author    = {Sun, Jiashuo and Zhong, Xianrui and Zhou, Sizhe and Han, Jiawei},
  title     = {{DynamicRAG}: Leveraging Outputs of Large Language Model as Feedback for Dynamic Reranking in Retrieval-Augmented Generation},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {38},
  year      = {2025},
  url       = {https://neurips.cc/virtual/2025/poster/118330}
}
```

## 4. Missing related work worth adding
| Paper (authors, venue, year) | Why it matters here | Where to cite | URL |
|---|---|---|---|
| Lee, Jo, Park and Lee, "Shifting from Ranking to Set Selection for Retrieval Augmented Generation" (SetR), ACL 2025 | Closest uncited competitor: selects a complementary passage set from a fixed top-20 pool on the same three datasets, but with a fine-tuned selector run on every query. | Related work (set-wise / evidence-conditioned reranking); baseline to run. | https://aclanthology.org/2025.acl-long.861/ |
| Jin, Yoon, Han and Arik, "Long-Context LLMs Meet RAG: Overcoming Challenges for Long Inputs in RAG", ICLR 2025 | Shows answer quality rises and then falls as more passages are added, because of hard negatives. It is the published explanation the long-context diagnosis must be contrasted with, and it supports adding only two documents. | Discussion of the long-context result; justification of the +2 budget. | https://iclr.cc/virtual/2025/poster/28355 |
| Du et al., "Context Length Alone Hurts LLM Performance Despite Perfect Retrieval", Findings of EMNLP 2025 | Strongest counter-position to the 'pipeline artifact' diagnosis: claims input length alone degrades accuracy even when retrieval is perfect. | Discussion of the long-context result; threats to validity. | https://aclanthology.org/2025.findings-emnlp.1264/ |
| Wen et al., "Know Your Limits: A Survey of Abstention in Large Language Models", TACL 13, 2025 | The abstention survey a reviewer will expect NOT_FOUND to be positioned within; the survey cites only individual benchmarks. | Related work on abstention; motivation for the verbalized trigger. | https://aclanthology.org/2025.tacl-1.26 |
| Leung et al., "Classifying and Addressing the Diversity of Errors in Retrieval-Augmented Generation Systems", EACL 2026 | Its error taxonomy names the defect LER repairs (E7: 'Necessary chunks are reranked too low and not forwarded to generation') and lists no false-abstention type. The type definitions were read from arXiv v1 — recheck against the camera-ready. | Failure-decomposition section (evidence-side vs reader-side). | https://aclanthology.org/2026.eacl-long.147/ |
| Li et al., "S2G-RAG: Structured Sufficiency and Gap Judging for Iterative Retrieval-Augmented QA", ACL 2026 | A sufficiency judge writes gap items that drive new retrieval on HotpotQA and 2Wiki: the re-retrieval counterpart to LER's zero-retrieval repair. | Related work on corrective RAG; candidate baseline in the cost–accuracy table. | https://aclanthology.org/2026.acl-long.1185/ |
| Song et al., "Measuring and Enhancing Trustworthiness of LLMs in RAG through Grounded Attributions and Learning to Refuse" (Trust-Align), ICLR 2025 | Trains the reader to refuse correctly. It is the training-based alternative to a frozen reader plus evidence repair, and a source of refusal metrics. | Related work on refusal in RAG; evaluation section. | https://proceedings.iclr.cc/paper_files/paper/2025/hash/4c88827decab6c046b881a2c3a99c76f-Abstract-Conference.html |
| Wang et al., "DeepNote: Note-Centric Deep Retrieval-Augmented Generation", Findings of EMNLP 2025 | Note-driven iterative retrieval with new queries on the same three datasets; the iterative-refinement alternative to a single retrieval-free pass. | Related work on self-refining RAG; optional baseline. | https://aclanthology.org/2025.findings-emnlp.1073/ |
| Barnett et al., "Seven Failure Points When Engineering a Retrieval Augmented Generation System", 3rd International Conference on AI Engineering – Software Engineering for AI, 2024 | States the 'retrieved but cut' failure qualitatively (FP2 'Missed the Top Ranked Documents', FP3 'Not in Context'); LER measures how often it sits behind an abstention. | Introduction / motivation. | https://arxiv.org/html/2401.05856v1 |
| Sun, Zhong, Zhou and Han, "DynamicRAG: Leveraging Outputs of Large Language Model as Feedback for Dynamic Reranking in Retrieval-Augmented Generation", NeurIPS 2025 | A reranker trained on generator feedback to set the order and number of documents: the learned version of what LER does training-free from an abstention signal. | Related work on reranking with reader feedback (trained vs frozen). | https://neurips.cc/virtual/2025/poster/118330 |

## 5. Venue assessment
| Venue | Quartile / IF (year of data) | Scope fit for this paper | Recent similar paper(s) | First decision time | Notes |
|---|---|---|---|---|---|
| IEEE Transactions on Knowledge and Data Engineering (TKDE) | Q1. JIF 10.4 (2024 data, IEEE title list). 11.6 (2025 data) seen on an aggregator only. | Possible. Scope covers 'Artificial Intelligence techniques relating to knowledge and data management' and performance evaluation, but never names NLP, LLMs or QA. Reviewers may want more algorithmic novelty than a training-free pipeline. | None found. The only LLM paper retrieved is a survey (Hong et al., 'Next-Generation Database Interfaces: A Survey of LLM-based Text-to-SQL', 2025). Journal contents were unreadable, so this is a tooling gap, not proof of absence. | Not verified (no official figure retrievable). | Hybrid: no fee on the subscription route; optional OA US$2,800. 12 two-column pages including references, US$220 per extra page. arXiv allowed. Most defensible IEEE target. |
| IEEE Transactions on Audio, Speech and Language Processing (TASLPRO; until 2024 'IEEE/ACM TASLP') | Q1 (Acoustics). JIF 5.1 (2024 data, IEEE title list); 2025-data value not found. | Possible. Scope wording is signal-centred, but the journal publishes text-only NLP and QA and has NLP reviewers. JIF is well below a 'top-10' bar. | 'Operation-Augmented Numerical Reasoning for Question Answering' (Zhou et al., vol. 32, 2024); 'An LLM-Empowered Graph-Structured Collaborative Inference Framework for Logical Reading Comprehension' (Zhao et al., 2026). No RAG or reranking paper found. | Not verified. | Hybrid; optional OA US$2,800. 13 pages at submission, 16 maximum; US$220 per page beyond the 10th. arXiv allowed. Rename confirmed via ISSN record (2998-4173, from vol. 33, 2025). |
| IEEE Transactions on Neural Networks and Learning Systems (TNNLS) | Q1. JIF 9.7 (2025 data, IEEE rankings page); 8.9 (2024 data). | Poor fit — exclude. Scope is 'theory, design, and applications of neural networks and related learning systems'; this paper trains nothing and proposes no learning method. | None found. | Not verified. | Hybrid; optional OA US$2,800. Page limit and overlength charges not retrieved. |
| IEEE Transactions on Artificial Intelligence (TAI) | No JIF and no JCR quartile (IEEE title list shows N/A). Scimago Q1. One aggregator claims 6.07, which conflicts with IEEE's own list. | Topic fits, but it fails the JIF / Q1 requirement — exclude unless a Scopus Q1 is acceptable. | 'TrumorGPT: Graph-Based Retrieval-Augmented Large Language Model for Fact-Checking' (Hang, Yu and Tan, vol. 6, 2025). | Not verified. | Hybrid; optional OA US$2,800. Page limit not retrieved. |
| ACM Transactions on Information Systems (TOIS) | Q1, rank 10 of 258 in Computer Science–Information Systems; JIF 9.1 (2024 data, ACM press release). 11.2 (2025 data) seen on an aggregator only. | Good fit. Core IR journal; re-ranking a retrieved pool is an IR contribution and RAG papers appear regularly. Open question: whether a training-free method clears its novelty bar. | 'TeaRAG: A Token-Efficient Agentic Retrieval-Augmented Generation Framework' (Zhang et al., 2026, doi 10.1145/3818621); 'CRUD-RAG: A Comprehensive Chinese Benchmark for Retrieval-Augmented Generation of Large Language Models' (Lyu et al., 2025, doi 10.1145/3701228). | Not retrieved (ACM sites refused every request). | ACM journals became fully open access in 2026, so an APC applies unless the institution is in ACM Open; the official amount was not retrieved. Current length rules not retrieved (2015 legacy page: typically 25–30 pages; at least 50% new material for conference extensions). |
| Information Processing & Management (IP&M) | JIF 8.1 (2025 data, journal page); CiteScore 16.8; Scimago Q1. JCR category rank not retrieved. | Good fit. Publishes many RAG papers, including a purely diagnostic one. | 'Defining the problem: The impact of OCR quality on retrieval-augmented generation performance and strategies for improvement' (Song, 2026, doi 10.1016/j.ipm.2025.104368); 'INKER: Adaptive dynamic retrieval augmented generation with internal-external knowledge integration' (Zhou et al., 2026, doi 10.1016/j.ipm.2025.104534). | 2 days (median, includes desk rejections); 61 days to a post-review decision; 145 days to acceptance. | Hybrid: no fee; optional OA US$3,350. No length limit stated. Double-anonymized, and the guide says submissions 'should not be published as a preprint before a final decision has been made' — the GitHub package must be anonymized and arXiv posting waits. |
| Knowledge-Based Systems (KBS) | JIF 8.0 (2025 data, journal page); JCR Q1, 34 of 210 in Computer Science–AI (aggregator, year unstated); CiteScore 13.7. | Good fit. Has published LLM-RAG multi-hop QA papers on the same benchmark family; leans toward new frameworks rather than diagnosis. | 'TreeQA: Enhanced LLM-RAG with logic tree reasoning for reliable and interpretable multi-hop question answering' (Zhang et al., 2025, doi 10.1016/j.knosys.2025.114526); 'Different paths to the same destination: Diversifying LLMs generation for multi-hop open-domain question answering' (Li et al., 2025, doi 10.1016/j.knosys.2024.112789). | 3 days; 56 days to a post-review decision; 158 days to acceptance. | Hybrid: no fee; optional OA US$3,240. 'Preferably no more than 20 double line spaced manuscript pages'. Single-anonymized; preprints allowed. |
| Artificial Intelligence (AIJ) | JIF 4.7 (2025 data, journal page); Scimago Q1; JCR quartile not retrieved. | Poor fit — exclude. Demands novel AI methods with 'completeness and maturity'; a title search of its articles since 2024 found no RAG or open-domain QA paper. | None found. | 6 days; 172 days to a post-review decision; 389 days to acceptance. | Hybrid; optional OA US$3,650. Slowest venue here. |
| Information Fusion | JIF 17.4 (2025 data, journal page); CiteScore 26.7. Quartile and rank not retrieved. | Possible only with reframing. Scope is multi-source fusion, and its RAG papers are framed that way; LER is a single-source re-rank. | 'Exploring knowledge poisoning attacks to retrieval-augmented generation' (Zhao et al., 2026, doi 10.1016/j.inffus.2025.103900); 'Fine-grained knowledge fusion for retrieval-augmented medical visual question answering' (Liang et al., 2025, doi 10.1016/j.inffus.2025.103059). | Not published by the journal. | Hybrid; optional OA US$4,130. 10–35 pages and at most 50 references. |
| Expert Systems with Applications (ESWA) | JIF 9.4 (2025 data, journal page); CiteScore 17.0. Quartile and rank not retrieved. | Possible (safe backup). Clearly in scope; a very high-volume generalist journal. | 'Retrieval is NOT always needed: Exploring the timing of retrieval in dynamic retrieval-augmented generation' (Liu et al., 2026, doi 10.1016/j.eswa.2026.133921); 'Consistency-driven evidence reconstruction for retrieval-augmented generation' (Shao et al., 2026, doi 10.1016/j.eswa.2026.133704). | 5 days; 62 days to a post-review decision; 147 days to acceptance. | Hybrid: no fee; optional OA US$3,630. No length limit stated. Double-anonymized; preprints allowed. |
| Transactions of the ACL (TACL) | Current JIF and quartile not retrieved (the MIT Press page still shows 4.2 for 2023). | Good fit in style: it publishes careful empirical dissections of RAG pipelines. Whether it meets a JIF-based 'top-10 Q1' rule is unverified. | 'Dissecting GraphRAG: A Modular Analysis of Knowledge Structuring for Factoid Question Answering' (Nishida et al., 2026, doi 10.1162/tacl.a.615); 'Toward Robust RALMs: Revealing the Impact of Imperfect Retrieval on Retrieval-Augmented Language Models' (Park et al., 2024, doi 10.1162/tacl_a_00724). | Target of 3 weeks for initial reviews; a July 2026 notice warns of delays. No measured statistic. | Fully open access, no fees. Direct submission on the 1st of each month; 10 pages plus appendices; double-blind; arXiv allowed if disclosed. A paper reviewed through ARR is ineligible for 9 months, so TACL must come before any ACL-family conference. |

IEEE note: no IEEE Transactions is a clean fit for a training-free empirical RAG paper. TNNLS is a poor fit (no learning contribution) and TAI has no impact factor. TASLPRO is in scope for NLP but its JIF is 5.1. TKDE is the only defensible IEEE target, as a "possible" rather than a good fit.

Also checked and excluded: IEEE TPAMI (JIF 20.4, 2025 data; vision and ML-methodology flagship), IEEE Transactions on Big Data (JIF 5.7, 2024 data; requires big data as the main focus), Computational Linguistics (no RAG systems papers found), JAIR (JIF 4.0 on an aggregator; free, but below the bar), Neurocomputing (JIF 6.7; publishes RAG papers but offers nothing over KBS or ESWA), TMLR (no JCR impact factor).

## 6. Recommendation
Primary: ACM Transactions on Information Systems (TOIS) — It is the only venue here that meets the "top-10 Q1" bar on a verified figure (rank 10 of 258, JIF 9.1 on 2024 data) and is a natural home for re-ranking an already-retrieved pool, with RAG papers published there in 2025–2026. Before committing, confirm the open-access fee (ACM went fully open access in 2026; the amount and your institution's ACM Open status were not retrievable) and frame LER as a principled IR method with the diagnosis as its motivation.
Backup: Information Processing & Management — It has published a purely diagnostic RAG paper, charges nothing on the subscription route and reports about two months to a post-review decision (JIF 8.1 on 2025 data). Its double-anonymized review and no-preprint-before-decision rule mean the GitHub package must be anonymized and arXiv must wait; if that is unacceptable use Knowledge-Based Systems instead (JIF 8.0, single-anonymized, preprints allowed), and if an IEEE venue is mandatory use TKDE.
Conference fallback worth considering: SIGIR 2027 (paper deadline 21 Jan 2027) or ACL 2027 through ARR (4 Jan 2027); WWW 2027 (25 Oct 2026) is the nearest open A* deadline, and any ARR review closes TACL for 9 months.

## 7. Caveats
- **Search budget ran out.** The session's web-search allowance (200 calls) was exhausted partway through. After that, records were checked by direct page fetches only. "No published venue found" for the 38 arXiv-only entries therefore rests on arXiv, Hugging Face, alphaXiv and papers.cool pages, not on DBLP or OpenReview searches. Recheck before camera-ready: CRAG, SR-RAG, Pre-Route, PRISM, R1-Searcher, STEC, E5, Hop Skip and Overthink.
- **Sources that could not be read:** IEEE Xplore, the ACM Digital Library, OpenReview forum pages, DBLP and Semantic Scholar; Crossref was rate-limited. Consequences: pages and DOIs for STRIDE, FE2H, Rowen and FlashRAG come from Crossref rather than the publisher page; ReSearch and CoRAG omit pages because sources disagree or could not be re-read; FrugalGPT's OpenReview URL is left out; the proceedings title, pages and DOI of "Seven Failure Points" (§4) were not retrieved.
- **Pages were read through a summarizing fetch tool.** Table values and quotations should be re-read in the PDF before being quoted verbatim. After the first pass I re-fetched 23 records myself (including REPAIR, Probing-RAG, TARG, Weakest Link, R1-Searcher, Adaptive-RAG Table 2, Sufficient Context Figure 1, 2Wiki construction, ICR Table 3, IndexRAG Table 5, HippoRAG, Gemma 4, BCEA); all were consistent with the table above.
- **Independent BibTeX audit.** A separate pass re-checked 111 of the 117 entries field by field against publisher or arXiv pages. 97 matched outright. Two real errors were found and fixed (BCEA's author list and title; an author initial in "Long-Context LLMs Meet RAG"), and three entries gained fields (FE2H booktitle and pages, Rowen pages, AbstentionBench DOI). Four could not be fully re-checked: STRIDE (Crossref rate-limited), the last two author spellings of Hop, Skip, and Overthink, the month of Contriever, and the proceedings title of "Seven Failure Points". The six entries not audited are web pages, model cards and software.
- **Sufficient Context percentages.** MuSiQue = 44.6% sufficient is confirmed by the Figure 1 caption (55.4% insufficient). HotpotQA = 46.2% was read from figure graphics only; confirm it by eye.
- **Possible venue upgrades, not confirmed:** DualView (its own ACM block names CIKM '26), SEAL-RAG (README points to an IEEE SDS 2026 paper with a different title), Know Before You Fetch (README says WSDM 2027), Is Escalation Worth It? (ICML 2026 workshop poster). All four are cited as arXiv preprints here.
- **Author-name conflicts.** Where the paper's own byline and the publisher's metadata disagree, the BibTeX follows the paper: "Jong C. Park" (Adaptive-RAG; the Anthology has "Jong Park"), "Frank F. Xu" (FLARE), "Jeff Z. Pan" (ReSearch), "Avirup Sil" (Self-RAG; the ICLR page has "Avi Sil"), "Yong Liu" (Beam Retrieval; the Anthology inverts it). MDR follows the arXiv listing; the ICLR camera-ready prints "Srinivasan Iyer" and "William Wang". Still open: the last two author spellings of Hop, Skip, and Overthink (arXiv metadata "Balasubramanian, Srinivasan" vs a different reading of the paper HTML — check the PDF), and the family-name split of Bernal Jiménez Gutiérrez (HippoRAG, HippoRAG 2, ICR). The MuSiQue title drops the leading "♫" glyph the Anthology prints.
- **Weight of non-peer-reviewed sources.** AdaGATE, which the survey treats as one of the two nearest prior works, states it is a course project. BridgeRAG, Regime-Conditional Retrieval and Per-Query Gating are single-author preprints by the same author; Dissecting Agentic RAG, GRAB-RAG, AAR, Attribution–Compression Frontier and Is Escalation Worth It? are also single-author preprints.
- **Venue data gaps.** Time to first decision could not be verified for any IEEE journal or for TOIS. The 2025-data JIFs for TKDE (11.6) and TOIS (11.2) come from an aggregator only. TACL's current JIF is unverified. JCR quartile or rank was not retrieved for IP&M, AIJ, Information Fusion or ESWA. No empirical RAG paper could be retrieved from TKDE or TNNLS because their contents pages were unreadable. CORE ranks for the conferences come from the ccfddl data files, because the CORE portal would not load.
- **bge-reranker-v2-m3.** Its model card also asks for arXiv 2312.15503 ("Making Large Language Models A Better Foundation For Dense Retrieval"); I did not verify that record, so no BibTeX is supplied for it.
- **Not checked (out of scope).** The survey's "own artifacts" are local file paths and cannot be verified or resolved by a reader. The survey's own numbers and naming (Anchored Recovery Cascade, macro F1 0.533 → 0.660 on 300 questions, a "~9B" reader) differ from the paper description in the skill (LER, 0.497 → 0.614 on 4,500 questions, a "~8B" reader); the two need reconciling.
- **Related work cap.** Six further verified candidates were left out of §4 to keep it at ten: LaRA (ICML 2025), OP-RAG "In Defense of RAG in the Era of Long-Context Language Models" (arXiv 2409.01666), Divide-Then-Align (ACL 2025), UAEval4RAG "Unanswerability Evaluation for Retrieval Augmented Generation" (ACL 2025), "Evidence Interfaces Shape How Retrieval-Augmented Readers Use Support" (arXiv 2607.17108) and "Drowning in Documents" (ReNeuIR workshop at SIGIR 2025).
