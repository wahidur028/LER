# Full rerun campaign on the corrected pipeline (LER-v2.0), started 2026-10-04

**Author decision, 2026-10-03:** every experiment the paper reports is rerun with valid code. The paper's
numbers will come from these runs, the corrected main runs (`AV2_AV3/`) and the corrected open-domain runs
(`AV4/`); historical numbers are kept only as the historical record. This file was written **before** any run
in this campaign started, and it fixes the design.

## What "valid code" means here
1. **Passage identity everywhere.** Every passage is `ds:qid:index` plus a text hash; titles never identify,
   deduplicate or exclude passages.
2. **No non-functional component.** The closed-pool pipeline uses no dense retriever: the cross-encoder
   scores the whole pool. The dense model is used only for open-domain retrieval, with its official
   tokenizer (`models/hf/bge-m3-safetensors-tokfix`).
3. **Pinned, logged serving.**
   - Readers: gemma4:latest (digest c6eb396d…) or qwen3:30b (digest ad815644…).
   - Options: temperature 0, top-p 1, top-k 1, seed 42.
   - Window: 32,768 tokens unless a run varies it.
   - Every request, raw response, finish reason and token count is logged.
4. **Within-execution comparisons.** All variants of one study run interleaved in one execution, with the
   order rotated per question.
5. **Gold isolation.** Gold is read only by the scorers and by explicitly labelled diagnostics: the
   gold-oracle arm and the gold-first/last position tests.
6. **Reproducible randomness.** The random arm and random ordering are seeded from sha256(seed, dataset,
   question id), not Python's process-randomized `hash()`.
7. **Admission policy.** It stays the historical permissive policy P1 (documented in
   `READER_CONTRACT.md`); P2 strict-visible is logged as a retrospective filter.

## Stages (in queue order; driver `tkde_validation/run_full_v2.sh`)

| # | Stage | What it reproduces | Design |
|---|---|---|---|
| 0 | AV4 scoring | open-domain table | `score_av4.py` (committed before scoring) on the fixed-tokenizer rerun |
| 1 | `ksweep_c102` | budget sweep on cohort 2 (historical E6) | LER k=2, 3 and 4 interleaved on cohort 2's 496 abstentions |
| 2 | `e4_*` | IRCoT / Adaptive-RAG comparison (E4) | 300-question set; our policy = cross-encoder top-4 backbone + LER k=2; baselines use the **same cross-encoder over the same pool as their retriever** (stronger than the original BM25, so the comparison favours the baselines), historical prompts, the same final reader |
| 3 | `judge_c101` | independent-model audit (E5) | Qwen3-30B-A3B judge on every admitted LER answer of cohort 1 (as in the paper's audit), shown the verbatim evidence block of the reader's own request, never gold |
| 4 | `ablations_c101` | 16-arm ablation + adaptive k (E7) | 17 arms interleaved on cohort 1's 473 abstentions, including a within-execution rerun of LER k=2 as the reference |
| 5 | `ctx_*`, `ler_on_*` | context-ceiling and cost study (E1, E8–E11) | 300-question set: inherited-reader K sweep (2, 4, 6, 8, 10, whole pool); window 4K/32K/131K; constraint lifting one at a time; position (gold first, gold last, random; diagnostic); clean K sweep (4, 8, 16, whole pool); K=10 at cap 25; LER k=2 and k=4 on the inherited and the unconstrained K=4 backbones |
| 6 | `qwen_c103_*` | second reader family (E2) | cohort 3 end to end with Qwen3-30B-A3B as both readers |
| 7 | `prof_*` | resource profiling (E12) | 60-question runs (20 per dataset), sampled by `profile_resources.py`; no dense model is loaded; Qwen unloaded first |
| 8 | `microbench` | prompt-length and context-window micro-benchmark (E11a) | `exp_e11_cost_profile.py --require-idle` on the idle GPU with only the pinned Gemma loaded; Ollama tags (digests) recorded |

Kept from earlier passage-faithful runs, because they already used this code:
- the main three-cohort evaluation and the same-reader whole-pool comparison (`AV2_AV3/`, run 2 October);
- the open-domain rerun (`AV4/`, fixed tokenizer).

Not rerun:
- the development-phase evidence (seeds 42–44 and the prior system). It documents how the design was
  chosen, not a held-out claim.

## Outputs
- One directory per stage under `FULL_V2/`.
- Scores are written beside each run by `score_full_v2.py` (`scores_<kind>.json`).
- Logs are in `FULL_V2/logs/`.
- Status markers are `FULL_V2/<stage>.done` and `.failed`; `FULL_V2/all.done` marks the end of the queue.

Qwen3-30B-A3B is unloaded from the GPU after the judge stage and after the second-reader stage, so that every later
latency and memory measurement runs with only the pinned Gemma resident, as in the main runs.

## Finalization (added 2026-10-04, before any campaign scoring; no change to the design)
- `tkde_validation/finalize_full_v2.sh` runs after `all.done` and is CPU only. It runs:
  - the scoring the driver does not do: the comparison's backbone alone and repair step alone, and the Qwen run's
    trigger-level statistics;
  - any missing scoring;
  - the four-arm contrasts;
  - `tkde_validation/full_v2_summary.py`.
- The summary builder writes `RESULTS_SUMMARY.md` and `results_summary.json` from the score files only.
  - Each section names the draft tables it replaces and lists its sources with sha256.
  - A failed stage appears as missing, never filled in.
- The scorer gained extra outputs before any scoring: per-dataset abstentions, per-question costs, the backbone's own
  scores in compose, the reference-minus-arm interval, and the judge's disagreement items. Every pre-existing output
  is unchanged on the mock runs (`logs/fixes.log`).

## Completion (2026-10-06)
- The driver finished at 14:27 UTC: 36 stages, 0 failed, 0 scoring failures.
- Request health across all FULL_V2 reader runs (Search-o1 excluded): 29,732 requests, 0 errors. Exactly one
  request ended at the length limit, in `context/all_shipped` (2WikiMultihopQA 08ef7412…). Its prompt had 2,150
  tokens, and it generated 30,618 tokens until the 32,768-token window filled. This is the summary's single
  "overflow risk" and "non-stop finish".
- `finalize_full_v2.sh` ran at 14:32 UTC (started by `tkde_validation/after_full_v2.sh`). `RESULTS_SUMMARY.md`
  has no MISSING line.
- Recent baseline Search-o1 (RERUN_SCOPE amendment 3): the record is in `logs/after_full_v2.log`,
  `logs/search_o1_gate*.json` and `logs/fixes.log`.
  - The smoke test with thinking on failed the gate; the one with thinking off passed.
  - The full run uses prefill with thinking off and writes to `e4/search_o1`.

## Recent baselines (RERUN_SCOPE amendment 3), complete
- **Search-o1 (EMNLP 2025)**, `e4/search_o1`: finished 2026-10-06 23:34 UTC.
  - 300 rows, 1,594 requests, 0 errors.
  - Run with thinking off and prefill continuation, chosen by the pre-registered gate.
- **THOR (ACL 2026)**, `e4/thor`: finished 2026-10-07 23:11 UTC.
  - 300 rows, 9,305 requests, 0 errors, 0 crashes.
  - The call budget bound on 223 of 300 questions.
  - Code was imported from a clean clone of the unlicensed official repository and is not copied here.
  - The first full-run attempt is archived unscored on the server.
- Both are scored in `e4/ircot/scores_e4.json` (ours minus each) and appear in `RESULTS_SUMMARY.md`. The GPT brief
  gives them in Parts 14.13 and 14.13b.
