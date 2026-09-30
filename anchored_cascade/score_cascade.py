"""Post-prediction scoring of a cascade run against gold (gold opened only here, after all predictions exist).

Reports, on the frozen trigger population:
  * trigger-subset F1 / EM for: backbone (all zero by construction), CURRENT_RECOVER comparator (cached),
    cascade final, cascade stage-1-only, and other cached controls when present;
  * exact / partial / zero-F1 rescues and remaining abstentions;
  * gold-doc coverage of incumbent vs augmented evidence (evidence diagnostics);
  * cost: generation calls, cross-encoder pairs, latency, versus the comparator's retrieval calls;
  * paired stratified bootstrap (equal dataset weight) cascade minus CURRENT_RECOVER.
Uses the archived project's official answer normalization (cessa_phase1.evaluation.metrics_answer); MuSiQue takes
the best score over answer aliases.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_sibling = HERE.parent / "RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL"
if _sibling.is_dir():
    sys.path.insert(0, str(_sibling))
from common import stratified_bootstrap_delta  # noqa: E402


def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--rows", required=True, type=Path)
    p.add_argument("--dataset-file", action="append", default=[])
    p.add_argument("--output", type=Path, default=None)
    a = p.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark

    rows = [json.loads(l) for l in a.rows.open(encoding="utf-8") if l.strip()]
    needed = {(r["dataset"], r["example_id"]) for r in rows}
    gold_ans, gold_docs = {}, {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1); path = Path(path); path = path if path.is_absolute() else root / path
        idk = "_id" if ds == "2wiki" else "id"
        for e in load_benchmark(ds, path):
            if (ds, str(e.example_id)) in needed:
                gold_docs[(ds, str(e.example_id))] = {tnorm(x) for x in (e.supporting_facts or [])}
        for l in path.open(encoding="utf-8"):
            if not l.strip():
                continue
            r = json.loads(l); k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
            if k in needed:
                gold_ans[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    miss = [k for k in needed if k not in gold_ans]
    if miss:
        raise SystemExit(f"ERROR=gold missing for {len(miss)} rows, e.g. {miss[:3]}")

    def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
    def sc(pred, refs):
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)
    def cov(ids, gold):
        s = {tnorm(x) for x in ids}
        if not gold: return "nogold"
        h = len(gold & s); return "full" if h == len(gold) else ("partial" if h else "none")

    systems = {"cascade_final": lambda r: r["final_answer"],
               "cascade_stage1_only": lambda r: (r["stage1"] or {}).get("answer"),
               "current_recover": lambda r: r["comparator"].get("current_recover")}
    for extra in ["query_rewrite_bge", "larger_bge_pool", "same_evidence_retry", "bge_evidence_learned_context"]:
        if any(r["comparator"].get(extra) is not None for r in rows):
            systems[extra] = (lambda ex: (lambda r: r["comparator"].get(ex)))(extra)

    per = defaultdict(lambda: defaultdict(float)); f1map = defaultdict(dict); emmap = defaultdict(dict)
    resc = defaultdict(Counter); evid = Counter(); stage = Counter(); reasons = Counter()
    for r in rows:
        k = (r["dataset"], r["example_id"]); refs = gold_ans[k]; g = gold_docs.get(k, set())
        for name, fn in systems.items():
            pred = fn(r); em, f1 = sc(pred, refs)
            f1map[name][k] = f1; emmap[name][k] = em
            s = per[name]; s["n"] += 1; s["em"] += em; s["f1"] += f1; s["answered"] += int(pred is not None and not nf(pred))
            if pred is not None and not nf(pred):
                resc[name]["exact" if em == 1 else ("partial" if f1 > 0 else "zero_f1")] += 1
        evid[("incumbent", cov(r["incumbent_doc_ids"], g))] += 1
        if r.get("stage2"):
            evid[("stage2_augmented", cov(r["stage2"]["doc_ids"], g))] += 1
        stage[r["final_stage"]] += 1
        for st in ("stage1", "stage2"):
            if r.get(st): reasons[(st, r[st].get("reason", "?"))] += 1
    # macro (equal dataset weight)
    def macro(name, key):
        by = defaultdict(list)
        for k, v in (f1map if key == "f1" else emmap)[name].items(): by[k[0]].append(v)
        return sum(sum(v) / len(v) for v in by.values()) / len(by)
    print(f"=== trigger-subset results, n={len(rows)} ===")
    print(f"{'system':28} {'answered':>8} {'exact':>6} {'partial':>8} {'zeroF1':>7} {'microF1':>8} {'macroF1':>8} {'macroEM':>8}")
    for name in systems:
        s = per[name]
        print(f"{name:28} {int(s['answered']):8d} {resc[name]['exact']:6d} {resc[name]['partial']:8d} {resc[name]['zero_f1']:7d} {s['f1']/s['n']:8.4f} {macro(name,'f1'):8.4f} {macro(name,'em'):8.4f}")
    print("\n=== per-dataset macro F1 (cascade_final vs current_recover) ===")
    byds = defaultdict(lambda: defaultdict(list))
    for name in ("cascade_final", "current_recover"):
        for k, v in f1map[name].items(): byds[k[0]][name].append(v)
    for ds, d in sorted(byds.items()):
        print(f"  {ds:9} n={len(d['cascade_final']):3d}  cascade={sum(d['cascade_final'])/len(d['cascade_final']):.4f}  current_recover={sum(d['current_recover'])/len(d['current_recover']):.4f}")
    b = stratified_bootstrap_delta(f1map["current_recover"], f1map["cascade_final"], replicates=20000, seed=20260922)
    print(f"\n=== paired stratified bootstrap: cascade_final - current_recover (macro F1) ===\n  delta={b['delta_right_minus_left']:+.4f} ci95={[round(x,4) for x in b['ci95']]} n={b['n']}")
    b1 = stratified_bootstrap_delta(f1map["current_recover"], f1map["cascade_stage1_only"], replicates=20000, seed=20260922)
    print(f"  stage1_only - current_recover: delta={b1['delta_right_minus_left']:+.4f} ci95={[round(x,4) for x in b1['ci95']]}")
    print("\n=== evidence coverage of gold docs ===")
    for k, v in sorted(evid.items()): print("  ", k, v)
    print("\n=== final stage distribution ===", dict(stage))
    print("=== reader outcome reasons ===")
    for k, v in sorted(reasons.items()): print("  ", k, v)
    n = len(rows)
    gen = sum(r["total_generation_calls"] for r in rows) / n; ce = sum(r["total_cross_encoder_pairs"] for r in rows) / n
    lat = sum(r["total_latency_ms"] for r in rows) / n / 1000
    cr = [r["comparator"] for r in rows]
    cr_retr = sum(float(c.get("current_recover_retrieval_calls") or 0) for c in cr) / n
    cr_gen = sum(float(c.get("current_recover_generation_calls") or 0) for c in cr) / n
    cr_lat = sum(float(c.get("current_recover_latency_ms") or 0) for c in cr) / n / 1000
    print(f"\n=== cost per trigger ===\n  cascade        : retrieval calls=0, cross-encoder pairs={ce:.1f}, generation calls={gen:.2f}, latency={lat:.1f}s")
    print(f"  current_recover: retrieval calls={cr_retr:.1f}, generation calls={cr_gen:.2f}, latency={cr_lat:.1f}s")
    if a.output:
        a.output.write_text(json.dumps({"n": n, "systems": {k: dict(v) for k, v in per.items()}, "rescues": {k: dict(v) for k, v in resc.items()},
                                        "bootstrap_cascade_minus_current_recover": b, "bootstrap_stage1_minus_current_recover": b1,
                                        "evidence": {str(k): v for k, v in evid.items()}, "final_stage": dict(stage),
                                        "cost": {"cascade": {"ce_pairs": ce, "gen": gen, "latency_s": lat}, "current_recover": {"retrieval": cr_retr, "gen": cr_gen, "latency_s": cr_lat}}},
                                       indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
