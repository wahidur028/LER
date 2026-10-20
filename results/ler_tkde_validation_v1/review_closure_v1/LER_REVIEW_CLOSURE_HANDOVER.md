# LER review closure: results and manuscript edits (handover for the revising agent)

8 October 2026. This report answers `LER_CLAUDE_REVIEW_CLOSURE.txt`.
- **What it is:** it is self-contained, and every number you need is written here. The attached package
  `LER_review_closure_v1_package.zip` holds the keyed CSV/JSON outputs, scripts, protocol and commands, so you
  can check any value.
- **Repository:** the GitHub repository has not been updated for this round. It will be updated after your
  feedback.
- **Inference:** one new GPU execution was run: the optional conditional top-8 control, authorized by the
  author and pre-registered before any code change. Everything else is offline reanalysis of saved records.

**Edit target:** your 8 October revision (`LER_manuscript.tex`, `LER_supplementary.tex`, `references.bib` from
`LER_revised_manuscript_Oct-8.zip`). Keep every rule of the earlier handover:
- no tie or equivalence wording;
- version labels unchanged;
- the THOR caveat kept;
- four decimals in tables, three in the abstract;
- open tasks kept out of the TeX.

---

## Part 1. Fixes to the 8 October revision

A line-by-line check of every number against the score files found **no wrong value, sign, interval or
contrast direction**. Both files compile with no undefined references. Apply these corrections.

1. **Decimals.**
   - In `tab:v2-admissions` (supplement), give trigger F1/EM with four decimals:
     - LER: 0.4081/0.3440, 0.4066/0.3485, 0.4358/0.3786;
     - whole pool: 0.4394/0.3675, 0.4376/0.3692, 0.4679/0.4143.
   - In `tab:v2-filter`, give P2 trigger F1 with four decimals:
     - LER: 0.3683, 0.3783, 0.3780;
     - whole pool: 0.4076, 0.3996, 0.4239.
2. **Historical dense-retriever disclosure** (missing). In the historical runs, the BGE-M3 dense model was
   loaded without its tokenizer, so its scores carried no information. The historical open-domain pools were
   therefore effectively BM25. In the historical closed pool, the cross-encoder ranked the whole pool.
   - **`tab:components`, dense-retrieval row:** add "historical runs: tokenizer missing, scores uninformative;
     the corrected open-domain run uses the official tokenizer".
   - **Supplement, historical open-domain protocol (S2) and historical text (S7):** add one sentence saying
     this.
   - **S12**, "BM25 and the archived combined retrieval setting have similar reported accuracy": delete it,
     or reword it so it does not imply a working dense retriever. Avoid "similar".
   - The corrected results do not depend on this model. Keep the disclosure in the supplement only.
3. **Practical-guidance sentence** (your edit M7), "When reconfiguration is allowed, uniform top-eight reading has
   higher recorded F1, fewer tokens and lower summed latency…": replace it using Part 2.2 and 2.3 below.
   - The point comparison holds only with the unconstrained reader.
   - The paired difference is not established.
   - A matched conditional control now favours LER.
4. **Serving variation sentence**, main text, "Repeated executions with identical first prompts produce
   different final answers on 6.6–9.3% of triggers…": begin it with "In an exploratory comparison of two
   executions, …".
5. **Historical pointers dropped from the main text.** Restore them where the page limit allows; each is one
   labelled sentence:
   - the historical four-arm result (conditioning given link +0.0048 [−0.0366, +0.0464]) in §VI-C;
   - a pointer to the historical judge audit (157/184, defective evidence input) in §VI-F;
   - a pointer to the historical open-domain study and its protocol defects in §VI-E;
   - the historical gains +0.104 / +0.123 / +0.126 (mean +0.1175) in §VI-B.
6. **Bibliography.** These fields could not be verified from the author's server, because the ACL Anthology was
   unreachable. The author will confirm them; until then, leave out any field you cannot verify yourself.
   - **THOR:** pages 20410–20437, DOI 10.18653/v1/2026.acl-long.935, address, month, url. Also "Ronald X. Xu"
     against "Ronald Xu".
   - **Search-o1:** pages 5420–5438, DOI 10.18653/v1/2025.emnlp-main.276, address.
   - **Ollama:** the edited entry.
7. **Minor.**
   - The `tab:ablation-hist` caption says "supplement S3" from inside the supplement; use
     `\ref{tab:ablfull-hist}`.
   - Search-o1 is cited twice in consecutive related-work sentences.
   - "gains are 0.035 and 0.053" in the abstract needs "+" signs.
   - Check three overfull tables on Overleaf: `tab:tax3-hist`, `tab:ablfull-hist`, `tab:v2-cost-totals`.

---

## Part 2. New evidence and the text it supports

### 2.1 Refusal provenance: resolved, stronger than your revised wording (edits M2, M6, S1, S7)
- **The replay.** The frozen backbone answer agent was replayed on the recorded model responses of all three
  cohorts.
  - The code hashes match the run manifests, and every prompt hash matched.
  - No network was used, and no unrecorded call occurred.
  - All **4,500 backbone answers reproduce exactly**.
- **The result.**
  - In **1,460 of the 1,462 triggers, every model reply was exactly `NOT_FOUND`.**
  - In the other 2, the first reply was a bare parenthetical date range (for example "(980–1037)"). The
    answer canonicalizer emptied it to NOT_FOUND, and the retry then replied NOT_FOUND.
  - The operational detector agrees on all 1,462.
- **Edit.** Replace "the detector … does not establish that every sentinel originated as a model refusal" (and the
  similar S1/S7 wording) with:
  > Replaying the frozen reader on the recorded responses reproduces all 4,500 backbone answers; in 1,460 of
  > the 1,462 triggers every model reply was exactly NOT_FOUND, and in the remaining two the first reply (a
  > bare date range) was emptied by the answer canonicalizer before the retry returned NOT_FOUND.
- Keep the detector definition as the operational rule.

### 2.2 Uniform top-8 versus LER, paired (300-question context set): narrowed
- **The paired difference** (LER k=2 on the unconstrained top-4 backbone, minus uniform top-8 with the
  unconstrained reader, end-to-end macro F1, 20,000 replicates, seed 20261002): **−0.0098 [−0.0433, +0.0233]**.
  - Official scorer: −0.0090 [−0.0418, +0.0235]. EM: −0.0100 [−0.0433, +0.0233].
  - Per dataset, all three intervals include zero:
    - HotpotQA −0.0229 [−0.0688, +0.0198];
    - 2Wiki +0.0063 [−0.0353, +0.0500];
    - MuSiQue −0.0129 [−0.0927, +0.0670].
  - These intervals cover question sampling only. The two policies ran in separate executions.
- **Committed answers.** Uniform top-8 re-answers every question. On the 208 questions the top-4 backbone had
  already answered, it changes 28 answers:
  - better: 5 non-exact→exact, 4 F1 up;
  - worse: 1 exact→non-exact, 1 F1 down, 6 now abstain;
  - neutral: 10 changed with the same F1, 1 only stylistic.

  LER keeps all 208 by construction.
- **Abstention triggers (92).** LER: 28 exact, 4 partial, 3 zero, 57 abstained. Uniform top-8 on the same keys:
  28 / 4 / 5 / 55.
- **Totals (descriptive, single run).** Tokens 768,138 (LER) and 721,938 (top-8). Summed latency 2,504.1 s and
  1,753.4 s.
- **Optional offline composition** (supplement only, labelled). Top-4 commitments plus the saved top-8 answers on
  the 92 triggers scores 0.6124; LER minus it is −0.0006 [−0.0312, +0.0299].
  - Its recomposed cost is 862,881 tokens; the identical rankings are reused, so no cross-encoder work is
    charged.
  - It uses a different reader on the triggers, so it is not a matched comparison.

### 2.3 New supplementary execution: the conditional top-8 control (pre-registered; review section 6)
- **Design** (protocol written before any code change; sha256 `339d260b…`).
  - **Questions:** the 473 cohort-1 triggers, which are already exposed. This is a supplementary execution,
    not a new held-out test.
  - **Execution:** one execution, arms interleaved with a rotating order.
  - **Reader:** the same GroundedReader for every arm: P1 admission, 1,800-character clip, one retry, pinned
    Gemma, greedy.
  - **Arms:**
    - A = LER k=2;
    - B = question-only order, append 2;
    - C = question-only order, append the next 4 (8 passages in total).
  - **Commitments:** non-trigger answers are kept in every arm.
- **Health.** 473 of 473 triggers completed, 2,362 reader requests (under the 2,838 cap), 0 errors, all
  finished normally.

| Arm | End-to-end macro F1 | Trigger macro F1 | Exact / partial / zero / abstained (473) | Reader tokens per trigger | Generation calls | Cross-encoder pairs |
|---|---|---|---|---|---|---|
| A: LER (k = 2) | 0.6249 | 0.4184 | 153 / 31 / 19 / 270 | 2,792 | 769 | 5,276 |
| B: question-only, append 2 | 0.5796 | 0.2597 | 94 / 16 / 18 / 345 | 3,046 | 824 | 0 (reused) |
| C: question-only, append 4 (8 total) | 0.6103 | 0.3754 | 137 / 21 / 26 / 289 | 3,293 | 769 | 0 (reused) |

- **Primary (pre-registered).** A minus C, end-to-end macro F1: **+0.0145 [+0.0042, +0.0250]**. Official scorer
  +0.0145 [+0.0042, +0.0251]; EM +0.0107 [+0.0007, +0.0207].
- **Secondary.**
  - A minus B, end to end: +0.0453 [+0.0338, +0.0572].
  - Trigger macro F1: A minus C +0.0430 [+0.0026, +0.0832]; A minus B +0.1587 [+0.1172, +0.2017];
    C minus B +0.1157 [+0.0725, +0.1596].
  - **Per dataset, A minus C, end to end** (exploratory):
    - HotpotQA +0.0033 [−0.0084, +0.0153] (61 triggers);
    - 2Wiki +0.0212 [+0.0022, +0.0404] (168);
    - MuSiQue +0.0191 [−0.0028, +0.0412] (244).
- **Resources.** Repair-only totals: tokens A 1,320,748, B 1,440,676, C 1,557,592; summed request latency 4,578 s,
  4,925 s, 4,834 s. A also spends 5,276 cross-encoder pairs on its conditioned ranking.
- **Claims allowed.**
  - "In a supplementary execution on the 473 cohort-1 triggers, LER was more accurate than appending the next
    four passages of the cached question-only ranking under the same reader and commitments (+0.0145
    [+0.0042, +0.0250] end-to-end macro F1), while using fewer reader tokens (2,792 versus 3,293 per trigger),
    the same number of generation calls, and additional cross-encoder work."
  - "The equal-budget question-only control is lower still (+0.0453 [+0.0338, +0.0572] for LER)."
- **Claims not allowed.**
  - Optimality.
  - Superiority over whole-pool re-reading, which remains more accurate.
  - A per-dataset generalization: only 2Wiki's interval excludes zero.
  - Calling it a held-out confirmation.
  - Comparing these answers with answers from other executions.
- **Where it goes.**
  - **Main text:** one paragraph in §VI-G ("What it costs, and the context ceiling"), next to the uniform
    top-8 discussion, and one clause in §VII-F (practical guidance).
  - **Supplement:** a new subsection, "Conditional expansion control (supplementary execution)", with the
    table above, the per-dataset contrasts and the protocol summary.
- **Practical guidance (replaces your M7 sentence).** For example:
  > Uniform top-eight reading with an unconstrained reader recorded a higher point estimate and fewer tokens on
  > a separate 300-question set, but the paired difference is not established (−0.0098 [−0.0433, +0.0233]) and
  > it re-answers already committed questions (28 of 208 changed). When the backbone's committed answers are
  > kept and the same reader is used, LER is more accurate than simply appending the next four question-ranked
  > passages, at fewer reader tokens. Whole-pool re-reading remains the higher-accuracy repair.

### 2.4 Mechanism by dataset: intervals for your new `tab:factorial-dataset` (exploratory)
- **Reproduction.** The raw keyed ablation records reproduce your aggregate decomposition exactly. Your
  reconstruction script also reproduces, with PASS and identical outputs.
- **Edit.** Add these paired within-dataset intervals (20,000 replicates, seed 20261002), with the caption
  "exploratory; no multiplicity correction".

| Contrast (trigger F1) | HotpotQA (61) | 2Wiki (168) | MuSiQue (244) | Macro |
|---|---|---|---|---|
| Link alone | +0.0511 [−0.0194, +0.1276] | +0.2096 [+0.1450, +0.2763] | +0.0376 [0.0000, +0.0765] | +0.0994 [+0.0648, +0.1346] |
| Conditioning alone | +0.1256 [+0.0164, +0.2370] | +0.0973 [+0.0259, +0.1691] | +0.0126 [−0.0271, +0.0531] | +0.0785 [+0.0330, +0.1252] |
| Conditioning given link | +0.0931 [+0.0147, +0.1778] | −0.0060 [−0.0387, +0.0268] | +0.0334 [−0.0075, +0.0749] | +0.0402 [+0.0086, +0.0741] |
| Link given conditioning | +0.0186 [−0.0410, +0.0820] | +0.1063 [+0.0527, +0.1628] | +0.0584 [+0.0215, +0.0978] | +0.0611 [+0.0311, +0.0918] |
| Both | +0.1442 [+0.0513, +0.2432] | +0.2036 [+0.1360, +0.2742] | +0.0710 [+0.0255, +0.1182] | +0.1396 [+0.0974, +0.1828] |

- **Optional text.**
  - **Title links** (descriptive). Discarded candidates with 0 / 1 / 2 / >2 title links per trigger:
    - HotpotQA 45 / 13 / 3 / 0;
    - 2Wiki 56 / 78 / 30 / 4;
    - MuSiQue 112 / 69 / 28 / 35.
  - **Linked candidates that are gold:** HotpotQA 11 of 19, 2Wiki 126 of 150, MuSiQue 65 of 291. The link
    signal is mostly gold on 2Wiki and mostly not on MuSiQue.
  - **Missing gold added** (any / all missing groups, 334 class-B triggers):
    - LER 227 / 190;
    - question-only + link 221 / 183;
    - conditioned without link 195 / 152;
    - question-only 161 / 111.
  - **Different selections:** LER selects a different pair than question-only + link on 339 of 473 triggers,
    and than conditioned-without-link on 138.
- **Do not** turn the per-dataset signs into a mechanism claim. The 2Wiki interaction interval excludes zero
  (−0.1033 [−0.1789, −0.0289]); the macro interaction does not (−0.0383 [−0.0815, +0.0058]).

### 2.5 Cost and probe accounting: resolved (closes the AV6 probe item)
- **Request checks.** Every request id is unique and resolves. Each is charged exactly once, to its own question
  and role. No token count is missing.
- **Published costs.** All 9 per-arm cost blocks (3 cohorts × backbone, LER, whole pool) and both policy totals
  reproduce exactly. Summed latency is request time plus cross-encoder time.
- **Probes.** 85 duplicate-prompt probe requests were executed (27/29/29). 84 repeat an earlier non-probe prompt,
  which is the published "84 matched" comparison. The 85th is a probe retry whose prompt differed after a
  different first reply. Probes are excluded from every policy total.
- **Supplement text** (S10/S14): one sentence stating this.

### 2.6 Diagnostic tie rule: resolved (your edit S3)
- Among 1,056 diagnostic-eligible triggers there are 0 exact score ties and 0 selection changes. The published
  counts reproduce.
- **Edit:** add "the rule difference has no numerical effect".

### 2.7 Normalization edge cases: resolved (closes the AV6 normalization item)
- **Inventory.** Project and official scores disagree on 449 of 13,500 main-evaluation predictions (3 cohorts ×
  backbone, LER, whole pool), all explained:
  - intra-word punctuation, 319 (for example "U.S.", "1990-91"): the project scorer splits on it, the official
    scorer joins;
  - non-ASCII characters, 130: the project scorer drops them, the official scorer keeps them.
- No yes/no-rule case occurs, and nothing is rescored.
- **Official-scorer LER gains:** +0.1110, +0.1244, +0.1319 (project +0.1121, +0.1253, +0.1330).
- **Supplement:** one sentence in the statistics section.

### 2.8 Artifact manifest and run environment: resolved except two gaps (closes the AV6 manifest item)
- **Runs.** 40 executed runs. Every recorded input hash matches the files.
- **Code.** Every FULL_V2 arms run's recorded code is committed in the repository. The only later change is the
  added review arm.
- **Models.** Two model digests: Gemma `c6eb396d…` (8.0B, Q4_K_M, GGUF) and Qwen3 `ad815644…` (30.5B, Q4_K_M).
- **Settings (archived).** Every reader request recorded temperature 0, top_p 1, top_k 1, seed 42, num_ctx 32,768.
  The thinking mode was the server default, except Search-o1 (off).
- **Serving.** One serving process (Ollama 0.34.2, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_KEEP_ALIVE=-1`) started
  2026-09-22, before the campaign, and served every run.
- **Unresolved:**
  - the code identity of one early diagnostic (the AV1 E0 check), whose `v2_common.py` version was not
    preserved;
  - the GPU model and driver and the library versions, which were not archived by the runs. Today's values are
    A100-SXM4-40GB, driver 575.57.08 / CUDA 12.9, torch 2.5.1 (CUDA 12.4), transformers 5.7.0. Label them
    "current environment", not archived.
- **Supplement S1.1:** state the archived fields, and give the current fields with that label.

---

## Part 3. Deliverables
1. The revised `LER_manuscript.tex`, `LER_supplementary.tex` and `references.bib`, compiling cleanly.
2. A change log keyed to this report (for example "Part 1 item 2" or "2.3 practical guidance").
3. A list of anything you could not apply or that conflicts with the draft.
4. The open items kept outside the TeX:
   - the bibliography fields to verify;
   - the two unresolved provenance gaps of 2.8.

Do not commit to the repository. The author will update it after reviewing your revision.
