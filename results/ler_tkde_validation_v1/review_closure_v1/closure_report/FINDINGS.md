# LER analysis-only closure report

19 October 2026. Existing records only: no inference was run, no model trained, nothing in the manuscript changed.
Tables: `1_matched_selection_levels.csv`, `1_matched_selection_contrasts.csv`, `2_execution_stability.csv`,
`3_evidence_selection.csv`, `4_resources.csv`, `5_provenance.csv`; source paths and timing definitions in
`sources.json`. Scores use the frozen project scorer; intervals are the campaign's paired stratified bootstrap
(20,000 replicates, seed 20261002), re-implemented bit-exactly. Per-dataset intervals are exploratory.

## 1. Matched selection: LER versus Append two and Title only

Each execution is reported on its own. End-to-end dataset-macro F1 / EM over 1,500 questions (non-triggers keep
the recorded backbone answer).

| Execution | LER | Append two | Title only | Other |
|---|---|---|---|---|
| Cohort 1, ablation execution (17 arms, 5 Oct) | 0.6224 / 0.5173 | 0.5822 / 0.4820 | 0.6123 / 0.5080 | — |
| Cohort 1, control execution (8 Oct) | 0.6249 / 0.5193 | 0.5796 / 0.4800 | not run | Append four (8 total) 0.6103 / 0.5087 |
| Cohort 2, blocks 1 / 2 / 3 (16 Oct) | 0.6159 / 0.6188 / 0.6173 | 0.5715 / 0.5688 / 0.5672 | 0.6080 / 0.6016 / 0.6034 | — |
| Cohort 3, blocks 1 / 2 / 3 (16–17 Oct) | 0.6397 / 0.6393 / 0.6381 | 0.5835 / 0.5862 / 0.5894 | 0.6175 / 0.6196 / 0.6156 | — |

Paired differences, LER minus control, end-to-end macro F1 [95% interval] (EM in the CSV):

| Execution | LER − Append two | LER − Title only |
|---|---|---|
| Cohort 1, ablation execution | +0.0402 [+0.0286, +0.0522] | +0.0102 [+0.0007, +0.0197] |
| Cohort 1, control execution | +0.0453 [+0.0338, +0.0572] | — (LER − Append four: +0.0145 [+0.0042, +0.0250]) |
| Cohort 2, block-averaged (3 blocks) | +0.0482 [+0.0364, +0.0602] | +0.0130 [+0.0053, +0.0209] |
| Cohort 3, block-averaged (3 blocks) | +0.0527 [+0.0404, +0.0653] | +0.0215 [+0.0132, +0.0303] |

By dataset (exploratory), LER − Append two: HotpotQA +0.0176 / +0.0206 / +0.0177 / +0.0097 (cohort-1 ablation,
cohort-1 control, cohort 2, cohort 3; the cohort-3 interval includes zero); 2WikiMultihopQA +0.0684 / +0.0767 /
+0.1108 / +0.1316 (all intervals exclude zero); MuSiQue +0.0346 / +0.0386 / +0.0160 / +0.0167 (cohort-1 intervals
exclude zero; cohorts 2 and 3 include it). LER − Title only by dataset: every cohort-1 interval includes zero;
in cohorts 2 and 3 only MuSiQue (+0.0196, +0.0315) and cohort-3 2Wiki (+0.0250) exclude zero. Full rows with
EM are in `1_matched_selection_contrasts.csv`.

**Reading.** LER exceeds Append two in all four executions and in 2Wiki everywhere. The gain over Title only is
smaller and, at the dataset level, mostly within sampling uncertainty.

## 2. Execution stability (confirmation blocks)

| Cohort | Contrast | Block estimates | Range | Direction consistent | Blocks with own 95% CI > 0 | Block-averaged (question bootstrap) | Bonferroni 97.5% |
|---|---|---|---|---|---|---|---|
| 2 | LER − Append two | +0.0444, +0.0500, +0.0501 | 0.0057 | yes | 3 / 3 | +0.0482 [+0.0364, +0.0602] | [+0.0347, +0.0621] |
| 2 | LER − Title only | +0.0079, +0.0172, +0.0139 | 0.0093 | yes | 2 / 3 | +0.0130 [+0.0053, +0.0209] | [+0.0042, +0.0220] |
| 3 | LER − Append two | +0.0561, +0.0532, +0.0487 | 0.0074 | yes | 3 / 3 | +0.0527 [+0.0404, +0.0653] | [+0.0385, +0.0670] |
| 3 | LER − Title only | +0.0222, +0.0198, +0.0225 | 0.0027 | yes | 3 / 3 | +0.0215 [+0.0132, +0.0303] | [+0.0121, +0.0315] |

- Block columns measure execution variation (repeated executions of the same questions; blocks are not
  independent samples). The bootstrap columns measure question-sampling uncertainty on block-averaged
  per-question scores. The two are kept separate throughout.
- Cohort 1 has two separate executions of LER − Append two: +0.0402 (5 Oct) and +0.0453 (8 Oct), both with
  intervals above zero. They differ by 0.005, in line with the block ranges above.
- Reference for serving variation: the same LER configuration executed twice gave different final answers on
  46 / 496 (cohort 2) and 31 / 473 (cohort 1) triggers, with macro F1 0.6189 vs 0.6170 and 0.6219 vs 0.6224
  (`AV6/post_queue/rerun_variability.json`).

## 3. Evidence-selection diagnosis

Classes are passage-level over triggers: A = every gold passage already in E0; B = some gold passage missing
from E0 but present in the pool. Denominators: cohort 1 139 A / 334 B (473); cohort 2 145 A / 351 B (496);
cohort 3 122 A / 371 B (493). "Complete" = after the arm's addition, every gold group is present.

Class B (the class where selection can matter):

| Execution | Policy | Answered / B | Benchmark-exact / B | Support complete / B |
|---|---|---|---|---|
| Cohort 1, ablation execution | LER | 146 / 334 | 120 / 334 | 190 / 334 |
| | Append two | 89 / 334 | 70 / 334 | 111 / 334 |
| | Title only | 131 / 334 | 104 / 334 | 159 / 334 |
| Cohort 1, control execution | LER | 155 / 334 | 124 / 334 | 190 / 334 |
| | Append two | 89 / 334 | 67 / 334 | 111 / 334 |
| | Append four (8 total) | 137 / 334 | 108 / 334 | 189 / 334 |
| Cohort 2, blocks 1–3 | LER | 169–171 / 351 | 136–141 / 351 | 214 / 351 |
| | Append two | 96–99 / 351 | 72–76 / 351 | 112 / 351 |
| | Title only | 142–147 / 351 | 118–127 / 351 | 187 / 351 |
| Cohort 3, blocks 1–3 | LER | 193–196 / 371 | 152–154 / 371 | 242 / 371 |
| | Append two | 104–107 / 371 | 77–84 / 371 | 120 / 371 |
| | Title only | 155–158 / 371 | 125–129 / 371 | 186 / 371 |
| Main evaluation (2 Oct), cohorts 1 / 2 / 3 | LER | 146 / 174 / 195 | 120 / 141 / 152 | 190 / 214 / 242 |
| | Whole-pool re-read | 186 / 205 / 216 | 141 / 164 / 176 | 334 / 351 / 371 (all, by construction) |

Class A (nothing missing; support complete for every policy): answered / exact, cohort 1: LER 48 / 30
(ablation), 48 / 29 (control); Append two 42 / 27, 39 / 27; Title only 47 / 32; Append four 47 / 29; main
evaluation LER 46 / 32, whole pool 44 / 25. Cohort 2 (145): LER 47–53 / 25–27; Append two 44–48 / 20–23;
Title only 46–49 / 25–27. Cohort 3 (122): LER 40–45 / 24–26; Append two 38–46 / 21–27; Title only 40–44 /
23–25. Full rows in `3_evidence_selection.csv`.

**Reading.** Selection completeness is deterministic for a given ranking (LER completes 190 / 214 / 242 class-B
triggers in every execution of a cohort). LER completes more than Title only, which completes more than
Append two; Append four reaches LER's completion (189 vs 190) but answers fewer exactly (108 vs 124).
Whole-pool re-reading completes every class-B trigger and answers the most.

## 4. Resource accounting

Definitions (`sources.json`): request latency = sum of client-side wall times of `/api/chat` calls, excluding
cross-encoder time; cross-encoder seconds are recorded per row for the backbone, the main-evaluation LER arm, the
uniform runs and the matched baselines; the published "Lat." columns are request latency + cross-encoder seconds.
In the arms executions (ablation, control, confirmation) cross-encoder seconds were **not recorded per arm**; only
each arm's wall time including selection is recorded, so "latency including reranking" is marked MISSING there.

Main evaluation (per cohort 1 / 2 / 3; repair stage over 473 / 496 / 493 triggers):

| Policy | Prompt tokens | Completion tokens | Generations | CE pairs | CE seconds | Request latency (s) | Incl. reranking (s) |
|---|---|---|---|---|---|---|---|
| Backbone, all 1,500 questions | 1,515,010 / 1,520,195 / 1,524,914 | 1,067,639 / 1,081,716 / 1,069,975 | 1,986 / 1,989 / 2,006 | 19,968 / 19,961 / 19,984 | 260.6 / 258.0 / 261.3 | 9,946.1 / 9,904.3 / 9,842.4 | 10,206.7 / 10,162.3 / 10,103.8 |
| LER repair | 772,352 / 789,335 / 771,372 | 541,425 / 559,091 / 548,010 | 768 / 777 / 767 | 5,276 / 5,225 / 5,424 | 108.4 / 107.6 / 111.4 | 5,036.2 / 5,032.7 / 5,050.5 | 5,144.6 / 5,140.3 / 5,161.9 |
| Whole-pool repair | 1,570,958 / 1,560,392 / 1,590,006 | 575,533 / 601,375 / 587,596 | 727 / 754 / 739 | 0 | 0 | 5,568.9 / 5,634.2 / 5,655.5 | same |

Confirmation blocks (repair stage; per-block totals, see CSV): LER prompt 763,840–794,965, completion
541,342–568,145, generations 761–782, CE pairs 5,225 (cohort 2) / 5,424 (cohort 3), request latency
4,587–4,969 s; Append two prompt 868,375–886,607, completion 592,627–608,288, generations 842–852, CE 0, request
latency 4,944–5,312 s; Title only prompt 808,685–824,280, completion 558,113–581,491, generations 792–809, CE 0,
request latency 4,707–5,069 s. Cohort-1 executions follow the same ordering.

Matched baselines (300 questions): IRCoT 790,357 / 586,529 tokens, 1,139 generations, 11,719 CE pairs
(148.7 s), 5,001.4 s requests, 5,150.1 s incl. reranking; Adaptive-RAG-style 618,433 / 572,660, 1,162, 9,079
(112.9 s), 4,789.6 s, 4,902.4 s; Search-o1 2,100,610 / 248,138, 1,594, 8,728 (107.7 s), 2,418.8 s, 2,526.5 s;
THOR 6,462,276 / 5,524,700, 9,305, 84,619 (548.1 s), 45,554.6 s, 46,102.7 s. Uniform context runs (300
questions): top-4 / 6 / 8 shipped prompt 288,044 / 379,443 / 430,197 tokens, generations 386 / 380 / 358, CE
3,999 each (49.4–49.7 s); top-8 and top-16 unconstrained 528,023 and 714,584 prompt tokens; whole pool 758,598
with no reranking.

## 5. Provenance

| Component | Trained on benchmark data? | Used in the current pipeline? | Overlap with the 4,500 test questions |
|---|---|---|---|
| Learned support-unit extractor, deployed version (`recover_su_flan_t5_large_qwen30b_train1000_v3`, sha256 `7df13e2a…`, FLAN-T5-large, fp32) | Yes: 2,696 questions from the benchmarks' train splits (898 / 900 / 898) with Qwen3-30B-labelled targets, 300 dev | **No.** The LER-v2.0 runners build `HeuristicSupportUnitExtractor`; the learned-completion path is disabled by default (`RECOVER_LEARNED_SU_COMPLETION`, unset) and is not imported by any LER-v2.0 runner, reader or extractor | 0 of 4,500 (verified by id) |
| Earlier extractor checkpoints (`..._base_debug` sha256 `2ff8d5b6…`, `..._base_qwen30b_pilot_v3` `ea751f2a…`, `..._pilot_v3_object` `4fe7c68d…`) | The project's exposure provenance states that an extractor's training data was carved from the benchmark dev sets (`raw_splits`: HotpotQA 4,443 / 1,481 / 1,481; 2Wiki 7,545 / 2,515 / 2,516; MuSiQue 1,450 / 483 / 484) | No (as above) | **The dev-set carve overlaps the test cohorts:** its train split contains 911 HotpotQA, 914 2Wiki and 912 MuSiQue of the 1,500 test questions per dataset; its dev split 323 / 288 / 282; its test split 266 / 298 / 306 |
| BAAI/bge-reranker-v2-m3 cross-encoder (sha256 `d9e3e081…`, float32) | Vendor fine-tuning on bge-m3-data (lists HotpotQA, NQ, TriviaQA, SQuAD, MS MARCO, among others), Quora and FEVER train data | **Yes**: backbone top-4 ranking, LER's conditioned ranking, and the search tool of every matched baseline; never fine-tuned here | Not recoverable from local records |
| BAAI/bge-m3 dense retriever (sha256 `993b2248…`) | Same vendor data | Only the corrected open-domain study (AV4); not loaded in the closed-pool pipeline; historical runs loaded it without its tokenizer | Not recoverable |
| gemma4:latest (GGUF blob `4c27e0f5…`, Q4_K_M, 7,996,157,674 parameters; manifest digest `c6eb396d…` pinned by every run) | Vendor | Yes (primary reader) | Not recoverable (vendor data) |
| qwen3:30b (GGUF blob `58574f2e…`, Q4_K_M; manifest digest `ad815644…`) | Vendor | Second reader and judge only | Not recoverable |

The exposure registry (`exposure_cascade/PROVENANCE.md`) records that the test cohorts are disjoint from every
question used to develop, tune or evaluate the proposed method (0 of 4,500 test ids in the exposure lists), and
not disjoint from the dev-set carve used to train the prior system's extractor, which the pipeline does not use.
That is the statement the records support.

## Missing information (not estimated)
1. Cross-encoder seconds per arm in the arms executions (ablation, control, confirmation): not recorded; only arm
   wall time including selection exists. Published latencies for these executions are request sums.
2. Overlap between the cross-encoder's (and BGE-M3's) vendor training data and the test questions: the training
   archive is not on the server, and the documentation does not say which HotpotQA split was used or whether
   2Wiki or MuSiQue questions were included.
3. Which extractor checkpoint was trained on the dev-set carve: linked by name (`_debug` files and checkpoint)
   and by the provenance note; the training script's `--train/--dev` paths are not stored in the checkpoints.
4. GPU model, driver and library versions of the historical executions were not archived (current values are
   recorded as such in `run_environment.json`).
5. The cohort-1 control execution has no Title-only arm; its LER − Title only contrast exists only in the
   ablation execution.

## Source files
`FULL_V2/ablations_c101/repair.jsonl`; `review_closure_v1/conditional_top8/repair.jsonl`;
`review_closure_v1/confirm/cohort10{2,3}/block{1,2,3}/repair.jsonl`; `AV2_AV3/cohort10{1,2,3}/{backbone,repair}.jsonl`;
`FULL_V2/context/*/backbone.jsonl`, `FULL_V2/context/ler_on_top4_*/repair.jsonl`; `FULL_V2/e4/*/baseline_rows.jsonl`;
`AV6/post_queue/rerun_variability.json`; `reports/recover_untouched_test_v1/exposure_cascade/`;
`reports/RECOVER_EXACT_REPRO_20260818_075224/04_DATA/learned_su/raw_splits/`;
`data/learned_su/teacher_audit/qwen3_30b_train1000_v3_split/`; `models/hf/*`, `models/recover_su_*`,
`/home/jovyan/.ollama/models/`. Full list with paths in `sources.json`.
