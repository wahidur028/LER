# Errata: revisions r2 and r1 of the additional-experiment package

Revision r2 is dated 2026-11-02. Scope: metadata and documentation. **No prediction, score, estimate, interval, population or
resource value changed.** No inference was run, and neither manuscript was edited. The original package and r1 stay as they were.

| Package | SHA-256 |
|---|---|
| Original | `099291dee766f0a6fe377e37c6e116f2ae3fc1b2885358c2bda73c3cbe063408` |
| r1 | `f5d8e12b2bc20c05bf1221b30cc192c235310668c3927313043958c7bc0e1bf0` |

# Revision r2

## 1. Primary classification

r1 left the five variant D F1 rows with `family = primary`. `PROTOCOL.md` section 5 makes variant B primary and variant D sensitivity.

Only rows with variant B, metric F1 and one of the five contrasts in `PROTOCOL.md` section 5 are primary now. `code_r2/score_addexp.py`
is the generator; the frozen `code/score_addexp.py` stays as it was. Regenerate only through this revision's `analysis/reproduce.sh`.

| Rows | `family` | `bonf_status` |
|---|---|---|
| Variant B, F1, the five | `primary` | `primary_family_m5` |
| Variant B, other rows | `secondary` | `descriptive_m5_tail_quantiles_no_prespecified_family` |
| Variant D, F1, the five | `sensitivity` | `sensitivity_variant_D_primary_adjustment_repeated_not_primary_inference` |
| Variant D, other rows | `sensitivity` | `sensitivity_variant_D_descriptive_m5_tail_quantiles_no_prespecified_family` |

Rows blank in the top-level CSV stay blank, with `bonf_status = not_reported_nominal_only`. `results.json` gains `in_primary_family`,
and `primary_family` gains `variant`. The variant D rows keep their intervals: the five F1 rows repeat the primary adjustment as a
sensitivity check, and the others are descriptive.

## 2. Ledger entry IRG-11

`SOURCE_AND_ADAPTATION_LEDGER.csv` said a response without a marker fell back to its "last non-empty line". The frozen code never did
that, and `PROTOCOL.md` section 4 states the rule correctly. Only the IRG-11 implementation cell changed; the parser did not.

The executed parser (`code/iterretgen_lib.py`):

* **Marker present:** the answer is the text after the first marker on that line. The ledger's "last marker" was also inexact.
  An answer on the next line is not captured.
* **No marker:** the fallback reads y_t, which is the response cut at any new `Question:` block. It accepts an answer only when y_t has
  exactly one non-empty line of at most 10 words. Otherwise the answer is empty.
* **Empty response:** the answer is empty.

**Effect on results: none.** No recorded response used the fallback, so the wrong description matched no recorded answer. Use the
corrected entry for any Supplement S5 text.

## 3. Audit of the Iter-RetGen responses

The claim "All 900 responses at each endpoint have the answer marker" is **true**. `code_r2/audit_irg_responses.py` tests the raw text,
not the saved `parse_status`. The reports are `analysis/secondary/irg_response_audit.json` and `.csv`.

| Endpoint | Executions 1 / 2 / 3 with marker | Missing marker | Empty response | Fallback used | Empty answer |
|---|---|---:|---:|---:|---:|
| T=1 | 300 / 300 / 300 | 0 | 0 | 0 | 0 |
| T=2 | 300 / 300 / 300 | 0 | 0 | 0 | 0 |
| T=3 | 300 / 300 / 300 | 0 | 0 | 0 | 0 |

* Every saved answer reproduces under the frozen parser and under a separately written reparse. Effect on saved answers: none.
* All 2,700 requests ended with `done_reason = stop`, and none had a context-overflow flag.
* 48 of the 2,700 responses contain a later marker after the first marker line. The frozen rule keeps the first line, so the later
  text is not scored.
* The marker branch has no word limit: 270 saved answers exceed 10 words. This is a description, not a parsing failure.
* The audit covers marker presence and parser agreement, not whether an extracted answer is correct. `HANDOVER.md` now says T=3 is
  not explained by missing markers, empty responses or the fallback, in place of "not a parsing artifact".

## 4. Historical and fresh runners: unverified

The package called the 2026-10-04 run "the same LER pipeline" as the fresh Study 3 run. The records do not establish that, so r2 removes
the wording. `analysis/secondary/s5_runner_comparison.json` records the evidence; the verdict is **UNVERIFIED**.

**Consistent with equivalence:**

* The model digest matches, and all backbone manifest fields except the start time match, including its 5 code hashes.
* All 522 pairable requests have identical prompts, system text and options.
* All 86 shared abstentions have the same selections.

**Not established:**

* `arms_v2_runner.py` differs (`fd32d133…` archived, `e72fa2b4…` fresh). By reading the diff, the change is timing fields, an arm this
  run does not use, and output fields. That is not a behavioural test.
* Each manifest hashes only 5 or 6 files.
* No Ollama version recorded with the archived run was found, and neither run records server restarts.
* 106 of the 522 pairs gave different responses from identical prompts. These records do not show why.

**Changes:** the wording in `HANDOVER.md` and `MANUSCRIPT_INTEGRATION.md` entries 5 and 7. In `RESULT_TO_CLAIM.csv`, the row "Three executions
measure between-session variation in Study 3" moves from `contradicted` to `uncertain`, because its only evidence was the archived
difference, which can no longer be attributed to sessions. No number changed.

## Records

| File | Contents |
|---|---|
| `ORIGINAL_PACKAGE_FILES.sha256`, `ORIGINAL_PROVENANCE.sha256` | Original hashes, unchanged |
| `history_r1/` | r1 manifest, verification, changed-file list and code |
| `R2_PACKAGE_FILES.sha256`, `R2_CHANGED_FILES.csv`, `R2_VERIFICATION.json` | r2 hashes, file-by-file status, checks |

# Revision r1

r1 is kept as issued. Its rule for primary status, below, is superseded by section 1 of r2 for variant D. Its verifier and generator
are in `history_r1/`.

Date: 2026-11-02. Scope: statistical metadata only. **No estimate, interval, prediction, population or scoring rule changed.**
No inference was run, and neither manuscript was edited.

## The error

The original package labelled the EM versions of the five primary contrasts as `family = primary`. `PROTOCOL.md` section 5 makes
macro F1 primary and EM secondary, so the five-contrast Bonferroni family contains F1 contrasts only.

| File | Wrong rows |
|---|---|
| `analysis/B/results.json`, `analysis/D/results.json` | 5 EM records each |
| `analysis/B/PRIMARY_CONTRASTS.csv`, `analysis/D/PRIMARY_CONTRASTS.csv` | 5 EM rows each |
| `PRIMARY_CONTRASTS.csv` (top level) | 10 EM rows |

The label did not reach any headline, table, claim or proposed manuscript text, all of which use F1.

## Source

`code/score_addexp.py:160` sets the label inside a loop over both metrics, but tests only the contrast name:

```python
res["contrasts"][metric][n]["family"] = "primary" if n in PRIMARY else "secondary"
```

`analysis/code/write_claims.py:14` then copied that label into the top-level CSV.

## Correction

Primary status now needs both conditions: the metric is F1 and the contrast is one of the five in `PROTOCOL.md` section 5.

* `code/score_addexp.py` is frozen and hash-listed, so it stays as it was. The corrected copy is `code_r1/score_addexp.py`.
* Added fields, none replacing an original value: `scorer_role`, `bonf_status` (CSV) or `bonferroni_status` (JSON), and `primary_family`.

| Example row | `family` | `bonf_status` |
|---|---|---|
| Original: variant B, EM, `LER_minus_ICRQ` | `primary` | not present |
| r1: variant B, EM, `LER_minus_ICRQ` | `secondary` | `descriptive_m5_tail_quantiles_no_prespecified_family` |
| r1: variant B, F1, `LER_minus_ICRQ` | `primary` | `primary_family_m5` |

The estimate and intervals on these rows are unchanged.

## Adjusted EM intervals

They are kept so that every original value is preserved. They are **secondary and descriptive**.

* **Adjustment applied:** the tail quantiles of the F1 family (0.005 and 0.995, a 99 % interval) and `p_bonferroni` = p × 5, capped at 1.
* **Status:** the frozen protocol does not specify an EM family, so these intervals are not multiplicity-controlled inference.
* **Same status:** the `ci_bonferroni` values on secondary F1 contrasts in `results.json` and `analysis/*/PRIMARY_CONTRASTS.csv`.
  The top-level CSV leaves those contrasts blank, as the original did.
* **Separate analyses, labels already correct:**
  * `analysis/secondary/class_contrasts.csv`: EM rows are `secondary_em`. Their `bonf6` columns borrow the quantiles of the six-contrast F1 family.
  * `analysis/secondary/bridge_exclusion.csv`: its intervals are sensitivity results, not part of the primary family.

## One related text correction

`HANDOVER.md` said "All six Class-A F1 and EM Bonferroni intervals include zero", which read as if EM were in that family. It now
separates the three F1 intervals from the three descriptive EM intervals. The conclusion is the same.

## Variant D

The rule above does not depend on the scorer, so the five F1 rows under variant D keep `family = primary`. `PROTOCOL.md` makes
variant B the primary scorer, so those rows now carry `scorer_role = sensitivity`. Primary inference rests on the five rows with
`family = primary` and `scorer_role = primary`.

## Files and provenance

* **Start here:** `R1_CHANGED_FILES.csv` lists each file with its original and r1 hash. `R1_VERIFICATION.json` holds the checks.
* **Original hashes:** `ORIGINAL_PROVENANCE.sha256` and `ORIGINAL_PACKAGE_FILES.sha256`. The original zip, directory, protocol and code were not changed.
* **Corrected hashes:** `CORRECTED_PACKAGE_FILES.sha256`, kept separate. Files in the first two lists may differ from it by design.
* **Reproduce:** `analysis/reproduce.sh` (CPU only, about 15 minutes). It needs this server's project tree, because raw run files stay in `addexp_v1_oct28/runs/`.
