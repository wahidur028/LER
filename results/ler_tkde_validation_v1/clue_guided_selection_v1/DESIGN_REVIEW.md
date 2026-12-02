# Clue-guided second-stage selection for LER: design review (2026-11-27)

Status: **proposal only.** Nothing was trained, run or changed. All numbers below are read from saved files.

## 0. Verdict

The idea is **viable only in a modified form**:

1. **The FLAN checkpoint cannot do passage-conditioned clue extraction as it is.**
   - It was trained on the question alone and never saw a passage.
   - Its useful output is a question decomposition: anchors, relation steps and bridge requirements.
   - The step "read E0 and find the bridge entity" needs either the base FLAN-T5 used zero-shot or a new, small
     distilled model.
2. **The headroom is small and known.**
   - On cohort 101, a gold-oracle k=2 selector gains +0.023 end-to-end F1 over LER.
   - Fixed k=4 already gains +0.012 for one changed parameter.
   - About half of the remaining failures are on the reader side, which no selector can fix.
3. **"Stop at 1 passage" is contradicted by two experiments on our own pipeline.**
   - k=1 scores −0.096 trigger F1.
   - The requirement-counting adaptive-k rule scores −0.081.
   - Dynamic k should range over {2, 3, 4}, with k=1 only as a pre-specified secondary arm.
   - **The competitor to beat is fixed k=4, not only k=2.**
4. **The selection misses are where this idea can help.** Its clue-directed part targets them exactly:
   - in 137 cases, an undirected title link promotes a wrong passage;
   - in 175 cases, an unlinked distractor outscores the gold passage;
   - 296 of the 329 misses are in MuSiQue.

Recommendation: run the cheap offline selection gate (P1, no reader, about 1 GPU hour) before any reader experiment.

## 1. Server and artifact check (verified 2026-11-27)

| Item | Finding |
|---|---|
| Checkpoint | `RECOVER/models/recover_su_flan_t5_large_qwen30b_train1000_v3/`. The directory is 21 GB (it includes checkpoint-676 and checkpoint-845). The final `model.safetensors` is 3.13 GB, fp32. The best checkpoint is checkpoint-845, which is the final one (eval loss 0.2033). |
| Second copy | `RECOVER/reports/RECOVER_EXACT_REPRO_20260818_075224/03_MODELS/…` |
| Base model | `RECOVER/models/hf/google_flan_t5_large` (3.0 GB). Needed for the zero-shot clue step (§2.4). |
| Architecture | `T5ForConditionalGeneration`, FLAN-T5-large (24+24 layers, d_model 1024, about 780 M parameters), `n_positions` 512 |
| Training | 5 epochs, lr 2e-5, effective batch 16, max input 512 tokens, max target 384 tokens, 31 min |
| Training data | `data/learned_su/teacher_audit/qwen3_30b_train1000_v3_split/all_{train,dev}_su.jsonl`: 2,696 training rows (2Wiki 900, HotpotQA 898, MuSiQue 898) and 300 dev rows. Labels come from the qwen3:30b teacher. Overlap with the 4,500 test questions is 0 (recorded in the provenance check). |
| **Input** | One fixed instruction, then `Question: {q}` and `JSON object:`. **All 2,996 rows are question only; no passage text appears.** |
| **Output** | `{"support_units":[{"role","query","text"}, …]}` with 2–6 units per question, mostly 3. Training role counts: anchor 2,848; relation_step 2,076; bridge_requirement 1,196; comparison_attribute 782; comparison_target 691; answer_type 206; constraint 39. |
| Loader | `cessa_phase1/retrieval/learned_support_unit_extractor.py` (`make_input` at line 32, `LearnedSupportUnitExtractor` at line 131; 4 beams, `max_new_tokens` 384, JSON repair fallback) |
| **Train/serve mismatch (new)** | All 13 saved copies of the loader ask for "Output ONLY a valid JSON array … JSON array:". The v3 model was trained on "one valid JSON object … top-level key support_units … JSON object:". The parser accepts both. The historical RECOVER run had SU parse failures on 15 of 94 triggers, and this mismatch may have contributed; that is not measured. Any reuse must use the training prompt (check P0-a). |
| Current use | Not used in LER-v2. LER uses the heuristic extractor and needs only public models. |
| GPU | A100 40 GB, 8.3 GB in use (Ollama). FLAN-T5-large fits (about 1.6 GB in bf16). |

## 2. Feasibility and bottlenecks

### 2.1 What the baseline does (`tkde_validation/v2_common.py`)
- **Query:** `ler_query` = the question + `"Already known: "` + `title: text[:220]` for each E0 passage.
- **Candidates:** pool passages not in E0, by passage id (about 11 per trigger).
- **Order:** by `(linked first, −CE score, pool index)`. Here `linked` means the candidate's title appears anywhere in
  the E0 text. The link is **undirected**: any title that E0 mentions counts, whether or not it is the entity the
  question needs next.
- **Cost:** k = 2, about 11 cross-encoder pairs, about 0.17 s.

### 2.2 Headroom (cohort 101, v2 pipeline, 473 triggers; `FULL_V2/RESULTS_SUMMARY.md`)
| Arm | Trigger F1 | End-to-end F1 | Zero-F1 rate | Latency |
|---|---|---|---|---|
| Oracle: gold-first k=2 (diagnostic) | 0.4711 | 0.6455 | 0.088 | 9.6 s |
| LER k=4 | 0.4453 | 0.6346 | 0.075 | 9.8 s |
| LER k=3 | 0.4274 | 0.6282 | 0.070 | 9.8 s |
| **LER k=2 (current)** | **0.4147** | **0.6224** | 0.077 | 9.8 s |
| Adaptive k (requirement counting, 1..4) | 0.3339 | 0.5952 | 0.099 | 10.1 s |
| LER k=1 | 0.3186 | 0.5930 | 0.108 | 10.1 s |

These scores use the original scoring. What follows from them:
- **Ceiling for a perfect 2-passage selector:** +0.056 trigger F1, or +0.023 end-to-end F1.
- **Extra passages are cheap in time:** k=4 has the same latency as k=2, because prefill is fast. They cost reader
  tokens (at most about 450 input tokens each at the 1,800-character clip).
- **No increase in errors:** k=4 does not raise the zero-F1 rate.
- **The same holds on answered questions:** CAO-v1 found that 2 added passages do not harm them (fresh Top-4 − U2 =
  +0.0007).
- **Consequence:** dynamic k buys reader tokens, not latency or accuracy, in the downward direction.

### 2.3 Where the current selector fails (`residual_abstention_nov06/FINDINGS.md`, 1,462 triggers)
Of 804 unanswered triggers:
- **404 are evidence failures:** 329 selection misses, 58 budget failures (more than 2 passages missing; all MuSiQue),
  17 display clipping.
- **400 have the support visible** but the reader still does not answer.

Among the 329 selection misses:
- 372 of the 389 missed gold passages are unlinked;
- 137 cases lose a slot to a linked passage that is not supporting;
- 175 cases lose to an unlinked distractor with a higher score;
- the best-ranked missed passage ranks 3rd in 68 cases, 4th–6th in 112 and 7th or lower in 149.

Reading the whole pool answers only 116 of the 387 budget and selection cases. **So the realistic gain of any
selector is about 100–150 extra answered questions out of 4,500, mostly MuSiQue.**

### 2.4 Transfer of the checkpoint, and the mechanism I propose (CG-LER)
1. **Decompose (FLAN v3, unchanged, question only).**
   - Output: units U. Use the relation_step and bridge_requirement units as the hop list R.
   - Use the training prompt, greedy decoding, bf16.
   - Because it reads only the question, it can run **in parallel with the first Top-4 read**, so it adds about 0 s
     of wall time.
   - If parsing fails, fall back to LER (log the fallback rate).
2. **Extract clues from E0 (needs adaptation).** For each hop r and each E0 passage p, the **base** FLAN-T5-large
   answers zero-shot: `"Answer from the passage, or say unanswerable. Question: {q} Sub-question: {r.query} Passage: {p}"`.
   - Each answer is a bridge value b, with confidence c = exp(mean token log-probability).
   - Keep b if b ≠ unanswerable and c ≥ θ_c.
   - If zero-shot is weak at P1, fall back to a small distilled model. Training data: (question, passage) →
     (bridge entity, next-hop query), labelled by a teacher on the training split. This is about 30 min of
     training, plus teacher hours.
3. **Score each candidate d:**
   - S(d) = β₁·z(s_LER) + β₂·z(s_clue) + β₃·ℓ_dir + β₄·ℓ_undir + β₀.
   - s_clue(d) = max over unresolved r of CE(`q` + `Need: r.query` + `Known: b`, d).
   - ℓ_dir = 1 if the title of d matches an extracted bridge value. This is a **directed** link, aimed at the 137
     wrong-link cases.
   - The 5 parameters β are fitted by logistic regression on dev-split gold labels.
   - p(d) = σ(S(d)) is then a calibrated probability that d is a missing supporting passage. Check calibration with
     ECE on held-out dev.

### 2.5 Dynamic k: options
Sort the candidates so that p₍₁₎ ≥ p₍₂₎ ≥ …. Bounds: k_min = 2 (k_min = 1 only in a secondary arm) and k_max = 4.

- **M1. Bayes threshold (recommended).**
  - Adding d has expected benefit p(d)·g and cost c (tokens, plus distractor risk).
  - Add d if p(d) ≥ τ = c/g, so k = clamp(#{d : p(d) ≥ τ}, k_min, k_max).
  - τ is chosen on dev, either by maximizing F1 − λ·tokens or by M2.
- **M2. Conformal risk control for the miss rate (sets τ in M1 with a guarantee).**
  - Loss: L_i(τ) = 1[some gold group available within the top k_max is still missing].
  - L_i is non-increasing as τ falls.
  - Choose τ̂ = max{τ : (n·R̂ₙ(τ) + 1)/(n + 1) ≤ α}. Then E[L_test] ≤ α when dev and test are exchangeable
    (Angelopoulos et al., 2022).
  - The guarantee covers selection misses, not answer accuracy.
- **M3. Score-gap elbow (calibration-free control).**
  - k* = argmax over j ∈ [k_min, k_max] of (p₍ⱼ₎ − p₍ⱼ₊₁₎).
  - It is cheap and has no guarantee. It is unstable when scores are flat, which is common in MuSiQue pools.
- **M4. Iterative clue completeness (exploratory only).**
  - Add the best passage for the first unresolved hop, then re-extract clues.
  - Stop when the last hop yields an answer of the expected answer_type with c ≥ θ_c.
  - It costs one extraction round per hop.
  - Its word-overlap ancestor (the adaptive-k row in §2.2) chose k = 1 on most triggers, because E0 was retrieved for
    the question and so always contains the question's words. A completeness check must therefore read passages,
    never count word overlap.

**Latency vs recall.**
- **Added wall time per trigger:**
  - decomposition: about 0 s if overlapped with the first read;
  - clue extraction: about 8 short batched generations, about 0.1–0.3 s;
  - additional cross-encoder pairs: about 22, about 0.3 s;
  - total: below 1 s against a 9.8 s trigger (all estimates; measure in P0).
- **Recall vs average k:** sweep τ on dev and compare the (average k, miss rate) curve with the fixed-k points k = 1..4.
  The method is worth adopting only if its curve lies **below** the fixed-k line.

## 3. Controlled experiment plan

### 3.1 Phases (each gate must pass before the next GPU spend)
| Phase | Data | What runs | GPU | Gate |
|---|---|---|---|---|
| P0 preflight | dev | Parse and latency smoke test; overlap check (below) | minutes | G0 |
| P1 offline selection | dev triggers (seeds 42/43/44: 302 + 280 + 306 = 888) | FLAN + cross-encoder only; **no reader**; gold labels used only for scoring | about 1 h | **G1 (main kill switch)** |
| P2 dev reader | dev seed 42 triggers | 6 arms × 302 triggers | about 5 h | Fit β, θ_c, τ; then **freeze the protocol (sha)** |
| P3 test | the 1,462 AV2_AV3 triggers (473/496/493) with saved E0; non-triggers keep their saved answers | 6 arms, interleaved per question in one session | about 24 h | Go / No-Go |

P0 checks:
- **(a)** Parse success on dev triggers with the training prompt and with the old array prompt.
- **(b)** Rate of non-null bridge values from E0.
- **(c)** p95 added wall time.
- **(d)** Overlap of the dev300 seeds with the 300 SU dev rows and the 2,696 training rows. If there is overlap, the
  calibration set must exclude those questions.
- **(e)** Selections are identical when 50 triggers are rerun.

### 3.2 Arms (2 × 2 factorial + strong control + ceiling)
| Arm | Scorer | k policy | Question it answers |
|---|---|---|---|
| A0 | LER | fixed 2 | Reference, rerun in the same session |
| A1 | LER | fixed 4 | Strong, simple competitor |
| A2 | CG-LER | fixed 2 | Does the clue signal improve ranking? |
| A3 | CG-LER | dynamic (M1/M2), k ∈ [2, 4] | **The proposal** |
| A4 | LER (calibrated) | dynamic, same rule | Does the stopping rule alone explain any gain? |
| A5 | Gold-first k=2 | fixed 2 | Ceiling (diagnostic; reads gold) |

There are two more controls:
- **Secondary arm (pre-specified):** A3 with k_min = 1.
- **P1 only:** the LER query with the full E0 text instead of 220 characters. This tests whether any gain is simply
  more query context.

Reader conditions:
- The same GroundedReader as the main pipeline, with P1 admission and retry.
- gemma4 digest c6eb396d; temperature 0, top-k 1, seed 42.
- Alias-inclusive scoring.

### 3.3 Metrics
- **Selection, per trigger:**
  - **full-support rate**: every gold group is in E0 ∪ added, among triggers whose pool contains all gold;
  - recall of the gold groups missing from E0;
  - precision of the added passages;
  - Recall@1..4 and MRR of the first missing gold passage;
  - wasted-slot rate;
  - average k and its distribution;
  - ECE of p(d).
- **Answers:**
  - trigger F1 and EM;
  - **end-to-end macro F1 and EM** (9 strata);
  - coverage;
  - zero-F1 rate among admitted answers;
  - error-penalty utility at c ∈ {0.5, 1, 2};
  - everything broken down by dataset and by hop count (MuSiQue 2/3/4).
- **Cost:**
  - reader input and output tokens;
  - generation calls;
  - selection latency (FLAN and cross-encoder separately);
  - total wall time per trigger;
  - peak GPU memory;
  - fallback rate.
- **Statistics:**
  - paired stratified bootstrap with 20,000 replicates, seed 20261002, 9 strata;
  - 3 primary contrasts (A3 − A0, A3 − A1, A2 − A0), each at the Bonferroni level of 98.33%.
  - Expected precision: the variance of the v2 k-ablation gives a half-width of about ±0.006 end-to-end F1 on 1,462
    triggers, which is about 90% power for a true +0.010.

### 3.4 Go / No-Go
**G1 (P1, offline, dev).** These are required before any reader run; otherwise **NO-GO**, with no reader GPU spent.
- At k=2, A2's full-support rate is at least A0 + 3.0 points, and the 95% interval excludes 0.
- The (average k, miss) curve of A3 lies below the fixed-k line.
- The gain does not disappear in the full-E0-text control.

**Change request (P3, test, pre-registered). GO only if all of the following hold:**
1. **Primary.** A3 − A0 end-to-end macro F1 ≥ +0.010, and the lower bound of the 98.33% interval is above 0.
2. **Against k=4.** The lower bound of the 98.33% interval for A3 − A1 is above −0.005, **and** A3 adds on average
   ≤ 3.0 passages (at least 25% fewer than k=4). A3 being better than A1 also counts.
3. **Mechanism.** The test interval for A2 − A0 full-support rate excludes 0, and A3 ≥ A4.
4. **Safety.**
   - The zero-F1 rate among admitted answers is at most 1.0 point above A0.
   - Utility at c = 1 is not significantly worse.
   - Non-trigger answers are unchanged (true by construction).
5. **Robustness.** The point estimate is ≥ 0 in every dataset, and no dataset interval lies wholly below 0.
6. **Engineering.**
   - Fallback rate ≤ 5%.
   - Mean added wall time ≤ 1.0 s per trigger.
   - Fits the GPU next to Ollama.
   - Selections are deterministic.

**Other outcomes:**
- **k=4 wins and CG-LER fails criterion 2:** no CR for CG-LER. Raise a separate k decision instead. That decision must
  respect the earlier pre-registration history: k=4 was seen on held-out data and was not promoted.
- **Any other failure:** NO-GO. Report it as a negative result.

## 4. Risks
- Zero-shot clue extraction may be weak; P1 measures this cheaply.
- The parse-failure history may repeat; fix the prompt mismatch first.
- Calibration may not transfer from dev seeds to test cohorts; M2's guarantee assumes exchangeability.
- MuSiQue 3- and 4-hop questions may still exceed k_max = 4.
- About half of the residual failures are reader failures, which this method does not touch.
