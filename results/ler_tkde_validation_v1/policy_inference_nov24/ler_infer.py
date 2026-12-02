#!/usr/bin/env python3
"""Run a few questions through six evidence policies and print the answers side by side (command line).

Policies (see policy_engine.py): FIRST_TOP4, FIRST_TOP6, FIRST_TOP8, FIRST_POOL (first pass on 4 / 6 / 8 / all passages,
no repair) and LER_ADD2, LER_ADD4 (published LER: the top-4 first pass; only if it returns NOT_FOUND, the repair reader
on top-4 + 2 / 4 LER-selected passages). --force-repair also runs the LER repair when the first pass answered; that
result is shown for inspection only and never changes a policy's answer or cost. The browser version is ui_server.py.

    PY=/home/jovyan/anaconda3/envs/care/bin/python
    $PY -I ler_infer.py --cohort 101 --dataset hotpotqa --id <example_id> [--id <example_id> ...]
    $PY -I ler_infer.py --cohort 101 --sample 5 [--abstentions-only] [--dataset musique] [--seed 1]
    $PY -I ler_infer.py --custom examples/custom_example.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))      # python -I does not add the script's folder
from policy_engine import DATASETS, DIGEST, HERE, LER_K, POLICIES, Engine, custom_items, is_nf, load_cohort


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--id", action="append", help="example id from the cohort file (repeatable; needs --dataset)")
    src.add_argument("--sample", type=int, help="draw this many questions from the cohort at random")
    src.add_argument("--custom", type=Path, help="JSON file with your own question(s) and passages (see README)")
    p.add_argument("--cohort", default="101", choices=("101", "102", "103"))
    p.add_argument("--dataset", choices=DATASETS)
    p.add_argument("--abstentions-only", action="store_true",
                   help="with --sample: draw only questions whose saved first pass was NOT_FOUND (shows LER at work)")
    p.add_argument("--seed", type=int, default=1, help="sampling seed for --sample")
    p.add_argument("--policies", default=",".join(POLICIES))
    p.add_argument("--force-repair", action="store_true", help="also run the LER repair when FIRST_TOP4 answered")
    p.add_argument("--out", type=Path, help="output folder (default: runs/<UTC time>); must not exist")
    p.add_argument("--ollama-model", default="gemma4:latest")
    p.add_argument("--expected-digest", default=DIGEST)
    p.add_argument("--ollama-base-url", default="http://localhost:11434")
    p.add_argument("--num-ctx", type=int, default=32768)
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    return p.parse_args()


def load_items(a):
    """[(dataset, example_id, question, passages, refs)]; refs are used only for scoring."""
    if a.custom:
        return custom_items(a.custom)
    if a.id and not a.dataset:
        sys.exit("--id needs --dataset")
    dss = [a.dataset] if a.dataset else list(DATASETS)
    data = {ds: load_cohort(a.cohort, ds) for ds in dss}
    if a.sample:
        keys = [(ds, qid) for ds in dss for qid, x in data[ds].items() if not a.abstentions_only or x["saved_abstained"]]
        keys = random.Random(a.seed).sample(keys, min(a.sample, len(keys)))
    else:
        keys = [(a.dataset, str(x)) for x in a.id]
    miss = [k for k in keys if k[1] not in data[k[0]]]
    if miss:
        sys.exit(f"not found in cohort {a.cohort}: {miss}")
    return [(ds, qid, data[ds][qid]["question"], data[ds][qid]["pool"], data[ds][qid]["refs"]) for ds, qid in keys]


def print_row(row, pols):
    print(f"{'Policy':<11} {'Passages':<9} {'Answer':<34} {'EM':>4} {'F1':>5} {'Tokens':>7} {'Calls':>5} {'LLM s':>6} {'Wall s':>6}")
    for name in pols:
        d = row["policies"][name]; em, f1, c = d["em"], d["f1"], d["cost"]
        np_ = len(d["evidence"])
        ptxt = f"4+{np_ - 4}" if name in LER_K and d["repaired"] else str(np_)
        tag = " (repaired)" if d["repaired"] else " (no repair)" if d["repaired"] is False else ""
        ans = d["answer"][:34 - len(tag)] + tag
        print(f"{name:<11} {ptxt:<9} {ans:<34} {'' if em is None else int(em):>4} {'' if f1 is None else f'{f1:.2f}':>5} "
              f"{c['prompt_tokens'] + c['completion_tokens']:>7,} {c['generation_calls']:>5} {c['summed_request_latency_s']:>6.1f} {d['wall_s']:>6.1f}")
        if name in LER_K and d.get("repair"):
            print("            added: " + "; ".join(f"{x['title']}{' [linked]' if x['linked'] else ''}" for x in d["repair"]["added"]))
        if d.get("forced_repair_for_inspection"):
            fr = d["forced_repair_for_inspection"]
            print(f"            forced repair (inspection only): {fr['answer'][:40]!r}; added: "
                  + "; ".join(f"{x['title']}{' [linked]' if x['linked'] else ''}" for x in fr["added"]))


def main() -> int:
    a = parse_args()
    pols = [x.strip() for x in a.policies.split(",") if x.strip()]
    bad = [x for x in pols if x not in POLICIES]
    if bad:
        sys.exit(f"unknown policies {bad}; choose from {POLICIES}")
    out = a.out or HERE / "runs" / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    if out.exists():
        sys.exit(f"output folder exists: {out}")
    items = load_items(a)
    eng = Engine(a.ollama_model, a.expected_digest, a.ollama_base_url, a.num_ctx, a.reranker_model)
    out.mkdir(parents=True)
    (out / "run_manifest.json").write_text(json.dumps({
        "tool": "ler_infer.py", "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "argv": sys.argv[1:],
        "cohort": None if a.custom else a.cohort, "policies": pols, "force_repair": a.force_repair, **eng.manifest(),
        "questions": [[d, q] for d, q, *_ in items]}, indent=2))
    rows, allreqs = [], []
    with eng:
        for n, (ds, qid, q, pool, refs) in enumerate(items, 1):
            print(f"\n[{n}/{len(items)}] {ds} {qid}  ({len(pool)} passages in the pool)\nQ: {q}\nGold: {refs or '(none given)'}", flush=True)
            row, reqs = eng.run(ds, qid, q, pool, refs, pols, a.force_repair)
            row["cohort"] = None if a.custom else a.cohort
            print_row(row, pols)
            rows.append(row); allreqs += reqs
            with open(out / "results.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    with open(out / "requests.jsonl", "w", encoding="utf-8") as fh:
        for x in allreqs:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    L = [f"# Policy inference, {len(rows)} question(s)", "",
         "Means over the questions of this run only (a handful of questions is a demonstration, not an evaluation). "
         "Cost = whole policy per question: first pass, plus the repair when it ran. Tokens = Ollama prompt_eval_count + "
         "eval_count. LLM s = summed model request latency. Wall s = elapsed time to produce that policy's answer "
         "(ranking + reading; LER includes its top-4 first pass).", "",
         "| Policy | EM | F1 | Answered | Repaired | Mean passages | Tokens | Calls | LLM s | Wall s | CE pairs |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    mean = lambda v: sum(v) / len(v) if v else float("nan")
    for name in pols:
        ds_ = [r["policies"][name] for r in rows]; sc = [d for d in ds_ if d["em"] is not None]
        L.append(f"| {name} | {mean([d['em'] for d in sc]):.3f} | {mean([d['f1'] for d in sc]):.3f} | "
                 f"{sum(not is_nf(d['answer']) for d in ds_)}/{len(ds_)} | "
                 f"{sum(bool(d['repaired']) for d in ds_) if name in LER_K else '-'} | {mean([len(d['evidence']) for d in ds_]):.1f} | "
                 f"{mean([d['cost']['prompt_tokens'] + d['cost']['completion_tokens'] for d in ds_]):,.0f} | "
                 f"{mean([d['cost']['generation_calls'] for d in ds_]):.2f} | {mean([d['cost']['summed_request_latency_s'] for d in ds_]):.1f} | "
                 f"{mean([d['wall_s'] for d in ds_]):.1f} | {mean([d['cost']['ce_pairs'] for d in ds_]):.1f} |")
    (out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n" + "\n".join(L) + f"\n\nSaved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
