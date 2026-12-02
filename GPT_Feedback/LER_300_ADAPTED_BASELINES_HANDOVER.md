# Handover: 300-question adapted-baseline reconciliation

**Prepared:** 10 November 2026, by Claude, on the server.

**Request.** "Prepare one consolidated adapted-baseline comparison on the existing 300 questions", in six steps.

**Status.** Complete and verified: `consolidate.py` passes 71/71 checks.

**What this table is now.** Following GPT's later instructions
(`LER_900_Adapted_Baselines_Claude_Instructions.md`), the author chose, on 10 November, the *earliest complete compatible
execution* as the canonical record for every method. So this 300-question table is **no longer the primary table**. It
is the **cohort-2 sensitivity analysis** for the 900-question study, which is running now in
`adapted_baselines_900_v1/`. The manuscript has not been edited.

**Path shorthand.**
- `R` = `RECOVER/reports/ler_tkde_validation_v1`.
- `D` = `R/baseline_consolidation_nov10` (this study).

---

## 1. Population, references, scorer

**Questions.** 300 questions from cohort 102, 100 each from HotpotQA, 2WikiMultihopQA and MuSiQue, in
`RECOVER/reports/experiments/e4_cohort/{hotpotqa,2wiki,musique}_e4.jsonl`.
- **How they were selected.** `run_all_experiments.sh` (2026-09-29) took `head -100` of each cohort-102 file.
- **Why that is not random.** `build_test_cohort.py` writes cohort files in **sorted-ID order**, so the sample is the 100 smallest IDs per dataset. The selection is outcome-independent but not random.
- **MuSiQue consequence.** IDs begin with the hop count, so **all 100 MuSiQue questions are 2-hop**; the full cohort is 47% 2-hop.
- **HotpotQA and 2Wiki.** Their IDs are hex, and their type mixes are close to the full cohort.

**Scoring.**
- Every method is scored on all 300 questions with the project EM/F1 scorer (`score_v2.GoldV2.score`).
- Variant-B references are used: the 2Wiki aliases from `alias_sensitivity_v1/mapping/alias_refs.json`.

**Statistics.**
- Paired differences are **LER − method**, from the joint stratified paired bootstrap of `addexp_v1_oct28/code/score_addexp.boot`: dataset strata, 20,000 replicates, seed 20261002.
- Each interval is a percentile interval. Bonferroni correction covers the retrospective family of 8 contrasts (IRCoT, Adaptive-RAG-style, Search-o1, THOR, Iter-RetGen T = 1/2/3, ICR-Q).
- This family was specified retrospectively. It is not a preregistered comparison.

## 2. Results

| Method | Exec. | F1 | EM | Answered | LER − method, F1 [95% CI] | Bonferroni CI | LLM tokens/q | LLM calls/q | Time s/q |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| LER (fresh) | 3 | 0.6262 | 0.5333 | 82.3% | — | — | 2,435 | 1.77 | 8.53 |
| IRCoT | 1 | 0.5990 | 0.5100 | 78.3% | +0.0273 [−0.0038, +0.0591] | [−0.0161, +0.0710] | 4,590 | 3.80 | 17.17 |
| Adaptive-RAG-style | 1 | 0.5781 | 0.4867 | 74.7% | +0.0481 [+0.0173, +0.0802] | [+0.0062, +0.0921] | 3,970 | 3.87 | 16.34 |
| Search-o1 | 1 | 0.6211 | 0.4867 | 98.7% | +0.0051 [−0.0412, +0.0517] | [−0.0604, +0.0697] | 7,829 | 5.31 | 8.42 |
| THOR | 1 | 0.5492 | 0.4567 | 99.0% | +0.0771 [+0.0284, +0.1267] | [+0.0077, +0.1468] | 39,957 | 31.02 | 153.68 |
| Iter-RetGen T = 1 | 3 | 0.5822 | 0.4767 | 100% | +0.0440 [−0.0004, +0.0886] | [−0.0168, +0.1068] | 3,428 | 1.00 | 4.81 |
| Iter-RetGen T = 2 | 3 | 0.6728 | 0.5767 | 100% | −0.0466 [−0.0889, −0.0045] | [−0.1054, +0.0111] | 6,752 | 2.00 | 9.42 |
| Iter-RetGen T = 3 | 3 | 0.6426 | 0.5433 | 100% | −0.0164 [−0.0562, +0.0235] | [−0.0733, +0.0386] | 10,091 | 3.00 | 14.15 |
| ICR-Q | 3 | 0.5903 | 0.5011 | 78.1% | +0.0359 [+0.0114, +0.0620] | [+0.0020, +0.0733] | 2,501 | 1.80 | 8.74 |

### EM contrasts

These are secondary: LER − method, unadjusted 95% intervals.

| Method | EM difference | 95% CI |
|---|---:|---|
| IRCoT | +0.0233 | [−0.0100, +0.0567] |
| Adaptive-RAG-style | +0.0467 | [+0.0133, +0.0800] |
| Search-o1 | +0.0467 | [−0.0067, +0.1000] |
| THOR | +0.0767 | [+0.0267, +0.1267] |
| Iter-RetGen T = 1 | +0.0567 | [+0.0100, +0.1067] |
| Iter-RetGen T = 2 | −0.0433 | [−0.0900, +0.0033] |
| Iter-RetGen T = 3 | −0.0100 | [−0.0567, +0.0367] |
| ICR-Q | +0.0322 | [+0.0089, +0.0567] |

### F1 by dataset (HotpotQA / 2Wiki / MuSiQue)

| Method | HotpotQA | 2Wiki | MuSiQue |
|---|---:|---:|---:|
| LER | .7397 | .6836 | .4554 |
| IRCoT | .7210 | .6369 | .4390 |
| Adaptive-RAG-style | .6915 | .6136 | .4293 |
| Search-o1 | .7705 | .7045 | .3882 |
| THOR | .6885 | .6270 | .3319 |
| Iter-RetGen T = 1 | .7188 | .5510 | .4767 |
| Iter-RetGen T = 2 | .7566 | .7066 | .5552 |
| Iter-RetGen T = 3 | .7725 | .6908 | .4645 |
| ICR-Q | .7230 | .5987 | .4494 |

### What the results support

- **LER is ahead of three baselines.** It beats Adaptive-RAG-style, THOR and ICR-Q under the 8-contrast Bonferroni intervals.
- **Two differences are unresolved.** The comparisons with IRCoT and Search-o1 are not resolved. A CI that includes zero is not evidence of equivalence.
- **Iter-RetGen T = 2 has the highest F1,** 0.0466 above LER.
  - The difference is significant unadjusted, but its Bonferroni interval includes zero.
  - Its largest gap is on MuSiQue, where every MuSiQue question in this sample is 2-hop.
- **Cost.**
  - LER has the **lowest LLM token use** of all rows.
  - It has the second-lowest call count (1.77; only Iter-RetGen T = 1 makes fewer calls).
  - Its time (8.53 s) is close to Search-o1's (8.42 s), and Iter-RetGen T = 1 is faster (4.81 s). Iter-RetGen T = 1 uses more tokens and is less accurate as a point estimate.

## 3. The LER reference

**Reference used.** The fresh LER execution from the additional-experiments Study 3,
`R/addexp_v1_oct28/runs/study3/exec{1,2,3}/{ler_backbone,ler_repair}`, run 29–31 October 2026.
- The three executions give identical answers on 300/300 questions.
- 89 initial abstentions (12 / 40 / 37); 36 are admitted after repair.

**It implements the manuscript's method.** This was verified on actual runs, not only by reading the code:

| Component | Fresh pipeline | Main-study runner | Evidence |
|---|---|---|---|
| Initial reading | `uniform_v2_runner` K = 4 | `ler_v2_runner` backbone | Same pool, E0, cross-encoder scores (bit-identical) and first prompts on 1,500 questions (`AV2_AV3/cohort103` vs `FULL_V2/qwen_c103/backbone`). |
| Repair | `arms_v2_runner` LER_k2 | `ler_v2_runner` LER_MATCHED | Same added passages, rankings and first prompts on all 2,431 trigger pairs (ablations c101, ksweep c102, four-policy c101–103). |

The two versions of `arms_v2_runner` (`fd32d133` → `e72fa2b4`) differ only by:
- timing fields;
- a new Q_TOP8_CONDITIONAL arm;
- a pass-through timing wrapper.

None of these can change selection, prompts or admission.

**How it differs from the archived LER run.** The archived run is `FULL_V2/e4/ours_{backbone,ler}`, 2026-10-04, F1 0.6104 (variant B).
- **Same inputs.** The run fingerprint, code hashes, model digest, E0 (300/300) and cross-encoder scores are identical.
- **Same prompts, different outputs.** All **522/522** aligned requests have byte-identical prompts (Claude rechecked this independently). Raw outputs differ on 106 of them.
- **Downstream effect:** 24 initial-reading answers differ, the triggers number 91 against 89 (86 shared), 9 repair answers differ, and **31 final answers** differ.
- **Cause not established.** The divergence is between two Ollama server processes. The server configuration and runtime of 4 October were not logged. The difference is therefore not attributed to randomness, and no execution averaging is applied.
- **Size.** LER fresh − archived F1 = **+0.0158** [−0.0033, +0.0359]. This drift between serving sessions is comparable in size to several contrasts in the table.

## 4. Baselines

**Status.** All baseline records were reused and rescored. Nothing was rerun.

| Method | Source | Execution | Status |
|---|---|---|---|
| IRCoT | `R/FULL_V2/e4/ircot` | 2026-10-04 | 300 rows, 1,139 requests, 0 errors |
| Adaptive-RAG-style | `R/FULL_V2/e4/adaptive_rag` | 2026-10-04 | 300 rows, 1,162 requests, 0 errors |
| Search-o1 | `R/FULL_V2/e4/search_o1` | 2026-10-06 | 300 rows, 1,594 requests, 0 errors; thinking off and prefill, both pre-registered after the thinking-on gate failed |
| THOR | `R/FULL_V2/e4/thor` | 2026-10-07 | 300 rows, 9,305 requests, 0 errors; the crashed first attempt is excluded |
| Iter-RetGen | `R/addexp_v1_oct28/runs/study3/exec{1,2,3}/iterretgen` | 29–31 October | 3 × 300 rows, identical answers; cumulative endpoints T = 1/2/3 |

**Shared across all methods:**
- the same 300 question IDs;
- the same per-question candidate pool (pids, texts and hashes identical; the cross-encoder scores match LER's);
- `gemma4:latest` with digest c6eb396d, and options temperature 0, top-p 1, top-k 1, seed 42 and a 32,768-token context.

**Scores and accounting.**
- Each run's row-level request IDs cover its request ledger exactly.
- The recorded variant-B scores reproduce exactly.
- The method-specific prompts, algorithms and output contracts differ by design.

## 5. ICR-Q (rerun)

**Why the existing records could not be used.** The existing ICR-Q records (Study 1/2, cohort 102) did not share the fresh reference's starting state:
- They reused the initial answers from 2 October (`AV2_AV3/cohort102`). Those differ from the fresh ones on 25/300 questions, with byte-identical prompts.
- Their triggers number 90, against 89 for the fresh reference (85 shared).

**The rerun.** On 10 November, ICR-Q was rerun on the fresh reference's **89 frozen triggers**:
- **Code:** `addexp_v1_oct28/code/selection_runner.py`, unchanged.
- **Arm:** `S_ICR_Q` only, k = 2, question-only ICR attention ranking over the pool minus E0.
- **ICR model:** `gemma-4-E4B-it@ee0ef602`.
- **Reader:** the same GroundedReader (1,800-character clip, retry, P1 admission) and the same Ollama server process as the fresh reference.
- **Executions:** 3, taking 943, 922 and 920 s.
- **Initial reading** was not repeated. Questions without a trigger keep the fresh initial answer.

**Results.**
- Answers are identical across the three executions on 296/300 questions; the 4 that differ are all among the triggers.
- **Departure from Study 1/2:** that study interleaved 5 arms in a rotated order, whereas this run read ICR-Q alone.
- ICR attention forward passes average 717 Hugging Face tokens per question over all 300. They are **not** counted as LLM tokens or calls.

**Documentation.** `D/PROTOCOL_ADDENDUM.md` was written before the run, and records the run as post hoc and outside the frozen additional-experiments protocol.

## 6. Resource accounting

| Measure | Definition |
|---|---|
| LLM tokens | Ollama `prompt_eval_count` + `eval_count` over every LLM generation request per question (initial reading, planning, repair, retries), averaged over all 300 questions. |
| LLM calls | Generation requests per question. |
| Time | Summed client request latency of all LLM calls + method-dependent ranking or selection compute (cross-encoder `ce_s`; LER repair `selection_s`; ICR `selection_s`, which includes the attention passes). It excludes model loading and process start-up. It is a **sum of phase durations, not a measured end-to-end wall clock**, and the timings come from different serving campaigns. |

**How thinking affects token counts.** Search-o1 ran with thinking off. Every other method left thinking at the server default, and their completion tokens include hidden reasoning that was not logged. Token counts are therefore not fully like-for-like.

## 7. What not to claim from this table

- "LER outperforms all adapted baselines": Iter-RetGen T = 2 has a higher F1, and the IRCoT and Search-o1 comparisons are unresolved.
- "LER and IRCoT/Search-o1 have comparable accuracy": the CIs include zero, which is not evidence of equivalence.
- "The 300 questions are a random sample" or "they are unseen": they are the sorted-ID head of cohort 102, MuSiQue is 2-hop only, and the questions were examined earlier.
- "The archived-versus-fresh difference is random noise": the cause is not established.
- Do not mix rows from this table with intervals computed against the archived LER (0.6104).

## 8. Files

All files are under `RECOVER/reports/ler_tkde_validation_v1/baseline_consolidation_nov10/` on the server.

| File | Content | SHA-256 (first 16) |
|---|---|---|
| `RECORD.md` | Record of what was reused, rescored and rerun | eac389307fd455cf |
| `PROTOCOL_ADDENDUM.md` | Post-hoc ICR-Q run definition, written before the run | 405a2cff9b13ef36 |
| `run_icr.sh` | ICR-Q launcher | 244071bc1a08bba1 |
| `code/consolidate.py` | Scoring, bootstrap, resources and all 71 checks | 39f8392a250362b0 |
| `outputs/RESULTS.json` | All values, contrasts, input hashes and checks | 2d43a10e94129472 |
| `outputs/TABLE.md` | The table above | 131b6196e085d9e8 |
| `outputs/per_question.csv` | Per-question F1, EM, answered, tokens, calls and time for every method | 1e7ca5f3e022b245 |
| `runs/icr_q/exec{1,2,3}/` | New ICR-Q records: `repair.jsonl`, `requests.jsonl`, `run_manifest.json`, `status.txt` | hashes in `RESULTS.json` |

**Smoke run.** `runs/_smoke/` holds a 6-trigger smoke run. It is excluded from every analysis.

**Raw records.** Raw `*.jsonl` run records stay on the server. Their SHA-256 values are listed in `RESULTS.json` under `inputs`.

## 9. Relation to the 900-question study

**Records used there instead.** Under the author's earliest-run rule, the 900-question table (cohorts 101–103) uses:
- for LER, the main study's records of 2 October 2026 (`AV2_AV3`), for all three cohorts;
- for ICR-Q, the matched Study 1/2 execution 1;
- for cohort 2, the same October baselines and Iter-RetGen execution 1;
- for cohorts 1 and 3, new baseline runs (one execution each).

**Status of this table.** The fresh-LER results here (F1 0.6262, ICR-Q 0.5903) become a repeated-run **sensitivity analysis**. The 900-question protocol is frozen in `adapted_baselines_900_v1/PROTOCOL.md`. Its results and proposed manuscript text will follow in a separate handover, once the runs finish (expected 11 November).
