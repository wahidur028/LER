# Policy inference tool

`ler_infer.py` runs one question, a handful of questions, or your own question through six evidence policies and
prints their answers side by side, with cost.

## The six policies

All six rank the question's passage pool with the same cross-encoder (bge-reranker-v2-m3) and use the same model
(gemma4, digest checked; temperature 0, top-p 1, top-k 1, seed 42, 32,768-token context).

| Policy | What the reader sees | Reader |
|---|---|---|
| `FIRST_TOP4` | top-4 passages (this is the published first pass) | first-pass reader |
| `FIRST_TOP6` | top-6 passages | first-pass reader |
| `FIRST_TOP8` | top-8 passages | first-pass reader |
| `FIRST_POOL` | every passage in the pool (2Wiki 10; HotpotQA 10, a few smaller; MuSiQue 17–20, almost always 20) | first-pass reader |
| `LER_ADD2` | top-4; only if that answer is `NOT_FOUND`: top-4 + 2 passages chosen by LER | first-pass reader, then repair reader |
| `LER_ADD4` | as `LER_ADD2`, with 4 passages added | first-pass reader, then repair reader |

* The `FIRST_*` policies answer in one pass with no repair.
* The first-pass reader normally shows at most 8 passages. The cap is lifted for `FIRST_POOL` only, so it really reads
  the whole pool.
* The LER policies are the published system. When the first pass answers, LER does nothing and keeps that answer.
  `--force-repair` also runs the LER repair in that case. The forced result is printed for inspection only; it never
  changes the policy's answer or cost.
* The first-pass reader sometimes answers without calling the model (a rule picks a candidate span directly; 108 of
  4,500 questions in the published run). Such rows show 0 tokens and 0 calls.

## Browser interface

```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/policy_inference_nov24
setsid nohup /home/jovyan/anaconda3/envs/care/bin/python -I ui_server.py --port 7860 > ui_server.log 2>&1 < /dev/null &
```

1. Open http://localhost:7860. VS Code forwards the port automatically; if it does not, add port 7860 in the PORTS tab.
2. Wait until the badge at the top says **Ready** (about 30 seconds while the models load).
3. Choose a cohort and dataset, then pick a question. You can filter by words or ID, show only questions where the
   published first pass said NOT_FOUND, or press **Random question**.
4. Tick the passage settings you want and press **Run**.

The results table shows, for each setting:
* the number of passages read;
* the answer;
* the correct answer, with Correct / Partly correct / Wrong / Abstained;
* F1;
* the response time (elapsed seconds for that setting on its own; for LER this includes its top-4 first pass);
* model time, tokens and model calls.

Click a row to see the passages it read; LER's added passages are tagged.

When LER rereads, a card **LER: augmented query and title priority map** shows two things:
* **The augmented query:** the exact text LER scores the remaining passages against. It is the question plus
  "Already known:" and the title and first 220 characters of each top-4 passage.
* **The title priority map:** every passage outside the top 4, in LER's order. For each passage it shows whether it is
  linked (its title appears in the top-4 text), which top-4 passage mentions it, its LER score, and its original rank.
  Lines mark the cut-offs for LER +2 and LER +4. The ranked passage pool is listed below the
table, with the dataset's supporting passages marked for reference.

Practical notes:
* The server runs one question at a time and listens on this machine only (127.0.0.1).
* Every question run from the page is logged to `runs/ui_<UTC time>/`, in the same format as the command-line tool, so
  `verify_against_saved.py` works on it.
* Python standard library only; nothing was installed into the experiment environment.
* To stop the server: `pkill -f "ui_server.py --port 7860"`.

## Running it from the command line

```bash
cd /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/policy_inference_nov24
PY=/home/jovyan/anaconda3/envs/care/bin/python

# specific questions from a test cohort (101, 102 or 103)
$PY -I ler_infer.py --cohort 101 --dataset hotpotqa --id 5a71148b5542994082a3e567

# random questions; --abstentions-only draws questions on which the published first pass said NOT_FOUND,
# which are the cases where LER does something
$PY -I ler_infer.py --cohort 101 --sample 5 --abstentions-only --seed 1
$PY -I ler_infer.py --cohort 102 --sample 5 --dataset musique

# your own question and passages (format: examples/custom_example.json; "answers" is optional, used for scoring)
$PY -I ler_infer.py --custom examples/custom_example.json

# options: --policies FIRST_TOP4,LER_ADD2 (a subset)   --force-repair   --out <new folder>
```

Requirements:
* The Ollama server must be running with `gemma4:latest`. The tool refuses a different model build.
* Nothing else should be using the server: it serves one request at a time.

Time is about 1 minute of model time per question with all six policies. It is less when the first pass answers,
because both LER policies then reuse the top-4 first pass.

## Output

* **Console:** for each question, a table of the passages read, the answer, EM and F1 against the gold answers, tokens,
  model calls and model seconds. For LER, it also lists the added passages; `[linked]` means the added passage's title
  appears in the top-4 text.
* **Run folder** (default `runs/<UTC time>/`):
  * `results.jsonl`: everything per question and policy (ranking, passages, answers, repair details, cost).
  * `requests.jsonl`: every prompt and raw model output.
  * `summary.md`: means over the questions of the run.
  * `run_manifest.json`: settings, model digest, Ollama version and code hashes.

Notes on the numbers:
* **Cost is the whole policy per question:** the first pass, plus the repair when it ran.
* **Tokens** are Ollama's input and output counts. Output includes the model's hidden reasoning.
* **Model seconds** are summed request latency, not wall-clock time.
* **Scoring:** EM and F1 use the project scorer with the 2Wiki answer aliases.
* **Sample size:** a few questions are a demonstration, not an evaluation. The full-cohort numbers come from the saved
  studies.

## Fidelity check

`verify_against_saved.py <run folder> --cohort <c>` compares a run on cohort questions with the saved published run
(AV2_AV3). It checks:
* the passage ranking, the top-4 and the whole-pool order;
* the first-pass prompt and answer;
* LER's added passages, its repair prompt and its answer.

Prompts and passage choices must be identical. Answers can occasionally differ between server sessions even with
identical prompts.

Test runs on 2026-11-24, all with prompts byte-identical to the published run and the same passages chosen:
* `runs/smoke_*` (4 cohort questions + 1 custom): 29/29 checks equal.
* After moving the logic into `policy_engine.py` (shared by `ler_infer.py` and `ui_server.py`):
  * `runs/reverify_*`: 25/26 checks equal. The one difference is a first-pass answer: identical prompt, "United
    Kingdom" instead of NOT_FOUND. This is the known run-to-run variation of the model.
  * The first browser run: 8/8 checks equal.
