"""Score E1: accuracy against context budget, in tokens, calls, latency and memory.

Answers the question a reviewer will ask about any efficiency claim: is Local Evidence Repair cheaper
than simply giving the reader more context? Every arm is scored with the same official normalisation
and the same cost accounting, and the LER arms are scored end to end (backbone answers on
non-abstentions, repaired answers on abstentions) so the comparison is like-for-like.

    python score_e1_efficiency.py --root . --exp reports/exp_e1_efficiency
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def macro(m):
    by = defaultdict(list)
    for k, v in m.items():
        by[k[0]].append(v)
    return sum(sum(v) / len(v) for v in by.values()) / len(by) if by else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--exp", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    E = a.exp if a.exp.is_absolute() else root / a.exp
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1

    gold = {}
    for ds, idk in (("hotpotqa", "id"), ("2wiki", "_id"), ("musique", "id")):
        f = E / "cohort" / f"{ds}_e1.jsonl"
        for line in f.open(encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                gold[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]

    def sc(pred, k):
        if pred is None or nf(pred) or k not in gold:
            return 0.0, 0.0
        return (max(exact_match(pred, g) for g in gold[k]),
                max(token_f1(pred, g) for g in gold[k]))

    def load(d, name):
        p = E / d / name
        return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []

    rows_out, blob = [], {}
    base = None
    ARMS = [("no reranking, whole pool", "ctx_all"), ("rerank, K=2", "ctx_top2"),
            ("rerank, K=4 (backbone)", "ctx_top4"), ("rerank, K=6", "ctx_top6"),
            ("rerank, K=8", "ctx_top8"), ("rerank, K=10", "ctx_top10")]
    for label, d in ARMS:
        rows = load(d, "backbone_rows.jsonl")
        if not rows:
            continue
        F1, EM = {}, {}
        for r in rows:
            k = (r["dataset"], r["example_id"])
            EM[k], F1[k] = sc(r["predicted_answer"], k)
        n = len(rows)
        rec = {"arm": label, "n": n, "macro_f1": macro(F1), "macro_em": macro(EM),
               "abstention_rate": sum(1 for r in rows if r["triggered"]) / n,
               "prompt_tokens": sum(r["prompt_tokens"] for r in rows) / n,
               "completion_tokens": sum(r["completion_tokens"] for r in rows) / n,
               "total_tokens": sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows) / n,
               "generation_calls": sum(r["generation_calls"] for r in rows) / n,
               "retrieval_calls": sum(r["retrieval_calls"] for r in rows) / n,
               "cross_encoder_pairs": sum(r["cross_encoder_pairs"] for r in rows) / n,
               "latency_s": sum(r["latency_ms"] for r in rows) / n / 1000}
        rows_out.append(rec)
        if d == "ctx_top4":
            base = {"rows": rows}

    # LER arms, scored end to end on top of the K=4 backbone
    for label, d, k_add in (("LER k=2 (ours)", "ler_k2", 2), ("LER k=4 (ours)", "ler_k4", 4)):
        casc = {(r["dataset"], r["example_id"]): r for r in load(d, "cascade_rows.jsonl")}
        if not casc or base is None:
            continue
        F1, EM = {}, {}
        pt = ct = g = ce = rc = lat = 0.0
        still_abstained = 0
        for r in base["rows"]:
            k = (r["dataset"], r["example_id"])
            repaired = k in casc
            ans = casc[k]["final_answer"] if (nf(r["predicted_answer"]) and repaired) else r["predicted_answer"]
            EM[k], F1[k] = sc(ans, k)
            still_abstained += int(nf(ans))
            pt += r["prompt_tokens"]; ct += r["completion_tokens"]
            g += r["generation_calls"]; ce += r["cross_encoder_pairs"]
            rc += r["retrieval_calls"]; lat += r["latency_ms"]
            if repaired:
                c = casc[k]
                pt += c.get("total_prompt_tokens", 0); ct += c.get("total_completion_tokens", 0)
                g += c.get("total_generation_calls", 0); ce += c.get("total_cross_encoder_pairs", 0)
                rc += c.get("total_retrieval_calls", 0); lat += c.get("total_latency_ms", 0)
        n = len(base["rows"])
        rows_out.append({"arm": label, "n": n, "macro_f1": macro(F1), "macro_em": macro(EM),
                         "abstention_rate": still_abstained / n,
                         "prompt_tokens": pt / n, "completion_tokens": ct / n,
                         "total_tokens": (pt + ct) / n, "generation_calls": g / n,
                         "retrieval_calls": rc / n, "cross_encoder_pairs": ce / n,
                         "latency_s": lat / n / 1000})

    hdr = (f"{'arm':26} {'F1':>7} {'EM':>7} {'abst':>6} {'prompt':>8} {'compl':>7} "
           f"{'tokens':>8} {'gen':>5} {'CE':>6} {'lat s':>7}")
    print(hdr); print("-" * len(hdr))
    for r in rows_out:
        print(f"{r['arm']:26} {r['macro_f1']:7.4f} {r['macro_em']:7.4f} {r['abstention_rate']:6.2f} "
              f"{r['prompt_tokens']:8.0f} {r['completion_tokens']:7.0f} {r['total_tokens']:8.0f} "
              f"{r['generation_calls']:5.2f} {r['cross_encoder_pairs']:6.1f} {r['latency_s']:7.2f}")

    # tokens spent per F1 point over the cheapest arm, the efficiency statement the paper needs
    if rows_out:
        cheap = min(rows_out, key=lambda r: r["total_tokens"])
        print(f"\nMarginal cost over the cheapest arm ({cheap['arm']}, {cheap['total_tokens']:.0f} tokens):")
        for r in rows_out:
            df1 = r["macro_f1"] - cheap["macro_f1"]
            dtok = r["total_tokens"] - cheap["total_tokens"]
            if df1 > 1e-9:
                print(f"  {r['arm']:26} +{df1:.4f} F1 for +{dtok:6.0f} tokens "
                      f"= {dtok / df1 / 1000:6.1f}k tokens per F1 point")
    blob = {"arms": rows_out}
    out = a.out or (E / "e1_efficiency_scores.json")
    out.write_text(json.dumps(blob, indent=2), encoding="utf-8")
    print(f"\nwritten -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
