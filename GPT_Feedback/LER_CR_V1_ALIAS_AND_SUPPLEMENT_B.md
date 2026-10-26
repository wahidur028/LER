# CR-v1 final results under alias-inclusive scoring, and supplement-wide variant B replacements

26 October 2026. For the GPT agent integrating results into `LER_manuscript_oct-26.tex` and
`LER_supplementary_oct-26.tex` (neither file was edited). Package: `LER_CR_V1_ALIAS_AND_SUPPLEMENT_B_package.zip`.
CPU only; no model inference; frozen CR-v1 study unchanged (131/131 hashes); DCR stopped.

## A. Common-reader study (CR-v1), scoring update (`common_reader_v1_alias_scoring/`)
- **Record:** `SCORING_UPDATE.md` (sha256 `c54cafb7…`, written before any rescoring) logs this as a post-freeze
  scoring update.
  - The 2Wiki references gain the official aliases and demonyms.
  - **B** (primary normaliser) is the manuscript scoring; **D** (alternative normaliser) is a sensitivity analysis.
  - Questions, execution averaging, bootstrap and comparison families are unchanged.
- **Validation (all PASS):**
  - The frozen analysis reproduces byte for byte with the existing references.
  - The alias run validates 31 of 31 gates and logs 185 changed scores.
  - All 54,000 answers were rescored independently: 0 mismatches.
  - D equals the authors' 2Wiki evaluator on 13,107 answers.
  - Resource, cache, memory and displayed-passage files are identical under A and B.
  - LER's measured time encloses selection plus cross-encoder scoring on all 5,127 repairs.
- **Primary contrasts, B** (aggregate F1, Bonferroni 97.5%), with D in brackets:
  - LER − Top-6: **+0.0699 [0.0605, 0.0796]** (D +0.0690);
  - LER − Top-8: **+0.0261 [0.0175, 0.0345]** (D +0.0254);
  - both decide "LER higher", as under A.
- **What changed:** none of the 144 accuracy contrasts changes sign, zero exclusion or decision. One of 216 per-run
  contrasts does, and it is unfavourable: run c101_e2, LER − Top-8 EM, now has a 97.5% lower bound of exactly 0.
- **Unchanged and unfavourable:** LER uses more resources per question than uniform Top-6 / Top-8:
  - input tokens +315 / +47;
  - output tokens +432 / +433;
  - reader calls +0.67 / +0.71;
  - time +3.65 / +3.59 s.
- **Unchanged and uncertain:** cohort 2's LER − Top-8 interval includes zero at 97.5%.
- **Manuscript-ready material:**
  - `tables/cr_tables.tex`: `tab:common-reader`, with accuracy and resources together, denominators in the caption,
    and paired differences; plus `tab:common-reader-populations`.
  - `tables/cr_tables.md`: execution variation and transitions.
  - `CR_V1_ALIAS_FINDINGS.md`: the short findings report and a suggested results sentence.
- **Keep estimands separate:** the CR-v1 estimand is separate from the answer-recovery gain (0.1243 under B) and the
  matched-selection contrasts.

## B. Supplement-wide variant B replacements (`alias_sensitivity_v1_variantB_supplement/`)
- **Coverage:** all 5,643 printed numbers in `LER_supplementary_oct-26.tex` were classified, with 0 unresolved.
- **Results:**
  - **967 replacements** (`supp_replacements.csv`) in 56 tables and passages. Every one has its A side checked against
    the printed number. Basis: 306 explicit mappings, 521 unique, 140 structural (row and column).
  - **40 cells already B** in the Oct-26 file, confirmed correct. Only `tab:v2-overall` is fully converted, so the
    supplement currently mixes A and B.
  - **Historical audit figures, 1,662 numbers in 65 locations** (`-hist` tables, "Historical …" sections, the
    development phase): keep their original scoring and are listed separately.
- **Text and status changes** (`supp_text_and_status_changes.csv`), three of them unfavourable to LER:
  1. Cohort-1 L − W EM now excludes zero (L737).
  2. Cohort-1 2Wiki L − W F1 now excludes zero, so the "exactly 0.0000" sentence (L769–772) must change.
  3. `tab:abldeltas` "k = 4, no retry … excl. 0" becomes "incl. 0" (L1310).

  Also:
  - the K=8 commitment-change words change from four/one to three/two (L3188–3189);
  - a sign change within zero in `tab:penalty-excluded` (L5028).
- **Report:** `SUPPLEMENT_VARIANT_B_REPORT.md`.

## C. Remaining
- Integrate the CR-v1 table and text, and the supplement replacements; the manuscript author does this.
- The Oct-26 main manuscript's B values were not re-audited against `alias_sensitivity_v1_variantB_main/`. That check
  is available if wanted.
- Nothing is committed or pushed.
