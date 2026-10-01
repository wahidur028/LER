# Project history: the complete record

**Purpose.** This is the end-to-end account of how the final system and its evidence came to be,
including unsuccessful designs, every bug found and fixed, and every claim that had to be corrected.
`TECHNICAL_REPORT.md` deliberately excludes all of this so the manuscript draft is not confused by
dead ends; this file exists so nothing is lost and every correction is auditable. Internal document.

---

## Phase 0 — Before this effort: RECOVER as an always-on retriever (pre 2026-09)

The project's original hypothesis was that a constrained evidence-set beam search (support-unit
decomposition by a fine-tuned FLAN-T5, candidate generation per unit, bridge-entity queries mined
from partial states, a hand-built constraint scorer, LLM query repair) would beat strong
retrieve-rerank baselines. It did not: on dev cohorts the always-on variants scored macro F1 0.39–
0.44 against 0.50 for plain BGE-M3 + cross-encoder rerank (verified again on seeds 42/43/44 in
`COMPARISON_TABLE.md`). Twenty-four experiments in
`RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL/RESEARCH_REPORT.md` document that arc, including
selector/verifier attempts that were rejected (margin calibration admitted 74/865 harmful answers;
a transition-scorer policy made 82% unnecessary edits; a recovery-gate certification was infeasible
on the available events).

**Contamination discovered much later (2026-09-24):** the FLAN-T5 support-unit model had been trained
on splits carved from the *entire dev sets* of all three benchmarks (2Wiki 7,545/2,515/2,516;
HotpotQA 4,443/1,481/1,481; MuSiQue 1,450/483/484 — raw_splits under
`reports/RECOVER_EXACT_REPRO_20260818_075224/04_DATA/learned_su/`). This taints the old system's
numbers on those questions but not the final method, which uses no component trained here.

## Phase 1 — The conditional pivot (to 2026-09-11)

RECOVER was re-scoped as a fallback: run the BGE backbone, trigger the expensive branch only on an
exact `NOT_FOUND`. The 2026-09-11 live run (300 questions) passed after a PosixPath JSON bug was
patched by `fix_and_run_recover_v1.sh`: 94 triggers, 16 recovery answers, macro F1 0.533 → 0.564.
A five-control study on 302 frozen dev triggers showed CURRENT_RECOVER (trigger F1 0.141, ~231
retrieval calls) beating retry/larger-pool/query-rewrite controls — feasibility, but confounded by
budget.

## Phase 2 — Diagnostics that changed the direction (2026-09-22)

Post-hoc analysis (`reports/recover_conditional_false_abstention_final/diagnostics_20260922/`):

* 30/94 live triggers already had all gold docs in the prompt; 64/94 were missing exactly one doc
  that was **in the pool**.
* The beam search *destroyed* complete evidence in 25/30 full-coverage cases and reached full
  coverage in only 15/94; historical 302: destroyed 33/84, repaired 31/200.
* Reader-side defects in the inherited agent: the candidate-span regex omitted the in-text gold
  answer in 32/51 cases; the sentence filter dropped a gold sentence ~10%; the recovery context
  carried no answer type (a signature gap in the learned extractor); 15/94 triggers hit a
  support-unit parse failure that collapsed the search.
* Cost mechanism (subagent code audit): retrieval count O(beam × steps × units), early stop
  hard-coded off, no query cache, LLM repair re-runs the whole beam.
* Pilot: one evidence-conditioned cross-encoder pass over the unselected pool (11 pairs, 0.17 s),
  title-linked docs first, reached full coverage 37/64 @2 vs the beam's 10/64.

## Phase 3 — The cascade (2026-09-22/23)

`RECOVER_ANCHORED_CASCADE_V1/` built as an adapter (no core edits): stage-1 grounded re-read +
stage-2 local hop completion. Live 94: 43 answered / 32 exact vs 16 / 6; dev300 seed42 end-to-end
0.510 → 0.607. Ollama had to be reinstalled user-locally (no root; official tarball moved to
`.tar.zst`; port 22 blocked → SSH over 443 later for GitHub).

**Corrections in this phase.**
* *"The cross-encoder conditioning finds the bridge"* — refuted by a live demo: in the worked
  Anhalt example the CE ranked the gold document last under both queries; the title link did the
  work. Aggregates later showed both signals contribute (link +28 cases, conditioning +3 on the
  historical set; on held-out both significant). The published walkthrough artifact was corrected.
* *"Stage-2-only loses nothing and has zero wrong answers"* — true on 94 triggers, did **not**
  replicate at scale (seed42: 0.390 vs 0.366); README and results docs corrected, commit
  `3787461` documents the change. Final design keeps the repair stage only (the separate
  re-read pass remained not-significant at double cost on held-out too).

## Phase 4 — Three-seed development + full baseline table (2026-09-23)

Seeds 42/43/44: 0.510→0.607, 0.510→0.630, 0.495→0.614 (mean +0.112). A cached `full10` baseline
folder was **excluded** after its MuSiQue predictions turned out to be degenerate single tokens
("It", "EA") — a broken June run; seeds 43/44's verified folders supplied BM25_Rerank instead.

## Phase 5 — Release (2026-09-23)

Clean 17 MB repo staged (`build_release.sh`), classification in `FILE_INVENTORY.md`; secret scan
clean; benchmark files replaced by id lists; pushed private to `github.com/wahidur028/RECOVER`
(SSH key generated on the server, port-443 config; first key the user offered lived only on their
laptop). Raw literature-survey notes were pulled from the release (unverified citations).

## Phase 6 — Held-out campaign (2026-09-23 → 25)

* **Exposure crisis.** First scan: 0% exposed (impossible). Cause: `(?:…)` non-capturing groups are
  undefined in POSIX ERE — GNU grep matched nothing when invoked from Python. Fixed with plain
  alternation + a self-check that refuses to emit a registry if known files yield zero.
* Second scan: **100% exposed** (also useless for cohort-drawing) — this one was *real* (Phase 0
  contamination) and forced the narrow, defensible registry: exposure relevant to *this method*
  (140 files, 945/972/858 questions), documented in `exposure_cascade/PROVENANCE.md`.
* Attribution scan had its own bug: Python `re` alternation is first-match, so `[0-9a-f]{24,25}`
  truncated every 32-char 2wiki id → 2wiki "0 exposed". Fixed by longest-first ordering.
* `argparse` `action="append"` **appends to a non-empty default** — a "narrow" scan silently
  rescanned all 6,987 files. Fixed (`default=None` + post-parse fallback).
* Campaign ran 32 h: 3 × 1500 backbone + LER + 16 ablations; +0.118 replicated the dev +0.112.
* Post-hoc reporting fix: the main configuration was missing from the ablation table and deltas
  were computed against `k1`; `manuscript_report.py` corrected to include MAIN as reference.
* k=4 > k=2 observed **on test**; deliberately not promoted (see E6 below).

## Phase 7 — E1–E12 (2026-09-28 → 30)

Infrastructure: exact token counting via a patched Ollama client (`instrumentation.py`), GPU/RAM
sampling (`profile_resources.py`), context/reader knobs added to the runners.

**Bugs found and fixed in this phase.**
1. Bash `local a="$1" b="…$a"` expands `$a` *before* assigning it → every cohort path became
   `…/seed` → E2–E7 all failed instantly and E5's judge ran with no gold and no evidence (its first
   "judge_correct 3.8%" output was garbage and was discarded). Fixed by splitting `local`
   declarations + loud guards; all runs redone.
2. `pgrep -f <name>` matches *our own monitoring shells* whose command lines contain the name →
   E8/E9 waited 6 h on a driver that had finished. Fixed: marker-file waits.
3. First cost micro-benchmark invalid three ways: concurrent GPU load; all prompts shared a prefix
   so the server's prompt cache made 10k-token prefill look free (1.8 µs/token — implausible);
   changing `num_ctx` reloads the model mid-measurement. Fixed: unique random prompts, idle guard,
   settle-and-warm per window, 5 repeats → clean 144 µs/token, memory-by-window results.
4. Per-process GPU attribution via `nvidia-smi` impossible in this container (host-namespace PIDs);
   attribution switched to in-process torch counters + device totals, noted in the report.
5. An early inline scorer mis-ordered a conditional and, worse, my first open-domain summary
   counted "some gold in pool" as recoverable — the corrected A+B-only figure (17.4% at P=20, not
   "90.5%") materially changed the open-domain story and was announced as a correction.

**Findings that overturned earlier claims.**
* E9: the long-context collapse was the inherited reader's `max_docs_for_prompt = 8` (plus span cap
  and sentence filter), not the model — my E1-era claim "you cannot get there by enlarging the
  prompt" was measuring that bug. K=8 ≡ K=10 to four decimals had been the tell.
* E10/E11: with both readers unconstrained, rerank-K=16 ties LER on accuracy; the surviving
  advantages are tokens (−14%), marginal token cost (~55–60%), server-RAM, and working under the
  shipped cap — while losing ~50% wall-clock and needing the 2.5 GiB reranker. Reframed as a
  trade-off.

**Failed approaches recorded as negatives.** LLM yes/no verification (harmful, 0.394→0.208);
stage-1 re-read (worthless alone, n.s. in front); reader retry (n.s., raises error rate);
requirement-counting adaptive k (0.320 — picked k=1 on 94% of triggers).

**Honest replication.** E6 re-ran k∈{2,3,4} on seed102 (529 triggers, k never selected there):
k=4 − k=2 = +0.028 [−0.006, +0.063], **not significant** — the seed101 significance did not
replicate; k=2 stays the headline.

## Standing corrections index (what changed, where)

| Claim once made | Status | Where corrected |
|---|---|---|
| Stage-2-only: no accuracy loss, zero wrong answers | sample-size artifact | RESULTS_DEV300 §3b; repo commit 2 |
| CE conditioning finds the bridge in the worked example | wrong; link did | session demo; artifact updated; both signals significant on held-out |
| Open-domain "90.5% recoverable" | counting error; 17.4% (A+B) | §11.2 of the report |
| "Cannot reach LER by enlarging the prompt" | pipeline-cap artifact | E9/E10; report §9–§10 |
| First E5 judge output; first E11a benchmark | invalid runs, discarded | reruns in `reports/experiments/e5_judge/`, `exp_e11_cost_profile/` |
| k=4 as the better default | not confirmed on seed102 | report §8.3 |
| Second-reader comparator "gemma4 +0.104 on the same cohort" (§11.1) | wrong cohort's number; seed103 gemma is +0.126 | manuscript verification 2026-10-01; report §11.1 |
| "<½ tokens and <½ latency" vs IRCoT/Adaptive-RAG (§1, §12, claim 6) | false for Adaptive-RAG tokens (56%); now "roughly half" with exact ratios | same |
| C1 "on 1,517 held-out abstentions" | was true only for cohort 1 (483); taxonomy then recomputed on all three cohorts and the pooled claim is now correct (495/1,022/0) | report §2, §4; `supplement_numbers.py` |
| "Adaptive-RAG router sent 100% of the subset to iterative retrieval" (§12, paper §V-E) | false; cost_summary records 7/108/185 (2/36/62%) | manuscript supplement expansion 2026-10-01 |

## Chronology of compute

Dev cascade + ablations ≈ 20 h · held-out campaign 32 h · E1 ≈ 10 h · E2–E7 ≈ 33 h (run twice due to
bug 1) · E8 ≈ 2 h · E9 ≈ 10 h · E10 ≈ 1 h · E11–E12 ≈ 1 h. One A100; reader served by Ollama
throughout.
