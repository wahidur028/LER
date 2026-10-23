# 2WikiMultihopQA alias sensitivity: analysis specification (post hoc)

**Written 23 October 2026, before any new score was computed.** This is a **post hoc sensitivity analysis**. It is
not pre-registered, it changes no primary result, and it is reported alongside the original results, never in place
of them. It runs on CPU only, with no inference and no new answers. Saved predictions, admission decisions,
passages, prompts, original scores, scripts and frozen protocols stay unchanged. Outputs go to
`reports/ler_tkde_validation_v1/alias_sensitivity_v1/` only. The running common-reader study (CR-v1) is excluded
until its nine executions and its frozen analysis finish. DCR stays stopped.

## 1. References
- **Source:** the authors' repository, `https://github.com/Alab-NII/2wikimultihop`.
  - README "Update on December 8, 2020", line 22: dataset with `evidences_id` and `answer_id`, at
    `https://www.dropbox.com/s/7ep3h8unu2njfxv/data_ids.zip`. Its `id_aliases.json` is the alias file used for
    evaluation.
  - Evaluator `2wikimultihop_evaluate_v1.1.py`, commit `209e761834d1` (2020-12-08), SHA-256 `7c09ee2e…`.
    Repository main branch at download: `13800e5b` (2023-08-21). README SHA-256 `bb0cf423…`.
- **Download status at writing:** `data_ids.zip` could not be fetched. Every connection to `www.dropbox.com` and
  `dl.dropboxusercontent.com` timed out (curl error 28 after 60 s, three attempts), although the names resolve.
  GitHub and Hugging Face are reachable. The author's Hugging Face copy, `xanhho/2WikiMultihopQA`, has no
  `answer_id` and no `id_aliases.json`. **Variants B and D wait for that file.** Variants A and C, and every
  validation that does not need it, run now.
- **Join** (once the file is available):
  - Each frozen 2Wiki question is joined by exact `_id` to the official validation file (`dev.json` in
    `data_ids.zip`). The question text and the original answer must match exactly.
  - Each question is then classified as one of:
    - matched, with additional aliases: `answer_id` is in `id_aliases.json`, with a non-empty union of aliases and
      demonyms;
    - matched, with no additional aliases: `answer_id` is missing from the alias file, or its alias sets are empty;
    - join failure: no `_id` match, or a duplicate `_id`;
    - text discrepancy: a question or answer mismatch.
  - Join failures and discrepancies are reported and must be resolved before any experiment containing them enters
    a complete comparison. There are no fuzzy joins, no invented aliases and no silent fallback.
  - The source URL, release, file hashes and coverage counts are recorded.
- **Reference sets:**
  - HotpotQA and MuSiQue: unchanged (`answer`; MuSiQue `answer` + `answer_aliases`).
  - 2Wiki under variants B and D: the original `answer` plus every alias and demonym of its `answer_id`, exactly as
    the evaluator builds `gold_answers`.

## 2. Scoring variants

| Variant | Normaliser and F1 | 2Wiki references |
|---|---|---|
| A | primary project scorer (`metrics_answer.exact_match` / `token_f1`) | existing (`answer` only) |
| B | primary project scorer | `answer` + official aliases and demonyms |
| C | existing alternative scorer (`score_v2.off_norm` / `off_f1`) | existing |
| D | existing alternative scorer | `answer` + official aliases and demonyms |

- Abstention (`NOT_FOUND`) scores 0 in every variant.
- EM and F1 are each the maximum over the reference set, taken independently.
- Only 2Wiki references differ between variants A and B, and between C and D.
- Variant D is called "the authors' answer scoring" only after the per-question check in section 3.

## 3. Validation (before any variant B or D result is read)
1. **Reproduction:** A and C, recomputed through the archived scoring code paths with the existing references, must
   reproduce every archived score file, with each value equal to its stored precision. Any unexplained discrepancy
   is investigated first.
2. **Scorer identity:** D's 2Wiki per-question EM and F1 must equal the evaluator's `update_answer` on the same
   reference set, for every non-abstained prediction. The evaluator functions are imported from the downloaded file,
   which has been read in full. Before the alias file arrives, this check runs on the existing references, and on a
   synthetic alias set for unit testing.
3. **Predictions unchanged:** the hashes of every prediction file are taken before and after the analysis.

## 4. Experiments (completed results used in the manuscript)

| Id | Experiment | Saved predictions | Original scoring path |
|---|---|---|---|
| E1 | Main answer recovery: RAG baseline, LER, whole-pool rereading; cohorts 101–103 | `AV2_AV3/cohort10X/{backbone,repair}.jsonl` | `score_v2.py --out` |
| E2 | Four-policy selection: LER, Append two, Append four, Title only | `four_policy/analysis/policy_scores.csv` (answers) | `analyze_four_policy.py` (shadow directory) |
| E3a | Question types and per-dataset contrasts (AV2/AV3) | `AV2_AV3` | `post_queue_analysis.py` (shadow root) |
| E3b | Bridge-comparison exclusion (four-policy) | E2 answers | `question_type_exclusion/analyze_exclusion.py` |
| E4 | Supplement S17: 24 penalty contrasts, counts, P2, with P2 decisions unchanged | E2 answers plus the recorded `strict_admit` | `s17_verification/analyze_saved_data.py` |
| E5 | FULL_V2 stages: recent-policy baselines (e4), second reader (`qwen_c103`), context study, LER on top-4, ablations, k-sweep | `FULL_V2/**` | `score_full_v2.py --out`, as in `finalize_full_v2.sh` |
| E6 | Open retrieval AV4 (P20, P50) | `AV4/P{20,50}` | `score_av4.py --out` |
| E7 | Review closure: confirmation (cohorts 102 and 103) and conditional top-8 | `review_closure_v1/{confirm,conditional_top8}` | `analyze_confirmation.py` / `analyze_conditional_top8.py` (shadow directory) |
| E8 | Other 2Wiki-dependent claims (historical LER-v1, E-series): inventoried; rescored where predictions and scorer exist, otherwise listed as not checkable | — | — |

## 5. Statistics
Each experiment keeps its original settings unchanged:
- question population, pairing and strata;
- dataset or stratum weights;
- bootstrap implementation, replicates and seed;
- interval levels and multiple-comparison corrections.

Intervals are recomputed from the rescored question-level outputs. Significance is never inferred from a bound on
the mean change.

## 6. Reporting
- **Scores and contrasts:** scores and paired differences before and after, with original and updated intervals.
- **Derived figures:**
  - relative gains, including the reported 24.5% (LER over the baseline) and 7.84% (LER over Append two);
  - whole-pool gain retention, (LER − baseline) / (whole pool − baseline);
  - changes in exact, partial and zero-overlap classifications.
- **Conclusions:** every conclusion whose direction or statistical support changes, favourable and unfavourable
  alike.
- **Audit files:**
  - a CSV of changed predictions, with their old and new scores;
  - input and output hashes;
  - validation results;
  - the reference mapping;
  - the scripts.

## 7. Resources
CPU only. Processes run under `nice -n 19` with `OPENBLAS_NUM_THREADS=1` / `OMP_NUM_THREADS=1`, one scoring
process at a time, to avoid disturbing the GPU inference of CR-v1.
