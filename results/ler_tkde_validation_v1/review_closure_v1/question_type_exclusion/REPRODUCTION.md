# Question-type exclusion analysis: server reproduction

21 October 2026. Status: **COMPLETE, reproduced**. Exploratory question-type sensitivity analysis of the
four-policy comparison, specified after the primary evaluation (not pre-registered). CPU only; no model call,
no rescoring, no change to any saved answer or to the primary full-sample results.

## Received
- `LER/GPT_Feedback/LER_question_type_exclusion_analysis_oct21.zip` (sha256 `a76db41d…0cdd`), unpacked here
  unchanged: `README.txt`, `REPORT.txt`, `SHA256SUMS.json`, `analyze_exclusion.py` (sha256 `5a92c563…7cc1`),
  `inputs/`, `results/`. `SHA256SUMS.json` verifies all 16 listed files. The same script is kept with the other
  review-closure scripts as `tkde_validation/review_closure_v1/analyze_question_type_exclusion.py` (byte-identical).
- Every input is byte-identical to the server record it was taken from:

| Supplied input | Server record |
|---|---|
| `inputs/policy_scores.csv` | `four_policy/analysis/policy_scores.csv` |
| `inputs/original_paired_contrasts.csv` | `four_policy/analysis/paired_contrasts.csv` |
| `inputs/manifests/cohort10{1,2,3}/run_manifest.json` | `four_policy/cohort10{1,2,3}/run_manifest.json` |
| `inputs/LER_question_type_map.zip` | `LER/GPT_Feedback/LER_question_type_map.zip` (export of `question_types/`) |

## Command (run from this folder)
```
python analyze_exclusion.py --map-zip inputs/LER_question_type_map.zip --scores inputs/policy_scores.csv \
  --manifest-root inputs/manifests --reference-contrasts inputs/original_paired_contrasts.csv --out reproduced_results
```
Server run: Python 3.10.19, NumPy 2.2.5 (`care` environment), about 95 s. The supplier used Python 3.12.14 and
NumPy 2.3.5. Run twice, with identical output both times. Result: `VALIDATION PASS`, 34 checks.

## Verified
- 329 excluded bridge_comparison questions (105 / 106 / 118 in cohorts 101 / 102 / 103); 4,171 remain.
- Nine cohort × dataset strata keep equal weight 1/9; the 2Wiki strata hold 395 / 394 / 382 questions and the
  other six hold 500 each. The estimate is therefore not the pooled mean over 4,171 questions.
- The full-sample aggregate estimates and 95% intervals (three contrasts × F1, EM, official F1) reproduce the
  campaign's `paired_contrasts.csv` within 1e-12.
- After exclusion, end-to-end dataset-macro F1, LER minus control (paired bootstrap, 20,000 replicates, seed
  20261002):

| Contrast | ΔF1 [95%] | 98.3333% (three contrasts) | Relative | ΔEM [95%] |
|---|---|---|---|---|
| LER − Append two | +0.0222 [+0.0159, +0.0286] | [+0.0145, +0.0300] | 3.78% | +0.0186 [+0.0124, +0.0249] |
| LER − Append four | +0.0037 [−0.0018, +0.0093] | [−0.0031, +0.0106] | 0.61% | +0.0017 [−0.0037, +0.0071] |
| LER − Title only | +0.0118 [+0.0069, +0.0167] | [+0.0059, +0.0178] | 1.96% | +0.0110 [+0.0063, +0.0159] |

- Policy F1 / EM after exclusion: Append two 0.5880 / 0.4825; Append four 0.6065 / 0.4993; Title only
  0.5985 / 0.4900; LER 0.6102 / 0.5010 (full sample: 0.5789, 0.6154, 0.6084, 0.6243 F1).
- Share of the original summed F1 gain carried by the 329 excluded questions (original weights): 56.8% over
  Append two, 70.6% over Append four, 26.7% over Title only.
- Independent check: the point estimates, stratum sizes and shares above were also recomputed directly from
  `question_types/question_type_map.csv` and `four_policy/analysis/policy_scores.csv` without the supplied script,
  with the same values.

## Comparison with the supplied `results/`
- Byte-identical: `paired_contrasts.csv`, `policy_scores_summary.csv`, `stratum_scores.csv`, `type_counts.csv`,
  `wins_losses.csv`.
- `gain_concentration.csv`: two values differ in the last floating-point digit (for example 204.3300856148682
  supplied, 204.33008561486824 here). The likely cause is that Python 3.12 sums floats with compensated
  summation and Python 3.10 does not. Every share is unchanged to 15 significant digits.
- `validation.json`: the runtime block differs, as expected. The supplied file also has a `replication_scope` key
  that the supplied script does not write, so it was added after the run. Its text agrees with the reproduction.

## Interpretation (binding for any write-up)
- The aggregate gains over Append two and Title only survive the exclusion, including the three-contrast
  Bonferroni adjustment.
- The advantage over Append four becomes uncertain: its interval includes zero. This does not establish
  equivalence.
- The excluded questions carry 56.8%, 70.6% and 26.7% of the original matched F1 gains over Append two, Append
  four and Title only. These percentages concern matched-selection gains, not the complete repair-policy gain
  over the RAG baseline.
- The exclusion was specified after the primary evaluation; it is an exploratory sensitivity analysis and does not
  replace the primary full-sample results (`four_policy/analysis/FINDINGS.md`).
- Title guidance remains active in every policy, and the remaining benchmarks are still Wikipedia-derived; the
  analysis does not show title-independent or non-Wikipedia generalization.
- Bootstrap intervals measure question-sampling uncertainty given the saved outputs, not execution variation.
