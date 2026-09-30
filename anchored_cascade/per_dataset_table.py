"""Per-dataset EM/F1 breakdown for every system, across the dev300 seed cohorts.

Same scoring protocol as comparison_table.py: all systems re-scored from stored predictions with
cessa_phase1.evaluation.metrics_answer, MuSiQue best-over-aliases, gold opened only here.

Emits, per dataset: EM, F1, abstention count, answered count, and the paired bootstrap of the cascade
against the backbone computed WITHIN that dataset (so each dataset gets its own CI).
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
PRETTY = {"hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue"}


def load_dir(d: Path, method: str) -> dict:
    out = {}
    for ds in DATASETS:
        f = d / f"{ds}_{method}_rows.jsonl"
        if not f.exists():
            return {}
        for l in f.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                out[(ds, str(r["example_id"]))] = r["predicted_answer"]
    return out


def load_jsonl(path: Path, field: str) -> dict:
    out = {}
    for l in path.open(encoding="utf-8"):
        if l.strip():
            r = json.loads(l)
            out[(str(r["dataset"]), str(r["example_id"]))] = r[field]
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--seed", required=True)
    p.add_argument("--baseline-dir", action="append", default=[])
    p.add_argument("--baseline-jsonl", action="append", default=[])
    p.add_argument("--backbone", required=True)
    p.add_argument("--cascade-rows", required=True)
    p.add_argument("--dataset-file", action="append", default=[])
    p.add_argument("--output", type=Path, default=None)
    a = p.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1

    systems = {}
    for spec in a.baseline_dir:
        label, d, method = spec.split("=", 2)
        rows = load_dir(Path(d) if Path(d).is_absolute() else root / d, method)
        if rows:
            systems[label] = rows
    for spec in a.baseline_jsonl:
        label, path, field = spec.split("=", 2)
        systems[label] = load_jsonl(Path(path) if Path(path).is_absolute() else root / path, field)
    if a.backbone not in systems:
        raise SystemExit(f"ERROR=backbone {a.backbone!r} not loaded")
    cohort = set(systems[a.backbone])

    gold = {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1); path = Path(path); path = path if path.is_absolute() else root / path
        idk = "_id" if ds == "2wiki" else "id"
        for l in path.open(encoding="utf-8"):
            if not l.strip():
                continue
            r = json.loads(l); k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
            if k in cohort:
                gold[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]

    bb = systems[a.backbone]
    def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
    casc = {(r["dataset"], r["example_id"]): r["final_answer"]
            for r in (json.loads(l) for l in Path(a.cascade_rows).open(encoding="utf-8") if l.strip())}
    label_ours = "Anchored Cascade (ours)"
    systems[label_ours] = {k: (casc.get(k, "NOT_FOUND") if nf(bb.get(k)) else bb.get(k)) for k in cohort}

    def sc(pred, refs):
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)

    EM, F1 = defaultdict(dict), defaultdict(dict)
    for label, preds in systems.items():
        for k in cohort:
            if k in preds:
                EM[label][k], F1[label][k] = sc(preds[k], gold[k])

    order = [label_ours] + sorted((l for l in systems if l != label_ours),
                                 key=lambda l: -sum(F1[l].values()) / max(1, len(F1[l])))
    result = {}
    print(f"\n{'='*104}\nPER-DATASET RESULTS — dev300 seed {a.seed} (300 questions per dataset)\n{'='*104}")
    for ds in DATASETS:
        keys = [k for k in cohort if k[0] == ds]
        print(f"\n### {PRETTY[ds]}  (n={len(keys)})")
        print(f"{'system':38} {'EM':>7} {'F1':>7} {'answered':>9} {'abstain':>8}")
        print("-" * 72)
        for label in order:
            ks = [k for k in keys if k in F1[label]]
            if not ks:
                continue
            em = sum(EM[label][k] for k in ks) / len(ks)
            f1 = sum(F1[label][k] for k in ks) / len(ks)
            ab = sum(1 for k in ks if nf(systems[label].get(k)))
            print(f"{label:38} {em:7.4f} {f1:7.4f} {len(ks)-ab:9d} {ab:8d}")
            result.setdefault(ds, {})[label] = {"em": em, "f1": f1, "answered": len(ks) - ab, "abstain": ab}
        # within-dataset bootstrap of ours vs backbone
        sub_bb = {k: F1[a.backbone][k] for k in keys if k in F1[a.backbone]}
        sub_ours = {k: F1[label_ours][k] for k in keys if k in F1[label_ours]}
        b = stratified_bootstrap_delta(sub_bb, sub_ours, replicates=20000, seed=20260923)
        lo, hi = b["ci95"]
        print(f"  ours - backbone: delta={b['delta_right_minus_left']:+.4f} ci95=[{lo:+.4f}, {hi:+.4f}]")
        result.setdefault(ds, {})["_bootstrap_vs_backbone"] = {"delta": b["delta_right_minus_left"], "ci95": [lo, hi]}
    if a.output:
        a.output.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
