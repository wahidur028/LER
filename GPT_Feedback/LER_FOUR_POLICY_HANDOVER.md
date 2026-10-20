# LER four-policy comparison: results handover

20 October 2026. This answers `LER_complete_control_experiment_prompt.md`. The complete result matrix exists for
every policy–cohort cell. Package: `LER_four_policy_package.zip` (protocol, analysis tables, manifests, scripts,
portable records). Nothing in the manuscript or repository was changed; no run was overwritten.

## 1. Campaign
- **Design (pre-registered, `four_policy/PROTOCOL.md`, sha256 `c431f504…`, written before the first scored
  request):** one fresh execution block per cohort with the four policies interleaved; recorded initial answers,
  E0 and pools reused; triggers 473 / 496 / 493 (verified against the backbone files by hash); arm order rotated
  per trigger (cyclic Latin square, recorded). Same reader for every arm (gemma4, digest `c6eb396d…`, greedy,
  32,768 context, 1,800-character clip, P1 admission, one retry). The only reused artifact is the recorded
  question-only ranking for Append two/four (accounted as 0 new cross-encoder pairs); LER recomputes its ranking.
- **Execution:** 5,848 repair invocations, 9,603 scored generations (cap 11,696), 0 errors, 0 abnormal finishes;
  smoke (15 requests) kept separate; 17.0 h wall time. Validation PASS: all keys present, unique request ids,
  E0 unchanged, additions pool-confined, tokens and calls reconciled with the ledger, scorer agreement.
- **Timing fix applied:** the runner now measures conditioned-selection time explicitly; `arm_wall_s` is no
  longer labelled as including selection.

## 2. Result matrix (end-to-end dataset-macro, 1,500 questions per cohort; project scorer)

| Policy | Cohort 1 F1 / EM | Cohort 2 F1 / EM | Cohort 3 F1 / EM | Mean ± SD across cohorts (ddof 1), F1 | EM |
|---|---|---|---|---|---|
| Append two | 0.5829 / 0.4813 | 0.5700 / 0.4707 | 0.5837 / 0.4893 | 0.5789 ± 0.0077 | 0.4804 ± 0.0094 |
| Append four | 0.6147 / 0.5133 | 0.6136 / 0.5133 | 0.6180 / 0.5200 | 0.6154 ± 0.0023 | 0.5156 ± 0.0038 |
| Title only | 0.6092 / 0.5047 | 0.6013 / 0.5013 | 0.6149 / 0.5167 | 0.6084 ± 0.0068 | 0.5076 ± 0.0081 |
| LER | 0.6223 / 0.5193 | 0.6161 / 0.5133 | 0.6344 / 0.5353 | 0.6243 ± 0.0093 | 0.5227 ± 0.0114 |

The SD is variation across the three cohort estimates (one block each), not model-call variability. The
official scorer lowers every F1 by 0.004–0.005 and changes no ordering.

## 3. Contrasts (paired bootstrap, 20,000 replicates, seed 20261002, index-based quantiles)

**Aggregate, 4,500 questions, 9 cohort×dataset strata (family of 3; Bonferroni 98.3333%):**

| Contrast | ΔF1 [95%] | [98.33%] | Relative (aggregate means; mean of cohort ratios) | ΔEM [95%] |
|---|---|---|---|---|
| LER − Append two | **+0.0454 [+0.0381, +0.0527]** | [+0.0363, +0.0544] | 7.84%; 7.85% | +0.0422 [+0.0349, +0.0496] |
| LER − Append four | **+0.0088 [+0.0028, +0.0148]** | [+0.0015, +0.0162] | 1.43%; 1.43% | +0.0071 [+0.0013, +0.0131]; 98.33% lower bound 0.0000 |
| LER − Title only | **+0.0158 [+0.0107, +0.0210]** | [+0.0096, +0.0222] | 2.60%; 2.60% | +0.0151 [+0.0100, +0.0204] |

**Cohort-specific (dataset strata; family of 9; Bonferroni 99.4444%), ΔF1:**

| Contrast | Cohort 1 | Cohort 2 | Cohort 3 |
|---|---|---|---|
| LER − Append two | +0.0394 [+0.0273, +0.0517] (99.44%: [+0.0219, +0.0571]) | +0.0461 [+0.0336, +0.0590] ([+0.0283, +0.0645]) | +0.0507 [+0.0378, +0.0641] ([+0.0319, +0.0693]) |
| LER − Append four | +0.0076 [−0.0020, +0.0172] | +0.0025 [−0.0083, +0.0130] | +0.0163 [+0.0057, +0.0272] ([+0.0017, +0.0314]) |
| LER − Title only | +0.0131 [+0.0044, +0.0220] ([+0.0009, +0.0259]) | +0.0148 [+0.0058, +0.0241] ([+0.0020, +0.0280]) | +0.0195 [+0.0105, +0.0289] ([+0.0068, +0.0330]) |

- Relative improvement over Append two per cohort: 6.76%, 8.09%, 8.69%.
- Trigger-level F1 (secondary): LER − Append two +0.134 / +0.151 / +0.143; LER − Append four +0.031 [−0.009,
  +0.070] / +0.004 [−0.033, +0.041] / +0.061 [+0.024, +0.100]; LER − Title only +0.042 / +0.064 / +0.062.
- Control versus control (exploratory, aggregate): Append four − Append two +0.0366 [+0.0301, +0.0431];
  Title only − Append two +0.0296 [+0.0223, +0.0370]; Append four − Title only +0.0070 [+0.0004, +0.0134].
- Per dataset (exploratory): LER − Append two is concentrated in 2WikiMultihopQA (+0.076 / +0.107 / +0.130, all
  excluding zero); HotpotQA and MuSiQue intervals include zero in at least one cohort. LER − Append four has
  negative point estimates on MuSiQue (cohorts 2, 3) and HotpotQA (cohort 2), intervals including zero.

## 4. Trigger outcomes (exact / partial / zero / abstained)
Cohort 1: LER 153/24/18/278; Append two 96/21/15/341; Append four 144/21/19/289; Title only 131/27/9/306.
Cohort 2: LER 161/39/19/277; Append two 97/28/17/354; Append four 161/31/21/283; Title only 143/30/17/306.
Cohort 3: LER 171/36/25/261; Append two 102/23/19/349; Append four 148/31/27/287; Title only 143/33/20/297.

## 5. Resources (repair stage, trigger-weighted means over 1,462 triggers)

| Policy | Reader tokens / trigger (prompt / completion) | Generations | CE pairs | Selection s (CE scoring s) | Reader s | Total repair latency s | Passages |
|---|---|---|---|---|---|---|---|
| Append two | 3,014 (1,787 / 1,227) | 1.728 | 0 | 0 | 10.69 | 10.69 | 6 |
| Append four | 3,282 (2,071 / 1,211) | 1.620 | 0 | 0 | 10.64 | 10.65 | 8 |
| Title only | 2,848 (1,674 / 1,174) | 1.637 | 0 | 0 | 10.23 | 10.24 | 6 |
| LER | 2,732 (1,600 / 1,133) | 1.583 | 10.9 | 0.224 (0.222) | 9.84 | 10.07 | 6 |

- Definitions: selection = digest/query preparation plus conditioned cross-encoder scoring, measured around the
  selection call and attributed to LER; reader = sum of client-side request wall times (serial, one server);
  total = selection + pick + reader. Shared preparation is about 1 s per block and unattributed.
- Full policy per question (reconstructed: recorded backbone cost added once): LER 2,594 / 2,648 / 2,607 tokens
  and 16.8–16.9 cross-encoder pairs; Append two 2,682 / 2,726 / 2,716 and 13.3; Append four 2,765 / 2,812 / 2,809
  and 13.3; Title only 2,632 / 2,669 / 2,661 and 13.3 (cohorts 1 / 2 / 3). Reconstructed, not measured wall time.
- Memory (2 s sampling around each block): device GPU peak 8,667–8,683 MiB vs 5,329–5,333 MiB loaded-reader
  baseline (≈3,340 MiB for the cross-encoder process); runner RSS ≈1.55 GB; Ollama RSS 11.5–12.1 GB. Per-process
  GPU attribution unavailable; shared-host RAM not attributable.

## 6. What may be written, and what may not
- **Allowed:** LER exceeds Append two and Title only in aggregate and in every cohort (intervals exclude zero,
  including the Bonferroni-adjusted ones), at fewer reader tokens and generations, with about 11 extra
  cross-encoder pairs and 0.22 s of scoring per trigger. Give absolute differences with intervals; relative
  gains as 7.84% (aggregate) or per cohort 6.76–8.69%; do not reuse the earlier 8.42%.
- **Allowed with care:** LER exceeds Append four in aggregate (+0.0088 [+0.0028, +0.0148]) and in cohort 3, at 17%
  fewer reader tokens; not established in cohorts 1 and 2; MuSiQue point estimates favour Append four. Present
  as a trade-off, not dominance.
- **Not allowed:** superiority on every dataset; conditioning "necessary" (Title only measures adding the
  reranker to title guidance); any claim about unconditional initial top-6/top-8 reading; equivalence or
  non-inferiority; pooling this campaign with the earlier three-block campaign (separate executions; they agree
  in direction: cohort-1 LER − Append two +0.0402 / +0.0453 earlier, +0.0394 here; cohorts 2 / 3 +0.0482 /
  +0.0527 earlier, +0.0461 / +0.0507 here).
- Whole-pool re-reading remains more accurate than every policy here (main evaluation).

## 7. Package contents
`four_policy/PROTOCOL.md`; `analysis/`: `policy_scores.csv` (18,000 rows with source flags),
`repair_outputs.jsonl` (5,848), `request_ledger.csv` (9,603), `cohort_accuracy.csv`, `dataset_accuracy.csv`,
`across_cohort_summary.csv`, `paired_contrasts.csv`, `resources.csv`, `memory_profile.csv`,
`table_accuracy.tex`, `table_accuracy_panel.tex`, `table_resources.tex`, `validation.json` (manifests, code and
input hashes, model digest), `FINDINGS.md`; `cohort10{1,2,3}/run_manifest.json`, `status.txt`;
`profile/*_resources.json`; `scripts/` (`arms_v2_runner.py` as run, `run_four_policy.sh`,
`analyze_four_policy.py`, `rc_common.py`); `raw_record_hashes.json` with server paths and sha256 of the raw
`repair.jsonl` / `requests.jsonl` files, which stay on the server.
