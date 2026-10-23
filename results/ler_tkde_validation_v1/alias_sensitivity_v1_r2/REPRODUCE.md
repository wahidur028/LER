# Reproducing the 2Wiki alias sensitivity (CPU only)

## Required inputs
1. **Server tree** `/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER`, which holds:
   - the frozen cohort question files (`reports/recover_untouched_test_v1/cohorts/seed10{1,2,3}/`, with the E1 and
     E4 subsets under `reports/exp_e1_efficiency/cohort/` and `reports/experiments/e4_cohort/`);
   - every saved prediction file used by the archived scoring scripts (`reports/ler_tkde_validation_v1/**`);
   - the shared scorers (`RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py`,
     `cessa_phase1/evaluation/metrics_answer.py`, `av0_rescore.py`).

   Their hashes are in `../alias_sensitivity_v1/originals_after.sha256` and `verification/hashes.json`.
2. **Python environment** `/home/jovyan/anaconda3/envs/care`: Python 3.10.19, NumPy 2.2.5, pandas 2.3.3.
3. **Dataset archive** `../alias_sensitivity_v1/downloads/data_ids.zip`.
   - The authors' December 8, 2020 release (`Alab-NII/2wikimultihop`, README; Dropbox link). The server cannot
     reach Dropbox, so a manually downloaded copy is used.
   - SHA-256 `664013d34f169ed5223aedde0c8f013ac6be9568426966319240f722867c5b2d`. It is not redistributed.
4. **Evaluator** `../alias_sensitivity_v1/downloads/2wikimultihop_evaluate_v1.1.py`: commit `209e761834d1`,
   SHA-256 `7c09ee2e…`, Apache-2.0.

## Commands (as run; each step is CPU only, `nice -n 19`, one BLAS thread)
```
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1/code
PY=/home/jovyan/anaconda3/envs/care/bin/python
$PY -I build_alias_map.py --zip ../downloads/data_ids.zip --out ../mapping                    # join + references
$PY validate_vs_evaluator.py --out ../outputs/validation_evaluator_existing_refs.json         # C == evaluator (existing refs)
$PY validate_vs_evaluator.py --alias-refs ../mapping/alias_refs.json --out ../outputs/validation_evaluator_alias_refs.json   # D == evaluator
$PY run_scoring.py --refs existing                         # A and C through every archived scoring path (~110 min)
$PY run_scoring_hist.py --refs existing                    # historical scorers
$PY compare.py --refs existing --out ../outputs/reproduction_check.json                       # reproduction gate
$PY run_scoring.py --refs aliases --alias-refs ../mapping/alias_refs.json                     # B and D (~110 min)
$PY run_scoring_hist.py --refs aliases --alias-refs ../mapping/alias_refs.json
for v in A B C D; do $PY run_table_variants.py --variant $v; done                             # S17 and bridge-comparison exclusion
$PY summarize.py                                           # outputs/summary/*
```
- **These commands write into `alias_sensitivity_v1/`.** They are deterministic, and a rerun reproduces the archived
  files.
- **Checking without writing to the archive:**
  ```
  cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1_r2/verification
  /home/jovyan/anaconda3/envs/care/bin/python verify_r2.py
  ```
  This writes only `verification.json` and `hashes.json` in this folder, and takes about 10 s.

## The corrected harness
- **How the patch works:** `alias_patch.py` extends `score_v2.GoldV2`'s 2Wiki reference lists in a fresh scoring
  subprocess, and `alias_patch_av0.py` does the same for `av0_rescore.Gold`. The shared scoring files are never
  edited. Scripts that import the class from its module receive the patched class.
- **The defect, now corrected:** `score_v2.py` (main recovery) and `av0_rescore.py` (historical headline values)
  define the class themselves. Run as `__main__`, they built an unpatched copy, and their first alias run silently
  used the existing references.
- **The correction:** both are now imported as modules and their `main()` is called (`"module"` in `run_scoring.py`
  and `run_scoring_hist.py`).
- **Re-verification:** both steps reproduced the archive byte for byte with the existing references, before being
  rerun with the aliases.
- **Detection safeguard:** with `CHANGE_LOG` set, every changed (EM, F1) pair is logged per step. A step that scores
  2Wiki answers but logs no change is a red flag.
- **Output redirection:** to a new directory, or to shadow directories in which small files are copies and large
  inputs read-only symlinks. Originals are hashed before and after.

## Common-reader study (pending)
After all nine CR-v1 executions and its frozen analysis (`analyze_common_reader.py`) finish, the same rescoring can
run as a separate step:
- `analyze_common_reader.py` through `rc_common.gold` and `GoldV2`, with outputs redirected via `CR_DIR` / shadow;
- existing references first, to reproduce, then the aliases.

It must not touch CR-v1's frozen code or outputs.
