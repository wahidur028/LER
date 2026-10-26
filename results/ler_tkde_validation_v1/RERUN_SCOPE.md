# Rerun scope (decided before inference; 2026-10-02)

Decisions follow the plan's reuse table and are made on **input validity and configuration
compatibility**, never on whether an old answer was right. Evidence: `AV1/av1_counts.json`,
`AV1/e0_check_cohort101/e0_check_summary.json`, `AV1/av1_open_domain.json`.

## Findings that force reruns

| Finding (verified from data) | Consequence |
|---|---|
| Backbone `_dedup` keys on lower-cased title: 1,328 passages in 440 trigger pools never scored | Backbone selection must be rerun with passage identity |
| Corrected backbone E0 = historical E0 on **1,214/1,214** unique-title questions (cohort 101), differs on 153-158 of 286 duplicate-title questions | Rerun the whole coherent block (backbone + repair); the 1,214 identical-input questions measure serving noise |
| 319/1,517 triggers rebuilt incumbents by title with a different rule than the backbone | Historical LER inputs deviate from the declared method on these triggers |
| Identical-config cohort-102 runs: identical inputs, 53/529 answers differ | Never mix responses across runs; paired arms run together, order balanced |
| Open domain: pool = BM25 top-P on 1,500/1,500 questions at P=20 and P=50; 1,658 distinct MuSiQue passages dropped; 212/500 MuSiQue questions lost a gold passage at corpus construction | AV4 rerun with passage-preserving corpus and the documented hybrid fusion |
| Judge and annotation inputs built from a global title->text map: judge saw a different passage on 31/184, items on 31/141 | AV5 rebuilt from logged reader inputs; historical judge kept as historical only |

## Block-by-block decision

| Block | Treatment | Reason |
|---|---|---|
| Cohorts 101-103, historical backbone + LER-v1 + 16 ablations | **RETAIN as historical, RESCORED** (AV0) | Valid records of the historical code; reproduced to 4 d.p.; labelled LER-v1, never presented as LER-v2 results |
| Cohort 101: backbone + LER_MATCHED + POOL_MATCHED | **RERUN under LER-v2** | AV2 reference population and AV3 comparison |
| Cohorts 102, 103: same three arms | **RERUN under LER-v2, after 101, configuration unchanged** | Needed to keep a three-cohort claim; also replicates AV3 |
| 16 historical ablation arms | **RETAIN as historical** | Not repeated (plan section 16); mechanism contrasts re-derived on LER-v2 rows where possible |
| Second reader (qwen3:30b, cohort 103) | **RETAIN as historical, label it** | Re-running is ~10 h for a transfer claim; claim narrowed to "historical LER-v1" unless re-run later |
| Matched IRCoT / Adaptive-RAG (300 q) | **RETAIN as historical** | Their own code paths do not use the title-keyed repair; label backbone dedup caveat |
| E1/E9-E12 context and cost studies | **RETAIN as historical** | Not affected by repair identity; title dedup affects only duplicate-title pools in the whole-pool arm (caveat) |
| Open domain P=20, P=50 | **RERUN (AV4)** with passage-preserving corpus + documented alpha=0.5 min-max hybrid fusion | Historical pools were BM25-only and the corpus dropped gold |
| E5 judge | **HISTORICAL only**; not rerun unless its result stays a paper claim | Inputs were wrong for 31/184 items |
| Human audit | **REBUILT (AV5)** from LER-v2 logged inputs; WAITING_FOR_HUMAN | Old package invalid for 31/141 items |

## Model-call budget (from trigger counts and maximum attempts)

Per closed-pool cohort: backbone <= 2 calls x 1,500 = 3,000 (historical mean 1.33 -> ~2,000);
repair <= 2 calls x 2 arms x T, plus <= 2 x 20 duplicate-probe calls. With T ~ 480-530:
**<= 5,160 calls, expected ~3,700 per cohort; three cohorts <= 15,500, expected ~11,000.**
Open domain, per P: backbone <= 3,000 + LER <= 2 x T_P (T_P ~ 750-780) -> **<= 4,560 per P, <= 9,120 for both.**
**Campaign ceiling ~24,600 calls.** No arm, seed or retry is added after results are seen.

## Order
101 -> 102 -> 103 (one driver, no edits between cohorts) -> AV4 (P=20, then P=50) -> AV5 package -> AV6.

## Amendment, 2026-10-02 (author decision)

Human audit (AV5): **deferred**. The author decided that this manuscript will not include human
annotation unless reviewers request it. The decision was made before any LER-v2 score was read and
changes no inference. `av5_build_package.py` and `av5_score_human.py` stay in the repository for a
reviewer request; no package is built or published. The order becomes:
101 -> 102 -> 103 -> AV4 (P=20, then P=50) -> AV6.

## Amendment 2, 2026-10-03 (defect found after the first AV4 run)

The first corrected open-domain run (2 Oct 20:13 to 3 Oct 08:40 UTC) is **invalid**: the BGE-M3 model
directory has no tokenizer files, so every word became `<unk>` and the dense retriever returned
length-only scores (reconciliation row N9). The defect was found from the implausible abstention rate
(77% against 52% historically). No accuracy was computed on that run, and it is archived unscored in
`AV4_invalid_missing_tokenizer/`. AV4 is rerun with the identical design, adding only the official BGE-M3
tokenizer (`models/hf/bge-m3-safetensors-tokfix`, same weights) and fail-fast guards. Closed-pool results
(AV2/AV3) are unaffected, because their candidate set is the whole pool and the cross-encoder scores every
passage.

## Amendment 3, 2026-10-06 (author request: recent published baselines)

The matched comparison against IRCoT came out without a significant accuracy difference
(+0.0116 [-0.0177, +0.0410]). The author asked for two recent baselines: one published in 2025 and one in
2026, each in a Q1 journal or at a CORE A* conference. This amendment was written before any new baseline
produced an output on the real reader. Whatever results follow are reported, and no baseline is added or
dropped because of its outcome.

- **2025: Search-o1** (Li et al., EMNLP 2025 main conference; CORE A*).
  - The official prompts are copied verbatim (`tkde_validation/vendor/search_o1/`, commit c76a700, MIT).
  - The official multi-hop settings are kept: 10 searches, 15 turns, 10 documents, 3,000 characters,
    8,192 tokens.
  - Runner: `tkde_validation/searcho1_v2_runner.py`.
- **2026:** chosen from training-free methods (no fine-tuned component) with a verifiable venue and a
  reproducible prompt specification. The candidate is FutureMind (ICLR 2026). It runs only if its prompts and
  inference setup can be reproduced faithfully; otherwise the next qualifying method is used, and the
  choice is recorded here before it runs.
- **Matched design**, identical to the IRCoT / Adaptive-RAG comparison:
  - the same 300 questions and pools;
  - the backbone cross-encoder over the question's own pool as the only search tool;
  - the same Gemma reader at the pinned digest, greedy for every call;
  - the method's own final answer;
  - scoring by `score_full_v2.py --kind e4`: our policy minus each baseline, paired stratified bootstrap
    (20,000 replicates, seed 20261002), and costs per question.
- **One live choice before the full run.** It concerns how the reasoning continues after a search result:
  prefill of the assistant message, or a new turn, plus the reader's thinking mode. It is made on a smoke
  test of two questions per dataset, checking only that the protocol executes (queries are emitted and
  parsed). Accuracy is not read at that point. The choice is recorded here.
- **Order:** after `FULL_V2/all.done`, one GPU job at a time.
- **Gate rule for the live choice** (recorded 2026-10-06 07:05 UTC, before any live Search-o1 request; applied
  unattended by `tkde_validation/after_full_v2.sh`). Both continuations are smoke-tested with `--think default`.
  A continuation passes when all of the following hold:
  - all 6 smoke questions produce a row;
  - there are 0 request errors;
  - at least 4 of 6 rows have one or more searches and every query is non-empty;
  - at least 3 of 6 rows end in a boxed answer. This is a format check only; correctness is not read.

  Prefill is preferred, because it is closest to the official continuous generation. Turns is the fallback.
  If neither passes, there is no full run. The verdict is written to `FULL_V2/logs/search_o1_gate.json`.
  The full run is marked done (`FULL_V2/e4_search_o1.done`) only after the smoke outputs and the run have been
  reviewed.
- **Smoke result with `--think default`** (2026-10-06 14:35 UTC, `FULL_V2/logs/search_o1_gate.json`): neither
  continuation passed. Only 2 of 6 rows had a parsed query and 2 of 6 a boxed answer.
  - The cause is in the request records. With thinking on, Gemma writes its plan ("I need to … I will use a web
    search") in the separate `thinking` field.
  - The content then either is empty (2/6) or ends at a leaked `<channel|>` marker before any search tag (2/6).
  - The official Search-o1 keeps the whole reasoning chain in the generated text, which the search tags must
    interrupt; thinking off puts it there.
- **Second smoke** (recorded 2026-10-06T22:47Z, before it ran): the same gate rule and the same two
  continuations, with `--think false`. Prefill is preferred and turns is the fallback.
  - If neither passes, there is no full run, and Search-o1 is reported as not executable on this reader under its
    official prompts.
  - The thinking setting is part of the one live choice named above; nothing else changes.
- **Second smoke result** (`FULL_V2/logs/search_o1_gate_nothink.json`): both continuations passed with
  `--think false`.
  - prefill: 6/6 rows with parsed queries, 5/6 with a boxed answer.
  - turns: 6/6 and 6/6.
  - Queries were real searches and the reasoning resumed after each search result.
- **Choice: `--continuation prefill --think false`**, as the rule specifies. The full run started
  2026-10-06T22:51Z into `FULL_V2/e4/search_o1`.
- **Full run complete** (2026-10-06 23:34 UTC). It was reviewed before it was marked done:
  - 300 rows and 1,594 requests, with 0 errors; every request finished normally and none produced thinking
    output;
  - 298 of 300 questions searched;
  - Gemma's `<channel|>` marker appears in the middle of 32 reasoning generations. This is disclosed and
    the text is kept as generated.

  It is scored by `score_full_v2.py --kind e4` (through `finalize_full_v2.sh`), with no change to the
  scorer.

### Amendment 3, part 2 (recorded 2026-10-07T09:25Z, before any THOR code or output existed): the 2026 baseline
- **FutureMind (ICLR 2026) cannot be run faithfully.**
  - It has no public code, and OpenReview blocks its PDF from this server, so the prompts cannot be checked.
  - Its abstract describes "adaptive knowledge distillation from large language models", that is, a teacher
    model, which the matched single-reader design excludes.
- **S2G-RAG (ACL 2026 main) is excluded:** its sufficiency judge is a LoRA-fine-tuned model, so it is not
  training-free.
- **Choice: THOR** (Ling, Xu and Sun, "THOR: A Theta–Gamma Hierarchical Oscillatory Reasoning Framework for
  Multi-hop QA"; ACL 2026 main conference, long paper). It is listed under "Accepted Main Conference Papers"
  on 2026.aclweb.org/program/accepted_papers (checked).
  - The official code is at github.com/ZaneLing/Theta-Gamma, commit d9ea2f2. That repository has no
    licence, so its code is **not copied into our repositories**. The runner imports it from a clean clone
    on the server at that commit and records file hashes in its manifest.
  - THOR is training-free: every module is either a prompted LLM call or a rule.
  - The pipeline:
    1. builds a question schema and decomposes the question into 2–4 subquestions;
    2. for each subquestion, retrieves the top 3 passages (titles first, then full text) and makes an answer
       call that returns JSON;
    3. rule-based checks of each sub-answer decide continue, retry, repair or replan;
    4. a final call integrates the answer.
- **Matched adaptation.** These are the same rules as the IRCoT, Adaptive-RAG and Search-o1 adaptations:
  1. THOR's control loop (`pipeline.run_one_example`), its prompts, its JSON parsing and its rule-based
     checks run unchanged, with `max_steps` 4 and `imax` 3 (official defaults).
  2. Search uses the shared cross-encoder over the question's own pool, top 3.
     - The title pass scores (query, title).
     - The context pass scores (query, title + text), as the backbone does.
     - THOR's dense pre-selection is dropped, because the cross-encoder is the only scorer in the matched
       design.
  3. Facts are the question's pool passages: index = pool position, with the full text.
  4. Every call goes to the same Gemma reader at the pinned digest, with greedy decoding and THOR's
     system/user message format. The official code instead uses o3-mini for planning, GPT-3.5 for answers,
     and temperature 0.1–0.3.
  5. Thinking mode is the reader's default, as for IRCoT, Adaptive-RAG and every LER reader call.
  6. **Call budget (deviation).** The released loop has no global cap on repair and replan cycles. After 30
     LLM calls on a question, the rhythm controller returns "continue". The remaining planned steps still
     run, and the final integration call still happens. How often the budget binds is reported.
  7. THOR's memory and log files are not written.
  8. An empty final answer counts as an abstention.
- **Smoke gate** (two questions per dataset; execution only; accuracy not read). THOR passes when:
  - all 6 rows are produced;
  - there are 0 request errors;
  - at least 90% of calls return output that THOR's own `extract_json_from_text` can parse;
  - at least 5 of 6 final answers are non-empty.

  If the gate fails with the default thinking mode, it is rerun once with thinking off (the Search-o1
  precedent). If that also fails, there is no full run, and THOR is reported as not executable on this
  reader.
- **Full run:** `FULL_V2/e4/thor`, the same 300 questions as the other baselines, scored by
  `score_full_v2.py --kind e4`. The result is reported whatever it is.
- **Smoke 1** (thinking default, 2026-10-07T09:40Z; stopped after 4 of 6 questions, accuracy not read).
  - Request health was fine: 118 requests, 0 errors, every response parsed.
  - **But the protocol did not execute as intended.** Gemma wraps each JSON reply in a markdown fence
    (```json … ```). On the fenced, nested plan JSON, THOR's `extract_json_from_text` fails to load the
    whole text. Its regex then returns the last *inner* object, a single subquestion, so
    `obj["subquestions"]` is empty.
  - Every decomposition, repair and replan was therefore discarded, and THOR fell back to its hard-coded
    two-step plan (the question, then "Using the answer from the previous step, <question>"), although Gemma's
    plans were valid.
  - The schema call survived only through THOR's own code-fence fallback, which the planning calls lack.
  - The "parsed" gate criterion missed this, because a wrong inner object still parses.
- **Fix, recorded before smoke 2: response normalization (deviation).** When a reader reply is a single
  markdown code block, the fence lines are removed before the text reaches THOR, so THOR receives the bare JSON
  the official API models return. The raw reply is still logged. Nothing else changes.
- **Gate addition.** At least 5 of 6 smoke questions must run on a plan parsed from the model's own
  decomposition, not THOR's hard-coded fallback.
- **Smoke 2** (thinking default, with the normalization): **passed the gate**
  (`FULL_V2/logs/thor_gate_default.json`).
  - 6 rows, 0 request errors, 157 of 157 calls parsed, 6 of 6 non-empty answers, 6 of 6 plans from the
    model's own decomposition.
  - The call budget bound on 3 of 6 questions; calls per question were 6–61.
  - The full run started 2026-10-07T09:55Z into `FULL_V2/e4/thor` (thinking default).
- **First full-run attempt** (2026-10-07T10:21Z; archived unscored as `e4/thor_failed_20261007T1021Z`): it crashed after 6
  of 300 questions inside THOR's own code.
  - The reader returned `selected_fact_indices` as a nested list. THOR's `_run_gamma_once` tests each item for
    membership in a dict, and raises `TypeError` on a list.
- **Fix, recorded before the second attempt (deviation; no other change):**
  - Nested lists in HPC's parsed `selected_fact_indices` are flattened. `[[1, 3]]` becomes `[1, 3]`, which is
    the prompt's "array of integers".
  - Any other exception raised inside THOR's code on a question is recorded as a crash: no answer, counted as an
    abstention, and reported. Serving errors still stop the run.
  - Mock test: the flattening path ran, with 0 crashes.
- **Second attempt:** started from scratch into `FULL_V2/e4/thor`, because the code fingerprint changed.
- **THOR full run complete** (second attempt, 2026-10-07 23:11 UTC). It was reviewed before it was marked done:
  - 300 rows; 9,305 requests, 0 errors; every request finished normally and every reply parsed;
  - 300 of 300 plans from the model; 0 crashes; nested indices flattened on 2 questions;
  - the call budget bound on 223 of 300 questions (586 replans, 233 repairs).

  It is scored by `score_full_v2.py --kind e4` through `finalize_full_v2.sh`, with no change to the scorer.

## Amendment 4, 2026-10-08: review closure (offline analyses plus one supplementary execution)
- The reviewer's closure request (`LER/GPT_Feedback/LER_CLAUDE_REVIEW_CLOSURE.txt`) asks for offline
  reanalysis of the saved records, in a new directory, `review_closure_v1/`. Existing results stay unchanged.
- At the author's request, it also includes the optional conditional top-8 control, a supplementary execution
  on the exposed cohort-1 triggers. It was pre-registered in
  `review_closure_v1/PROTOCOL_conditional_top8.md`, written before any code change or run.
- **Confirmation on cohorts 2 and 3 (2026-10-16).** The reviewer noted that the LER-versus-Append-two result is a
  single exploratory execution on cohort 1. At the author's request, the contrast is confirmed on cohort 2 (496
  abstentions) and cohort 3 (493), three separately recorded execution blocks each, with the Title-only control
  as a third arm. Pre-registered in `review_closure_v1/confirm/PROTOCOL_confirmation_cohorts_2_3.md`
  (sha256 059dda53…) before any run; driver `review_closure_v1/run_confirmation.sh`; outputs
  `review_closure_v1/confirm/cohort10{2,3}/block{1,2,3}`. No existing result changes.
- **Confirmation run complete** (driver 2026-10-16 00:34 → 2026-10-17 01:45 UTC; smoke 0 errors; six blocks, each
  exit 0, 4.0–4.3 h per block; all markers present). Analysis by `review_closure_v1/analyze_confirmation.py`
  (pre-registered contrasts; bootstrap re-implemented bit-exactly from `common.stratified_bootstrap_delta`,
  verified on the cohort-1 control data). No interim result was read before completion.
- **Four-policy comparison (2026-10-19).** At the author's request
  (`LER/GPT_Feedback/LER_complete_control_experiment_prompt.md`), LER, Append two, Append four and Title only
  are run in one fresh block per cohort (1, 2, 3), arms interleaved, order rotated per trigger. Pre-registered in
  `review_closure_v1/four_policy/PROTOCOL.md` (sha256 c431f504…) before the first scored request. The runner
  `arms_v2_runner.py` gained explicit selection, cross-encoder and reader timing fields; arm behaviour is
  unchanged. Driver `review_closure_v1/run_four_policy.sh`; analysis `review_closure_v1/analyze_four_policy.py`.
  Complete 2026-10-19 22:36 UTC: 9,603 scored generations, 0 errors, validation PASS
  (`review_closure_v1/four_policy/analysis/`). No existing result changes.
- **Question-type sensitivity (2026-10-21; exploratory, specified after the primary evaluation).** A CPU-only
  reanalysis of the saved four-policy scores that excludes the 329 2Wiki bridge_comparison questions. Labels are
  the benchmark `type` field, exported by `review_closure_v1/export_question_types.py` to
  `review_closure_v1/question_types/`. The analysis script was supplied with the request
  (`review_closure_v1/analyze_question_type_exclusion.py`) and reproduced on the server, validation PASS
  (`review_closure_v1/question_type_exclusion/REPRODUCTION.md`). No model call and no rescoring; the full-sample
  results stay primary. Complete.

## Amendment 5, 2026-10-21: common-reader study CR-v1 (separate study)
- At the author's request, conditional LER is compared with uniform Top-6 and Top-8 under one reader contract (the
  grounded reader for every policy), three executions per cohort, all 4,500 questions, frozen pools and rankings.
  It is a separate study: its scores are never pooled with, or substituted for, any earlier result.
- Protocol `common_reader_v1/PROTOCOL.md`, sha256 8d5fe6b13afb2489fade18ab70352e5cd6f8ee99cfef3592cdb1791b75f8fd36, frozen before any reader
  request of the study. Code (sha256, first 16 hex): cr_runner.py b9bec6d9898ba278, run_common_reader.sh
  a305c102904b3156, smoke_check.py 9ad7baa1a843956b, analyze_common_reader.py 64a300caaf6e251b;
  smoke list smoke_questions.json 3267a9e51f35efd1.
- CPU tests passed before the freeze (runner 33/33, analysis 25/25, driver refusal / full flow / stall watchdog).
- On the author's instruction, the Reader_Failures/DCR campaign is paused at a resumable point while CR-v1 runs,
  and resumed afterwards by `common_reader_v1/run_cr_then_resume_dcr.sh` (orchestration only).
- **CR-v1 v1.0 stopped; v1.1 frozen (2026-10-21 05:19 UTC).** The v1.0 run stopped at its cache-isolation smoke gate
  (03:07 UTC, before any main execution; v1.0 files kept unchanged, `_smoke_v1.0/`, `STOPPED_SMOKE_v1.0`). On the
  author's decision, v1.1 accepts prompt caching and reports it: the flush, the cache probe and the cache gate are
  removed; latency is labelled shared-server latency with caching enabled; the Ollama version and settings, and
  cached-token counts when returned, are recorded; the schedule claim is corrected to per-execution balance; the 140 h
  stop has a mock test. The reader, prompts, policies, questions, selection, decoding, contrasts, repetitions and
  decision rules are unchanged. Protocol `common_reader_v1/PROTOCOL.md` v1.1, sha256 6df4ceb3d70da1ce6617f8307817bbacf8894f7377da9233dea29cfa44c6ee98.
  Code (sha256, first 16 hex): cr_runner.py 0f6d280f1199d48e, run_common_reader.sh d98fee3dd4c2c9e2,
  smoke_check.py f4e451bef459d66f, analyze_common_reader.py 9741e47b1ed17a2f, schedule_check.py
  61b89e576d7b5d6f; smoke list 3267a9e51f35efd1. CPU tests: runner 35/35, analysis
  26/26, driver 4/4 scenarios. DCR stays stopped with no automatic resumption (the auto-resume wrapper is retired);
  the driver is launched directly.

## Amendment 6, 2026-10-26: post-freeze scoring update (official 2WikiMultihopQA aliases and demonyms)
- The revised manuscript scores 2WikiMultihopQA against its answer plus the official aliases and demonyms
  (`id_aliases.json`, joined on `answer_id`) for every experiment.
  - **B** (primary normaliser, alias references) is the manuscript scoring.
  - **D** (alternative normaliser, alias references) is an alternative-normalisation sensitivity analysis.
  - **A** and **C** (single 2Wiki answer, primary and alternative normalisers) remain the original frozen scoring and
    are kept unchanged.
  - HotpotQA and MuSiQue references are unchanged.
- **Completed results:** rescored post hoc from saved predictions in `alias_sensitivity_v1` (reports r1, r2, r3).
  - 17 of 972 contrasts change sign or zero exclusion; r3 corrects r2's count of 15 of 791.
  - The main aggregate F1 comparisons and all 24 adjusted S17 conclusions are unchanged.
- **CR-v1:** rescored under B and D as a scoring update recorded before rescoring
  (`common_reader_v1_alias_scoring/SCORING_UPDATE.md`, sha256 c54cafb7a360625941540582764a3dc3c2f96c313cdf7cf8272c9f8451fa4af9).
  - The frozen analysis reproduces byte for byte with the original references.
  - None of the 144 accuracy contrasts changes sign, zero exclusion or decision.
  - One of 216 per-execution contrasts changes: run c101_e2, LER - Top-8 EM, has a 97.5% lower bound of 0.
  - The resource outputs are identical.
  - Protocol v1.1, the predictions and the frozen A/C outputs are unchanged.
- No model inference was run. DCR stays stopped.
