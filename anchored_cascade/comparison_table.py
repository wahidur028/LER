"""Full comparison table: every cached baseline on the dev300 cohort vs the Anchored Recovery Cascade.

All systems are re-scored here with the SAME official scorer (cessa_phase1.evaluation.metrics_answer), so the
numbers are directly comparable and do not depend on each run's own cached em/f1 fields. MuSiQue takes the best
score over answer aliases. Macro = equal weight per dataset. Gold is opened only in this script, after prediction.

The cascade is a conditional system: backbone answer when the backbone did not abstain, cascade answer otherwise.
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


def load_method(d: Path, method: str) -> dict:
    """{(dataset, example_id): row} for a cached *_rows.jsonl method, or {} if absent."""
    out = {}
    for ds in DATASETS:
        f = d / f"{ds}_{method}_rows.jsonl"
        if not f.exists():
            return {}
        for l in f.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                out[(ds, str(r["example_id"]))] = r
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--baseline-dir", action="append", default=[], help="LABEL=DIR=METHOD for each cached system")
    p.add_argument("--baseline-jsonl", action="append", default=[], help="LABEL=PATH=FIELD for a cached system stored as one JSONL with dataset/example_id/<FIELD>")
    p.add_argument("--backbone", required=True, help="LABEL of the system used as the conditional backbone")
    p.add_argument("--cascade-rows", action="append", default=[], help="LABEL=PATH to cascade_rows.jsonl")
    p.add_argument("--dataset-file", action="append", default=[])
    p.add_argument("--cohort-from", default=None, help="LABEL whose question ids define the cohort (default: backbone)")
    p.add_argument("--output", type=Path, default=None)
    a = p.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1

    loaded, missing = {}, []
    for spec in a.baseline_dir:
        label, d, method = spec.split("=", 2)
        rows = load_method(Path(d) if Path(d).is_absolute() else root / d, method)
        if rows:
            loaded[label] = rows
        else:
            missing.append(label)
    for spec in a.baseline_jsonl:
        label, path, field = spec.split("=", 2)
        path = Path(path) if Path(path).is_absolute() else root / path
        rows = {}
        for l in path.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                rows[(str(r["dataset"]), str(r["example_id"]))] = {"predicted_answer": r[field]}
        if rows:
            loaded[label] = rows
        else:
            missing.append(label)
    if a.backbone not in loaded:
        raise SystemExit(f"ERROR=backbone {a.backbone!r} not loaded")
    cohort = set(loaded[a.cohort_from or a.backbone])

    gold, gold_docs = {}, {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1); path = Path(path); path = path if path.is_absolute() else root / path
        idk = "_id" if ds == "2wiki" else "id"
        for l in path.open(encoding="utf-8"):
            if not l.strip():
                continue
            r = json.loads(l); k = (ds, str(r.get(idk) or r.get("id") or r.get("_id")))
            if k in cohort:
                gold[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    if len(gold) < len(cohort):
        raise SystemExit(f"ERROR=gold missing for {len(cohort)-len(gold)} of {len(cohort)} questions")

    def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
    def sc(pred, refs):
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)

    systems = {}   # label -> {key: answer}
    extras = {}    # label -> dict of extra columns
    for label, rows in loaded.items():
        systems[label] = {k: rows[k]["predicted_answer"] for k in cohort if k in rows}
        sr = [float(rows[k].get("support_recall", 0) or 0) for k in cohort if k in rows and "support_recall" in rows[k]]
        extras[label] = {"support_recall": sum(sr) / len(sr) if sr else None, "kind": "always-on"}
    bb = systems[a.backbone]
    for spec in a.cascade_rows:
        label, path = spec.split("=", 1)
        casc = {(r["dataset"], r["example_id"]): r for r in (json.loads(l) for l in Path(path).open(encoding="utf-8") if l.strip())}
        cov = sum(1 for k in cohort if nf(bb.get(k)) and k in casc)
        tot = sum(1 for k in cohort if nf(bb.get(k)))
        systems[label] = {k: (casc[k]["final_answer"] if (k in casc) else "NOT_FOUND") if nf(bb.get(k)) else bb.get(k) for k in cohort if k in bb}
        gen = sum(r["total_generation_calls"] for r in casc.values()) / max(1, len(casc))
        ce = sum(r["total_cross_encoder_pairs"] for r in casc.values()) / max(1, len(casc))
        lat = sum(r["total_latency_ms"] for r in casc.values()) / max(1, len(casc)) / 1000
        extras[label] = {"support_recall": None, "kind": "conditional", "trigger_coverage": f"{cov}/{tot}",
                         "gen_per_trigger": gen, "ce_per_trigger": ce, "lat_per_trigger_s": lat}

    F1, EM, ABST = {}, {}, {}
    for label, preds in systems.items():
        F1[label], EM[label] = {}, {}
        ABST[label] = 0
        for k, pr in preds.items():
            EM[label][k], F1[label][k] = sc(pr, gold[k]); ABST[label] += int(nf(pr))

    def macro(m):
        by = defaultdict(list)
        for k, v in m.items(): by[k[0]].append(v)
        return {ds: sum(v) / len(v) for ds, v in by.items()}, (sum(sum(v) / len(v) for v in by.values()) / len(by) if by else 0.0)

    order = sorted(systems, key=lambda l: -macro(F1[l])[1])
    print(f"=== FULL COMPARISON on the dev300 cohort, n={len(cohort)} questions ({len(cohort)//3} per dataset) ===")
    print("all systems re-scored with cessa_phase1.evaluation.metrics_answer; macro = equal dataset weight\n")
    hdr = f"{'system':34} {'type':12} {'macroEM':>8} {'macroF1':>8} {'hotpot':>7} {'2wiki':>7} {'musique':>8} {'abst':>5} {'supRec':>7}"
    print(hdr); print("-" * len(hdr))
    for label in order:
        per, mac = macro(F1[label]); _, mem = macro(EM[label])
        sr = extras[label].get("support_recall")
        print(f"{label:34} {extras[label]['kind']:12} {mem:8.4f} {mac:8.4f} {per.get('hotpotqa',0):7.4f} {per.get('2wiki',0):7.4f} {per.get('musique',0):8.4f} {ABST[label]:5d} {(f'{sr:.4f}' if sr is not None else '-'):>7}")

    casc_labels = [s.split("=", 1)[0] for s in a.cascade_rows]
    if casc_labels:
        main = casc_labels[0]
        print(f"\n=== paired stratified bootstrap vs {main} (20,000 replicates, seed 20260923) ===")
        for label in order:
            if label == main:
                continue
            common = {k: F1[label][k] for k in F1[label] if k in F1[main]}
            if len(common) < len(cohort) * 0.9:
                continue
            b = stratified_bootstrap_delta(common, {k: F1[main][k] for k in common}, replicates=20000, seed=20260923)
            lo, hi = b["ci95"]
            sig = "significant" if lo > 0 else ("n.s." if hi > 0 else "WORSE")
            print(f"  {main} - {label:32} delta={b['delta_right_minus_left']:+.4f} ci95=[{lo:+.4f}, {hi:+.4f}]  {sig}")
        print("\n=== cost of the conditional branch (per triggered question) ===")
        for label in casc_labels:
            e = extras[label]
            print(f"  {label:32} triggers covered={e['trigger_coverage']:>9}  retrieval calls=0  cross-encoder pairs={e['ce_per_trigger']:.1f}  generation calls={e['gen_per_trigger']:.2f}  latency={e['lat_per_trigger_s']:.1f}s")
    if missing:
        print(f"\nNOTE: no cached rows found for: {', '.join(missing)}")
    if a.output:
        a.output.write_text(json.dumps({"n": len(cohort),
                                        "systems": {l: {"macro_f1": macro(F1[l])[1], "macro_em": macro(EM[l])[1],
                                                        "per_dataset_f1": macro(F1[l])[0], "abstentions": ABST[l],
                                                        **{k: v for k, v in extras[l].items() if v is not None}} for l in order}},
                                       indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
