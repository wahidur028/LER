"""End-to-end conditional scoring for a cached dev300 seed cohort.

Backbone = cached {dataset}_BGE_M3_Hybrid_Rerank_rows.jsonl (predicted_answer). Conditional cascade = backbone answer
when not NOT_FOUND, else the cascade final answer. Optional comparator dirs (e.g. the always-on RECOVER rows of the
same seed) are scored on the same questions. Gold comes from the full validation files; opened only here.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_sibling = HERE.parent / "RECOVER_CONDITIONAL_FALSE_ABSTENTION_FINAL"
if _sibling.is_dir():
    sys.path.insert(0, str(_sibling))
from common import stratified_bootstrap_delta  # noqa: E402

DATASETS = ("hotpotqa", "2wiki", "musique")


def read_rows_dir(d: Path, method: str):
    out = {}
    for ds in DATASETS:
        f = d / f"{ds}_{method}_rows.jsonl"
        if not f.exists():
            continue
        for l in f.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l); out[(ds, str(r["example_id"]))] = r
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--baseline-dir", required=True, type=Path)
    p.add_argument("--cascade-rows", required=True, type=Path)
    p.add_argument("--comparator", action="append", default=[], help="LABEL=DIR=METHOD of another cached system on the same cohort")
    p.add_argument("--dataset-file", action="append", default=[])
    a = p.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
    backbone = read_rows_dir(a.baseline_dir, "BGE_M3_Hybrid_Rerank")
    needed = set(backbone)
    gold = {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1); path = Path(path); path = path if path.is_absolute() else root / path
        idk = "_id" if ds == "2wiki" else "id"
        for l in path.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l); k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
                if k in needed:
                    gold[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    miss = [k for k in needed if k not in gold]
    if miss:
        raise SystemExit(f"ERROR=gold missing for {len(miss)} questions, e.g. {miss[:3]}")
    casc = {(r["dataset"], r["example_id"]): r for r in (json.loads(l) for l in a.cascade_rows.open(encoding="utf-8") if l.strip())}
    def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
    def sc(pred, refs):
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)
    systems = {"backbone": lambda k: backbone[k]["predicted_answer"],
               "conditional_cascade": lambda k: (casc[k]["final_answer"] if k in casc else "NOT_FOUND") if nf(backbone[k]["predicted_answer"]) else backbone[k]["predicted_answer"]}
    for spec in a.comparator:
        label, d, method = spec.split("=", 2)
        rows = read_rows_dir(Path(d), method)
        systems[label] = (lambda rows: (lambda k: rows[k]["predicted_answer"] if k in rows else None))(rows)
    triggers = [k for k in needed if nf(backbone[k]["predicted_answer"])]
    missing_casc = [k for k in triggers if k not in casc]
    F1 = {n: {} for n in systems}; EM = {n: {} for n in systems}; abst = defaultdict(int); cover = defaultdict(int)
    for k in needed:
        refs = gold[k]
        for n, fn in systems.items():
            pr = fn(k)
            if pr is None:
                continue
            EM[n][k], F1[n][k] = sc(pr, refs); abst[n] += int(nf(pr)); cover[n] += 1
    def macro(m):
        by = defaultdict(list)
        for k, v in m.items(): by[k[0]].append(v)
        return {ds: sum(v) / len(v) for ds, v in by.items()}, sum(sum(v) / len(v) for v in by.values()) / len(by)
    print(f"=== cohort {a.baseline_dir.name}: n={len(needed)}, backbone triggers={len(triggers)}, cascade rows present={len(triggers)-len(missing_casc)} ===")
    for n in systems:
        if not F1[n]: continue
        per, mac = macro(F1[n]); _, mem = macro(EM[n])
        print(f"  {n:22} n={cover[n]:4d} macroF1={mac:.4f} macroEM={mem:.4f} abstentions={abst[n]:3d} | " + " ".join(f"{ds}={v:.4f}" for ds, v in sorted(per.items())))
    b = stratified_bootstrap_delta(F1["backbone"], F1["conditional_cascade"], replicates=20000, seed=20260922)
    print(f"  conditional_cascade - backbone: delta={b['delta_right_minus_left']:+.4f} ci95={[round(x, 4) for x in b['ci95']]}")
    for n in systems:
        if n in ("backbone", "conditional_cascade") or not F1[n]: continue
        b = stratified_bootstrap_delta(F1[n], F1["conditional_cascade"], replicates=20000, seed=20260922)
        print(f"  conditional_cascade - {n}: delta={b['delta_right_minus_left']:+.4f} ci95={[round(x, 4) for x in b['ci95']]} (paired on {b['n']} questions)")
    tr_ans = sum(1 for k in triggers if k in casc and not nf(casc[k]["final_answer"]))
    tr_ex = sum(1 for k in triggers if k in casc and EM["conditional_cascade"].get(k, 0) == 1)
    tr_zero = sum(1 for k in triggers if k in casc and not nf(casc[k]["final_answer"]) and F1["conditional_cascade"].get(k, 0) == 0)
    print(f"  triggers: answered={tr_ans} exact={tr_ex} zero_f1={tr_zero} remaining_abstentions={len(triggers)-tr_ans}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
