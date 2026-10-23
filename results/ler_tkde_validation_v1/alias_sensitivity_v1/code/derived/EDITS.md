# Edits to the copied analysis scripts (post hoc alias sensitivity)

- `s17_variant.py` = `review_closure_v1/s17_verification/analyze_saved_data.py` with: input and output folders taken from `S17_INPUTS` / `S17_OUT`; the checks 'original baseline reproduced' and '<policy> F1 reproduced' (archived F1 values) run only when `S17_REQUIRE_ORIGINAL=1` (variant A). Nothing else changes.
- `exclusion_variant.py` = `review_closure_v1/question_type_exclusion/analyze_exclusion.py` with: the checks 'score-file SHA256 matches supplied type-map metadata' and 'full replication:*' run only when `EXCL_REQUIRE_ORIGINAL=1` (variant A). Nothing else changes.
