# Post hoc 2WikiMultihopQA alias sensitivity: revision r2

**This folder is a post hoc sensitivity analysis, not an original result.** The original LER results stay those
reported in the manuscript and in their own folders. Those results score 2WikiMultihopQA against its single `answer`
field. This analysis rescored the saved predictions with the official alternative answer names, on CPU only, without
new inference and without changing any prediction. It runs four scoring variants:

| Variant | Normaliser | 2Wiki references | Role |
|---|---|---|---|
| A | primary project normaliser (`cessa_phase1/evaluation/metrics_answer.py`) | original `answer` | the original reported results |
| B | primary project normaliser | `answer` + official aliases and demonyms (`id_aliases.json`, via `answer_id`) | sensitivity |
| C | alternative SQuAD/HotpotQA-style normaliser (`score_v2.off_norm` / `off_f1`) | original `answer` | archived alternative scores |
| D | alternative normaliser | `answer` + official aliases and demonyms | sensitivity |

- HotpotQA and MuSiQue references are the same in every variant: `answer`, and for MuSiQue also `answer_aliases`.
- EM and F1 each take their maximum over the references independently. Abstentions score 0.
- **What D is:** D reproduces the 2WikiMultihopQA answer metrics of the authors' `2wikimultihop_evaluate_v1.1.py`,
  with the same references and normaliser. Agreement was verified on every non-abstained saved prediction. Our
  abstentions are scored zero.
- **What D is not:** **not** the complete official evaluation. Supporting-fact, evidence and joint metrics are not
  computed.
- **The "alternative" scorer:** an alternative normalisation only. It must not be described as official evaluation.

## Contents
- `REPORT_r2.md`: the corrected report.
- `REPRODUCE.md`: required inputs, the corrected harness, and the exact CPU-only commands.
- `verification/`: the r2 verification.
  - `verify_r2.py`, `verification.json`: archive integrity, unchanged originals, summaries and reference map
    reproduced, evaluator identity, historical AV0 copies.
  - `hashes.json`: scorer, harness, evaluator, reference-map, dataset-member, specification, summary-table and
    historical AV0 hashes.
- `third_party/`: the Apache-2.0 licence and notice for the material taken from `Alab-NII/2wikimultihop`.

## The r1 archive (unchanged)
`../alias_sensitivity_v1/` holds the following, all left as written:
- `SPEC.md`: written and hashed before any new score.
- `mapping/`: the reference mapping.
- `code/`: the harness and the derived analysis copies.
- `outputs/`: `summary/`, `REPRODUCTION_NOTE.md`, `reproduction_check.json`, `validation_evaluator_*.json`,
  `tables_*`, and the regenerated outputs `existing/` and `aliases/`.
- Hashes of the originals and outputs.
- The r1 report.

## Repository copy
The repository holds a byte-identical subset of the server archive. These stay on the server only:
- `downloads/data_ids.zip`: the third-party dataset, 259 MB.
- `outputs/existing/` and `outputs/aliases/`: regenerated run outputs and shadow trees, about 40 MB, condensed in
  `outputs/summary/`.
- `outputs/tables_*/s17_inputs/`: symlinks to the original inputs.
- `outputs/tables_*/s17_results/human_audit_*`: human-audit material, not used.
- `downloads/hf_*.json`: search records.
- `__pycache__/`.

`verify_r2.py` needs the server tree. In the repository, `sha256sum -c SHA256SUMS.txt` at the root covers every
copied file.

## Scope
- **Covered:** main answer recovery, four-policy selection, question-type and bridge-comparison analyses,
  Supplement S17, FULL_V2 (recent-policy baselines, second reader, context study, ablations, budget sweep, judge),
  open retrieval, the review-closure confirmation and controls, and the historical headline values.
- **Not covered:** the common-reader study (CR-v1). It is added only after its nine executions and its frozen
  primary analysis finish.
