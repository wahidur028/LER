# Clue-guided selection: smoke test plan (written before running, 2026-11-27)

**Purpose:** before building anything, check two things:
1. whether the trained FLAN v3 model decomposes dev questions into reasoning steps;
2. whether the base FLAN-T5-large can read the first-stage passages (E0) and extract the right bridge clue.

This is a feasibility look only. It makes no accuracy claim and runs no reader (no Ollama calls).

**Data:** development only. No test-cohort question is used.
- **Source:** dev triggers in `LER/results/trigger_manifest_seed43_44.jsonl` (586 abstentions, dev300 seeds 43/44).
- **Pools and gold:** `RECOVER/data/benchmarks/full_validation/{ds}_validation.jsonl`, with gold groups from
  `score_v2.GoldV2`.
- **E0:** recomputed exactly as in LER-v2: the cross-encoder `bge-reranker-v2-m3-complete` over the whole pool, top 4
  by (−score, pool index).
- **Eligible questions:**
  - E0 misses at least 1 gold group, and the pool holds every gold group;
  - the question is not among the FLAN SU training or dev rows (checked by id and by question text).
- **Sample:** `random.Random(20261127)`, drawing 8 MuSiQue, 6 2Wiki and 6 HotpotQA questions (20 in all). Each
  eligible list is sorted by id first.

**Steps for each question:**
1. **Decompose with FLAN v3** (`models/recover_su_flan_t5_large_qwen30b_train1000_v3`, fp32, 4 beams,
   `max_new_tokens` 384).
   - Run both the training prompt (JSON object) and the old loader prompt (JSON array); record parse success for each.
   - The steps (hops) are the units with role relation_step or bridge_requirement. If there are none, the question
     itself is the only step.
2. **Extract clues with the base FLAN-T5-large** (`models/hf/google_flan_t5_large`, fp32, greedy decoding,
   `max_new_tokens` 24).
   - Run every (step, E0 passage) pair.
   - Two prompt variants are fixed now:
     - **V-A:** the step query only;
     - **V-B:** the main question as context, plus the step query.
   - "unanswerable" or an empty answer gives no clue.
   - Confidence = exp(mean token log-probability).
3. **Score the clues against gold** (gold is used only here):
   - **Gold bridge entities:**
     - MuSiQue: the answers of every decomposition step except the last;
     - 2Wiki: the entities in the evidence triples that are neither in the question nor the final answer;
     - HotpotQA: the titles of gold passages that do not appear in the question.
   - **Missing titles:** the titles of the gold passages missing from E0.
   - A clue matches a string if, after normalization, one contains the other and both are at least 3 characters.
4. **Ranking illustration** (20 questions are not evidence of anything). Compare the rank of the missing gold passages
   under two orders:
   - **LER:** `ler_select` (k = 2);
   - **clue order:** candidates whose title equals a clue first (directed link), then the best cross-encoder score
     over the queries `question + "Need: " + step + " Known: " + clue`. With no clues, use the LER order.

**Reported:**
- parse rates under both prompts;
- steps per question, compared with the gold step count (MuSiQue);
- for V-A and V-B:
  - clue rate;
  - bridge-hit rate;
  - missing-title hit rate;
  - wrong directed-link fires;
- whether FLAN v3 units name a gold bridge entity from memory (a hallucination or leak check);
- whether all gold groups are present at k = 2 (full support), for LER and for the clue order;
- timing per question.

**Reading the result (not a Go/No-Go; that is P1 on all dev triggers):**
- **Promising:** V-A or V-B hits a gold bridge or a missing title on at least half of the questions, with few wrong
  directed links.
- **Weak:** fewer than 1 in 4. Then zero-shot extraction is not enough, and a distilled clue model is needed.
