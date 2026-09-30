"""End-to-end conditional scoring on a full conditional run: normal backbone answers are preserved (by contract),
and on the triggers the cached CURRENT_RECOVER answer is compared with the cascade answer. Gold opened only here."""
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


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--conditional-rows", required=True, type=Path)
    p.add_argument("--cascade-rows", required=True, type=Path)
    p.add_argument("--dataset-file", action="append", default=[])
    a = p.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
    gold = {}
    for v in a.dataset_file:
        ds, path = v.split("=", 1); path = Path(path); path = path if path.is_absolute() else root / path
        idk = "_id" if ds == "2wiki" else "id"
        for l in path.open(encoding="utf-8"):
            if l.strip():
                r = json.loads(l); gold[(ds, str(r.get(idk) or r.get("id") or r.get("_id")))] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    rows = [json.loads(l) for l in a.conditional_rows.open(encoding="utf-8") if l.strip()]
    casc = {(r["dataset"], r["example_id"]): r for r in (json.loads(l) for l in a.cascade_rows.open(encoding="utf-8") if l.strip())}
    def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
    def sc(pred, refs):
        if pred is None or nf(pred): return 0.0, 0.0
        return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)
    F1 = {k: {} for k in ("backbone", "conditional_recover", "conditional_cascade")}; EM = {k: {} for k in F1}
    changed_normal = 0; abst = defaultdict(int)
    for r in rows:
        k = (r["dataset"], r["example_id"]); refs = gold[k]
        if r["triggered"] and k not in casc:
            raise SystemExit(f"ERROR=cascade row missing for trigger {k}")
        preds = {"backbone": r["backbone_answer"], "conditional_recover": r["final_answer"],
                 "conditional_cascade": casc[k]["final_answer"] if r["triggered"] else r["backbone_answer"]}
        if not r["triggered"] and preds["conditional_cascade"] != r["backbone_answer"]:
            changed_normal += 1
        for n, pr in preds.items():
            EM[n][k], F1[n][k] = sc(pr, refs); abst[n] += int(nf(pr))
    def macro(m):
        by = defaultdict(list)
        for k, v in m.items(): by[k[0]].append(v)
        return {ds: sum(v) / len(v) for ds, v in by.items()}, sum(sum(v) / len(v) for v in by.values()) / len(by)
    print(f"=== END-TO-END conditional scoring, n={len(rows)} questions, triggers={sum(r['triggered'] for r in rows)} ===")
    for n in F1:
        per, mac = macro(F1[n]); _, mem = macro(EM[n])
        print(f"  {n:20} macroF1={mac:.4f} macroEM={mem:.4f} abstentions={abst[n]:3d} | " + " ".join(f"{ds}={v:.4f}" for ds, v in sorted(per.items())))
    for left, right in (("backbone", "conditional_cascade"), ("conditional_recover", "conditional_cascade"), ("backbone", "conditional_recover")):
        b = stratified_bootstrap_delta(F1[left], F1[right], replicates=20000, seed=20260922)
        print(f"  {right} - {left}: delta={b['delta_right_minus_left']:+.4f} ci95={[round(x, 4) for x in b['ci95']]}")
    print(f"  normal backbone answers changed by cascade = {changed_normal}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
