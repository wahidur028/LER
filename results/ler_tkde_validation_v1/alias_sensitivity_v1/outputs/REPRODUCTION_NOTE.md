# Reproduction gate for variants A and C (existing references)

The archived scoring code paths were rerun with the existing references, outputs redirected (`outputs/existing/`).
Detailed comparisons are in `reproduction_check.json`, plus the E8 rows below.

**Result: PASS. Every archived score value is reproduced.**

| Steps | Outcome |
|---|---|
| 41 of 45 main steps | Byte-identical |
| All 8 historical outputs (E8) | Byte-identical |
| S17 variant A | Byte-identical to the verified S17 reproduction (18 files) |
| Bridge-comparison exclusion, variant A | 6 of 7 files byte-identical; `validation.json` differs only in `script_sha256` (an edited copy was run; all 34 checks equal) |

The four main steps that are not byte-identical differ for reasons unrelated to scoring:

| Step | File | Difference | Cause |
|---|---|---|---|
| E2 four-policy | `cohort_accuracy.csv` | 7 cells in `trigger_macro_f1` / `trigger_macro_em`, at most 1.1 × 10⁻¹⁶ | Floating-point summation order; every contrast file is byte-identical |
| E7 conditional top-8 | `conditional_top8_comparison.json` | Byte order only; the parsed JSON is equal | Dictionary key order in serialisation |
| E7 context policies | `context_policy_comparison.json` | Byte order only; the parsed JSON is equal | Dictionary key order in serialisation |
| E7 closure report | `sources.json` | 7 input-path strings | The shadow directory's paths are recorded; every CSV is byte-identical |

Variants B and D were computed only after this gate.

## Harness defect found and corrected before interpretation
- **What happened:** in the first alias run, two steps ran their script directly as the main program: E1 main
  recovery (`score_v2.py`) and E8 historical headline values (`av0_rescore.py`). Each script then defined a fresh,
  unpatched copy of its scoring class, so those two steps silently used the existing references.
- **How it was caught:** the change log showed zero changed scores for exactly those steps, while other steps
  scoring the same answers showed changes.
- **Fix:** both steps now import the script as a module and call its `main()`, so the patched class is used.
- **Re-check:** both steps were rerun with the existing references, and the archived outputs were reproduced byte
  for byte. They were then rerun with the official aliases (58, 64 and 66 changed score records for cohorts
  101–103; 206 for `av0_rescore`).
- **Status of other steps:** the other steps import the scoring class from its module, so the patch reached them.
  Their change logs confirm it.

## Integrity
All 1,180 original files were hashed before and after the analysis, with identical hashes
(`../originals_before.sha256`, `../originals_after.sha256`). They cover:
- the results tree, without the live common-reader folder;
- the scoring code;
- the frozen question files.

That includes every saved prediction file.
