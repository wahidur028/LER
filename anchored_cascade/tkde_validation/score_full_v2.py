"""Scorer for the full LER-v2.0 rerun campaign. The only campaign code that reads gold (plus labelled diagnostics).

Same definitions as score_v2.py: project and official scorers, macro F1/EM with equal dataset weight, paired
stratified question bootstrap (20,000 replicates, seed 20261002).

  --kind uniform  --run DIR                         one uniform policy: end to end, costs, request health
  --kind arms     --run DIR --backbone-run DIR      repair arms: trigger-level and end-to-end per arm, costs,
                                                    deltas vs --reference-arm (default LER_k2), within execution
  --kind compose  --run ARMS_DIR --backbone-run DIR --arm NAME [--reference-run UNIFORM_DIR]
                                                    a full policy = backbone + one repair arm on its abstentions;
                                                    marginal tokens per extra exact answer vs the reference run
  --kind e4       --run DIR [--run DIR ...] --ours-arms DIR --ours-backbone DIR
                                                    IRCoT / Adaptive-RAG vs our policy on the same questions
  --kind judge    --run JUDGE_DIR                   verdicts joined with benchmark scores (both directions)

All kinds take --dataset-file DATASET=PATH (x3) for gold, and write --out (default: <run>/scores_<kind>.json).
Extended 2026-10-04 before any campaign scoring (definitions unchanged): per-dataset abstention counts, costs per
question, the backbone's own scores in compose, the reference-minus-arm interval, and the judge's disagreement items.
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
DATASETS = ("hotpotqa", "2wiki", "musique")


def load(p: Path):
    return [json.loads(l) for l in p.open() if l.strip()] if p.exists() else []


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--kind", required=True, choices=["uniform", "arms", "compose", "e4", "judge"])
    ap.add_argument("--run", type=Path, action="append", required=True)
    ap.add_argument("--backbone-run", type=Path); ap.add_argument("--reference-run", type=Path)
    ap.add_argument("--reference-arm", default="LER_k2"); ap.add_argument("--arm")
    ap.add_argument("--ours-arms", type=Path); ap.add_argument("--ours-backbone", type=Path)
    ap.add_argument("--dataset-file", action="append", default=[]); ap.add_argument("--out", type=Path)
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
    from common import stratified_bootstrap_delta as boot
    from score_v2 import GoldV2, nf, macro
    R = lambda p: p if p.is_absolute() else root / p
    files = {ds: R(Path(p)) for ds, p in (x.split("=", 1) for x in a.dataset_file)}
    gold = GoldV2([(ds, files[ds]) for ds in DATASETS])
    runs = [R(r) for r in a.run]

    def e2e(answers: dict) -> dict:
        res = {}
        for scorer in ("project", "official"):
            em, f1 = {}, {}
            for k, x in answers.items(): em[k], f1[k] = gold.score(k, x, scorer)
            pf, mf = macro(f1); pe, me = macro(em)
            res[scorer] = {"macro_f1": mf, "macro_em": me, "per_dataset_f1": pf, "per_dataset_em": pe, "_f1": f1, "_em": em}
        res["abstentions"] = sum(1 for x in answers.values() if nf(x)); res["n"] = len(answers)
        res["per_dataset_abstentions"] = {ds: sum(1 for k, x in answers.items() if k[0] == ds and nf(x)) for ds in DATASETS}
        res["per_dataset_n"] = {ds: sum(1 for k in answers if k[0] == ds) for ds in DATASETS}
        res["exact_answers"] = sum(1 for v in res["project"]["_em"].values() if v == 1)
        return res

    def strip(d):                     # drop per-question vectors before writing
        return {k: (strip(v) if isinstance(v, dict) else v) for k, v in d.items() if not str(k).startswith("_")}

    def contrast(left: dict, right: dict) -> dict:
        b = boot(left, right, replicates=20000, seed=20261002)
        return {"delta": b["delta_right_minus_left"], "ci95": b["ci95"], "n": b["n"]}

    def health(Q):
        return {"requests": len(Q), "done_reasons": dict(Counter(q.get("done_reason") for q in Q)),
                "errors": sum(1 for q in Q if q.get("error")), "overflow_risk": sum(1 for q in Q if q.get("context_overflow_risk")),
                "max_prompt_tokens": max((q.get("prompt_eval_count") or 0) for q in Q) if Q else 0}

    def cost_sum(costs):
        c = Counter()
        for x in costs:
            for f in ("prompt_tokens", "completion_tokens", "generation_calls", "ce_pairs", "retrieval_calls"): c[f] += x.get(f, 0) or 0
            c["summed_request_latency_s"] += (x.get("summed_request_latency_s") or 0.0) + (x.get("ce_s") or 0.0)
        c["total_tokens"] = c["prompt_tokens"] + c["completion_tokens"]; return dict(c)

    res = {"kind": a.kind, "runs": [str(r) for r in runs]}
    if a.kind == "uniform":
        B = load(runs[0] / "backbone.jsonl")
        sc = e2e({(b["dataset"], b["example_id"]): b["answer"] for b in B})
        cs = cost_sum([b["cost"] for b in B])
        res.update({"questions": len(B), "end_to_end": strip(sc), "costs": cs,
                    "cost_per_question": {k: v / max(1, len(B)) for k, v in cs.items()},
                    "request_health": health(load(runs[0] / "requests.jsonl"))})

    elif a.kind in ("arms", "compose"):
        B = {(b["dataset"], b["example_id"]): b for b in load(R(a.backbone_run) / "backbone.jsonl")}
        Rows = {(r["dataset"], r["example_id"]): r for r in load(runs[0] / "repair.jsonl")}
        arms = list(next(iter(Rows.values()))["arms"]) if Rows else []
        base_answers = {k: b["answer"] for k, b in B.items()}
        base = e2e(base_answers); bbcost = cost_sum([b["cost"] for b in B.values()])
        per = {}
        for arm in (arms if a.kind == "arms" else [a.arm]):
            f1s, ems, cats, p2 = {}, {}, Counter(), 0
            for k, r in Rows.items():
                x = r["arms"][arm]; em, f1 = gold.score(k, x["answer"]); f1s[k], ems[k] = f1, em
                if not nf(x["answer"]):
                    cats["exact" if em == 1 else "partial" if f1 > 0 else "zero"] += 1; p2 += int(x["strict"]["strict_admit"])
            adm = sum(cats.values()); answers = dict(base_answers)
            for k, r in Rows.items(): answers[k] = r["arms"][arm]["answer"]
            full = e2e(answers); ac = cost_sum([dict(r["arms"][arm]["cost"], ce_pairs=r["arms"][arm].get("ce_pairs", 0)) for r in Rows.values()])
            n = max(1, len(Rows))
            per[arm] = {"triggers": len(Rows), "admitted": adm, **cats, "zero_f1_share_of_admitted": cats["zero"] / adm if adm else None,
                        "trigger_macro_f1": macro(f1s)[1], "trigger_macro_em": macro(ems)[1], "P2_admitted": p2,
                        "end_to_end": strip(full), "cost_per_trigger": {k: v / n for k, v in ac.items()}, "cost_total": ac,
                        "_tf1": f1s, "_full": full}
        if a.kind == "arms":
            ref = per.get(a.reference_arm)
            for arm, v in per.items():
                if ref is not None and arm != a.reference_arm:
                    v["trigger_f1_vs_reference"] = contrast(ref["_tf1"], v["_tf1"])
                    # the reference-minus-arm direction, bootstrapped as such: the percentile interval is taken by
                    # sample index, so negating the arm-minus-reference interval is not exactly this interval
                    v["reference_minus_arm_trigger_f1"] = contrast(v["_tf1"], ref["_tf1"])
                    v["e2e_f1_vs_reference"] = contrast(ref["_full"]["project"]["_f1"], v["_full"]["project"]["_f1"])
                v["e2e_f1_vs_backbone"] = contrast(base["project"]["_f1"], v["_full"]["project"]["_f1"])
            res.update({"backbone_end_to_end": strip(base), "reference_arm": a.reference_arm,
                        "arms": {k: strip(v) for k, v in per.items()},
                        "request_health": health(load(runs[0] / "requests.jsonl"))})
        else:
            v = per[a.arm]; pol = Counter(bbcost); pol.update(v["cost_total"]); pol["total_tokens"] = pol["prompt_tokens"] + pol["completion_tokens"]
            out = {"policy": f"backbone + {a.arm}", "end_to_end": v["end_to_end"], "costs": dict(pol),
                   "cost_per_question": {k: x / max(1, len(B)) for k, x in pol.items()}, "backbone_costs": bbcost,
                   "backbone_end_to_end": strip(base),
                   "e2e_f1_vs_backbone": contrast(base["project"]["_f1"], v["_full"]["project"]["_f1"])}
            if a.reference_run:
                RB = load(R(a.reference_run) / "backbone.jsonl"); ref = e2e({(b["dataset"], b["example_id"]): b["answer"] for b in RB})
                rc = cost_sum([b["cost"] for b in RB]); dx = v["_full"]["exact_answers"] - ref["exact_answers"]
                same = {(b["dataset"], b["example_id"]) for b in RB} == set(B)     # marginal cost only on identical question keys
                out["reference"] = {"run": str(R(a.reference_run)), "questions": len(RB), "same_question_keys": same,
                                    "exact_answers": ref["exact_answers"], "total_tokens": rc["total_tokens"]}
                out["marginal_tokens_per_extra_exact"] = (pol["total_tokens"] - rc["total_tokens"]) / dx if (dx > 0 and same) else None
            res.update(out)

    elif a.kind == "e4":
        OB = {(b["dataset"], b["example_id"]): b for b in load(R(a.ours_backbone) / "backbone.jsonl")}
        OR = {(r["dataset"], r["example_id"]): r for r in load(R(a.ours_arms) / "repair.jsonl")}
        ours = {k: (OR[k]["arms"]["LER_k2"]["answer"] if k in OR else b["answer"]) for k, b in OB.items()}
        so = e2e(ours); oc = cost_sum([b["cost"] for b in OB.values()] + [dict(r["arms"]["LER_k2"]["cost"], ce_pairs=r["arms"]["LER_k2"].get("ce_pairs", 0)) for r in OR.values()])
        res["ours"] = {"end_to_end": strip(so), "costs": oc, "per_question": {k: v / max(1, len(OB)) for k, v in oc.items()}}
        for run in runs:
            rows = load(run / "baseline_rows.jsonl"); m = rows[0]["method"] if rows else run.name
            sb = e2e({(r["dataset"], r["example_id"]): r["predicted_answer"] for r in rows}); bc = cost_sum([r["cost"] for r in rows])
            res[m] = {"end_to_end": strip(sb), "costs": bc, "per_question": {k: v / max(1, len(rows)) for k, v in bc.items()},
                      "ours_minus_this_f1": contrast(sb["project"]["_f1"], so["project"]["_f1"]),
                      "routes": dict(Counter(r["route"] for r in rows if r.get("route"))),
                      "request_health": health(load(run / "requests.jsonl"))}

    elif a.kind == "judge":
        J = load(runs[0] / "judgements.jsonl"); m = Counter(); supp = Counter(); corr = Counter()
        listed = {"zero|yes": [], "exact|no": []}          # the disagreement cells, item by item (the paper lists them)
        for j in J:
            k = (j["dataset"], j["example_id"]); em, f1 = gold.score(k, j["answer"])
            bench = "exact" if em == 1 else "partial" if f1 > 0 else "zero"
            cell = f"{bench}|{j['judge_correct']}"; m[cell] += 1; supp[j["judge_supported"]] += 1; corr[j["judge_correct"]] += 1
            if cell in listed:
                listed[cell].append({"dataset": k[0], "example_id": k[1], "question": j.get("question"), "answer": j["answer"],
                                     "gold_answers": gold.refs[k], "judge_supported": j["judge_supported"], "judge_why": j.get("judge_why")})
        res.update({"items_zero_overlap_judged_correct": listed["zero|yes"], "items_exact_judged_incorrect": listed["exact|no"]})
        n = max(1, len(J))
        res.update({"items": len(J), "matrix_benchmark_by_judge": dict(m), "judge_correct": dict(corr), "judge_supported": dict(supp),
                    "judge_correct_rate": corr["yes"] / n, "judge_supported_rate": supp["yes"] / n,
                    "benchmark_zero_judged_correct": m["zero|yes"], "benchmark_exact_judged_incorrect": m["exact|no"],
                    "benchmark_partial_judged_incorrect": m["partial|no"], "failed_by_both": m["zero|no"]})
    out = a.out or runs[0] / f"scores_{a.kind}{'_' + a.arm if a.arm else ''}.json"
    out.write_text(json.dumps(res, indent=1, default=str)); print("written", out)
    print(json.dumps({k: v for k, v in res.items() if k in ("questions", "items", "request_health", "reference_arm")}, default=str)[:800])


if __name__ == "__main__":
    main()
