# LER: repository-grounded audit for IEEE TKDE

**Date:** 2026-10-01  
**Source:** `LER-main.zip`  
**Archive SHA-256:** `9558f4284599fc2a9095ede6cbdec847715fddf100e2a8224ba38eabdd81b930`  
**Manuscript authority:** the separately uploaded `LER_V1(1).tex` and `LER_supplementary(1).tex`; repository manuscript copies were compared, not silently substituted.

## Executive assessment

The archive resolves several uncertainties from the manuscript-only review and supports the existence and internal consistency of the main experimental campaign. It also reveals consequential implementation–manuscript mismatches that could not be diagnosed reliably from prose alone.

The central result should not be dismissed: the three cohorts, their 1,517 triggers, 622 newly admitted answers, and 895 remaining abstentions are present in the raw prediction files. The cohorts are disjoint by dataset/question ID and do not overlap the supplied method-specific exposure lists. The token and recorded-latency trade-off against K=16 also survives independent arithmetic checks.

However, the current manuscript describes a stronger method than the evaluated implementation in several places. Most importantly: quotation matching is not an admission requirement; normalized document titles do not preserve passage identity; open-domain retrieval is a sparse-first capped merge rather than the described weighted hybrid; and the oracle adds exactly two candidates rather than ensuring that all annotated support is available. The judge and pending human audit also reconstruct passage text through a dataset-wide title dictionary, which can substitute a different passage.

**Recommendation:** preserve the local-repair research direction and verified historical results, but do not treat the present version as ready for submission. First establish passage-level identity and exact reader/evaluator contracts, then correct the limited experiments affected by those changes. A large, speculative new experiment campaign is not the first priority.

## 1. What was actually inspected and verified

This was an offline archive audit. It included archive integrity, syntax parsing of 96 Python files, execution of the repository's five dependency-free unit tests, direct inspection of the backbone, repair, ranking, reader, evaluation and scoring paths, programmatic joins of all main prediction rows, raw-label rescoring of the included live-development runs, and independent mock tests of the actual reader implementation. No remote model was called; no model weights were available locally; no new inference was run.

The unit tests pass, but their success does not certify the manuscript's stronger contract. One existing reader test deliberately accepts a correct lexical answer with `Support: x`, which is consistent with permissive code rather than mandatory quotation validation.

### 1.1 Archive and version integrity

- ZIP CRC check passes.
- 612 files match their recorded SHA-256 digests. There are no content-hash mismatches.
- One file listed in `SHA256SUMS.txt` is absent: `results/supplement_recompute/run.log`. This is a packaging omission, not evidence of damaged prediction files.
- All 96 Python source files parse successfully.
- All 71 citation keys used in the uploaded main text resolve in the repository bibliography. This checks keys only, not external bibliographic correctness.
- The repository main manuscript already uses pooled percentages 32.6%/67.4% in the abstract; the uploaded version uses cohort-1 percentages 34.8%/65.2% while referring to 1,517 abstentions. The copies differ principally in formatting/front matter and that numerical regression.
- The two supplements are identical apart from the final newline.

**Evidence:** `audit_results.json`, `audit_details.json`; direct byte comparison of the manuscript files.

### 1.2 Main prediction records

| Cohort | Backbone rows | Trigger/repair rows | Newly admitted | Still abstaining | Previously committed |
|---|---:|---:|---:|---:|---:|
| 101 | 1,500 | 483 | 184 | 299 | 1,017 |
| 102 | 1,500 | 529 | 216 | 313 | 971 |
| 103 | 1,500 | 505 | 222 | 283 | 995 |
| Total | 4,500 | 1,517 | 622 | 895 | 2,983 |

For every cohort, the repair question keys exactly equal the backbone's sentinel-trigger keys, with no duplicated main question keys. The supplied cohort ID lists match the actual backbone rows. Pairwise question-ID overlap is zero. Overlap with the supplied narrow exposure registry is zero. Every main repair row records zero new retrieval calls.

Normalized-title set inclusion holds between each repair's reconstructed incumbent list and its augmented list, and the augmented titles remain within the recorded pool. This is **not equivalent to byte-preserving the original selected passages**; Section 3 explains the distinction.

### 1.3 What was re-scored against raw labels

The archive includes 100 live-development questions for each of HotpotQA, 2Wiki and MuSiQue. All seven `live94_*` repair runs could be re-scored against those raw answer labels with the supplied loaders/answer metric functions. Examples:

| Included development run | Answers | Exact | Partial | Zero F1 | Trigger macro F1 |
|---|---:|---:|---:|---:|---:|
| `live94_grounded` | 43 | 32 | 9 | 2 | 0.437558 |
| `live94_legacy` | 45 | 32 | 11 | 2 | 0.465539 |
| `live94_stage2only` | 39 | 33 | 6 | 0 | 0.436683 |
| `live94_verify` | 20 | 14 | 5 | 1 | 0.214344 |

These reproduce the development behavior described in the repository. They must not be substituted for the held-out results.

The held-out cohort-1 gain can additionally be reconstructed as 0.1035822474 from the 184 judge records' **stored benchmark scores**, divided by 500 per dataset. Trigger macro F1 similarly reconstructs as 0.3936731236. This is a consistency check of recorded metrics, not fresh verification against raw held-out gold answers.

### 1.4 The ZIP is not self-contained for all published scores

The nine held-out question/context/answer files are not included. The supplied raw live-development files have zero question-ID overlap with the three held-out cohorts. The open-domain union corpora are also absent. `data/README.md` explicitly documents the exclusion of the larger benchmark datasets; `supplement_numbers.py` still expects server-side `reports/...` input paths.

Consequently, the archive alone does not permit a fresh, label-level reproduction of all 4,500-question EM/F1 values, gold-support taxonomy counts, all ablation confidence intervals, or open-domain coverage. This is a release/reproduction boundary, not proof that the stored scores are wrong.

## 2. Earlier concerns that the repository resolves or narrows

### 2.1 The reader retry is not an identical-prompt rerun

`reader.py:90–92,157–164` explicitly adds a new instruction after model abstention. A changed answer after retry is therefore expected to be possible even with fixed decoding options. The earlier concern about an unexplained same-prompt retry should be withdrawn. The manuscript still needs to describe the retry prompt and distinguish model abstention from subsequent lexical rejection, because only the former triggers the retry.

### 2.2 The 216-versus-222 discrepancy is two executions, not one table arithmetic error

The original cohort-102 main run admits 216 answers. The later E6 k=2 run admits 222 on the same 529 question keys. Their recorded incumbent titles, augmented titles, added candidates and cross-encoder score dictionaries are identical for all 529 questions. Nevertheless:

- 53 final answer strings differ;
- 21 original refusals become answers;
- 15 original answers become refusals;
- 337 stored raw response strings differ.

The net admission change is +6. This explains the two counts. It does not establish the cause of the generation differences: model digests, complete serving configuration, exact historical source versions and full request payloads are not pinned sufficiently to isolate ordinary serving variation from execution/configuration drift.

**Correction:** label the table as a separate execution on the same frozen cohort. Do not merge its k=2 outputs into the original main result. Do not describe the entire serving pipeline as empirically bitwise deterministic.

### 2.3 Stage-2-only selection has development-stage support

`PROJECT_HISTORY.md:55–77` describes testing stage-2-only and selecting it before the held-out campaign. Development result files for seeds 43 and 44 substantiate that the variant existed and was evaluated in development. The supplement's statement that the held-out ablation led to removing stage 1 is therefore an imprecise chronology, not sufficient evidence of test-set tuning. Rewrite it as a development choice later checked on held-out data. The ZIP does not contain a cryptographically timestamped preregistration history.

### 2.4 Sentence survival was already investigated

`diagnostics/sentence_survival.output.txt` records supporting-sentence loss in 2/30 live full-title-coverage triggers and 10/84 historical full-title-coverage triggers. The earlier impression that no sentence-filter diagnostic existed was incomplete.

This does not certify the 495 held-out class-A cases. The diagnostic populations are development cases, and the passage-identity problem below further limits what title coverage establishes. Extend an existing diagnostic rather than invent an entirely new study.

### 2.5 Many useful controls already exist

The archive confirms the re-read-only, original-reader, random, ordinary-reranker, link-only, conditioning-only, retry, verification and budget arms. Do not request these experiments again. The remaining important simple comparator is a refusal-triggered full-pool re-read under a carefully matched reader contract. Some conditional policies using the existing uniform clean-reader predictions can be composed offline once gold inputs are restored; a same-`g'` full-pool branch is not established by the archived uniform-reader runs.

## 3. Major finding: document titles are being used as passage identities

**Severity:** central implementation/measurement issue.  
**Affected claims:** untouched incumbent evidence, strict monotone augmentation, gold-passage sufficiency, attribution to newly added evidence, and evaluator input fidelity.

### 3.1 The mechanism

The MuSiQue loader assigns separate `evidence_id` values to paragraphs but uses only the title as `source_doc_id` (`musique.py:6–15`). The repair rebuilds incumbent objects as:

```python
bymap = {tnorm(d.source_doc_id): d for d in pool_docs}
incumbents = [bymap[tnorm(x)] for x in m['incumbent_doc_ids'] if tnorm(x) in bymap]
```

This is a last-write-wins dictionary. Distinct same-title passages overwrite each other. `tnorm` additionally removes punctuation and non-ASCII characters, creating collisions beyond exact duplicate titles. The hop completer then excludes every candidate with the same normalized title as an incumbent (`hop_completion.py:78–79`). A needed different paragraph can therefore become ineligible.

### 3.2 What the records establish

319/1,517 main triggers contain an incumbent title that occurs more than once after normalization in the associated candidate pool: 103, 110 and 106 across cohorts. This is the population with ambiguous incumbent reconstruction, **not a count of proven corrupted answers**.

One exact title substitution is visible without needing passage text. For cohort-102 MuSiQue example `2hop__126299_396277`, the backbone records `Shrek!` while the repair's incumbent list records `Shrek`. Both collapse to `shrek` under the normalizer. Thus the normalized-title invariant passes even though the recorded original title is not preserved exactly.

In the included live MuSiQue inputs, 26/100 questions contain distinct paragraphs sharing a title. In two questions, last-title lookup chooses a different non-supporting paragraph in place of an annotated supporting paragraph. These are concrete examples in available data, not estimates for the held-out corpus.

The mock reconstruction test in `audit_details.py` also demonstrates that the current code changes selected passage text while preserving its title.

### 3.3 Consequences and correction

Keep a stable paragraph-level identifier separate from the human-readable title. For example: question-scoped paragraph IDs in closed pools, and a documented corpus ID or title-plus-text hash in an open corpus. Store both the passage ID and content hash. Pass the **actual selected evidence objects or their immutable snapshots** forward from the backbone; do not reconstruct them from a lossy title key.

Use titles only as link features. Deduplicate only identical passages under the chosen corpus policy. Evaluate supporting-paragraph coverage using gold passage IDs rather than title sets.

The required invariant is:

```text
For every incumbent passage ID:
    same ID and same content hash exist in the repaired context.
Every appended passage ID exists in the original pool snapshot.
```

The current zero-loss measurement is valid as a normalized-title-set check, not as proof that no actual support text was removed. Whether historical selected bytes can be recovered determines the minimum rerun: reconstruct and re-score when snapshots exist; otherwise rerun the affected backbone/repair paths with immutable passage logging. Do not silently correct identities and reuse old accuracy numbers as if they came from the corrected implementation.

### 3.4 Stored rankings also lose information under duplicate titles

Cross-encoder score dictionaries are keyed by title. Multiple candidates with the same title can have different scores but only the last score survives in the dictionary. Apparent score-order inversions occur in 45/59/59 main trigger records across cohorts; every such inversion has duplicate exact candidate titles. There are zero inversions among unique-title candidate lists.

This is a logging/identity limitation, not evidence that the sorting algorithm itself was incorrect. Log a list of passage-ID/score pairs to make ranks reconstructable.

## 4. Major finding: the implemented reader does not enforce the paper's quotation contract

**Severity:** confirmed method–implementation mismatch.  
**Evidence:** `reader.py:125–133,144–188`; `audit_results.json`.

The paper says that an answer is admitted only when its supporting quotation is present and the answer is grounded in that quotation. The implementation computes `quote_found` but its rejection branch tests only `grounded`:

```python
qf, gr = self.grounding(ans, quote, ev_text, options)
res.quote_found, res.grounded = qf, gr
if not gr:
    ... reject ...
else:
    ... admit ...
```

`grounded` itself means that the normalized answer occurs anywhere in the evidence text, or matches an option named in the question. Yes/no answers bypass this lexical requirement. The check does not establish entailment.

Three additional distinctions matter:

1. `quote_found` accepts a match of the first 60 normalized characters of a longer quotation, not necessarily the entire quotation.
2. Grounding uses untruncated passage text, whereas the prompt can truncate each passage at 1,800 characters.
3. Post-processing can snap the answer to a named option; the implementation is not limited to converting an unchanged proposal to abstention.

### 4.1 Observed frequency

| Cohort | Admitted answers | `quote_found=False` among admissions |
|---|---:|---:|
| 101 | 184 | 23 |
| 102 | 216 | 20 |
| 103 | 222 | 31 |
| Total | 622 | 74 |

74/622 = 11.9% of admissions fail even the recorded permissive quotation-match test. This is **not a claim that those 74 answers are wrong or unsupported**. It proves that mandatory quotation matching was not the executed admission policy.

Four independent mock tests accept an answer with a fabricated quote, accept yes without support, accept an unsupported named option, and accept an answer found only beyond the displayed truncation boundary.

### 4.2 Two defensible routes

**Describe the evaluated version accurately.** Call it a quotation-requesting prompt with a heuristic lexical admissibility check. Remove claims of mandatory quote validation and answer-within-quote enforcement. The stored results can remain historical results of that explicitly defined policy.

**Evaluate a genuinely stricter version.** Enforce well-defined quotation matching against exactly the visible prompt evidence, define how multiple supporting sentences are checked, and handle comparison/yes-no reasoning without claiming lexical presence proves entailment. Give this implementation a new version and score it separately. Do not make a one-line guard change and retain the old results unchanged. The archived quote and raw response strings are truncated, so a full new quotation contract may not be reconstructable from these logs alone.

## 5. Major finding: open-domain retrieval is not the described hybrid policy

**Severity:** confirmed source-level policy mismatch; historical extent requires missing candidate/corpus inputs.  
**Evidence:** `opendomain_runner.py:105–167`.

The open-domain runner retrieves `P` sparse and `P` dense results, concatenates sparse first, deduplicates in that order, then truncates to `P`. It does not apply a score fusion or rank fusion before the truncation.

Whenever the sparse backend returns `P` distinct documents, every dense-only document is discarded. A source-equivalent probe with `P=2`, sparse `[S1,S2]` and dense `[D1,D2]` returns `[S1,S2]`.

The logged pools are all full-size, but that alone does not prove how many sparse candidates existed before merging. The exact number of affected historical queries cannot be inferred from the released rows because per-backend lists and union corpora are absent.

The closed-pool reranking path is different: `direct_and_rerank_baselines.py:229–269` unions candidates and applies the cross-encoder. The problematic capped merge should not be attributed to every pipeline path. Nevertheless, the supplement's generic hybrid alpha=0.5 description does not explain the actual open-domain selection procedure.

The union corpus is also built by first occurrence of `source_doc_id`. Different paragraphs with a shared title can be dropped before retrieval. This makes missing support potentially an indexing/identity defect as well as a retrieval-ranking failure.

**Correction:** define passage-preserving corpus identity first. Then use an explicit fusion rule or rerank the complete deduplicated sparse/dense union before selecting the final candidate pool. Log each backend's candidates and the exact fusion result. Re-evaluate P=20 and P=50 on the existing fixed cohort after this correction. Alternatively, retain the old numbers only as a clearly labeled sparse-first historical protocol, without presenting them as the advertised hybrid retrieval experiment.

## 6. Major finding: the oracle is a fixed-k reference, not a full-gold ceiling

**Severity:** confirmed experimental-description error.  
**Evidence:** `hop_completion.py:88–93,110–111`; oracle run manifest and all oracle prediction rows.

Every one of the 483 oracle rows uses `k_add=2`, adds exactly two candidates and ends with six recorded documents. The code places gold-title candidates first and then takes two entries. It does not insert an arbitrary number of missing gold documents or ensure that all supporting passages are present.

This invalidates the wording that the reader still refuses after all gold is inserted unless completeness is independently checked case by case. It also makes the k=4-to-oracle ratio an unequal-budget comparison, not “97.4% of the ceiling.” Even a full-gold context would be an empirical reference rather than a guaranteed upper bound on a non-monotone reader's answer score.

**Correction:** label the arm `gold-prioritized augmentation, k=2`. Remove the full-gold and guaranteed-ceiling interpretation. If a claim about residual reading failure is important, add a correctly identified all-support diagnostic or restrict the analysis to cases verified to have all support in the actual rendered context. A budget-aware completeness quantity should concern paragraph-level gold coverage, not automatically bound answer accuracy.

## 7. The correctness audit needs both a numerical correction and an evidence-input repair

### 7.1 The 5.4% conclusion remains unsupported

The raw judge outputs reproduce this matrix:

| Benchmark category | Judge correct | Judge incorrect | Total |
|---|---:|---:|---:|
| Exact | 124 | 15 | 139 |
| Partial overlap | 23 | 2 | 25 |
| Zero overlap | 10 | 10 | 20 |
| Total | 157 | 27 | 184 |

10/184 = 5.4% counts only the intersection of zero-overlap answers and judge rejection. It ignores 17 other judge-rejected answers. It is not an unbiased semantic-error estimate.

Keep these quantities separate: zero-overlap 20/184=10.9%; non-exact 45/184=24.5%; judge-incorrect 27/184=14.7%. None alone establishes the true semantic error rate. The judge's 85.3% correct rate is a recorded model-judge result, not a human-adjudicated accuracy estimate.

The example “1986 to 2013” versus “from 1986 to 2013” cannot be a zero-token-overlap case under the implemented normalization; both strings share three tokens. Remove that illustration unless the original record demonstrates a different pair.

### 7.2 Evaluator evidence is reconstructed through a global title map

`exp_e5_judge.py:105–114` stores text as `doctext[(dataset, normalized_title)]`, without the question or unique passage ID. Later queries overwrite earlier paragraphs. The judge additionally receives only the first 1,200 characters per reconstructed document, unlike the reader's nominal 1,800-character display.

`exp_e5_items_with_text.py:31–36` repeats the same dataset-wide title lookup for human audit sheets. In 8 of the 141 prepared human items, a quote logged as found in the repair cannot be matched using the same quotation test against the **full passages in the human sheet**. All eight are MuSiQue items. This is an observable evidence-consistency discrepancy; it does not identify all possible substitutions or prove that all eight answers are wrong.

**Correction:** do not ask annotators to complete the current sheets unchanged. Rebuild judge/human evidence from exact per-question passage snapshots and hashes. Give evaluators the same visible evidence, or explicitly distinguish an expanded-evidence audit. Re-run the automated judge only if its results will remain a main correctness claim. Complete the human audit on corrected inputs and adjudicate disagreements in both directions. Both current 141-row annotator sheets are blank.

## 8. Resource results: the trade-off survives, but reporting needs correction

Independent sums of the actual token and latency fields yield:

| Policy | Questions | Tokens | Generation calls | Sum of recorded per-question latency |
|---|---:|---:|---:|---:|
| Clean LER k=2 | 300 | 761,493 | 542 | 2,752.017 s |
| Clean rerank K=16 | 300 | 885,511 | 357 | 1,834.096 s |
| Clean whole pool | 300 | 967,166 | 353 | 1,921.137 s |
| Clean K=4 reference | 300 | 515,084 | 395 | 1,733.023 s |

The question-key sets are identical. LER consumes 14.005% fewer tokens and 50.048% more summed recorded latency than K=16. These are verified cost-field calculations. The aggregate script labels a sum of per-question latencies as wall time; it is not an independently measured complete-job elapsed duration, so the manuscript should use the accurate label or report both.

### 8.1 Marginal-cost reference mismatch

The supplement's old marginal costs use the shipped K=4 reference; the main table labels the clean K=4 reference. Using the clean reference consistently, and the archived exact-answer counts 163/160/162/131, gives 7,700.3 / 12,773.3 / 14,583.3 tokens per additional exact answer for LER / K=16 / whole pool. Correct-answer counts were not freshly re-scored because their raw labels are absent. The arithmetic is exact conditional on those archived counts.

### 8.2 The profiling workload was 60 questions, not 300

The E12 resource manifests, row counts and cost summaries show 60 questions for K=4, K=16 and whole-pool runs, and 21 triggers for the repair-only run. Correct the supplement's 300-question resource-table caption. Those elapsed times are not missing four-fifths of a 300-question run; they describe a smaller profiling workload.

### 8.3 Memory and reader matching

The K=16 policy does use a reranker; only the whole-pool branch avoids reranking. Measured allocated GPU totals and process RSS should remain measurements of this implementation/configuration. They do not by themselves prove a universal memory law or that document count caused every RSS difference.

The clean uniform branch still uses the inherited `AnswerAgent`; LER's second call uses `GroundedReader`. The `reader_simple_prompt` switch changes legacy behavior but does not replace `GroundedReader.build_prompt`. Thus “same underlying model” and “formatter constraints relaxed” are supported, while “identical reading contract” is not. This remains a system-policy comparison with more than one changed component.

## 9. Mechanism, inference boundaries and secondary reproducibility findings

### 9.1 Conditioning remains an incremental, unproven benefit on top of the link prior

The archived ablation scores retain the earlier conclusion: 0.3937 versus 0.3889 for conditioning+link versus question-only+link; stored paired interval includes zero. The archive does not turn this into evidence that conditioning is essential in the final combination. It also does not show conditioning is useless without the link prior.

The two arms choose the same augmented title sequence on 103/483 questions and different sequences on 380. Seven of the same-title-sequence cases produce different final answers. This is a recorded-input/response observation, not a causal decomposition or proof of bitwise-identical prompt bytes.

Keep the four-arm analysis and signal redundancy interpretation. Do not describe non-modularity as a theorem that all pointwise scorers must fail. Do not use the +0.0377 link-added contrast as the effect of conditioning without links.

### 9.2 No gold-conditioned main repair was identified, but “gold never loaded” is literally inaccurate

The loaders instantiate benchmark examples containing answers and supporting-fact fields. The inspected non-oracle decision paths use the question, document text and heuristic question signatures, not those gold fields. Oracle use is explicitly flagged in its manifest. There is no basis here to allege gold-driven main inference. Replace “never loads gold” with the precise claim that gold fields are not passed to inference/selection and are used only in scoring or flagged diagnostics.

### 9.3 Reader refusals are pipeline outputs

The inherited reader includes yes/no-specific prompts, deterministic candidate shortcuts and output normalization/guards. All 4,500 backbone rows carry method `ollama`, but 110 record a `direct_candidate` shortcut in the reason field. Therefore the baseline should not be described as a uniform one-call reader, and a final `NOT_FOUND` is not guaranteed to be an untouched raw model refusal. Logging raw outputs and rejection reasons is necessary for a true model-refusal taxonomy.

### 9.4 Guards and stable randomness

The repair runner trusts the frozen manifest; it does not independently reject a supplied non-trigger entry before processing it. The actual archived manifest population passes the sentinel check. Add an assertion and a test for future runs rather than claiming the uploaded main records contain non-trigger interference.

Random-control and random-position order use Python's process-randomized `hash()`. A fixed user seed alone does not establish cross-process order reproducibility unless the hash seed is also fixed. Use a deterministic digest of the question key. This matters for reproducibility of controls, not for the deterministic lexicographic main ranker.

Resume logic skips existing question keys and rewrites run manifests without verifying all old rows' configuration fingerprints. Add immutable configuration/input/model fingerprints and reject incompatible resumes. No mixed-configuration historical run is asserted here.

## 10. Minimal action plan

### Stage A: restore an auditable evidence bundle; no new model calls

Provide or locally reconstruct the nine held-out input files using recorded IDs and verify their recorded SHA-256 values. Restore the union corpora and the E1 subset inputs, or provide a deterministic local reconstruction command with hashes. Preserve original run directories. Add exact model/serving identifiers where historical records permit; do not invent missing historical provenance.

Re-run the existing scorers with strict question-key coverage checks. Rebuild the full paragraph-level identity audit and distinguish present-in-pool, selected, rendered and tokenized evidence. Correct reporting-only issues immediately: abstract percentages, separately executed k-sweep, resource N, marginal-cost reference, the fixed-k oracle label and 5.4% claim.

### Stage B: fix consequential implementation contracts before new comparisons

1. Unique passage IDs, immutable incumbent snapshots, no title-key reconstruction.
2. Passage-preserving union corpus and explicit sparse/dense fusion for open retrieval.
3. A declared reader admission policy: honestly preserve the evaluated weak policy or version and evaluate a stronger one.
4. Judge and human sheets built from exact reader-visible evidence, not dataset-wide title dictionaries.

Add mock regression tests for each failure before model inference. The current test suite should gain failures for title collisions, no-quote admission under a claimed quote-enforcing mode, beyond-truncation support, unsupported options/yes-no policy violations, fusion dropping all dense-only evidence unintentionally, and a mislabeled full-gold oracle.

### Stage C: conduct only the affected experiments

Re-score without inference wherever predictions and exact inputs suffice. For changed passage selection or changed prompts, generate genuinely new versioned outputs; do not relabel old outputs. Preserve a frozen backbone and trigger set when exact historical incumbent objects can be recovered. Otherwise rerun the backbone for affected evaluation scope and recompute its trigger set openly.

After these repairs, the most informative missing comparison is a conditional full-pool branch with the same intended reading contract, followed by the existing corrected P=20/P=50 open-retrieval experiment. Completing the corrected human audit is more important than adding a third model. No requirement for training a new model, many new datasets, or a large hyperparameter sweep follows from this audit.

## 11. Implication for the manuscript and TKDE framing

Retain the empirical question: can a bounded intervention over cached evidence recover abstentions without another retrieval call? Retain the multi-stage systems framing, historical result tables with accurate version labels, existing ablations and the token–latency trade-off.

Do not build the submission around universal retrieval failure claims, a guaranteed answer-recovery law, a full-gold oracle that was not run, or a mandatory quote check that was not enforced. The strongest defensible revised paper is a **stage-aware evidence-selection and conditional-computation study whose implemented constraints and evidence path are verifiable**.

The archive is enough to replace several speculative criticisms with concrete conclusions. It is not enough to certify every headline metric from raw gold or to claim that all apparent correctness and preservation guarantees hold at passage level. Targeted code/evaluation repairs, not more persuasive prose, are the necessary next step.

## Evidence files

- `audit_results.json`: main counts, integrity, repeated-run difference, weak-grounding probes.
- `audit_details.json`: included live raw-label rescoring, title and evaluator evidence checks, costs and profiling N.
- `audit_addendum.json`: oracle budget and recorded-input ablation comparison.
- `source_evidence.md`: original code paths, source line numbers and excerpts supporting the implementation findings.
- `MANUSCRIPT_CHANGE_MAP.md`: concrete edits and the conditions under which the historical numbers may be retained.
