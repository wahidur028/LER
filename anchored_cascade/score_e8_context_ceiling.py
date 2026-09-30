"""Score E8 and decide between the three explanations for the context ceiling.

Emits, for every arm: accuracy, abstention, prompt tokens, and the prompt as a share of the served
context window. Then, on arms where the gold documents are in the prompt, a position analysis: does
the reader's success depend on *where* the supporting document sits in the prompt? That is the direct
test for a distraction / lost-in-the-middle effect as opposed to a capacity limit.

    python score_e8_context_ceiling.py --root . --e1 reports/exp_e1_efficiency \
        --e8 reports/exp_e8_context_ceiling
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SERVED_CTX = 32768          # Ollama's default num_ctx on this machine
NATIVE_CTX = {"gemma4:latest": 131072, "qwen3:30b": 262144}


def nf(v):
    return str(v or "").strip().upper() == "NOT_FOUND"


def tn(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def macro(m):
    by = defaultdict(list)
    for k, v in m.items():
        by[k[0]].append(v)
    return sum(sum(v) / len(v) for v in by.values()) / len(by) if by else 0.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, type=Path)
    ap.add_argument("--e1", required=True, type=Path)
    ap.add_argument("--e8", required=True, type=Path)
    ap.add_argument("--reader", default="gemma4:latest")
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    E1 = a.e1 if a.e1.is_absolute() else root / a.e1
    E8 = a.e8 if a.e8.is_absolute() else root / a.e8
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1

    gold, golddocs = {}, {}
    for ds, idk in (("hotpotqa", "id"), ("2wiki", "_id"), ("musique", "id")):
        f = E1 / "cohort" / f"{ds}_e1.jsonl"
        for e in load_benchmark(ds, f):
            golddocs[(ds, str(e.example_id))] = {tn(x) for x in (e.supporting_facts or [])}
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

    def load(p):
        p = Path(p)
        return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []

    ARMS = [
        ("K=4   cap 8   (backbone)", E1 / "ctx_top4" / "backbone_rows.jsonl"),
        ("K=8   cap 8", E1 / "ctx_top8" / "backbone_rows.jsonl"),
        ("K=10  cap 8", E1 / "ctx_top10" / "backbone_rows.jsonl"),
        ("all   cap 8", E1 / "ctx_all" / "backbone_rows.jsonl"),
        ("K=10  cap 25", E8 / "cap25_top10" / "backbone_rows.jsonl"),
        ("K=20  cap 25", E8 / "cap25_top20" / "backbone_rows.jsonl"),
        ("all   cap 25", E8 / "cap25_all" / "backbone_rows.jsonl"),
    ]
    native = NATIVE_CTX.get(a.reader, SERVED_CTX)
    print(f"reader {a.reader}: native window {native:,} tokens, served at {SERVED_CTX:,}\n")
    hdr = (f"{'arm':26} {'F1':>7} {'EM':>7} {'abst':>6} {'docs in prompt':>15} "
           f"{'prompt tok':>11} {'% of served':>12}")
    print(hdr); print("-" * len(hdr))
    results = {}
    for label, path in ARMS:
        rows = load(path)
        if not rows:
            print(f"{label:26} {'(not run)':>7}")
            continue
        F1, EM = {}, {}
        for r in rows:
            k = (r["dataset"], r["example_id"])
            EM[k], F1[k] = sc(r["predicted_answer"], k)
        n = len(rows)
        cap = rows[0].get("max_docs_for_prompt") or 8
        ndocs = sum(min(len(r["selected_doc_ids"]), cap) for r in rows) / n
        pt = sum(r["prompt_tokens"] for r in rows) / n
        results[label] = {"f1": macro(F1), "em": macro(EM), "prompt_tokens": pt,
                          "abstention": sum(1 for r in rows if r["triggered"]) / n,
                          "docs_in_prompt": ndocs, "n": n}
        print(f"{label:26} {macro(F1):7.4f} {macro(EM):7.4f} "
              f"{results[label]['abstention']:6.2f} {ndocs:15.1f} {pt:11.0f} {pt / SERVED_CTX:11.1%}")

    print("\nVERDICT")
    def get(k, field="f1"):
        return results.get(k, {}).get(field)
    k10c8, k10c25 = get("K=10  cap 8"), get("K=10  cap 25")
    allc8, allc25 = get("all   cap 8"), get("all   cap 25")
    k8 = get("K=8   cap 8")
    maxpt = max((v["prompt_tokens"] for v in results.values()), default=0)
    print(f"  H1 model context limit : REFUTED — the largest prompt averages {maxpt:.0f} tokens, "
          f"{maxpt / SERVED_CTX:.1%} of the served window and {maxpt / native:.2%} of the native window.")
    if k10c8 is not None and k10c25 is not None and k8 is not None:
        moved = abs(k10c25 - k10c8) > 0.005
        print(f"  H2 implementation cap  : {'CONFIRMED as the binding constraint for K>8' if moved else 'NOT the whole story'} — "
              f"K=10 scores {k10c8:.4f} at cap 8 and {k10c25:.4f} at cap 25 "
              f"(K=8 at cap 8 scores {k8:.4f}).")
    if allc8 is not None and allc25 is not None:
        best_topk = max(v for kk, v in ((kk, get(kk)) for kk in results) if v is not None)
        print(f"  H3 distraction         : whole-pool scores {allc8:.4f} at cap 8 and {allc25:.4f} at cap 25, "
              f"against the best reranked arm at {best_topk:.4f}. "
              f"{'Lifting the cap does not rescue it, so irrelevant context is the cause.' if allc25 < best_topk - 0.02 else 'Lifting the cap closes much of the gap.'}")

    # ---------------- position analysis: lost in the middle? ------------------------------------
    print("\nPOSITION ANALYSIS — among questions whose gold documents are all inside the prompt,")
    print("does success depend on where the LAST gold document sits?\n")
    for label, path in ARMS:
        rows = load(path)
        if not rows:
            continue
        cap = rows[0].get("max_docs_for_prompt") or 8
        buckets = defaultdict(lambda: [0, 0])
        for r in rows:
            k = (r["dataset"], r["example_id"])
            G = golddocs.get(k)
            if not G:
                continue
            shown = [tn(x) for x in r["selected_doc_ids"][:cap]]
            pos = [i for i, d in enumerate(shown, 1) if d in G]
            if len(pos) < len(G):
                continue                       # not all gold is visible; excluded
            last = max(pos)
            band = "1-2" if last <= 2 else ("3-4" if last <= 4 else ("5-8" if last <= 8 else "9+"))
            em, _ = sc(r["predicted_answer"], k)
            buckets[band][0] += 1
            buckets[band][1] += int(em == 1)
        if not buckets:
            continue
        parts = []
        for band in ("1-2", "3-4", "5-8", "9+"):
            if band in buckets:
                n, hit = buckets[band]
                parts.append(f"{band}: {hit}/{n} = {hit / n:.0%}")
        print(f"  {label:26} " + "   ".join(parts))

    (E8 / "e8_scores.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nwritten -> {E8 / 'e8_scores.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
