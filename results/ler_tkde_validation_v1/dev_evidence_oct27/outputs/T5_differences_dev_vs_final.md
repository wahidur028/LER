# T5. Development runs versus the manuscript's 4,500-question evaluation

| Aspect | Development (Sept 2026) | Final evaluation (Oct 2026, manuscript) | Evidence |
|---|---|---|---|
| Passage identity | titles; incumbents rebuilt from normalised ids by `tnorm()` (`cascade_runner.py` L266) — on the seed-42 abstentions this dropped 1–4 incumbents on 80 / 302 triggers (45 lost a selected gold title) | passage ids and exact text ("passage-faithful", LER-v2.0) | this reconstruction; `TECHNICAL_REPORT`/supplement S14 |
| Method | anchored recovery cascade v1: optional stage-1 re-read of the incumbents + stage-2 conditioned hop completion, k = 2, link-first, retry; variants with verification, legacy reader | repair only (no re-read pass), k = 2, link-first, retry, no verification; E0 preserved and prefixed | `RESULTS_DEV300` §3b; supplement reader contract |
| Reader code | `anchored_cascade/reader.py` sha256 `3fbf799d7dc8f320…` | identical file hash in every October run manifest | hashes compared 2026-10-27 |
| Runner | `cascade_runner.py` (`c426326f…`) | `ler_v2_runner.py` / `arms_v2_runner.py` (new), `cascade_runner.py` still listed in manifests | run manifests |
| Backbone outputs | live300: run of 2026-09-11; seed42: reference answers of 2026-09-07; seeds 43/44: **cached June 2026 baseline answers, not re-run** (reader of that June run not named in the row files or log) | fresh backbone execution per cohort (AV2_AV3, 2026-10-02) | `RESULTS_DEV300` §5; `run_manifest.json` |
| Prior-system components | the RECOVER branch used the learned support-unit extractor (trained on dev-set splits) | none | live run manifest (`support_extractor_type: learned`); exposure PROVENANCE |
| Scoring | `cessa_phase1/evaluation/metrics_answer.py` (project normaliser, single reference; MuSiQue best-over-aliases) | `score_v2.GoldV2` variant B (same normaliser; official 2Wiki aliases/demonyms added) | scripts |
| Statistics | paired stratified bootstrap, 20,000 replicates, seed 20260922, dataset strata | 20,000 replicates, seed 20261002, dataset (or cohort × dataset) strata, Bonferroni families | `RESULTS_DEV300`; supplement S2 |
| Populations | 2,775 unique questions in four overlapping cohorts; development-exposed | 4,500 questions disjoint from all 2,775 and from the full 140-file registry | T1 |
| Coverage diagnostic | title-level buckets full / partial / none; "none" merged into B in the manuscript taxonomy | passage-level A / B / C with sentence-level visibility (L3) | diagnostics scripts; supplement S3 |
