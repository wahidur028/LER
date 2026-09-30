"""E5 — correctness and grounding audit of admitted recovery answers.

Two halves.

1. **Automatic judge (runs here).** An independent model — deliberately *not* the reader that produced
   the answer — is shown the question, the proposed answer and the evidence the system actually used,
   and is asked two questions: is the answer correct, and is it supported by that evidence. The judge
   never sees the gold answer, so its verdict is independent of benchmark string matching. We then
   report judge-vs-benchmark agreement, which is the number that tells you whether the reported exact
   match rate reflects real correctness or string overlap.

2. **Human annotation package (prepared here, completed by people).** A stratified sample is written
   as a blinded CSV with the method name and gold answer removed, ready for two annotators, plus an
   instruction sheet and a scoring script. This half cannot be executed by software and is reported
   as outstanding until the sheets come back.

    python exp_e5_judge.py --root . --rows <cascade_rows.jsonl> --dataset-file ... \
        --judge-model qwen3:30b --out reports/exp_e5_judge --sample 150
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

JUDGE_PROMPT = """You are auditing a question answering system. You are NOT given the reference answer.

Judge two things independently.

1. CORRECT: is the proposed answer a correct answer to the question, as far as the evidence shows?
2. SUPPORTED: do the evidence passages actually state the proposed answer, or entail it?

Answer with exactly three lines and nothing else:
CORRECT: yes | no | unclear
SUPPORTED: yes | partly | no
WHY: <one short sentence>

Question: {question}

Proposed answer: {answer}

Evidence:
{evidence}
"""


def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def parse_verdict(text: str) -> dict:
    out = {"correct": "unparsed", "supported": "unparsed", "why": ""}
    for line in str(text or "").splitlines():
        low = line.strip().lower()
        if low.startswith("correct:"):
            v = low.split(":", 1)[1].strip()
            out["correct"] = next((x for x in ("yes", "no", "unclear") if v.startswith(x)), "unparsed")
        elif low.startswith("supported:"):
            v = low.split(":", 1)[1].strip()
            out["supported"] = next((x for x in ("yes", "partly", "no") if v.startswith(x)), "unparsed")
        elif low.startswith("why:"):
            out["why"] = line.split(":", 1)[1].strip()[:200]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--rows", required=True, type=Path, help="cascade_rows.jsonl of the run to audit")
    ap.add_argument("--dataset-file", action="append", default=[])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--judge-model", default="qwen3:30b")
    ap.add_argument("--judge-url", default="http://localhost:11434")
    ap.add_argument("--sample", type=int, default=150, help="size of the human annotation sample")
    ap.add_argument("--limit", type=int, default=0, help="limit judged answers (0 = all admitted)")
    ap.add_argument("--seed", type=int, default=20260928)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out if a.out.is_absolute() else root / a.out
    out.mkdir(parents=True, exist_ok=True)

    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
    from cessa_phase1.llm.ollama_client import OllamaClient

    rows = [json.loads(l) for l in a.rows.open(encoding="utf-8") if l.strip()]
    admitted = [r for r in rows if not nf(r["final_answer"])]
    if a.limit > 0:
        admitted = admitted[: a.limit]
    print(f"{len(rows)} rows, {len(admitted)} admitted answers to audit")

    # gold and document text, loaded only for scoring and for the evidence the judge sees
    gold, doctext = {}, {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1)
        pp = Path(path); pp = pp if pp.is_absolute() else root / pp
        for e in load_benchmark(ds, pp):
            k = (ds, str(e.example_id))
            gold[k] = [str(e.answer)]
            for d in e.context_docs:
                doctext[(ds, tnorm(d.source_doc_id))] = str(d.text)
        idk = "_id" if ds == "2wiki" else "id"
        for line in pp.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                if k in gold:
                    gold[k] += [str(x) for x in (r.get("answer_aliases") or [])]

    client = OllamaClient(model=a.judge_model, base_url=a.judge_url, timeout=600)
    judged_path = out / "judgements.jsonl"
    done = set()
    if judged_path.exists():
        for l in judged_path.open(encoding="utf-8"):
            if l.strip():
                j = json.loads(l)
                done.add((j["dataset"], j["example_id"]))

    t0 = time.perf_counter()
    for i, r in enumerate(admitted, 1):
        key = (r["dataset"], r["example_id"])
        if key in done:
            continue
        stage = r.get(f"stage{r['final_stage']}") or {}
        ev_ids = stage.get("doc_ids") or r.get("incumbent_doc_ids") or []
        evidence = "\n\n".join(f"[{n}] {d}\n{doctext.get((r['dataset'], tnorm(d)), '')[:1200]}"
                               for n, d in enumerate(ev_ids, 1))
        prompt = JUDGE_PROMPT.format(question=r["question"], answer=r["final_answer"], evidence=evidence)
        try:
            raw = client.generate(prompt)
        except Exception as exc:
            print(f"  judge error on {key}: {type(exc).__name__}", flush=True)
            continue
        v = parse_verdict(raw)
        em, f1 = (0.0, 0.0)
        if key in gold:
            em = max(exact_match(r["final_answer"], g) for g in gold[key])
            f1 = max(token_f1(r["final_answer"], g) for g in gold[key])
        rec = {"dataset": r["dataset"], "example_id": r["example_id"], "question": r["question"],
               "answer": r["final_answer"], "evidence_doc_ids": ev_ids,
               "judge_model": a.judge_model, "judge_correct": v["correct"],
               "judge_supported": v["supported"], "judge_why": v["why"],
               "benchmark_em": em, "benchmark_f1": f1, "raw": str(raw)[-400:]}
        with judged_path.open("a", encoding="utf-8") as h:
            h.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        done.add(key)
        if i % 20 == 0:
            print(f"  judged {len(done)}/{len(admitted)}  ({(time.perf_counter()-t0)/60:.1f} min)", flush=True)

    judged = [json.loads(l) for l in judged_path.open(encoding="utf-8") if l.strip()]
    print(f"\njudged {len(judged)} answers with {a.judge_model}")

    # ---------------- agreement analysis --------------------------------------------------------
    agree = Counter()
    for j in judged:
        bench = "exact" if j["benchmark_em"] == 1 else ("partial" if j["benchmark_f1"] > 0 else "zero")
        agree[(bench, j["judge_correct"])] += 1
    corr = Counter(j["judge_correct"] for j in judged)
    supp = Counter(j["judge_supported"] for j in judged)
    n = max(1, len(judged))

    # the number the paper needs: answers the benchmark scores zero but the judge calls correct
    false_negatives = [j for j in judged if j["benchmark_f1"] == 0 and j["judge_correct"] == "yes"]
    true_errors = [j for j in judged if j["benchmark_f1"] == 0 and j["judge_correct"] == "no"]

    summary = {
        "judge_model": a.judge_model, "n_admitted_judged": len(judged),
        "judge_correct": {k: v for k, v in corr.items()},
        "judge_supported": {k: v for k, v in supp.items()},
        "judge_correct_rate": corr["yes"] / n,
        "judge_supported_rate": supp["yes"] / n,
        "benchmark_exact_rate": sum(1 for j in judged if j["benchmark_em"] == 1) / n,
        "agreement_matrix": {f"{b}|{c}": v for (b, c), v in agree.items()},
        "benchmark_zero_but_judge_correct": len(false_negatives),
        "benchmark_zero_and_judge_incorrect": len(true_errors),
        "note": ("answers the benchmark scores zero but an independent judge calls correct are "
                 "evidence that EM/F1 understates the method; the reverse are genuine errors"),
    }
    (out / "judge_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    (out / "judge_false_negatives.jsonl").write_text(
        "".join(json.dumps(j, ensure_ascii=False) + "\n" for j in false_negatives), encoding="utf-8")

    # ---------------- human annotation package --------------------------------------------------
    rng = random.Random(a.seed)
    by_ds = {}
    for j in judged:
        by_ds.setdefault(j["dataset"], []).append(j)
    per = max(1, a.sample // max(1, len(by_ds)))
    sample = []
    for ds, items in sorted(by_ds.items()):
        sample += rng.sample(items, min(per, len(items)))
    rng.shuffle(sample)

    pack = out / "human_annotation"
    pack.mkdir(exist_ok=True)
    for annotator in ("A", "B"):
        with (pack / f"sheet_annotator_{annotator}.csv").open("w", newline="", encoding="utf-8") as h:
            w = csv.writer(h)
            w.writerow(["item_id", "question", "proposed_answer", "evidence_doc_ids",
                        "correct (correct/partial/incorrect)", "supported (full/partial/none)", "notes"])
            for i, j in enumerate(sample, 1):
                w.writerow([f"IT{i:04d}", j["question"], j["answer"],
                            " | ".join(j["evidence_doc_ids"]), "", "", ""])
    with (pack / "key.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h)
        w.writerow(["item_id", "dataset", "example_id", "benchmark_em", "benchmark_f1",
                    "judge_correct", "judge_supported"])
        for i, j in enumerate(sample, 1):
            w.writerow([f"IT{i:04d}", j["dataset"], j["example_id"], j["benchmark_em"],
                        j["benchmark_f1"], j["judge_correct"], j["judge_supported"]])
    (pack / "INSTRUCTIONS.md").write_text(f"""# Annotation instructions

{len(sample)} items, two annotators, independently. Do not confer until both sheets are complete.

You see a question, a proposed answer, and the identifiers of the evidence passages the system used.
You do **not** see which system produced the answer or what the reference answer is. That is deliberate.

For each item record two labels.

**correct** — is the proposed answer a correct answer to the question?
  * `correct` — right, including a differently worded but equivalent form (e.g. "1986 to 2013" for
    "from 1986 to 2013"; "Lee Hazlewood" for "Barton Lee Hazlewood").
  * `partial` — right entity or value but incomplete or over-specified in a way that changes meaning.
  * `incorrect` — wrong, or answers a different question.

**supported** — do the listed evidence passages state or entail the answer?
  * `full` — a passage states it, or two passages together entail it.
  * `partial` — related but a step is missing.
  * `none` — the evidence does not support it.

The two labels are independent: an answer can be correct but unsupported (the model knew it from
pre-training) or supported but incorrect (the evidence was misread).

When both sheets are done, score with:

    python {Path(__file__).name.replace('exp_e5_judge', 'exp_e5_score_human')} \\
        --sheet-a sheet_annotator_A.csv --sheet-b sheet_annotator_B.csv --key key.csv

That reports Cohen's kappa, the adjudicated rates, and agreement with both the benchmark and the
automatic judge.
""", encoding="utf-8")
    print(f"\nhuman annotation package -> {pack} ({len(sample)} items, 2 sheets)")
    print("STATUS=JUDGE_COMPLETE  HUMAN_ANNOTATION=PENDING (requires people)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
