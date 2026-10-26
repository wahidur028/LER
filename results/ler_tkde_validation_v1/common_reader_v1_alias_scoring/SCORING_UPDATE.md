# CR-v1 scoring update after the protocol freeze: official 2WikiMultihopQA aliases and demonyms

**Recorded:** 26 October 2026, before any CR-v1 rescoring.

**What this is:** a scoring update to the completed and frozen CR-v1 study. It is not a protocol amendment and not a
new execution.
- The frozen protocol (`common_reader_v1/PROTOCOL.md` v1.1, sha256 `6df4ceb3d70da1ce…`) is not edited.
- The frozen outputs (`common_reader_v1/analysis/`, `c10*_e*/`) are not edited.
- No model inference is run.

## Reason
The revised manuscript (`LER_manuscript_oct-26.tex`, Metrics paragraph) now scores 2WikiMultihopQA against its
reference answer plus the official aliases and demonyms, for every experiment. CR-v1 was frozen and scored before
that decision, against the single 2Wiki answer. It is rescored here so that it uses the same reference sets as the
rest of the manuscript.

## The change
- **2Wiki references:** each 2WikiMultihopQA reference list becomes [answer] plus the aliases and demonyms of the
  record's `answer_id`.
  - The aliases and demonyms come from `id_aliases.json` in the authors' `data_ids.zip` (sha256 `664013d3…`).
  - The joined lists are in `alias_sensitivity_v1/mapping/alias_refs.json` (sha256 `a7bd020a…`), joined on `_id`
    for 1,500 of 1,500 questions.
- **Unchanged references:** HotpotQA uses its single answer and MuSiQue uses its answer plus supplied aliases.
- **Variants:**
  - **B** = the primary (project) normaliser with the alias references. It is the scoring of the revised
    manuscript.
  - **D** = the alternative normaliser with the alias references. It reproduces the 2Wiki answer EM/F1 of the
    authors' `2wikimultihop_evaluate_v1.1.py`, with our abstentions scored zero; it is not the complete official
    evaluation.
  - **A** (project normaliser, single 2Wiki answer) is the frozen result, and **C** is its alternative-normaliser
    counterpart.
- **Mechanism:** the archived reference patch `alias_sensitivity_v1/code/alias_patch.py` (sha256 `29a5adde…`). It
  extends `score_v2.GoldV2` reference lists in a fresh process. The scoring code itself is unchanged:
  - `score_v2.py` `7a539bdc…`;
  - `metrics_answer.py` `5476d071…`;
  - `analyze_common_reader.py` `9741e47b…`.

## Unchanged by this update
- **Inputs:** the saved predictions, the nine executions, the 4,500 questions and their strata.
- **Analysis:** the per-question mean over three executions, and the nine equally weighted cohort × dataset strata.
- **Bootstraps:** 20,000 replicates with seed 20261002 and index quantiles; the two-stage bootstrap with 5,000
  replicates and seed 20261003.
- **Comparison families and rules:**
  - the primary contrasts (LER − TOP6 and LER − TOP8 on aggregate F1);
  - Bonferroni 97.5% intervals and the decision rule;
  - no equivalence margin;
  - every secondary contrast, the bridge-comparison exclusion, the execution analyses, the transitions and the
    resources.

## Procedure
1. **Reproduction gate:** run the frozen `analyze_common_reader.py` unchanged, with the existing references, on a
   read-only shadow of the study. Its output must equal the frozen `analysis/` byte for byte, except
   `validation.json` `runtime_s`.
2. **Alias rescoring:** run the same script with the alias references, giving B (project columns) and D (official
   columns) in one run. Log every changed (EM, F1).
3. **Independent checks:**
   - rescore every saved answer outside the harness;
   - D must equal the authors' evaluator on CR-v1's 2Wiki answers;
   - resource, cache, memory and displayed-passage files must be identical under A and B;
   - LER's measured time must enclose its selection and cross-encoder scoring.
4. **Report:** every conclusion whose decision, sign or zero exclusion changes, favourable or not.

## Reporting rule
- The B results become CR-v1's manuscript results, matching the revised manuscript's scoring.
- The frozen A results stay the study's record and are reported next to B, labelled as scored before this update.
- D is reported as the alternative-normaliser sensitivity.
- No result is pooled with any other study.
