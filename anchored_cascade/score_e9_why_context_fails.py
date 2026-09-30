"""Score E9 and attribute the context ceiling to a mechanism.

Prints four blocks, one per candidate mechanism, then a verdict. Each block answers a single
question with a controlled contrast, so the manuscript can state which explanation the evidence
supports rather than asserting "long context does not work".

    python score_e9_why_context_fails.py --root . --e1 reports/exp_e1_efficiency \
        --e9 reports/exp_e9_why_context_fails
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SERVED_DEFAULT = 32768
NATIVE = {"gemma4:latest": 131072, "qwen3:30b": 262144}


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
    ap.add_argument("--e9", required=True, type=Path)
    ap.add_argument("--e8", type=Path, default=None)
    ap.add_argument("--reader", default="gemma4:latest")
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    E1 = a.e1 if a.e1.is_absolute() else root / a.e1
    E9 = a.e9 if a.e9.is_absolute() else root / a.e9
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

    cache: dict[str, dict] = {}

    def arm(path: Path, label: str):
        if label in cache:
            return cache[label]
        p = Path(path)
        if not p.exists():
            return None
        rows = [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]
        if not rows:
            return None
        F1, EM = {}, {}
        for r in rows:
            k = (r["dataset"], r["example_id"])
            EM[k], F1[k] = sc(r["predicted_answer"], k)
        n = len(rows)
        cache[label] = {"f1": macro(F1), "em": macro(EM), "n": n, "rows": rows,
                        "abst": sum(1 for r in rows if r["triggered"]) / n,
                        "ptok": sum(r["prompt_tokens"] for r in rows) / n,
                        "F1": F1, "EM": EM}
        return cache[label]

    def show(title, items):
        print(f"\n{title}")
        print(f"  {'configuration':34} {'F1':>7} {'EM':>7} {'abstain':>8} {'prompt tok':>11}")
        print("  " + "-" * 70)
        for label, path in items:
            r = arm(path, label)
            if r is None:
                print(f"  {label:34} {'(not run)':>7}")
                continue
            print(f"  {label:34} {r['f1']:7.4f} {r['em']:7.4f} {r['abst']:8.2f} {r['ptok']:11.0f}")

    native = NATIVE.get(a.reader, SERVED_DEFAULT)
    print(f"reader {a.reader}: native context {native:,} tokens; Ollama default {SERVED_DEFAULT:,}")

    show("M1 — does the SERVED CONTEXT WINDOW matter? (K=4 fixed, only num_ctx changes)", [
        ("num_ctx =   4,096", E9 / "a_ctx4096" / "backbone_rows.jsonl"),
        ("num_ctx =  32,768 (default)", E9 / "a_ctx32768" / "backbone_rows.jsonl"),
        ("num_ctx = 131,072 (native max)", E9 / "a_ctx131072" / "backbone_rows.jsonl")])

    show("M2 + M3 — lift the reader's own constraints, whole pool in the prompt", [
        ("whole pool, cap 8 (E1 baseline)", E1 / "ctx_all" / "backbone_rows.jsonl"),
        ("+ cap raised to 25", E9 / "b0_cap25" / "backbone_rows.jsonl"),
        ("+ no sentence filter", E9 / "b1_nofilter" / "backbone_rows.jsonl"),
        ("+ candidate spans 45 -> 200", E9 / "b2_spans200" / "backbone_rows.jsonl"),
        ("+ simple prompt (no span list)", E9 / "b3_simpleprompt" / "backbone_rows.jsonl"),
        ("+ ALL constraints removed", E9 / "b4_all_constraints" / "backbone_rows.jsonl")])

    show("M4 — position sensitivity (ORACLE placement, diagnostic only)", [
        ("gold documents placed FIRST", E9 / "c1_gold_first" / "backbone_rows.jsonl"),
        ("gold documents placed LAST", E9 / "c2_gold_last" / "backbone_rows.jsonl"),
        ("random document order", E9 / "c3_random" / "backbone_rows.jsonl"),
        ("reranked order (b0_cap25)", E9 / "b0_cap25" / "backbone_rows.jsonl")])

    show("Does MORE context help once the pipeline no longer degrades?", [
        ("K=4,  unconstrained", E9 / "d_K4_unconstrained" / "backbone_rows.jsonl"),
        ("K=8,  unconstrained", E9 / "d_K8_unconstrained" / "backbone_rows.jsonl"),
        ("K=16, unconstrained", E9 / "d_K16_unconstrained" / "backbone_rows.jsonl"),
        ("whole pool, unconstrained", E9 / "b4_all_constraints" / "backbone_rows.jsonl"),
        ("--- reference: K=4 as shipped", E1 / "ctx_top4" / "backbone_rows.jsonl"),
        ("--- reference: K=8 as shipped", E1 / "ctx_top8" / "backbone_rows.jsonl")])

    # ---------------------------------------------------------------- verdict
    print("\n" + "=" * 72 + "\nVERDICT\n" + "=" * 72)
    g = lambda lbl: (cache.get(lbl) or {}).get("f1")
    ptok = lambda lbl: (cache.get(lbl) or {}).get("ptok")

    c4, c32, c131 = g("num_ctx =   4,096"), g("num_ctx =  32,768 (default)"), g("num_ctx = 131,072 (native max)")
    if None not in (c32, c131):
        spread = max(x for x in (c4, c32, c131) if x is not None) - min(x for x in (c4, c32, c131) if x is not None)
        print(f"M1 served context window : spread across 4k / 32k / 131k is {spread:.4f} F1. "
              f"Prompts average {ptok('num_ctx =  32,768 (default)') or 0:.0f} tokens, "
              f"{(ptok('num_ctx =  32,768 (default)') or 0) / native:.2%} of the native window.")
        print("   -> Enlarging the context window does NOT change accuracy, because the prompt never "
              "approached the limit." if spread < 0.02 else
              "   -> The window DOES matter; revisit the assumption that prompts are small.")

    base_all, capped, unconstrained = g("whole pool, cap 8 (E1 baseline)"), g("+ cap raised to 25"), g("+ ALL constraints removed")
    if None not in (base_all, unconstrained):
        print(f"\nM2+M3 reader pipeline    : whole pool scores {base_all:.4f} as shipped and "
              f"{unconstrained:.4f} with the document cap, sentence filter and span cap removed "
              f"(delta {unconstrained - base_all:+.4f}).")
        print("   -> Most of the long-context failure is the SURROUNDING PIPELINE, not the model."
              if (unconstrained - base_all) > 0.05 else
              "   -> Removing the pipeline constraints does not recover the loss.")

    gf, gl = g("gold documents placed FIRST"), g("gold documents placed LAST")
    if None not in (gf, gl):
        print(f"\nM4 position sensitivity  : gold first {gf:.4f} vs gold last {gl:.4f} "
              f"(delta {gf - gl:+.4f}).")
        print("   -> Evidence position matters materially: a lost-in-the-middle effect is present."
              if abs(gf - gl) > 0.03 else
              "   -> Position has little effect at this context size.")

    d4, d8, d16, dall = (g("K=4,  unconstrained"), g("K=8,  unconstrained"),
                         g("K=16, unconstrained"), g("whole pool, unconstrained"))
    known = [x for x in (d4, d8, d16, dall) if x is not None]
    if len(known) >= 3:
        best = max(known)
        where = ["K=4", "K=8", "K=16", "whole pool"][[d4, d8, d16, dall].index(best)]
        print(f"\nMore context, clean pipe : best is {best:.4f} at {where}; "
              f"K=4 {d4 if d4 is not None else float('nan'):.4f} -> whole pool "
              f"{dall if dall is not None else float('nan'):.4f}.")
        print("   -> Even with every pipeline constraint removed, more context does not monotonically help."
              if dall is not None and d4 is not None and dall <= d4 + 0.02 else
              "   -> With a clean pipeline, more context DOES help; the ceiling was implementation, not the model.")

    out = E9 / "e9_scores.json"
    out.write_text(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("rows", "F1", "EM")}
                               for k, v in cache.items()}, indent=2), encoding="utf-8")
    print(f"\nwritten -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
