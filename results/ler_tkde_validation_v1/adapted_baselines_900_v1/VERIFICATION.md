# Verification: 900-question adapted-baseline study (2026-11-13)

All checks are reproducible from the scripts in `code/`. Saved records only, CPU only.

## Check summary

| Stage | Script | Result |
|---|---|---|
| Sample freeze, before any new scored inference | `make_sample.py` | **16/16** pass. Manifest SHA-256 `7e7e5019…`. Checked: 900 unique questions, nine cells of 100, disjoint cohorts, cohort-2 file equal to `head -100` of its cohort file. Protocol frozen 2026-11-10T01:37:05Z (`PROTOCOL_FREEZE.sha256`). |
| Smoke runs (1 question per dataset per runner, cohort 101) | `check_compat.py smoke` | **ALL OK**: configuration, code hashes, model digest and request options identical to the cohort-102 reference runs; no request errors. Excluded from all analysis. |
| Ten new runs (5 methods × cohorts 101, 103) | `check_compat.py main` | **ALL OK**: 300 rows each, unique keys, `STATUS=COMPLETE`, 0 request errors, model `gemma4:latest` only, no configuration, code or option difference from the reference run. |
| Analysis | `analyze_900.py` | **96/96** pass; 0 missing records. |
| Sensitivity S1 | `sensitivity_900.py` | Reproduces the primary values exactly before substituting cohort-2 LER and ICR-Q. |
| Independent recomputation | `recompute_from_export.py` | See the export README: run inside the extracted export. |

### What the 96 analysis checks cover

- **Manifest:** the manifest hash; each cohort's question files cover exactly its 300 IDs.
- **Canonical records:**
  - LER repair rows exist for every subset trigger.
  - ICR exec1 rows exist exactly for the subset triggers, and carry the canonical E0 for every trigger.
  - 83 / 90 / 93 LER triggers in cohorts 101 / 102 / 103.
- **Completeness:** every method has exactly the 900 manifest IDs.
- **Ledger:** no smoke or failed-attempt record is used. The THOR crashed first attempt of 2026-10-07 is excluded.
- **Aggregates:** for every method and metric, the ddof = 1 SD equals the manual formula, and the mean of the cohort macros equals the 900-question dataset macro.
- **Bootstrap:** 9 strata of 100 for every contrast, at the Bonferroni level 99.375%.

## Things verified by hand

- **Cohort-102 values reproduce the 300-question reconciliation exactly** for every baseline: IRCoT 0.5990, Adaptive-RAG-style 0.5781, Search-o1 0.6211, THOR 0.5492, and Iter-RetGen 0.5822 / 0.6728 / 0.6426.
- **No duplicated initial costs.** LER and ICR-Q both add the canonical initial-reading cost once per question, and repair cost only for triggers.
  - ICR attention forward passes are not counted as LLM tokens or calls; they average 796 Hugging Face tokens per question.
  - Iter-RetGen costs are cumulative through T.
- **Full precision.** `per_question.csv` stores full-precision F1 and time (`repr`). The table was unchanged when this rounding fix was applied on 2026-11-13.

## Infrastructure event

The container moved host on 2026-11-11 at about 06:04 UTC. Details are in `logs/INFRA_EVENTS.md`.

**What was killed.** The driver and the Ollama server. At the kill, THOR cohort 103 had 206/300 rows:
- all lines are valid;
- there are no orphan requests;
- no row was lost.

**How it resumed** (2026-11-12 06:43 UTC):
- Ollama 0.34.2 was restarted with identical settings, and the model digest is unchanged.
- The GPU and driver are the same model and version.
- The runs resumed by question key.

## Not verified, or limited

- **Serving sessions differ across sources, and the cause of between-session output changes is not established:**
  - LER: 2026-10-02;
  - cohort-102 baselines: 10-04 to 10-07;
  - ICR-Q: 10-28 to 10-29;
  - Iter-RetGen cohort 102: 10-29;
  - new runs: 11-10 to 11-12, on two hosts.
- **The cohort-102 sample is not random.** It is the sorted-ID head, so its MuSiQue questions are all 2-hop.
- **Times are sums of phase durations.** Model loading and process start-up are excluded; they are not wall-clock measurements.
- **Raw request logs are not in the export.** For the new runs they total 166 MB; their SHA-256 values are listed in `OMITTED.tsv`. Per-question rows, manifests and status files are included.
