# Answer-scoring alias audit (main answer-recovery and four-policy results)

**Report time:** 22 October 2026, about 18:00 KST. This audit read code and saved data only. Nothing was
launched, rescored, overwritten or edited. The common-reader study (CR-v1) was left untouched and was still running,
with execution c103_e1 in progress. DCR stays stopped.

## 1. Answer: actual scoring rules

| | HotpotQA | 2WikiMultihopQA | MuSiQue |
|---|---|---|---|
| Reference field(s) used | `answer` | `answer` | `answer` + `answer_aliases` |
| Aliases in the data actually read | none (no alias field) | none in the file; **no `answer_id`** | 415 of 1,500 questions have ≥1 alias |
| Official alias resource used | not applicable | **no** (`id_aliases.json` not loaded and not on the server) | not applicable; aliases are in the record |
| EM | max over references (one) | max over references (one) | max over answer and aliases |
| Token F1 | max over references (one) | max over references (one) | max over answer and aliases, **independently of EM** |
| Project normaliser (primary) | lowercase; drop *a/an/the*; every character outside `[a-z0-9\s]` → space (so punctuation and non-ASCII letters become spaces) | same | same |
| "Official" normaliser (secondary) | lowercase; delete ASCII punctuation; drop articles; F1 = 0 when either side is yes/no/noanswer and they differ | same rule set as HotpotQA, single reference | lowercase; delete ASCII punctuation; drop articles; no yes/no rule |
| NOT_FOUND | scores 0 | scores 0 | scores 0 |

**The scorer labelled "official" is an alternative normalisation, not the full official evaluation for every
dataset.** For 2WikiMultihopQA it omits the dataset's alias set. For HotpotQA and MuSiQue, it uses the same
reference sets as the official answer metrics: the single answer, and the answer plus its aliases. This was
checked against the data fields; the official scripts themselves were not run.

## 2. Sources, excerpts and provenance

**Scorer:** `RECOVER/RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py`, mirrored in the LER repo at
`anchored_cascade/tkde_validation/score_v2.py`.
- SHA-256 `7a539bdcea02a9c2f19a46b292e9c0e31ee52f174f2691249efee58205d811d9`.
- Server file last modified 2 October 02:35 UTC.
- One git version only: commit `700864f`, 2 October 02:44 UTC, whose blob has the same hash.

```python
# score_v2.py:58  (GoldV2.__init__, reads the frozen cohort JSONL directly)
self.refs[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
# score_v2.py:81-86  (GoldV2.score)
if pred is None or nf(pred): return 0.0, 0.0
if scorer == "project":
    return max(exact_match(pred, g) for g in self.refs[k]), max(token_f1(pred, g) for g in self.refs[k])
return max(float(off_norm(pred) == off_norm(g)) for g in self.refs[k]), max(off_f1(pred, g, k[0]) for g in self.refs[k])
# score_v2.py:39-46  off_norm / off_f1; the yes/no/noanswer rule applies only to ds in ("hotpotqa", "2wiki")
```

**Project metrics:** `RECOVER/cessa_phase1/evaluation/metrics_answer.py`, functions `normalize_answer`,
`exact_match` and `token_f1`.
- SHA-256 `5476d0717ac3209c2ce6826f682d0271cf5f0179b6b9b0c388d967dea8c70424`.
- Unchanged since 29 April, with one git version, commit `caac18f`.

**Callers (the same `GoldV2` for every policy within each experiment):**

| Experiment | Code location | How the scorer is used |
|---|---|---|
| Main answer recovery (AV2/AV3) | `score_v2.py` main, line 113 | One `GoldV2` per cohort, from the frozen cohort files |
| Main answer recovery (AV2/AV3) | `score_v2.py`, line 152 | BACKBONE, LER and POOL all scored by that object |
| Four-policy | `review_closure_v1/rc_common.py`, lines 35–37 | `gold()` returns `GoldV2` (SHA-256 `05b64330…`) |
| Four-policy | `review_closure_v1/analyze_four_policy.py`, line 93 | `G[c].score` with the project and official scorers for all four policies (SHA-256 `b467a10e…`) |
| FULL_V2 | `score_full_v2.py`, lines 43–53 | Same `GoldV2` |

The CR-v1 analysis (`analyze_common_reader.py`, line 189) also uses the same `GoldV2`.

**Version actually used.** The score outputs do not record a scorer hash, so provenance rests on the single
version and the timestamps:
- The main results were scored on 2 October from 08:23 UTC (cohort 101) to 21:32 UTC (cohorts 102 and 103). That is
  after the only version of `score_v2.py` existed, from 02:35 UTC.
- The four-policy analysis wrote `policy_scores.csv` on 19 October at 22:45 UTC. That is after the last changes to
  `rc_common.py` (05:33 UTC that day) and `analyze_four_policy.py` (05:59 UTC). The `rc_common.py` change only
  touched CSV writing.

**Data actually read:** the frozen cohort files `recover_untouched_test_v1/cohorts/seed10{1,2,3}/*_test500_seed*.jsonl`,
with hashes in `cohort_manifest.json`.

| Dataset | Top-level fields, excluding passages |
|---|---|
| HotpotQA | `answer`, `id`, `level`, `question`, `type` |
| 2WikiMultihopQA | `_id`, `answer`, `question`, `type` |
| MuSiQue | `answer`, `answer_aliases`, `answerable` (all True), `id`, `question` |

- The 2Wiki cohorts were drawn from `data/benchmarks/full_validation/2wiki_validation.jsonl` (SHA-256
  `7234ba68…`; the Hugging Face copy `xanhho/2WikiMultihopQA`, validation split, 12,576 rows). That file has no
  `answer_id` either.
- **Missing resources:**
  - `id_aliases.json`: a filesystem search of the server found no copy.
  - `answer_id`, the 2Wiki field that keys into it.
- No other project scorer uses 2Wiki aliases. Every historical scoring script builds references the same way
  (`answer` + `answer_aliases`), for example `manuscript_report.py:65` and `end_to_end.py:34`.

## 3. Same rules for every compared policy
**Yes.** Within each completed experiment, every policy is scored by one `GoldV2` object built from one set of
cohort files, with the same reference lists and normalisers. Policy-specific rescoring does not occur.

## 4. The manuscript's MuSiQue statement
- **Main text, Metrics section:** "using the highest score across reference aliases for MuSiQue". **Accurate:**
  MuSiQue EM and F1 each take their maximum over `answer` and `answer_aliases`.
- **Supplement, "Statistics and metric provenance":** "MuSiQue uses the best score over reference aliases".
  **Accurate.**
- **Incomplete:** neither sentence says that 2WikiMultihopQA is scored against its single `answer` field without
  its official aliases. The supplement's "Official identifies the alternative normalization" is correct, but
  readers may still assume full official 2Wiki evaluation.

## 5. Suggested clarifications (wording only; the author's call)
- **Main text, Metrics section,** replace the alias clause with: "For MuSiQue, EM and $F_1$ each take the highest
  value over the answer and its listed aliases. HotpotQA and 2WikiMultihopQA are scored against the single
  `answer` field. The 2WikiMultihopQA alias file is not used, because the dataset copy used here has no answer
  identifiers."
- **Supplement, Statistics and metric provenance:** after "MuSiQue uses the best score over reference aliases",
  add: "EM and $F_1$ are maximized separately. 2WikiMultihopQA answers are scored without the official alias set."
- **Supplement, the note that "Official" identifies the alternative normalization:** add: "It is not the complete
  official evaluation of every dataset; in particular, it omits the 2WikiMultihopQA aliases."

## 6. Is a separate CPU-only rescoring warranted?
**It is warranted as a labelled sensitivity analysis, but it is blocked** until the official 2WikiMultihopQA
release is supplied. That means the validation split with `answer_id`, plus `id_aliases.json`, joined to our
questions by `_id` and verified. The predictions themselves are all saved.

Adding aliases can only raise a prediction's score, because each score is a maximum over a larger set. Answers that
are identical across two policies cancel in a paired contrast. The worst-case effects below come from saved scores:
they count only the questions with an admitted, non-exact 2Wiki answer, where an alias could change the score.

| Comparison | Effect of adding 2Wiki aliases | Worst-case size | Warranted? |
|---|---|---|---|
| Main answer recovery: LER − RAG baseline | Can only **increase**. Baseline triggers abstain and score 0, and non-triggers are identical | Not needed for direction | Optional (magnitude only) |
| LER − whole-pool rereading (AV3) | Either sign | Cohorts 101/102/103: 9/20/24 triggers, ≤0.0060/0.0133/0.0160, against intervals ending at −0.0023/−0.0076/−0.0028 | **Yes**: could change significance |
| Four-policy: LER − Append two | Either sign | 27 questions, ≤0.006 aggregate | Robust (+0.0454) |
| Four-policy: LER − Append four | Either sign | 25 questions, ≤0.006 aggregate | **Yes**: the interval [+0.0028, +0.0148] is within reach |
| Four-policy: LER − Title only | Either sign | 26 questions, ≤0.006 aggregate | Robust (+0.0158) |
| 2Wiki per-dataset contrasts; bridge-comparison analyses; S17 exact-match penalties | Either sign; concentrated in 2Wiki | Larger relative effect | **Yes** |
| FULL_V2 comparisons with recent baselines (IRCoT, Search-o1, THOR) | Either sign | Not bounded here | Optional |
| CR-v1 (running) | Same scorer; frozen analysis unchanged | n/a | Only as a separate post hoc analysis after completion |

Per policy, the four-policy run has 31–43 non-exact admitted answers on 2Wiki triggers, and 350–362 across all
admitted 2Wiki answers.

**Recommendation:** keep every primary result as scored. Add the clarifications in section 5 now. If the official
2Wiki alias resource can be supplied, run one CPU-only rescoring of saved predictions as a sensitivity analysis,
with the project scorer and the alternative normaliser, for the "Yes" rows above. Report it separately and do not
replace any primary number.
