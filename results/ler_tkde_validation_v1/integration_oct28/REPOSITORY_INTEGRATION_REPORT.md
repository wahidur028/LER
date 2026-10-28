# Repository integration report: development evidence and supplement (27–28 October 2026)

Branch `tkde-integration-oct26`. This is a repository-integration record, not the final scientific audit. All checks
were CPU-only; no inference, GPU job or model-server request was made, and DCR was not touched. DCR was not running
on 28 October: its experiments had completed on 27 October.

## 1. Corrected check table for the 27 October integration (commit `5f18689`)

The 27 October summary said that every validation check passed. That was wrong. Of 25 checks, **20 were OK and 5
were NOT OK**, and the commit was pushed with those five open. The table separates the three kinds of NOT OK.

| # | Check on 27 October | Result | Kind | Status on 28 October |
|---|---|---|---|---|
| 1 | Branch and upstream identified | OK | — | — |
| 2 | Repository private before pushing (anonymous API 404; SSH access) | OK | — | indirect evidence only; see §9 |
| 3 | Remote unchanged before the push (fast-forward) | OK | — | — |
| 4 | Only identified files staged; unrelated work preserved | OK | — | — |
| 5 | Package byte-identical to the server original | OK | — | wording corrected in both copies (§6) |
| 6 | Package hash file verifies | OK | — | 17 of 17 after the correction |
| 7 | Run log committed despite `*.log` | OK | — | — |
| 8 | Committed supplement identical to the supplied file | OK | — | superseded by the 28 October supplement |
| 9 | Canonical supplement keeps the 2 October edits | NOT OK | unresolved check | **resolved**: all 87 lines mapped (§3); 3 substantive omissions reported, not restored |
| 10 | Supplement citations resolve against the bibliography | OK | — | re-checked for the 28 October file |
| 11 | Main manuscript unchanged | OK | — | still unchanged |
| 12 | `SHA256SUMS.txt` matches every committed file | OK | — | refreshed again |
| 13 | Development counts (3,000 / 2,775; abstentions 302 / 280 / 306 / 94) | OK | — | re-run |
| 14 | live300: 30 / 64 title level; 29 A / 64 B / 1 undetermined | OK | — | re-run |
| 15 | 896 under the record-selection rule; 900 abstained at least once | OK | — | wording of the rule corrected (§6) |
| 16 | 0 overlap with the 4,500; development ids equal the exposure registry | OK | — | re-run |
| 17 | Analysis script reproduces committed outputs | OK | — | re-run after the label correction |
| 18 | Supplement compiles | OK | — | re-run for the 28 October file |
| 19 | Main manuscript compiles with the new bibliography | OK | — | re-run |
| 20 | LaTeX compiles from the repository alone | NOT OK | documented dependency | **resolved**: declared standard environment, tested without the audit texinputs (§5) |
| 21 | Analysis re-runs from a clean checkout | NOT OK | documented dependency | **documented**: reconstruction needs private inputs; tracked-only checks are separate (§7) |
| 22 | Paths cited in the supplement exist in the repository | NOT OK | unresolved check | **resolved for the repository**: cited packages committed. 13 path errors in the supplement text and 1 missing file are reported for the author (§4) |
| 23 | Author's working-tree deletions untouched | NOT OK | intentional file replacement | **recorded**: the deletion of `manuscript/supplementary.tex` was intentionally superseded by the authorized integration (§8) |
| 24 | DCR untouched; no model-server requests | OK | — | — |
| 25 | Push succeeded; local and remote match | OK | — | 28 October commit not pushed (§9) |

## 2. Checks repeated on 28 October (clean export of the staged tree)

| Check | Result |
|---|---|
| `verify_from_tracked.py`: 14 checks over hash inventories, development counts and overlaps, Class-A/B tables and contrasts, B export | 14 of 14 pass |
| `closure_oct27/work/verify_two_stage_tracked.py --repo`: common-reader primary and two-stage intervals, alias-inclusive four-policy contrasts | all 7 printed results reproduced |
| `check_cited_paths.py` on `manuscript/supplementary.tex` | 157 mentions: 129 resolved, 11 resolved by context, 13 text mismatches, 3 private by design, 1 not available, 0 unresolved |
| LaTeX build with the declared environment (`fetch_tex_deps.sh` into a fresh directory, then `build.sh`) | supplement 57 pp., main manuscript 16 pp.; 0 errors, 0 undefined references or citations, 0 BibTeX warnings |
| Same build with system TeX only | stops with "TeX file not found: IEEEtran.cls", as documented |
| Development package re-run after the label correction | all outputs byte-identical except the T2 row label and `validation.json` run metadata |
| `SHA256SUMS.txt` | refreshed from the staged blobs; verified in the clean export |

## 3. Supplement preservation comparison (all 87 lines added on 2 October)

Commits `700864f` (53 lines), `c11bd74` (33) and `039cd2b` (1) added 29 substantive statements to the 2 October
supplement. Each was mapped to the 28 October supplement; the full map with line numbers is in
`supplement_preservation_map.csv`.

| Outcome | Statements |
|---|---|
| Present, reworded or relocated | S2–S8, S9a, S10, S13, S15, S17–S24, S25a, S26, S27a, S28, S29 |
| Corrected by later findings | S1 (dense-retrieval row: tokenizer missing), S11 (historical pools were BM25-only) |
| Superseded | S16 (withdrawn human-audit package; the human audit was dropped and no human review is claimed) |
| Not content | S12 (`% PENDING-VALIDATION` comment) |
| **Omitted, substantive** | **S9c**: of the historical admissions, 56 involved a passage longer than the 1,800-character clip and none was grounded only beyond it. **S14**: every historical headline re-scored under the official normaliser changes absolute macro F1 by at most 0.009 and no gain by more than 0.0007. **S27b**: the preliminary re-read was dropped on development evidence before the held-out draw (3.35 → 1.56 generation calls, 17.3 → 8.6 s per live trigger, about 0.004 end-to-end F1). S27b was still in the 27 October supplement and was removed in the 28 October revision; it is supported by `RESULTS_DEV300_THREE_SEEDS.md` §3/§3b (dated 2026-09-23) and `TECHNICAL_REPORT.md` §5.4. |
| Omitted, minor detail | S9b (split of the 74 unmatched quotes into 56 span / 18 named-option), S25b ("exact counts re-scored from raw labels") |

The omissions were not restored. Whether to reinstate S9c, S14 or S27b is the author's decision.

## 4. Repository paths cited by the supplement

`check_cited_paths.py` resolves every `\path{}` and file-like `\texttt{}` mention. It follows the supplement's own stated
bases. The per-mention results are in `cited_paths_supplementary.csv`.

* **Committed on 28 October because the supplement cites them:** `classAB_v2_oct26/` (script, rows files, tables,
  validation, determinism runs) and `closure_oct27/` (including `outputs/fourpolicy_policy_scores_B.csv`, its sha256
  file, its export script and the package hash inventory). Both packages are byte-identical to the server copies.
  The closure package omits three manuscript copies under `inputs/`; their sha256 values remain listed in
  `inputs/INPUT_HASHES.sha256`.
* **Private by design (3):** generic `repair.jsonl`, `requests.jsonl` and `analysis/repair_outputs.jsonl`. These are
  raw prompts and responses whose digests are tracked in `review_closure_v1/four_policy/analysis/raw_record_hashes.json`.
* **Text mismatches for the author (13).** The repository holds these files under different paths from the ones the
  supplement prints:
  * the historical trace table's `results/experiments/e{2,3,4,5,6,7}_*` are `results/experiments/experiments/…`;
  * its `results/exp_e{1,9,11,12}_*` are `results/experiments/exp_e…`;
  * `results/heldout/cohorts/seed10*/` is `data/heldout_cohorts/seed10*/` (id lists only);
  * the S17 row's `results/{penalized_contrasts,policy_outcomes,strict_filter}.csv` are under
    `review_closure_v1/s17_verification/reproduced_results/`.
* **Not available (1):** `FULL_V2/qwen_c103/{backbone,ler}/scores_*.json`. No backbone scores file exists in the
  repository or the archive; the Qwen backbone figures are inside `ler/scores_arms.json`.

## 5. LaTeX build: declared environment and commands

See `manuscript/BUILD.md`. The tested environment is Ubuntu 22.04 TeX Live 2021.20220204 (pdfTeX
3.141592653-2.6-1.40.22, BibTeX 0.99d) with the packages `texlive-base`, `-latex-base`, `-latex-recommended`,
`-latex-extra`, `-fonts-recommended`, `-pictures`, `-publishers` and `-science`. The server lacks the last two. Without
root, `manuscript/fetch_tex_deps.sh DIR` downloads the jammy builds of those two packages: `texlive-publishers` (sha256
`bc8208d6…`) and `texlive-science` (sha256 `656b5932…`). It checks them against the signed jammy index and unpacks them
locally. `manuscript/build.sh --texdeps DIR` then builds both documents. The test in §2 used a fresh directory and no
audit files.

## 6. Record-selection wording

The pooled 896 count keeps one record per question under the fixed priority seed 42 > live300 > seed 43 > seed 44.
That is a selection rule, not chronological order, because seeds 43 and 44 reuse cached June backbone answers that
predate the seed-42 reference answers of 2026-09-07. The 27 October wording ("first execution") was corrected in the
development package (`ERRATA_2026-10-28.md`), in its T2 row label and in the integration note. The 900 count — distinct
questions abstaining in at least one recorded execution — is kept separate. The 28 October supplement already used the
correct wording.

## 7. Analysis reproduction boundary

**A. From tracked files only** (clean checkout; Python 3 standard library plus numpy; no network, no model):

```bash
python results/ler_tkde_validation_v1/integration_oct28/verify_from_tracked.py --repo .
python results/ler_tkde_validation_v1/closure_oct27/work/verify_two_stage_tracked.py --repo .
python results/ler_tkde_validation_v1/integration_oct28/check_cited_paths.py --repo .
```

These verify the hash inventories and re-derive the development counts and overlaps. They recompute the Class-A/B
outcome tables and the 12 within-class contrasts from the rows files. They reproduce the four-policy and common-reader
intervals from the tracked scored rows, and resolve the supplement's cited paths. They cannot re-score answers, rebuild
passage identity or recompute resources.

**B. Needs inputs that this repository does not contain** (verified only on the lab server; not demonstrated on a clean
checkout):

| Script | Inputs tracked here | Inputs needed from elsewhere | Command on the lab server |
|---|---|---|---|
| `dev_evidence_oct27/work/reconstruct_dev_evidence.py` | 42 of 46 (byte-identical at HEAD) | The three full benchmark dev sets (`RECOVER/data/benchmarks/full_validation/*_validation.jsonl`; public, sha256 in `inputs/INPUT_HASHES.sha256`). One derived seed-42 reference rows file (`RECOVER/reports/recover_anchored_cascade_v1/dev300_seed42_conditional_rows_from_reference.jsonl`, private archive). | `nice -n 19 python work/reconstruct_dev_evidence.py`; the script hard-codes the archive root `/home/jovyan/wahidur_vol/RECOVER_ASTAR`. Last run 2026-10-28, all 23 checks pass. |
| `classAB_v2_oct26/work/classAB_analysis.py` | 5 of 29 (scorer, alias map, three evidence-transition files) | 15 raw backbone, repair and request records and 9 cohort question files (`INPUT_HASHES.sha256`) | `CLASSAB_OUT=DIR PYTHONHASHSEED=0 python work/classAB_analysis.py`; root hard-coded. Three seeds gave identical results on 2026-10-26. |
| `closure_oct27/work/verify_{interaction_2wiki,ksweep,ranking,aggregate,v2_costs}.py`, `export_fourpolicy_scores_B.py` | scorer and alias map | raw execution records and cohort files (listed per output in `outputs/*.json` → `meta.inputs_sha256`; 6–29 files each) | `python work/<script>.py --root /path/to/RECOVER` (or `LER_PROJECT_ROOT`). The `verify_*` scripts name any missing input and exit with status 2; `export_fourpolicy_scores_B.py` stops with a file error instead |

Dependencies: Python 3.10.19 for the recorded runs; standard library, plus numpy 2.2.5 for the Class-A/B and closure
scripts. `cessa_phase1` and `anchored_cascade` are imported from this repository. No private input is published to
remove this boundary.

## 8. `manuscript/supplementary.tex` replacement

The author's working tree deleted `manuscript/supplementary.tex` when dated copies were introduced. The authorized
integration of 27 October intentionally superseded that deletion by writing the supplied supplement to the canonical
path. On 28 October the file was updated to the author's next revision, `LER_supplementary_oct-28.tex` (sha256
`7f368db3…`). The deletion is not to be restored. The other working-tree deletions and edits remain uncommitted and
untouched: `manuscript/manuscript.tex`, `manuscript/README.md`, `manuscript/MANUSCRIPT_PATCH_MAP.md`,
`manuscript/stub_compile_check.py`, the top-level `README.md` and `.gitignore`, `RELEASE_ALLOWLIST.txt`,
`requirements-analysis.txt`, the dated manuscript copies and `audit_v2_oct26/`.

## 9. Push status

The 28 October commit was prepared locally and **not pushed**. Its privacy could not be confirmed through authenticated
repository metadata: this server has no GitHub API token and no `gh` CLI, and GitHub returns no metadata over SSH. The
available evidence is indirect: an anonymous API request returns 404, and the authenticated SSH key `wahidur028` can
read the repository. To push, confirm visibility with an authenticated call or in the repository settings. Then run
`git push origin tkde-integration-oct26`, which is a fast-forward from `5f18689`.

## 10. Remaining items

1. Author decision on the three substantive omissions (S9c, S14, S27b) in §3.
2. Author correction of the 13 supplement path mismatches and the Qwen backbone scores reference in §4.
3. Push after authenticated privacy confirmation (§9).
4. Reconstruction from a clean checkout remains impossible without the private inputs in §7B; this is by design.
