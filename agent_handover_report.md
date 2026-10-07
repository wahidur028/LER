# Agent handover report: LER manuscript for IEEE TKDE

**State as of 2026-10-08:**
- Every experiment is complete and pushed to `main`, including the FULL_V2 rerun and the recent baselines
  Search-o1 (EMNLP 2025) and THOR (ACL 2026).
- `manuscript_handover_for_gpt.md` Parts 13–14 give every result, claim rule and text-located edit for the
  4 October draft.
- The first manuscript revision is next, done by the GPT agent.
- Optional later work: a larger baseline comparison on cohort 1, IRCoT+LER, and further 2026 baselines
  (STRIDE, LogicRAG, Hi-Q).

**State as of 2026-10-06, 23:30 UTC:**
- The FULL_V2 full rerun is complete: 36 stages, 0 failed. Finalized results are in
  `results/ler_tkde_validation_v1/FULL_V2/RESULTS_SUMMARY.md`, built from score files only.
- Part 14 of `manuscript_handover_for_gpt.md` maps every rerun result onto the tables and sentences of the
  4 October draft (`Draft/`).
- The Search-o1 baseline is running (RERUN_SCOPE amendment 3); its numbers will be added to Part 14.13.
- The 2026 baseline is not chosen yet: the FutureMind paper is needed to check its setup.
- Earlier state follows.

**State as of 2026-10-04, 09:00 UTC:** AV2/AV3 are complete and scored on all three cohorts (`results/ler_tkde_validation_v1/AV2_AV3/REPORT_THREE_COHORTS.md`). AV4 is complete and valid: it was rerun with the official BGE-M3 tokenizer (`models/hf/bge-m3-safetensors-tokfix`, rebuilt by `tkde_validation/make_bge_m3_tokfix.sh`) after the first run proved invalid (missing tokenizer; reconciliation row N9; archived unscored in `AV4_invalid_missing_tokenizer/`). Every gate passes at both pool sizes: LER minus backbone is +0.0347 [+0.0262, +0.0439] at P=20 and +0.0529 [+0.0423, +0.0639] at P=50 (`results/ler_tkde_validation_v1/AV4/P*/scores/scores.json`). The full rerun of every other reported experiment (`results/ler_tkde_validation_v1/FULL_V2/README.md`) has been running since 08:13 UTC on 4 October and should end around 7 October. The manuscript brief is `manuscript_handover_for_gpt.md`; its Part 13 gives the corrected open-domain results and edits.
manuscript up to date. Read the whole file before editing anything.

**For the manuscript revision itself, use `manuscript_handover_for_gpt.md` (repository root).** It is self-contained, with every result written out, and supersedes §6–§7 of this file where they differ.

Canonical copy: `agent_handover_report.md` at the root of GitHub `wahidur028/LER`, branch `tkde-validation`.
Mirrors: the same path in `wahidur028/RECOVER` (same branch) and the server record
`RECOVER/reports/ler_tkde_validation_v1/agent_handover_report.md`. If copies differ, the LER copy wins.

---

## 1. Orientation

| What | Where (repo paths; server paths in §1.1) |
|---|---|
| Manuscript (IEEEtran, compsoc journal) | `manuscript/manuscript.tex`, `manuscript/supplementary.tex`, `manuscript/references.bib`. Branch `tkde-validation`; `main` still holds the pre-validation draft |
| Every manuscript edit, with reason and evidence | `results/ler_tkde_validation_v1/MANUSCRIPT_PATCH_MAP.md` (copy in `manuscript/`), rows 1–34 |
| Every audit finding and how it was checked | `results/ler_tkde_validation_v1/audit_reconciliation.csv`: A1–A10 (plan), N1–N8 (new), F1–F13 (audit package) |
| Frozen analysis protocol | `results/ler_tkde_validation_v1/protocol_frozen.json` |
| Reader admission policy actually run | `results/ler_tkde_validation_v1/READER_CONTRACT.md` |
| What is rerun and what stays historical | `results/ler_tkde_validation_v1/RERUN_SCOPE.md` (with a 2026-10-02 amendment) |
| Package status table | `results/ler_tkde_validation_v1/README.md` |
| Validation code | `anchored_cascade/tkde_validation/` |
| Local LaTeX check (IEEEtran is not installed on the server) | `python manuscript/stub_compile_check.py` |
| The audit that started this | `GPT_Feedback/` |
| General resume guide for the repository | `CONTINUITY.md` |

### 1.1 Server

Root `/home/jovyan/wahidur_vol/RECOVER_ASTAR/`. `RECOVER/` is the non-git working tree where every run writes
(validation workspace `RECOVER/reports/ler_tkde_validation_v1/`, code `RECOVER/RECOVER_ANCHORED_CASCADE_V1/
tkde_validation/`). `LER/` and `recover-anchored-cascade/` are the git trees of the two GitHub repositories.
Python: `/home/jovyan/anaconda3/envs/care/bin/python`. Model server: Ollama 0.34.2,
`/home/jovyan/.local/ollama/bin/ollama`, started with `OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1`.

**If you only have the repository** (no server), you cannot run or score the experiments. Ask the author for
the scored outputs listed in §4.3, or for someone with server access to run the commands there.

---

## 2. Binding decisions

1. **No human annotation in this manuscript** unless a reviewer asks for it (author decision,
   2026-10-02, taken before any new-run score was read). Remove every passage that describes a pending
   human audit (§6 lists them, with replacement text). Keep `av5_build_package.py` and
   `av5_score_human.py` in the repository, unused, so a reviewer request can be met. Do not build or
   publish an annotation package. The earlier annotation web page (141 items) is withdrawn; do not reuse it.
2. **Historical results stay historical.** Every number from the original code (method version LER-v1)
   keeps that label. Never relabel it as corrected, and never replace it silently. New numbers come only
   from the LER-v2 runs in §3 and carry that label.
3. **The protocol is frozen** (`protocol_frozen.json`):
   - primary contrasts and paired stratified bootstrap (20,000 replicates, seed 20261002);
   - no equivalence or non-inferiority claim: write "estimate and interval", never "matches" or "ties";
   - secondary contrasts are exploratory.
   Do not add arms, seeds, retries or analyses chosen after seeing results. If something must be added,
   label it post hoc.
4. **k = 2 is the pre-registered configuration.** k = 4 appears only as an ablation.
5. **Gold never enters a runner.** Only scorers and labelled diagnostics read gold.
6. **Corrections are visible.** Every change to a reported number gets a patch-map row and, where it rests
   on an audit finding, a reconciliation row.
7. **Both repositories stay in sync** for overlapping content. Commits are authored
   `Wahidur <sm.wahidur@gm.gist.ac.kr>`. Raw run records stay on the server; push summaries and scores.
8. **The GPU runs one job at a time.** While the drivers in §3 run, run nothing else on the GPU. Scorers
   run on CPU with `CUDA_VISIBLE_DEVICES=""`.

---

## 3. What changed on 2026-10-02

### 3.1 Why

An external audit (`GPT_Feedback/`) found that the evaluated code identified passages by **title**, while
the manuscript describes passage-level operations, and found several reporting errors. Every finding was
re-derived from our own raw records before anything changed. All of them hold; none of them changed the
design of the new runs.

### 3.2 Evidence produced (all in `results/ler_tkde_validation_v1/`)

| Package | Result |
|---|---|
| AV0: score reproduction | 79/79 historical headline numbers reproduce from the raw prediction files. Under the official SQuAD/HotpotQA scorer every gain moves by ≤ 0.0007; the project normalization is not the official one |
| AV1: identity, prompts, reader contract | Title used as identity in three places: the backbone's duplicate-title removal hid **1,328 passages in 440 trigger pools** from the reranker; the repair rebuilt its incumbents by title; gold coverage was title-level. A CPU replay that reproduces the recorded backbone selection on **319/319** ambiguous triggers shows the repair read a different same-title passage than the backbone on **230 of 1,517 triggers** (gold passage lost 72, gained 36). The swap can account for at most **0.0035** of any cohort's gain (`AV6/swap_inflation_bound.json`) |
| AV1: reader contract | The reader admits an answer whose string occurs in the evidence; the requested quote is logged, not enforced (74/622 admissions had no matching quote). Yes/no answers are always admitted; named-option answers are admitted by construction (221/622). Policy P1, `READER_CONTRACT.md` |
| AV1: other facts | 110/4,500 backbone answers came from a shortcut with no model call; two nominally identical cohort-102 executions differ on 53/529 final answers (337/529 raw responses); historical open domain was BM25-only, and its corpus dropped 1,658 distinct MuSiQue passages (212/500 questions lost a gold passage); the model judge saw the wrong passage text on 31/184 items. 22/22 regression tests pass |
| AV6 (historical part) | Four-arm ranking contrasts (cohort 101): conditioning without the link +0.088 [+0.039, +0.136]; with the link, +0.005 [−0.037, +0.046]. Cost accounting over one reference (unconstrained K=4: 131 exact answers, 515,084 tokens): LER 7,700, K=16 12,773, whole pool 14,583 tokens per extra exact answer. `av6_historical_rescore.py` regenerates all four AV6 files |

### 3.3 Code added (LER-v2.0, passage-faithful)

`anchored_cascade/tkde_validation/`:
- `v2_common.py`: passage identity `pid = <ds>:<qid>:<index>` plus a text hash, the recording client,
  LER selection, the strict-visible filter.
- `ler_v2_runner.py`: AV2/AV3 runner.
- `opendomain_v2_runner.py`: AV4 runner.
- `score_v2.py`: AV2/AV3 scorer.
- `hist_vs_revised.py`: historical vs corrected, per question.
- `av0_rescore.py`, `av01_audit.py`, `av01_open_domain.py`, `av1_replay_ambiguous.py`,
  `av6_historical_rescore.py`: audit evidence.
- `test_v2.py` (22 tests) and `test_av4.py` (6 tests).
- `av5_*`: deferred, see §2.1.

The historical code is untouched.

### 3.4 Manuscript (Track A: historical facts only; patch map rows 1–18 and 21–34)

Every edit corrects how a historical result or the historical code is described. No result-dependent number
was changed. In brief:
- Reader: the admission policy is described as run (P1); the retry and the no-call shortcut are described
  exactly; a backbone abstention is a *pipeline abstention* (a model refusal or a post-processing
  rejection), not necessarily the model's refusal.
- Identity: the 1,328 hidden passages, the 230 same-title substitutions, and title-level coverage are
  disclosed in §VI-B and §VII-E; the conclusion now says coverage held at the title level.
- Diagnostics: the oracle is a gold-prioritized fixed-budget reference, not a ceiling; the random arm is
  not bit-reproducible.
- Evaluation: the model judge is historical and inconclusive (both disagreement directions, defective
  inputs). The open-domain study is disclosed as BM25-only with a title-deduplicated corpus.
- Cost: one marginal-cost reference ("53–60%" of the uniform policy's price); "wall" relabelled as summed
  request latency; the table states that the two policies use different readers.
- Statistics and wording: the conditioning contrast is labelled correctly; there is no "law" of
  proportional gain; "adapted re-implementations"; gold handling is worded exactly.

The manuscript and the supplement compile with 0 errors and 0 undefined references under the stub check.
The supplement has three overfull boxes of at most 6.3 pt, which predate these edits.

### 3.5 Commits on `tkde-validation`

- Part 1: LER `700864f`, RECOVER `f301a66`.
- Part 2: LER `c11bd74`, RECOVER `b3c449a`.
- This handover (part 3): see `git log`.

---

## 4. Experiments still running

### 4.1 AV2/AV3: passage-faithful reruns of the three held-out cohorts

- **Driver:** `RECOVER_ANCHORED_CASCADE_V1/tkde_validation/run_av23.sh`, pid 310073, started
  2026-10-02 02:26:55 UTC. It runs cohorts 101 → 102 → 103 under one frozen configuration.
- **Per question:** the corrected backbone (cross-encoder over every passage, top 4, historical reader).
- **On each `NOT_FOUND`:** two repair arms, read by one shared reader:
  - **LER_MATCHED:** E0 plus the top 2 by LER's ranking.
  - **POOL_MATCHED:** E0 plus every remaining passage, in backbone order.
  - Arm order alternates by trigger.
  - The first 20 triggers repeat the LER request once, as a determinism probe.
- **Output:** `RECOVER/reports/ler_tkde_validation_v1/AV2_AV3/cohort{101,102,103}/`, containing
  `backbone.jsonl`, `repair.jsonl`, `requests.jsonl` (every prompt and raw response), `run_manifest.json`
  and `status.txt`.
- **Markers:** `AV2_AV3/cohort{s}.done` and `AV2_AV3/all.done`. Logs: `AV2_AV3/logs/driver.log` and
  `cohort{s}.log`.
- **Progress at 04:57 UTC:** cohort 101 at 906/1,500 questions (HotpotQA 500/500, 2Wiki 406/500),
  about 10 s per question. MuSiQue, the slowest, comes last.
  - A smoke score of a partial snapshot (values not read) found every invariant holding, 0 request
    errors, every request ending with `done_reason=stop`, and a largest prompt of 2,212 tokens.
- **Estimated completion (UTC, 2026-10-02):** cohort 101 about 07:00–08:00, cohort 102 about
  12:00–13:30, cohort 103 about 17:00–19:00.

### 4.2 AV4: open-domain rerun with a corrected corpus and fusion

- **Driver:** `run_av4.sh`, pid 310725. It waits for `AV2_AV3/all.done`, runs a smoke test
  (P=20, 2 questions per dataset), then P=20 and P=50.
- **Corpus:** passage-preserving. A passage is the same only if its title and text are byte-identical:
  HotpotQA 4,933, 2Wiki 3,341, MuSiQue 6,897 passages; 0 gold groups absent.
- **Retrieval:** the documented hybrid (α = 0.5, min-max scores over the union of BM25 top-P and dense
  top-P, fused **before** truncation). Then the backbone, then LER (k=2) on each `NOT_FOUND`.
- **Output:** `AV4/P20/`, `AV4/P50/` (backbone, repair, requests, `corpus_{ds}.jsonl`,
  `pid_map_{ds}.json`, manifest, status). Markers `AV4/P20.done`, `P50.done`, `all.done`; logs in
  `AV4/logs/`.
- **Estimated completion:** roughly 03:00–07:00 UTC on 2026-10-03.

### 4.3 Monitoring and recovery

```bash
D=/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1
tail -3 $D/AV2_AV3/logs/driver.log $D/AV4/logs/driver.log
wc -l $D/AV2_AV3/cohort*/backbone.jsonl
ls $D/AV2_AV3/*.done $D/AV4/*.done 2>/dev/null
```

Each driver retries a failed cohort or pool size up to 3 times. Resume is guarded by a fingerprint of
configuration, inputs and code.
- **Exit code 4** means a fingerprinted file changed under a run. Restore it; never "fix" a run by
  editing its code. The fingerprinted files are listed in each `run_manifest.json`, field `code`.
- **Exit code 2** means three failures. Read the cohort log, make sure Ollama is serving, and restart
  the driver from `RECOVER/`; it skips finished cohorts and resumes a partial one:
  `nohup bash RECOVER_ANCHORED_CASCADE_V1/tkde_validation/run_av23.sh > /dev/null 2>&1 &`.
  The AV4 driver restarts the same way with `run_av4.sh`.

---

## 5. When each run finishes

### 5.1 AV2/AV3, per cohort (run on CPU)

```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER
PY=/home/jovyan/anaconda3/envs/care/bin/python; export CUDA_VISIBLE_DEVICES=""
$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py --root . \
    --run reports/ler_tkde_validation_v1/AV2_AV3/cohort101 --cohort-seed 101
$PY RECOVER_ANCHORED_CASCADE_V1/tkde_validation/hist_vs_revised.py --root . --cohort-seed 101
```

Outputs: `AV2_AV3/cohort101/scores/scores.json`, `evidence_transitions.csv`, and
`AV6/hist_vs_revised_cohort101.json`.

**Gates before any number is used:**
- `complete` is true.
- Every entry of `invariants` holds: E0 preserved in both arms, appended passages within the pool, no
  duplicates, repair only on triggers, every trigger repaired, `repair_retrieval_calls` 0.
- `request_health` shows 0 errors, every `done_reason` is `stop`, and overflow risk is 0.
If any gate fails, stop and report; do not score around it.

The keys of `scores.json` that the manuscript needs:

| Key | Use |
|---|---|
| `end_to_end` (`BACKBONE/LER/POOL`, `project` and `official`) | macro F1/EM per policy, per dataset, abstentions |
| `contrasts` (`LER_minus_BACKBONE`, `LER_minus_POOL`, `POOL_minus_BACKBONE`) | primary AV2 and AV3 estimates with 95% intervals |
| `trigger_conditional`, `outcome_by_class` | trigger-level F1, admissions, exact/partial/zero split (the admitted-answer error rate) |
| `taxonomy_passage_level`, `taxonomy_by_dataset`, `psi` | passage-level A/B/C split and local repairability |
| `trigger_provenance` | raw model refusals vs post-processing rejections vs no-call triggers |
| `ladder`, `mechanism_selection_level` | what reached the reader; which ranking rule would have added the missing gold |
| `costs`, `determinism_probe` | tokens, calls, latency per arm; repeat-request agreement (n = 20) |

The primary population is cohort 101. Cohorts 102 and 103 are replications under the same configuration.

### 5.2 AV4 (the scorer still has to be written)

There is no `score_av4.py` yet. Write it **and commit it before running it on P20/P50**, testing it only
on the smoke output `AV4/_smoke`. It must:
- Read gold through `score_v2.GoldV2` for cohort 101 and map question-local passages to corpus passages
  through `pid_map_{ds}.json`.
- Classify each trigger exactly as `score_v2.py` does:
  - A: every gold group is in E0.
  - B: not A, and every gold group is in the retrieved pool.
  - C: some gold group is missing from the pool.
  - ψ = (A + B) / triggers, plus `psi_k2`.
- Report end-to-end macro F1 for the backbone and backbone+LER (project and official scorers), with the
  same bootstrap.
- Report trigger counts, admissions, the zero-F1 rate among admissions, costs, request health, and
  invariants (E0 kept, appended passages within the pool, no retrieval inside repair).

### 5.3 What to push when scored

- **To both repositories, under `results/ler_tkde_validation_v1/`:**
  - `AV2_AV3/cohort{s}/scores/`, `run_manifest.json`, `status.txt`;
  - `AV6/hist_vs_revised_cohort{s}.json`;
  - the AV4 equivalents.
- **Server only:** the raw `*.jsonl`, unless the author asks for them.
- **Before committing in LER**, regenerate the manifest from the git index:
  `git ls-files -z | grep -zv '^SHA256SUMS.txt$' | xargs -0 sha256sum > SHA256SUMS.txt`.

---

## 6. Manuscript update map

### 6.1 Marked passages (`% PENDING-VALIDATION (...)`; line numbers as of this report)

| # | Location | Package | Source | What to do |
|---|---|---|---|---|
| M1 | `manuscript.tex:84`, abstract | AV4 | AV4 ψ and gains at P=20, 50 | Replace "17–26%" and the gain clause with corrected values |
| M2 | `manuscript.tex:186`, §I | AV4 | same | Replace "17.4% … 26.4%" and "+0.104 → +0.032 → +0.049"; drop the BM25-only/title-dedup clause if the corrected run is the one reported |
| M3 | `manuscript.tex:460`, §III-A | AV2 | `trigger_provenance` | Add the shares of raw refusals, post-processing rejections and no-call triggers |
| M4 | `manuscript.tex:1073`, §VI-B | AV2 | `invariants` | State passage-level E0 preservation in LER-v2 beside the historical title-level statement and the 230 substitutions |
| M5 | `manuscript.tex:1251`, §VI-E and Table `tab:opendomain` | AV4 (open rows), AV2 cohort 101 (closed-pool row) | AV4 scores | Corrected rows (Base, LER, Δ [CI], A, B, C, ψ); keep the historical protocol as one disclosed sentence or move it to supplement S7 |
| M6 | `manuscript.tex:1284`, §VI-F | AV5 | none | Delete (see §7) |
| M7 | `manuscript.tex:1319`, §VI-G and Table `tab:cost` | AV3 | `contrasts.LER_minus_POOL`, `costs` | Add the same-reader comparison (cohort 101 primary; 102/103 replication): estimate, interval, and tokens/calls/latency on triggers. No equivalence wording |
| M8 | `manuscript.tex:1494`, §VII-E | AV2 | AV2 + `hist_vs_revised` | State the corrected effect and how far it moved from the historical one |
| M9 | `supplementary.tex:183`, S2 open-domain protocol | AV4 | `AV4_CORPUS_MANIFEST.json`, runner docstring | Describe the corrected corpus and the fusion-before-truncation retrieval |
| M10 | `supplementary.tex:217`, S2 | AV5 | none | Delete with its subsection (see §7) |

### 6.2 Unmarked result-dependent numbers (patch map row 19)

These currently hold historical LER-v1 values:
- **Abstract:** "roughly a third", "1{,}517", "32.6\%", "67.4\%", "0.497 to 0.614", "$+0.118$", "41\%",
  "2{,}983", and "transfers to a second reader family" (historical only).
- **§I**, the same claims.
- **Tables:** `tab:main`, `tab:perdataset`.
- **§VI-A:** the per-cohort A/B/C counts.
- **§VI-B:** "0.410 to 0.516", "1{,}517 to 895", and the development-estimate comparison.
- **§VIII:** "$+0.118$", "41\%", and the coverage sentence.

Find them with
`grep -n -E '1\{,\}517|32\.6|67\.4|0\.497|0\.614|0\.118|41\\%|2\{,\}983|0\.410|0\.516' manuscript/manuscript.tex`.
Trigger counts will differ from 483/529/505, because the corrected backbone abstains on a different set.

**Presentation decision to raise with the author before editing:**
- **(a) Recommended:** LER-v2 becomes the primary result in the abstract and main tables, labelled
  "LER-v2 (passage-faithful)". The historical LER-v1 numbers move to a supplement section, "Historical
  runs and what changed", built from AV0, the replay, the swap bound and `hist_vs_revised`.
- **(b)** Keep LER-v1 as primary and add LER-v2 columns.

Either way, results that are not rerun (§8) stay labelled LER-v1, so every mixed table needs a version
label.

---

## 7. Remove the human audit (decision §2.1)

| # | Location | Current text (abridged) | Replace with |
|---|---|---|---|
| H1 | `manuscript.tex:1281–1284`, §VI-F | "…historical and inconclusive (verdict matrix in supplement S8). A two-annotator human audit, rebuilt from the reader's logged inputs, is pending; we report it as such rather than substituting the model judgement for it." + marker | "…historical and inconclusive (verdict matrix in supplement S8); we draw no corrected error rate from it, and the admitted-answer error rate under the benchmark scorer remains the operative risk measure." Delete the marker |
| H2 | `manuscript.tex:1482–1485`, §VII-E *Metric* | "…the admitted-answer error rate and the independent audit are the measures that carry the actual risk information, and the human audit is still outstanding." | "…the admitted-answer error rate is the measure that carries the actual risk information; the model-judge audit is historical and inconclusive." |
| H3 | `manuscript.tex:1559`, acknowledgments comment | "add funding, compute and annotators" | "add funding and compute" |
| H4 | `supplementary.tex:209–217`, S2 | `\subsection{Human audit (pending)}` with its paragraph and marker | Delete the subsection. The main text cites supplement sections only at section level, so no reference breaks |
| H5 | `supplementary.tex:675–676`, S8 | "…reported as historical and inconclusive; adjudication is the purpose of the pending human audit." | "…reported as historical and inconclusive." |

After deleting, `grep -n -i 'human\|annotat' manuscript/*.tex` should return nothing. Already done
outside the manuscript: `RERUN_SCOPE.md` (amendment), the package README, `CONTINUITY.md`, both
repository READMEs and `manuscript/README.md`. The technical report v2 (`docs/TECHNICAL_REPORT.md`) still
lists the human audit as outstanding; v3 must not.

---

## 8. What stays historical (not rerun; label "historical, LER-v1")

| Result | Location | Caveat to state |
|---|---|---|
| 16-arm ablation, cohort 101 | Table `tab:ablation`, supplement S3–S4 | Title-keyed identity on 319 of its triggers |
| Second reader (qwen3:30b, cohort 103) | abstract, §VI-E, supplement S6 | Transfer claim is historical |
| Matched IRCoT / Adaptive-RAG (300 questions) | Table `tab:baselines`, supplement S5 | Backbone duplicate-title removal applies |
| Context and cost studies (E1, E9–E12) | §VI-G, supplement S9–S11 | Whole-pool arm affected only in duplicate-title pools |
| Model judge (E5) | §VI-F, supplement S8 | Inputs defective on 31/184 items; inconclusive |
| Four-arm mechanism contrasts | §VI-C (ranking signals), §VII-E | Historical; LER-v2 adds a selection-level version (`mechanism_selection_level`) |

---

## 9. Finishing the campaign (AV6)

1. In `results/ler_tkde_validation_v1/AV6/`, write:
   - `CLAIM_STATUS.csv`: one row per manuscript claim, with status historical-only /
     corrected-confirmed / corrected-changed / withdrawn;
   - `HISTORICAL_VS_REVISED.md`;
   - `FINAL_VALIDATION_REPORT.md`.
2. Write technical report **v3** as a new version with a change log; do not overwrite v2. Add the
   corrections to the corrections index in `docs/PROJECT_HISTORY.md`.
3. Apply §6 and §7. Mark patch-map rows 19, 20 and every new row APPLIED, with evidence paths.
4. Run `python manuscript/stub_compile_check.py`: it must report 0 errors and 0 undefined references.
   Real page length comes only from Overleaf. TKDE allows 14 pages including references; the ordered
   trim list is in `manuscript/README.md`.
5. Sync both repositories, regenerate `SHA256SUMS.txt` in LER (§5.3), commit, push `tkde-validation`.

---

## 10. Known issues

- **IEEEtran is not installed on the server** and CTAN is unreachable. Use the stub check for syntax and
  Overleaf for the real build. Stub page counts (20 + 12) do not estimate the IEEEtran length.
- **The author's Overleaf copy may be stale.** The uploaded `LER_V1(1).tex` paired 1,517 abstentions with
  cohort-1 percentages (34.8/65.2); the repository has the pooled 32.6/67.4. Sync Overleaf from the
  repository, never the other way.
- **Cross-document numbers are hard-coded.** The supplement cites main-text table and equation numbers,
  and the main text cites supplement sections S2–S12. Recheck both directions after adding or removing
  a table, equation or section.
- **Expect different trigger sets.** The corrected backbone abstains on a different set of questions. Use
  `hist_vs_revised` (identical-E0 vs changed-E0 questions) to separate serving variation from the
  identity correction before interpreting any difference.
