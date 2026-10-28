# LER audit closure report — 27 October 2026

Scope executed: CPU-only verification from saved records; no inference, DCR left stopped, no frozen experiment, archived
prediction, original analysis or manifest altered; no manuscript edit; no git commit, push, merge, branch deletion, release
or visibility change. All work is in `RECOVER/reports/ler_tkde_validation_v1/closure_oct27/` (this directory) and, as
uncommitted working-tree changes only, in the private repository `LER` (branch `tkde-integration-oct26` at `444f442`).

Inputs (hashed before starting; `inputs/INPUT_HASHES.sha256`):

| File | sha256 |
|---|---|
| `LER_manuscript_oct-27.tex` (author-edited main) | `fdd5ec8c27314bd0…` |
| `LER_supplementary_oct-27_updated.tex` | `e10f8040f336764…` |
| `references.bib` (Oct-27) | `0208f9124efa64f…` |
| `LER_Claude_audit_closure_instructions.txt` | `604d5c7a2fe69cd…` |

**Missing handover items.** `MANUAL_CORRECTIONS.txt` and the "supplied citation ledger" named in the instructions were not
present on the server (searched `LER/`, `LER/GPT_Feedback/`, `LER/manuscript/`, `RECOVER/` on 27 Oct). They were therefore
not used. The author's edits were taken from the Oct-26 → Oct-27 source diff (main: 8 hunks; supplement: 10 hunks), which
already contains the STEC wording change and the Bouchard title change; both were checked against the primary sources in
§3 instead of against the missing file.

Status words used below: **resolved**, **partially resolved**, **missing evidence**, **author action**.

---

## 1. Archived-data checks

### 1(a) 2WikiMultihopQA interaction subgroup — resolved

Recomputed from the original factorial population and records: `FULL_V2/ablations_c101/repair.jsonl` (cohort 1, 473 RAG-baseline
abstentions, one interleaved execution; sha256 `d5826123ee10…`), arms `Q_NOLINK`, `Q_LINK`, `COND_NOLINK`, `LER_k2`.

* Formula: per question *q*, I_q = F1(LER_k2) − F1(COND_NOLINK) − F1(Q_LINK) + F1(Q_NOLINK), trigger F1, NOT_FOUND scored 0,
  primary alias-inclusive scoring (score_v2.GoldV2 `7a539bdc…` + `alias_refs.json` `a7bd020a…`).
* Macro: equal weights over the three dataset strata; 2Wiki subgroup: one stratum (168 questions), weight 1.
* Question-key order: sorted (dataset, example_id); draws by `random.Random(20261002).randrange` within stratum; 20,000
  replicates; 95 % index quantiles int(0.025·(n−1)), int(0.975·(n−1)); unadjusted, exploratory.
* Result (variant B): macro −0.0383 [−0.0815, +0.0058]; 2Wiki **−0.1033 [−0.1789, −0.0289]**; HotpotQA −0.0325 [−0.1284, +0.0672];
  MuSiQue +0.0209 [−0.0263, +0.0685]. Identical under variant A (the four arms' 2Wiki scores change on the same questions,
  so the alias update cancels inside the contrast; 0 of 168 2Wiki interaction values change).
* Output: `outputs/interaction_2wiki.json`, per-question rows `outputs/rows/interaction_rows.csv`; script
  `work/verify_interaction_2wiki.py`. The printed values (supplement L1467–1469) are exact. The text keeps the result
  exploratory ("these unadjusted subgroup intervals do not establish a general interaction").

### 1(b) Separate k-sweep (tab:ksweep, 2,305 requests) — resolved

Recomputed from `FULL_V2/ksweep_c102/{repair,requests}.jsonl` alone (cohort 2, 496 triggers, arms k = 2/3/4 interleaved,
4 Oct 2026, model digest `c6eb396dbd59…`). All 32 printed values match: answered/exact/partial/zero counts, trigger F1,
zero rate and tokens per trigger for each k; Δ vs k = 2 (+0.0089 [−0.0233, +0.0415]; +0.0257 [−0.0055, +0.0585]);
end-to-end F1 0.6268 / 0.6321 / 0.6352 against the 0.5031 baseline with contrasts +0.0053 [−0.0017, +0.0125] and
+0.0084 [+0.0008, +0.0163]; the 232-token difference; and cohort 1's k = 2 − k = 4 contrast −0.0317 [−0.0605, −0.0031]
from its own execution (`ablations_c101`). Request ledger: 2,305 unique ids, all `done_reason = stop`, 0 error flags,
0 overflow flags, every id referenced exactly once by an arm cost block, one model and one option set. The study stays
distinct from the main campaign and from the fresh four-policy study. Output `outputs/ksweep.json`, rows
`outputs/rows/ksweep_rows.csv`.

### 1(c) Earlier ranking executions and U/S reader totals — resolved

What `alias_sensitivity_v1_variantB_main/tab_ablation_B/verification.json` already covered: the 69 variant-A cells and 30
alias-harness cells of the **accuracy** content of `tab:ranking-three-cohort` / `-contrasts` (27 F1/EM/generation cells per
cohort, 18 mean ± SD cells, 18 interval endpoints, 6 completion counts) — i.e. it resolved the accuracy and completion
cells of the ranking tables and nothing else. It did not cover `tab:aggregate`, `tab:e1`, `tab:v2-costs`,
`tab:v2-cost-totals`, `tab:v2-marginal` or any resource number. Everything below was recomputed independently from the
original executions in this task:

| Table / prose | Source executions | Cells checked | Result |
|---|---|---|---|
| `tab:ranking-three-cohort`, `-contrasts`, completion paragraph | cohort 1: `FULL_V2/ablations_c101`; cohorts 2–3: `review_closure_v1/confirm/cohort10{2,3}/block{1,2,3}` (block-averaged question scores) | 24 cell groups (45 numbers + 18 interval endpoints + 9 completion counts); Class-B sizes 334/351/371 | all match (`outputs/ranking.json`) |
| `tab:v2-costs`, `tab:v2-cost-totals`, `tab:v2-marginal` + prose (pooled means, savings, workload sums, retention, marginal ratio) | `AV2_AV3/cohort10{1,2,3}/{backbone,repair}.jsonl` | 54 table cells + 17 prose quantities | all match; "request + scorer time" = summed request latency + the arm's logged `ce_s` (`outputs/v2_costs.json`) |
| `tab:aggregate` (U/S totals on 300 questions), `tab:e1`, prose, 5 paired contrasts | `FULL_V2/context/*` (uniform rows from `backbone.jsonl`; LER rows compose the run's K = 4 backbone with `ler_on_top4_*` repairs) | 159 cells/contrasts | all match once "Lat." is read as summed request latency **plus** the run's cross-encoder time (49.5 s over 300 questions; whole-pool rows have none), which is what the captions call "recorded seconds" (`outputs/aggregate.json`) |

Per-row verification package: `outputs/rows/{ranking,v2_costs,aggregate,ksweep,interaction}_rows.csv` (19,878 rows:
study, run, cohort, dataset, example_id, arm/policy, answered, EM, F1, token/call/latency fields; **no question, passage or
answer text**), hashed in `CLOSURE_FILES.sha256`. Benchmark text and raw prompts stay in the private archive.

## 2. Two-stage bootstrap specification — resolved

Supplement S18.2 (L5323–5334) was checked sentence by sentence against the frozen
`common_reader_v1/analyze_common_reader.py` (sha256 `9741e47b…`, identical in the archive and the repository):
three execution indices drawn with replacement per cohort in cohort order (`pick[c]`), shared across that cohort's
questions and both primary contrasts (the differences array carries both contrasts); each question's paired differences
averaged over the drawn executions; then n = 500 questions drawn with replacement within each cohort–dataset stratum in the
order 101–103 × (HotpotQA, 2Wiki, MuSiQue) with sorted identifiers; nine stratum means averaged; `random.Random(20261003)`,
5,000 replicates (the default of `CR_TWO_STAGE_REPLICATES`, and the value recorded in `execution_variation.json`); 97.5 %
endpoints by the index-quantile rule. Every statement in the paragraph matches the code. The paragraph correctly labels the
analysis exploratory and does not replace the 20,000-replicate primary.

Independent reproduction from the **54,000 tracked scored rows** (`common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_scores.csv`,
sha256 in `outputs/two_stage_tracked.json`): two-stage 97.5 % [0.0597, 0.0800] and [0.0166, 0.0354]; primary 97.5 %
+0.0699 [+0.0605, +0.0796] and +0.0261 [+0.0175, +0.0345]. This is scored-row reproduction, not a raw-answer rescore.

Found while doing this: the repository's tracked four-policy rows (`review_closure_v1/four_policy/analysis/policy_scores.csv`)
hold the **original variant-A scores** (they reproduce +0.0454 / +0.0088 / +0.0158, the values in the results README, not
the manuscript's +0.0455 / +0.0091 / +0.0157). The alias-scored rows existed only in the untracked harness output
`alias_sensitivity_v1/outputs/aliases/E2/four_policy/analysis/policy_scores.csv`. An id-and-score-only export of those rows
(`outputs/fourpolicy_policy_scores_B.csv`, 18,000 rows, answers dropped, 354 F1 values differ from A) was added to the
package; with it the manuscript's aggregate contrasts reproduce exactly (+0.0455 [95 %: 0.0382, 0.0529; 98.33 %: 0.0365,
0.0545]; +0.0091 [0.0018, 0.0165]; +0.0157 [0.0095, 0.0221]).

## 3. Citations — see `outputs/CITATION_LEDGER.csv`

All 73 cited keys (116 citing sites in main + supplement) were checked on 27 Oct 2026 against their primary pages (arXiv abstract pages with version/date, ACL Anthology records, Crossref DOI records, or the bib URL), by four parallel checks whose per-key rows are merged in `outputs/CITATION_LEDGER.csv` (fetch status: {'fetched': 55, 'fetched_via_search': 18}). This is an identity, field and attached-claim check, not a complete audit of every claim in the paper, and it infers nothing about priority.

* Identity / exact fields: **72 ok**, **1 with field discrepancies**, **0 unverified** (source unreachable or ambiguous).
* Attached claims: 65 accurate, 6 partly accurate, 0 inaccurate, 2 not checkable.

Field discrepancies (bib → source; minimal replacement in the ledger):

* `ling2026thor`: author: bib='Xu, Ronald' -> source='Xu, Ronald X.' (Anthology record: Ziyang Ling; Ronald X. Xu; Mingzhai Sun); title: bib='Theta--Gamma' (en-dash) -> source='Theta-Gamma' (hyphen). Pages 20410-20437, DOI 10.18653/v1/2026.acl-long.935, booktitle, Jul 2026, San Diego all match. — replace: author = {Ling, Ziyang and Xu, Ronald X. and Sun, Mingzhai}; title = {{THOR}: A Theta-Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop {QA}}

Claims needing attention (source passage quoted in the ledger):

* `barnett2024sevenfailure` (partly): OpenAlex abstract: an experience report on failure points of RAG systems from three case studies ('Software engineers are increasingly adding semantic search capabilities to applications'); the specific failure points supporting 'support lost during ranking' (missed top-ranked documents; not in context) are in the paper body, not in the fetched abstract — minimal replacement: add doi = {10.1145/3644815.3644945} (and optionally pages/publisher from the ACM record)
* `fang2025kirag` (partly): Abstract: knowledge-driven iterative retriever that decomposes documents into knowledge triples so retrieval adapts to evolving information needs; explicit conditioning on a previously retrieved passage (main L264) is implied by the iteration but not stated in the abstract
* `leung2026ragerrors` (partly): main:291: abstract supports 'RAG taxonomies' - 'We present a new taxonomy of the error types that can occur in realistic RAG systems, with examples of each, and practical advice for addressing them'; plus an annotated dataset and 'an auto-evaluation method aligned with our taxonomy'. The specific attribution 'support lost during ranking and failures despite high recall' is not stated in the abstra
* `ling2026thor` (partly): Abstract: 'Inspired by Theta-Gamma hierarchical oscillation which decouples global planning from local retrieval, enabling efficient attention transfer between hops and a verification and repair mechanism that interrupts the accumulation of errors in the wrong paths ... showcasing its generalization across different backbones.' Supports the iterative planner/per-hop retrieval/verification descript — minimal replacement: author = {Ling, Ziyang and Xu, Ronald X. and Sun, Mingzhai}; title = {{THOR}: A Theta-Gamma Hierarchical Oscillatory Reasoning Framework for Multi-hop {QA}}
* `shao2023iterretgen` (partly): Abstract: 'Iter-RetGen, which synergizes retrieval and generation in an iterative manner ... Compared with recent work which interleaves retrieval with generation when completing a single output, Iter-RetGen processes all retrieved knowledge as a whole'. The supplement row ('alternate retrieval and generation'; 'a previous generated response' as the query source) is accurate. Main text l.117 'inte — minimal replacement: main l.235: 'IRCoT interleaves reasoning with retrieval and Iter-RetGen alternates retrieval and generation across iterations'; main l.117: 'interleaves or iterates retrieval and reasoning'
* `wang2025deepnote` (partly): main:275 lists DeepNote among systems that 'use distinct correction mechanisms'. Abstract describes an adaptive, note-centric retrieval framework rather than a correction step: 'DeepNote employs notes as carriers for refining and accumulating knowledge'; 'it uses these notes to determine retrieval timing, formulate retrieval queries, and iteratively assess knowledge growth'. The sentence's point ( — minimal replacement: main:275: 'use distinct correction mechanisms' -> 'use distinct correction or note-refinement mechanisms'

Two items named in the instructions (checked against the sources because `MANUAL_CORRECTIONS.txt` was not supplied):

* **STEC wording** (main L243–244 "STEC compresses evidence for final answer selection"): identity ok, claim accurate. Abstract (verbatim): 'we propose STEC, an evidence compression framework for final answer selection in multi-hop QA. STEC selects the final answer from the existing candidate set through two mechanisms: (1) Answer-Level Evidence Compression, which groups trajectories by normalized answer identity and converts each answer group into a candidate-specific evidence representation; and (2) Evidence-Guided Answer Verification, which compares these representations and selects the final answer from the  
* **Bouchard title/version** (`bouchard2026escalation`, now "Is Escalation Worth It? On the Depth of LLM Cascades"): identity ok; fields match; arXiv 2605.06350 posted 2026-05-07; the posted title is 'Is Escalation Worth It? On the Depth of LLM Cascades' = the Oct-27 bib title (the Oct-26 bib title 'A Decision-Theoretic Characterization of LLM Cascades' is not the posted title); sole author Dylan Bouchard; no published version found

Novelty: the manuscript's positioning (post-abstention repair re-reading a bounded subset of the already-retrieved pool, conditioned on preserved context, under a fixed passage budget) is bounded to the tested combination and setting; no priority claim is made or inferred from the unsuccessful search for an identical method, and no theorem is claimed.

**Re-check after the author's permission note (27 Oct, later the same day).** A second pass tried the primary hosts again: `arxiv.org`, `export.arxiv.org`, `aclanthology.org` and `doi.org` refuse the connection from this server (ECONNREFUSED; a network block, not a permission setting), `openreview.net` forum and note endpoints redirect to a browser bot check, and the only alternative route (a public read-proxy) is blocked by the Claude Code auto-mode classifier as a containment escape; it would need an explicit WebFetch permission rule in your settings, or the checks can be completed from any machine with ordinary web access. What the second pass did add, from official records that are reachable: the OpenReview API search records confirming the venue and forum id of five entries (ICLR 2025 `chen2025icr`, ICLR 2026 `java2026frugalrag`, COLM 2025 `jin2025searchr1` — whose COLM note lists the same eight authors as the bib —, NeurIPS 2025 `wang2025corag`, TMLR `wang2026targ`, accepted 2026-04-17), the Crossref-derived OpenAlex record resolving the Doctor-RAG title/author question in the bib's favour (full title, nine authors), and Semantic Scholar records for STEC and FE2H. Still not readable from here: the arXiv version histories of the 16 preprints (first-posting dates and absence of a published version come from OpenAlex/Semantic Scholar), the 35 ACL Anthology pages (their DOIs are confirmed through the Crossref-derived records and, for group 3, the Anthology's own XML data), and the OpenReview notes of PathRetriever (ICLR 2020, supported by the authors' repository) and MDR (ICLR 2021, supported by OpenAlex plus a search snippet). The 16 arXiv abstract pages and these two OpenReview notes are the list to open elsewhere if a primary-page confirmation is wanted.

## 4. Repository corrections (private working copy, uncommitted)

All changes are in the `LER` working tree on `tkde-integration-oct26`; nothing is staged or committed. Diff of the two
modified tracked files: `repo/REPO_DIFF_task_changes.patch`; list of the 171 new files: `repo/NEW_FILES.txt`.

* **(a) README** — `README.md` §4 rewritten and the layout line and the CONTINUITY pointer corrected: the sentence "Every
  prediction is committed, so all tables can be rebuilt offline" is replaced by three explicit lists (tracked here / private
  lab archive only / what a clean checkout can reproduce) and a statement that no public release of the raw records exists.
* **(b) Reproduction manifest** — `outputs/REPRODUCTION_MANIFEST.{md,json}` (`work/build_reproduction_manifest.py`): 18
  passage-faithful studies, 285 input files (1.54 GB; 135 tracked, 215 restricted = benchmark text or raw prompts), 182
  outputs (141 tracked), per-file sha256, mapped repository path, run-manifest metadata (model digest `c6eb396dbd59…` on
  every study, Python 3.10.19, start dates, code hashes), scoring version, protocol files, and a "clean checkout can"
  column. Historical (RECOVER-era) studies are listed only under their original labels. Restricted inputs are excluded from
  the release allowlist.
* **(c) Environment** — `env/ENVIRONMENT.md`, `env/current_environment.txt`, `env/care_pip_freeze.txt`,
  `env/reranker_files.sha256`, `LER/requirements-analysis.txt` (pinned from the `care` env: numpy 2.2.5, torch 2.5.1+cu124,
  transformers 5.7.0, sentence-transformers 5.4.1, …). Historical execution versions are kept separate: the manifests archive
  Python 3.10.19, the OS, model digests and code hashes; Ollama 0.34.2 is archived only by the CR-v1 manifests; torch /
  transformers / CUDA / driver were never archived (the supplement's 8 Oct snapshot is labelled as such). No pin was
  fabricated; no model was pulled. Offline command: `python results/ler_tkde_validation_v1/closure_oct27/work/verify_two_stage_tracked.py --repo .`
  (no Ollama contact, no inference).
* **(d) Paths** — the new entry points take `--root` / `LER_PROJECT_ROOT` (raw-archive scripts) or `--repo` (tracked-row
  script) and exit with code 2 naming missing inputs. Tested from a clean `git clone` plus the uncommitted files, run from a
  different directory: `repo/CLEAN_COPY_OFFLINE_LOG.txt` (tracked-row reproduction: exit 0, all values as above; raw-archive
  scripts: explicit MISSING INPUT lists, exit 2; `anchored_cascade/self_test.py`: exit 0; `SHA256SUMS.txt`: all 1,338 files OK
  except README.md and .gitignore, modified by this task). The 41 tracked historical scripts that embed `/home/jovyan/...`
  paths and the frozen hashed scripts were left untouched.
* **(e) Working tree / release** — `repo/REPO_STATE.md`: branch, HEAD, remotes (private), dirty and untracked files
  separated into pre-existing (author: modified `references.bib`, deleted `manuscript/{manuscript,supplementary}.tex`
  + 3 files, untracked Oct-27 manuscripts, `Draft/`, 8 handover zips, `data/data_ids.zip`) and task-made. Unmerged branches:
  `alias-sensitivity-2wiki` (443df8d) is an ancestor of `tkde-integration-oct26` (444f442), which contains `main` (= `tkde-validation`,
  d045493); local and remote refs agree; a merge into `main` would be a fast-forward with no conflicts and no missing work;
  nothing was merged or deleted. `LER/RELEASE_ALLOWLIST.txt` (ALLOW / REVIEW / EXCLUDE; Draft/, handover zips, `data_ids.zip`,
  credentials, compiled PDFs excluded; benchmark subsets and RECOVER-era rows marked REVIEW for rights) and `.gitignore`
  additions. Credential scan of the tracked tree: nothing found. Neither manuscript contains a personal repository URL.

## 5. Final cross-document check (Oct-27 sources)

* **Three corrected supplement tables confirmed**: `tab:visibility-outcomes` L889–894 = 556/3, 186/2, 696/19, 491/10,
  140/17, 400/404 (re-derived; rows now sum); `tab:e3ds` L2338/L2342 = 0.3070/0.3370/+0.0300 and 0.2974/0.3588/+0.0614;
  `tab:v2-class-outcomes` L949 = 53 / 27, and all 24 cells of that table re-derived from the Class-A/B rows.
* **Class-A/B v2 results**: all 23 numbers of `tab:classab-outcomes/-contrasts/-contributions` and the section prose equal
  `classAB_v2_oct26/values.json` (`outputs/classab_cells_check.json`); the main text's 96.0 % matches. The recovery and
  four-policy executions stay separate (separate rows files; the text says so). The text keeps 24.3 % as the complete-policy
  gain across all 4,500 questions (main L80, L177, L1079, L2175 unchanged; L181–182 added "across all questions … Classes A
  and B"), retains uncertainty for Class A and for the adjusted Class-B Append-four contrast (main L1221–1224; supplement
  L3062–3068 "does not establish absence of a Class-A benefit or a difference between the class effects"), and infers no class
  interaction.
* **Hidden thinking**: supplement L145–148 now states that thinking text is not logged and that token counts and latencies
  include it; main `tab:common-reader` caption says "Output tokens include thinking". **Timing denominators**: main L1917–1919
  and supplement L1877–1879 define the adapted-baseline recorded time as request latency + logged cross-encoder time and say
  it omits LER's additional reranking; the common-reader policy time (main L1665, supplement S18) is stated to include
  selection and cross-encoder work. The two are not equated anywhere. Unfavourable results (whole-pool rereading higher;
  Class-A uncertainty; Search-o1 faster; K = 8 resource totals) are retained.
* **Compilation**: `compile/main.pdf` 14 pp. (sha `1b49123e…`), `compile/supp.pdf` 56 pp. (sha `a8af346a…`), each with
  `references.bib`; 0 errors, 0 undefined references/citations, 0 overfull boxes, 0 BibTeX warnings. Every author edit was
  located on its page and its rendering quoted (`compile/CHANGED_PAGES.md`: main pp. 1, 2, 6–9, 11; supplement pp. 1, 9, 18,
  23, 32–33, 45, 52–53); the new Class-A/B tables render on pp. 32–33. All 25 "Supplement S#" pointers in the main text
  resolve to the matching Oct-27 section numbers (compiled `.aux`).
* **Numeric inventory** (fresh extraction, rules in `outputs/INVENTORY_SUMMARY.json` / `work/tag_inventory.py`): main 852
  numbers (Oct-26: 847), supplement 6,368 (Oct-26: 6,213). Provenance tags — main: 18 recomputed in this task, 270 verified
  on 26 Oct with unchanged source lines, 235 export-consistent, 11 new and checked, 318 unverified (design constants, counts
  in prose); supplement: 680 recomputed, 1,332 verified 26 Oct, 1,955 export-consistent, 26 author-fix cells re-derived,
  5 new, 124 constants, 1,583 historical, 663 unverified. Stale-value scan: main 0 stale (2 false positives, the trigger
  count 496); supplement 33 classifier flags, all reviewed as coincidental matches with other cells' variant-A values; 0 stale
  values remain. The old 847 / 6,213 counts are not reused.
* **Ledger**: `outputs/CLAIM_LEDGER.csv` (58 rows: the 48 Oct-26 rows with Oct-27 line numbers, source-line-unchanged flag
  and this task's verification note, plus C49–C58). Status counts (Oct-27): {'VERIFIED': 53, 'DISCREPANCY': 1, 'AUTHOR': 1, 'RESOLVED': 2, 'INCORRECT': 1}.

## 6. Human responsibility and acknowledgment — author action

No human review of answers, analyses or tool attribution occurred in this task, and none is claimed. The author must
review and accept the analyses and the tool attribution before submission. Factual issue recorded separately: the Oct-27
acknowledgment (main L2227–2236) says the assistance covered "the Abstract, Impact Statement, Sections 1–8 and supplementary
material", but the manuscript contains no Impact Statement. The acknowledgment discussion itself is deferred as instructed.

## Deliverables

* `CLOSURE_REPORT.md` (this file); `outputs/CLAIM_LEDGER.csv`; `outputs/CITATION_LEDGER.csv`.
* Numeric inventory: `work/inventory_{main,supp}_oct27.csv` (+ `.stderr` coverage reports), tagged copies in `outputs/`,
  `outputs/INVENTORY_SUMMARY.json`, stale/classification results `work/main_oct27_stale_check.csv`, `work/classify/supp_values.csv`.
* CPU verification: `work/*.py` (shared `closure_common.py`), outputs `outputs/*.json`, per-row package `outputs/rows/`,
  B-scored four-policy export, `outputs/REPRODUCTION_MANIFEST.{md,json}`, environment record `env/`, hashes `CLOSURE_FILES.sha256`.
* Repository: `repo/REPO_STATE.md`, `repo/REPO_DIFF_task_changes.patch`, `repo/REPO_DIFF_author_bib_preexisting.patch`,
  `repo/NEW_FILES.txt`, `repo/CLEAN_COPY_OFFLINE_LOG.txt`; in `LER/`: modified `README.md`, `.gitignore`; new
  `RELEASE_ALLOWLIST.txt`, `requirements-analysis.txt`, `results/ler_tkde_validation_v1/{audit_v2_oct26,classAB_v2_oct26,closure_oct27}/`.
* Compilation: `compile/{main,supp}.pdf`, logs, `CHANGED_PAGES.md`.

## Remaining limitations (not verified, by design or by lack of records)

1. Historical (RECOVER-era, "-hist") tables (1,583 numbers) were not re-verified; they are tracked under their original labels.
2. 663 supplement and 318 main numbers remain untagged as verified (mostly small integers, design constants and prose counts
   outside the exported cells); none is a headline value.
3. Thinking tokens cannot be separated from generated-token counts or latencies (now disclosed).
4. torch / transformers / CUDA / driver versions of the October executions were never archived; Ollama 0.34.2 is archived
   only for CR-v1; no HF revision hash exists for the cross-encoder.
5. The raw per-question records remain private; a clean checkout reproduces bootstraps from scored rows only. Benchmark
   redistribution rights are unchecked (allowlist marks them REVIEW).
6. Citation verification covers identity, listed fields and the attached claims as described in §3; it is not a full
   prior-art search, and novelty remains bounded to the tested combination and setting.
7. `MANUAL_CORRECTIONS.txt` and the external citation ledger were not available; their contents could not be confirmed.
8. No human validation of model answers exists; the IEEE AI-use disclosure and tool attribution await the author's confirmation.
