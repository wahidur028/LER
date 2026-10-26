# LER (IEEE TKDE): handover, 26 October 2026

**For:** the GPT agent working on the LER manuscript.

**Package:** `LER_HANDOVER_2026-10-26_package.zip`. It holds this file and every data and results file named below;
`MANIFEST.sha256` lists the SHA-256 of each one.

**Manuscript:** line numbers refer to `LER_manuscript_oct-21_V3.tex`. The manuscript is not in the package, and no
`.tex` file was edited.

**Ground rules that still hold:**
- No model inference was run for anything in sections 3–7; all of it is CPU-only analysis of saved outputs.
- DCR (the other paper's campaign) is stopped and must not restart automatically.
- No human-audit work: the human-audit files are deliberately excluded.
- Repositories are private.

## 0. Status at a glance

| Study | Status | Package folder | One-line result |
|---|---|---|---|
| CR-v1: common-reader LER vs uniform Top-6/Top-8 (GPU, preregistered) | **COMPLETE** 25 Oct, 12:14 UTC; validation **PASS** (31/31) | `common_reader_v1/` | LER beats Top-6 (+0.0698 F1) and Top-8 (+0.0261 F1) at 97.5%, but **uses more reader input, calls and time** than either |
| 2Wiki alias sensitivity r1/r2 (post hoc, CPU) | COMPLETE; pushed to private branch `alias-sensitivity-2wiki` (443df8d) | `alias_sensitivity/` | Main aggregate F1 conclusions and all 24 adjusted S17 conclusions unchanged; some secondary results change |
| Main-manuscript values under variant B (aliases + primary normaliser) | COMPLETE 23 Oct; not committed | `variant_B_main/` | 596 values exported, with the A values validated against the print; 3 text statements fail under B; `tab:ablation` LaTeX replacement verified |
| Erratum to r2 (contrast coverage) | Found 23 Oct | `variant_B_main/uncovered_contrasts_*` | r2 says 15 of 791 contrasts change; correct is 17 of 972 |
| Supplement S17 verification (CPU) | COMPLETE 21 Oct | `reports/LER_S17_VERIFICATION_REPORT.md`, `review_closure_v1/s17_verification/` | S17 fully reproduced, 126 of 126 values; no correction needed |
| Answer-scoring alias audit (read-only) | COMPLETE 22 Oct | `reports/LER_SCORING_ALIAS_AUDIT.md` | 2Wiki is scored on the single answer without official aliases; the "official" scorer is only an alternative normaliser |
| Review closure: confirmation, four-policy, top-8 control, question-type exclusion | COMPLETE 21 Oct; committed to `tkde-validation`/`main` (d045493) | `review_closure_v1/` | Delivered earlier; included again for completeness |
| CR-v1 alias sensitivity | **NOT STARTED** (allowed now that CR-v1 is final) | n/a | n/a |

## 1. CR-v1: complete results
These results are labelled CR-v1. They must never be pooled with, or shown as one series with, the main evaluation
(+0.1235), the four-policy comparison (+0.0454), FULL_V2, the confirmation runs or the question-type analyses.

### 1.1 Design
The protocol is `common_reader_v1/PROTOCOL.md`, frozen as v1.1 on 21 October 2026 at 05:19 UTC, before any main
execution (sha256 `6df4ceb3…`). It records every change from v1.0.
- **Question:** under one reader contract, does conditional repair beat reading more question-ranked passages for
  every question?
- **Reader:** every policy uses the `GroundedReader` with P1 admission, one retry on NOT_FOUND, and
  `gemma4:latest` (digest `c6eb396d…`) at temperature 0 and seed 42. The server's default thinking is on.
- **Policies:**
  - TOP4, TOP6 and TOP8 read the first 4, 6 or 8 ranked passages for every question.
  - LER uses the same execution's TOP4 and repairs only when its final answer is NOT_FOUND: E0 plus 2 passages from
    `ler_select`, read with the same reader.
  - CR-v1's LER is therefore "LER on a grounded Top-4". It is not the primary pipeline, whose initial read uses
    `AnswerAgent`.
- **Questions and executions:** 4,500 questions (cohorts 101/102/103 × 500 per dataset). There are three
  executions per cohort, nine in all, each a fresh process. Questions are shuffled, and unit order is balanced per
  execution (`schedule_check.json`).
- **Analysis:**
  - Each question's score is the mean over its three executions.
  - The aggregate is the mean over the nine cohort × dataset strata.
  - One paired stratified bootstrap over questions: 20,000 replicates, seed 20261002.
- **Primary contrasts:** LER − TOP6 and LER − TOP8 on aggregate end-to-end F1 (project scorer).
  - Intervals are Bonferroni 97.5%.
  - Decision rule: a lower bound above 0 means LER is higher; an upper bound below 0 means LER is lower; anything
    else means no difference is established.
  - **No equivalence margin is defined, and no tie may be claimed.**
- **v1.0 → v1.1:**
  - v1.0 stopped at its cache-isolation gate during the smoke: Ollama 0.34.2 retains several prompt prefixes.
  - The author accepted prompt caching, and it is reported in `analysis/cache.csv`.
  - The schedule claim was corrected: balance holds per execution, not per question.
- **Scoring:** all CR-v1 numbers use variant A (2Wiki scored against its single answer). See section 6.

### 1.2 Validation
`analysis/validation.json` reports status PASS, with 31 of 31 gates passing:
- all nine executions are COMPLETE, with 1,500 unique questions each;
- one Ollama version, one model digest, one protocol hash, identical code hashes and an identical configuration;
- backbone hashes match the frozen AV2/AV3 rows;
- displayed Top-K passages equal the recorded ranking[:K];
- repair happens if and only if TOP4's final answer is NOT_FOUND, and LER's answer equals TOP4's when there is no
  trigger;
- the schedule and unit positions are as frozen, and the clocks are positive;
- each read uses 1 or 2 calls;
- every referenced request exists exactly once, with no error, `done_reason` stop, no overflow risk and server
  metadata recorded;
- tokens reconcile with the request log;
- no unit flush in any scored execution;
- LER's selections agree with the four-policy LER_k2 selections;
- the bridge-comparison sensitivity is computable.

The driver log shows every execution completing on its first attempt (rc=0), and the analysis finished with rc=0.

### 1.3 Primary results (aggregate end-to-end F1)

| Contrast | Δ F1 | 95% CI | 97.5% CI (decision) | Decision |
|---|---|---|---|---|
| **LER − TOP6** | **+0.0698** | [+0.0615, +0.0782] | [+0.0603, +0.0794] | **LER higher** |
| **LER − TOP8** | **+0.0261** | [+0.0186, +0.0334] | [+0.0175, +0.0346] | **LER higher** |

### 1.4 Policy levels (per-question means over executions; F1 / EM)

| Policy | Aggregate | Cohort 101 | Cohort 102 | Cohort 103 | HotpotQA | 2Wiki | MuSiQue | Abstentions per execution (of 4,500) |
|---|---|---|---|---|---|---|---|---|
| TOP4 | 0.5079 / 0.4319 | 0.5085 | 0.4979 | 0.5173 | 0.7107 | 0.4973 | 0.3157 | 1,709.0 |
| TOP6 | 0.5639 / 0.4816 | 0.5669 | 0.5527 | 0.5722 | 0.7240 | 0.6046 | 0.3632 | 1,414.7 |
| TOP8 | 0.6076 / 0.5247 | 0.6030 | 0.6050 | 0.6148 | 0.7422 | 0.6918 | 0.3889 | 1,186.7 |
| LER | 0.6337 / 0.5467 | 0.6253 | 0.6191 | 0.6569 | 0.7618 | 0.7253 | 0.4141 | 1,028.0 |

Cohort and dataset columns are F1. All per-execution levels and the official-scorer levels are in
`analysis/policy_levels.csv`. Per-question answers and scores for all 54,000 policy × question × execution
combinations are in `analysis/policy_scores.csv`.

### 1.5 Secondary contrasts (95% CI; the 97.5% intervals are in `analysis/paired_contrasts.csv`)
- **EM, aggregate:**
  - LER − TOP6: +0.0650 [+0.0567, +0.0735];
  - LER − TOP8: +0.0220 [+0.0144, +0.0294].
- **Other aggregate F1 contrasts:**
  - LER − TOP4: +0.1258 [+0.1172, +0.1345] (a CR-v1 estimand, not the manuscript's +0.1235);
  - TOP6 − TOP4: +0.0560;
  - TOP8 − TOP4: +0.0997;
  - TOP8 − TOP6: +0.0437.
- **Per cohort, F1:**
  - LER − TOP6: +0.0584, +0.0663 and +0.0847, all excluding 0 at 97.5%.
  - LER − TOP8:
    - cohort 101: +0.0222 [+0.0101, +0.0344];
    - **cohort 102: +0.0140 [+0.0012, +0.0268]. Its 97.5% interval [−0.0006, +0.0286] includes 0, so this result
      is uncertain;**
    - cohort 103: +0.0421 [+0.0285, +0.0553].
- **Per dataset, F1 (every interval excludes 0 at 97.5%):**
  - LER − TOP6: HotpotQA +0.0378, 2Wiki **+0.1207**, MuSiQue +0.0509;
  - LER − TOP8: HotpotQA +0.0196, 2Wiki +0.0335, MuSiQue +0.0252.
- **Prespecified sensitivity, excluding the 329 2Wiki bridge-comparison questions:**
  - LER − TOP6: +0.0476 [+0.0402, +0.0552];
  - LER − TOP8: +0.0225 [+0.0153, +0.0296].
  - Both are smaller than the full-sample contrasts and still positive at 97.5%.

### 1.6 Variation between executions
- **Per-execution F1 deltas within each cohort** (all nine positive for both contrasts):

  | Contrast | Cohort 101 | Cohort 102 | Cohort 103 |
  |---|---|---|---|
  | LER − TOP6 | 0.0575 / 0.0568 / 0.0608 | 0.0716 / 0.0657 / 0.0617 | 0.0843 / 0.0822 / 0.0876 |
  | LER − TOP8 | 0.0233 / 0.0229 / 0.0204 | 0.0193 / 0.0125 / 0.0102 | 0.0439 / 0.0344 / 0.0479 |

- **Within-cohort SD:**
  - LER − TOP6: 0.0021, 0.0050 and 0.0027;
  - LER − TOP8: 0.0016, 0.0047 and 0.0069.
- **Each cohort-execution with its own interval:**
  - LER − TOP6: 9 of 9 exclude 0 at 95%.
  - LER − TOP8: 7 of 9 exclude 0. **The two that include 0 are cohort 102, executions 2 and 3.**
- **Execution-index aggregates, F1** (all exclude 0 at 97.5%):
  - LER − TOP6: 0.0712, 0.0683 and 0.0700;
  - LER − TOP8: 0.0288, 0.0233 and 0.0262.
- **Exploratory two-stage bootstrap** (executions within cohort, then questions; 5,000 replicates, seed 20261003),
  97.5% intervals:
  - LER − TOP6: [+0.0597, +0.0797];
  - LER − TOP8: [+0.0166, +0.0356].
- **Same answer in all three executions:**
  - TOP4: 3,927 of 4,500 (87.3%);
  - TOP6: 3,852 (85.6%);
  - TOP8: 3,847 (85.5%);
  - LER: 3,860 (85.8%).

### 1.7 Answer changes relative to the same execution's TOP4 (summed over nine executions)
Source: `analysis/transitions_vs_top4.csv`.
- **LER:**
  - abstention → exact: 1,549;
  - abstention → partial: 260;
  - abstention → zero-overlap: 234;
  - both abstain: 3,084;
  - every answered TOP4 is preserved (8,373 unchanged), by construction and as checked.
- **TOP8:**
  - abstention → exact: 1,450;
  - it also **loses 403 exact TOP4 answers**: 210 exact → abstention and 193 exact → non-exact.
- **TOP6:** abstention → exact 898; it loses 413 exact answers (202 + 211).

Uniform larger contexts therefore both recover and disturb answers, whereas LER only adds.

### 1.8 Resources (per question over the complete workload, averaged over executions) — unfavourable to LER

| Policy | Reader input tokens | Output tokens | Reader calls | Measured time (s) | Cross-encoder pairs |
|---|---|---|---|---|---|
| TOP4 | 1,041 | 920 | 1.387 | 7.62 | 0 |
| TOP6 | 1,341 | 935 | 1.327 | 7.80 | 0 |
| TOP8 | 1,609 | 935 | 1.282 | 7.87 | 0 |
| LER | 1,656 | 1,368 | 1.996 | 11.46 | 4.22 (11.10 per trigger; trigger rate 38.0%) |

- **LER − TOP6:**
  - input tokens +315 [+292, +338];
  - reader calls +0.67;
  - measured time +3.65 s [+3.50, +3.81].
- **LER − TOP8:**
  - input tokens +47 [+23, +71];
  - reader calls +0.71;
  - measured time +3.59 s [+3.43, +3.75].
- **Output tokens** include the server's default thinking.
- **Other costs:**
  - LER's selection and scoring takes 0.087 s per question.
  - The shared question-ranking re-score (0.169 s per question) is outside every policy.
- **Caching:** measured times include prompt caching, as accepted in v1.1. See `cache.csv` and `memory.csv`.
- **Displayed passages:**
  - TOP4: 3.998;
  - TOP6: 5.995;
  - TOP8: 7.990;
  - LER repair: 5.996.
- **Truncation:** 1.2–1.5% of displayed passages are clipped.
- **Maximum prompt tokens:** 1,855 (TOP4), 2,531 (TOP6), 2,951 (TOP8) and 2,337 (LER).

### 1.9 What CR-v1 means for the manuscript
1. **Supported:**
   - Under one grounded reader, conditional LER (at most 6 passages) is more accurate than uniformly reading 6 or 8
     question-ranked passages: F1 is primary and EM secondary.
   - The result holds on every dataset and after excluding bridge-comparison questions, and the contrast is
     positive in every execution.
   - This answers the reviewer question that Supplement S9 and L2269–2271 leave open: "do not establish that
     conditional repair is … more efficient than using a larger initial context".
2. **Not supported, and unfavourable:**
   - In CR-v1, LER costs more than uniform Top-6 or Top-8: more reader input tokens, more output tokens, about 0.7
     more reader calls and about 3.6 s more per question, plus cross-encoder scoring.
   - Any efficiency claim against uniform larger contexts would be false. The accurate summary is "more accurate but
     more expensive than uniform Top-6/Top-8 under a common reader".
   - The manuscript's token-saving claims (L1684–1686: 50.6% fewer prompt tokens) are relative to **whole-pool
     rereading** within the primary pipeline, a different comparison that CR-v1 does not change.
3. **Uncertain:**
   - LER − TOP8 in cohort 102 at the adjusted level.
   - Two cohort-102 executions whose own intervals include 0.
   - The size of the TOP8 margin, +0.0261, is modest.
   - Do not describe non-significant subsets as ties or equivalence.
4. **Keep estimands separate:**
   - CR-v1 LER − TOP4 (+0.1258) is not the main result (+0.1235).
   - CR-v1 LER − TOP6 and LER − TOP8 are not the four-policy contrasts (+0.0454 against Append two, a conditional
     control).
   - CR-v1's absolute scores differ from the main tables because the initial reader differs.
5. **2Wiki dependence:**
   - LER − TOP6 is largest on 2Wiki (+0.1207).
   - The alias sensitivity on CR-v1 (section 6) should be run before final wording.

## 2. 2WikiMultihopQA alias sensitivity (r1 and corrected r2)
Folder: `alias_sensitivity/`. Read `alias_sensitivity_v1_r2/README.md` and `REPORT_r2.md` first.
- **What was done:** saved predictions were rescored with the official 2Wiki aliases and demonyms (`id_aliases.json`
  from the authors' `data_ids.zip`, joined on `answer_id`; 1,500 of 1,500 questions joined).
  - Variants: A = original references with the primary normaliser (as reported); B = aliases with the primary
    normaliser; C = original references with the alternative normaliser; D = aliases with the alternative
    normaliser.
  - D reproduces the 2Wiki answer metrics of `2wikimultihop_evaluate_v1.1.py` (6,635 of 6,635 predictions agree),
    with our abstentions scored 0. **It is not the complete official evaluation.**
- **Precise conclusion (r2):** these keep their sign and zero-exclusion under A→B and C→D:
  - the main aggregate F1 comparisons (main recovery per cohort, four-policy Families A and B, bridge-comparison
    exclusion, confirmation, top-8 control, external and transfer);
  - all 24 adjusted S17 conclusions.
- **Secondary results that change:** these are listed in r2, section 3, including two at adjusted levels.
- **Validation:** `alias_sensitivity_v1_r2/verification/` records six checks, all PASS: archive integrity, 1,180
  originals unchanged, summaries and map reproduced, evaluator identity, and the historical AV0 copies.
- **Harness correction:** documented in `REPRODUCE.md`. `score_v2.py` and `av0_rescore.py` must run in module mode
  so the patch reaches their scorer classes.

## 3. Main-manuscript values under variant B
Folder: `variant_B_main/`. Read `VARIANT_B_MAIN_RESULTS.md` first.
- **Contents:**
  - `variant_B_main_values.csv` holds all 596 numeric items of the main manuscript: tables plus text lines.
  - Each row carries the printed value, the unrounded A recomputation and whether it reproduces the print, the
    unrounded B value, B at print precision, and its source.
- **Validation:**
  - 498 of 498 recomputable printed values reproduce under A.
  - Three printed percentages (L1567–1571: 6.96%, 7.46%, 6.13%) were computed in the manuscript from rounded table
    entries; unrounded they are 6.97%, 7.45% and 6.12%.
  - The 15 `tab:setup-data` values use no answers and are carried over.
  - Nothing was reconstructed from rounded numbers.
  - No bold/underline mark changes.
- **Headline B values:**
  - F1 0.5114 → 0.6357, a gain of 0.1243, or 24.3% relative (24.5% printed);
  - EM 0.4271 → 0.5384, a gain of 0.1113, or 26.1%;
  - LER − Append two: 0.0455 [0.0382, 0.0529], or 7.75% relative (7.84% printed);
  - retention 89.8%;
  - penalty analysis: 0.0389 [0.0158, 0.0616], and −0.0064 [−0.0282, 0.0158] after exclusion;
  - LER − Search-o1: −0.0107 [−0.0573, 0.0359], so the F1 gap is 1.72%, not 0.65%.
- **Three text statements fail under B, all against LER** (`variant_B_text_claims.csv`, with suggested wording in
  the report):
  1. **L1571–1572:** LER − k=4 (no retry) becomes +0.0277 [−0.0008, 0.0579], which includes 0.
  2. **L1690:** the cohort-1 EM difference against whole-pool rereading becomes −0.0100 [−0.0193, −0.0007].
     Whole-pool rereading is now favoured in F1 and EM in every cohort.
  3. **L1702–1704:** cohort-1 2Wiki LER − whole-pool F1 becomes −0.0170 [−0.0330, −0.0020].
- **`tab:ablation`:**
  - `tab_ablation_B/tab_ablation_B.tex` is a complete LaTeX replacement. It keeps the original executions: the
    cohort-1 ranking ablation and the three-block means for cohorts 2–3, not the four-policy runs.
  - It was verified a second time from the raw per-question records: 69 of 69 A cells reproduce the print, 30 of 30
    B cells match the harness, and Title only's 532 was re-derived.
  - Its text statements (L1376–1392) all hold.
- **Erratum to r2:**
  - `summarize.py` skipped intervals stored without a `delta` key. 181 further intervals exist, two of which change:
    item 3 above, and a trivial sign change within 0.
  - The correct count is 17 of 972, not "15 of 791". The r2 files themselves were left unchanged.

## 4. S17 verification and the scoring audit
Both reports are in `reports/`.
- **S17:**
  - The saved-data analysis was rerun: 40 of 40 checks PASS.
  - 17 of 18 result files are byte-identical; the 18th differs only in version strings.
  - All 13 inputs equal their server originals.
  - All 126 S17 values agree at the printed precision. **No correction is needed.**
  - The reproduced outputs are in `review_closure_v1/s17_verification/`, without the human-audit files.
- **Audit:** the primary scorer takes the max over references for EM and F1 independently.
  - MuSiQue uses answer + aliases.
  - HotpotQA and 2Wiki use the single answer, and 2Wiki has no official alias set.
  - The scorer labelled "official" is an alternative normaliser and must not be called the official evaluation.
  - The manuscript's metric sentence (L1046–1048) should state this. See r2, section 5, for the recommended
    sentences.

## 5. Repository state
- **LER repo (private):**
  - `main` = `tkde-validation` = d045493, which includes the review closure and the question-type exclusion.
  - `alias-sensitivity-2wiki` = 443df8d (alias sensitivity r1/r2), pushed and not merged.
- **Not committed anywhere yet:** the variant B folder, the CR-v1 results and the CR-v1 code. The CR-v1 code is in
  `common_reader_v1/code/` of this package.
- **RECOVER (lab) repository:** not updated for any of this work.

## 6. Open tasks and decisions
1. **CR-v1 alias sensitivity** (CPU only, allowed now). Rescore `analysis/policy_scores.csv` answers under variant B,
   and if wanted under D, through `analyze_common_reader.py`, with outputs redirected.
   - First reproduce variant A byte for byte, then run the aliases.
   - CR-v1's frozen code and outputs must not change.
2. **Manuscript decisions for the author:**
   - Whether to adopt variant B (or keep A and report B as a sensitivity analysis). If B is adopted, apply the three
     statement changes and the replacement values.
   - How to report CR-v1, including its resource result.
   - Whether to add the scoring-rule sentence.
3. **Repository:** whether to commit the variant B folder, CR-v1 and an r3 alias report (with the 17-of-972
   correction), and whether to merge `alias-sensitivity-2wiki`.
4. **DCR:** stays stopped until the author decides.

## 7. Package contents

| Folder | Contents | Excluded (stays on the server) |
|---|---|---|
| `common_reader_v1/` | `PROTOCOL.md` (v1.1) and `PROTOCOL_v1.0.md` with hashes; `schedule_check.json`; smoke question lists; `analysis/` complete, including `policy_scores.csv` (all answers and scores); per-execution `run_manifest.json` and `status.txt`; `logs/`; `profile/*_resources.json`; `code/` (runner, analysis, driver, schedule and smoke checks, tests) | Raw `rows.jsonl` (≈130 MB) and `requests.jsonl` (≈330 MB, prompts and responses), whose SHA-256 are in `analysis/validation.json`; memory sample streams |
| `alias_sensitivity/` | `alias_sensitivity_v1/` (the r1 archive subset: SPEC, mapping, code, summaries, validation, tables, manifests, r1 report) and `alias_sensitivity_v1_r2/` (README, REPORT_r2, REPRODUCE, verification, licence) | `data_ids.zip` (259 MB, third-party); regenerated run trees |
| `variant_B_main/` | Scripts, `variant_B_main_values.csv`, claims, tables, mark changes, the erratum audit, `tab_ablation_B/` (LaTeX and verification), the report | none |
| `review_closure_v1/` | Every non-`.jsonl` file: four-policy analysis, confirmation, top-8 control, mechanism, accounting, dataset statistics, question types and exclusion, closure report, scripts, S17 verification | Raw `.jsonl` records (≈193 MB); `human_audit_*` files |
| `reports/` | The handover reports: r1, r2, variant B, `tab:ablation` LaTeX, scoring audit, S17 verification, and the CR-v1 protocol and status notes | none |
