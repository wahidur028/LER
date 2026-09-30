# Annotation instructions

141 items, two annotators, independently. Do not confer until both sheets are complete.

You see a question, a proposed answer, and the identifiers of the evidence passages the system used.
You do **not** see which system produced the answer or what the reference answer is. That is deliberate.

For each item record two labels.

**correct** — is the proposed answer a correct answer to the question?
  * `correct` — right, including a differently worded but equivalent form (e.g. "1986 to 2013" for
    "from 1986 to 2013"; "Lee Hazlewood" for "Barton Lee Hazlewood").
  * `partial` — right entity or value but incomplete or over-specified in a way that changes meaning.
  * `incorrect` — wrong, or answers a different question.

**supported** — do the listed evidence passages state or entail the answer?
  * `full` — a passage states it, or two passages together entail it.
  * `partial` — related but a step is missing.
  * `none` — the evidence does not support it.

The two labels are independent: an answer can be correct but unsupported (the model knew it from
pre-training) or supported but incorrect (the evidence was misread).

When both sheets are done, score with:

    python exp_e5_score_human.py \
        --sheet-a sheet_annotator_A.csv --sheet-b sheet_annotator_B.csv --key key.csv

That reports Cohen's kappa, the adjudicated rates, and agreement with both the benchmark and the
automatic judge.
