# S17 verification record (21 October 2026)
Exploratory CPU-only reanalysis of the saved four-policy outputs; separate from the common-reader study (CR-v1).
- `LER_S17_VERIFICATION_REPORT.md`: the report (also in `LER/GPT_Feedback/`).
- `analyze_saved_data.py`, `README.txt`, `ANALYSIS_PLAN.txt`: as supplied in `LER_saved_data_submission_package.zip`
  (archive hashes in `source_archives.sha256`); inputs are the server files listed in the report, not copied here.
- `reproduced_results/`: outputs of `OPENBLAS_NUM_THREADS=1 python analyze_saved_data.py` in a separate working
  copy (Python 3.10.19, NumPy 2.2.5, pandas 2.3.3); 17 of 18 files byte-identical to the supplied results,
  `validation.json` differing only in version strings. The human-audit template files are a side effect of the
  script and were not used.
- `seed_sensitivity/`: `penalized_contrasts.csv` from 20 alternative seed pairs (1001-1020 full, 2001-2020
  excluded); every adjusted-interval conclusion agreed with the reported one (480/480).
No manuscript correction was needed; no further S17 analysis is planned.
