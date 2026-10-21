CONTENTS AND REPRODUCTION

REPORT.txt: findings and scientific limitations.
analyze_exclusion.py: CPU-only analysis of saved scores.
results/: full policy, contrast, stratum, concentration, validation outputs.
inputs/: supplied type-map ZIP, saved campaign scores, reference aggregate
contrasts, and executed run manifests. Original benchmark files and raw
model response logs are not included.

Run from this directory with Python 3.12 and NumPy (tested: 2.3.5):

python analyze_exclusion.py --map-zip inputs/LER_question_type_map.zip --scores inputs/policy_scores.csv --manifest-root inputs/manifests --reference-contrasts inputs/original_paired_contrasts.csv --out reproduced_results

The script does not call a model, update the manuscript, or modify inputs.
Runtime on the analysis host was approximately 95 seconds.
The results are exploratory and post hoc; see REPORT.txt before quoting.
