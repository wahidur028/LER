# AV0 — Inputs restored and historical scores reproduced

**Status: COMPLETE_VALID** (no new inference). Scripts: `tkde_validation/av01_audit.py`,
`tkde_validation/av0_rescore.py`. Outputs: `AV0_INPUT_MANIFEST.json`, `AV0_SCORE_COMPARISON.csv`,
`av0_rescore.json`.

## Inputs
* The nine held-out cohort files (3 cohorts x 3 datasets x 500 questions) are on the server and their
  SHA-256 **match the recorded manifest 9/9**; observed n = recorded n = 500 each.
* Cohorts are pairwise disjoint (0 shared IDs in every pair, every dataset) and share **0** IDs with the
  method-relevant exposure lists.
* The public repositories carry the cohort ID lists and hashes, not the benchmark files (licensing and size);
  that is a packaging limitation, not a discrepancy. The E4 cohort files, the six historical union corpora
  and the exposure lists are present and hashed in the manifest.

## Bookkeeping (join on `(dataset, question_id)`)
No duplicate or missing backbone rows; every trigger manifest equals the set of backbone `NOT_FOUND`
answers; every repair file has exactly one row per trigger.

| Cohort | Backbone rows | Triggers | Admitted | Remaining |
|---|---:|---:|---:|---:|
| 101 | 1500 | 483 | 184 | 299 |
| 102 | 1500 | 529 | 216 | 313 |
| 103 | 1500 | 505 | 222 | 283 |
| Total | 4500 | 1517 | 622 | 895 |

## Scores
**79 of 79 historical headline values reproduce** from raw rows to within 5e-4: the main result per
cohort and per dataset, all sixteen cohort-101 ablation arms, the second reader, both open-domain
settings, the four matched-baseline systems, the k-sweep, the adaptive-k arm, and every E1 and E9 context
arm. Bootstrap intervals reproduce to +/-0.0001 (cohort 101: [0.0888, 0.1188] vs published [0.0888, 0.1187]).

## Scorer
The published numbers use the project's `metrics_answer.normalize_answer`, which is SQuAD-*style* but
not the official function: it replaces punctuation with spaces (`"2,615"` -> `"2 615"`), strips non-ASCII
letters, and removes articles before punctuation; the official SQuAD v1.1 / HotpotQA function deletes
punctuation, keeps non-ASCII letters, and the HotpotQA/2Wiki F1 gives yes/no answers no partial credit.
Re-scored under both (`official_scorer_metric` column):

| Cohort | Gain, project scorer | Gain, official scorer |
|---|---|---|
| 101 | +0.1036 [0.0888, 0.1188] | +0.1030 [0.0883, 0.1182] |
| 102 | +0.1228 [0.1072, 0.1386] | +0.1221 [0.1065, 0.1380] |
| 103 | +0.1262 [0.1107, 0.1422] | +0.1258 [0.1103, 0.1418] |

Absolute macro F1 falls by up to 0.009 under the official scorer; **no gain changes by more than 0.0007**.
The manuscript's phrase "official SQuAD-style normalization" must become "SQuAD-style normalization
(project implementation)", with the official-scorer figures reported alongside.

## What AV0 does not establish
That the historical method was the declared method. AV1 shows it was not on 21% of triggers (title-keyed
incumbent reconstruction) and that the backbone itself was title-lossy; reproduction of a number is not
validation of the procedure that produced it.
