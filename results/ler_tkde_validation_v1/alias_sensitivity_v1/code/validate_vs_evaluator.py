"""Check that variant C/D 2Wiki answer scoring equals the authors' evaluator on the same reference sets (CPU only).

    python validate_vs_evaluator.py [--alias-refs ../mapping/alias_refs.json] --out ../outputs/validation_evaluator_<refs>.json

For every non-abstained 2Wiki prediction in the saved four-policy outputs (all four policies) and the main
answer-recovery outputs (baseline, LER, whole pool; cohorts 101-103), the reference set is the frozen answer (plus the
official extra references when --alias-refs is given). Our score: score_v2.GoldV2.score(k, pred, "official"), with the
same reference list. Evaluator: update_answer() from 2wikimultihop_evaluate_v1.1.py (downloaded, read in full),
which returns max EM and max F1 over the set. A synthetic block adds hand-built alias cases (punctuation, articles,
yes/no, multi-reference maxima) to exercise the maximum. Abstentions (NOT_FOUND) are excluded: our convention scores
them 0, the evaluator would score the literal string.
"""
from __future__ import annotations
import argparse, csv, importlib.util, json, sys
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"); TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
V = ROOT / "reports/ler_tkde_validation_v1"; A = V / "alias_sensitivity_v1"
sys.path[:0] = [str(TV), str(TV.parent), str(ROOT)]


def load_evaluator():
    sys.modules.setdefault("ujson", json)
    spec = importlib.util.spec_from_file_location("wiki_eval_v11", A / "downloads/2wikimultihop_evaluate_v1.1.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--alias-refs", type=Path); ap.add_argument("--out", type=Path, required=True); a = ap.parse_args()
    ev = load_evaluator()
    from score_v2 import GoldV2, nf
    extra = json.load(open(a.alias_refs)) if a.alias_refs else {}
    gold = {}
    for c in ("101", "102", "103"):
        g = GoldV2([("2wiki", ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/2wiki_test500_seed{c}.jsonl")])
        for k, refs in g.refs.items():
            gold[k[1]] = (g, list(refs) + [x for x in extra.get(k[1], []) if x not in refs])
    preds = []
    for r in csv.DictReader(open(V / "review_closure_v1/four_policy/analysis/policy_scores.csv", encoding="utf-8")):
        if r["dataset"] == "2wiki": preds.append((f"four_policy:{r['policy']}", r["example_id"], r["answer"]))
    for c in ("101", "102", "103"):
        for l in open(V / f"AV2_AV3/cohort{c}/backbone.jsonl", encoding="utf-8"):
            b = json.loads(l)
            if b["dataset"] == "2wiki": preds.append(("main:baseline", b["example_id"], b["answer"]))
        for l in open(V / f"AV2_AV3/cohort{c}/repair.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if r["dataset"] == "2wiki":
                for arm, x in r["arms"].items(): preds.append((f"main:{arm}", r["example_id"], x["answer"]))
    n = mism = abst = 0; examples = []
    for src, qid, p in preds:
        if p is None or nf(p): abst += 1; continue
        g, refs = gold[qid]
        saved = g.refs[("2wiki", qid)]; g.refs[("2wiki", qid)] = refs
        ours = g.score(("2wiki", qid), p, "official"); g.refs[("2wiki", qid)] = saved
        m = {"em": 0, "f1": 0, "prec": 0, "recall": 0}; ev.update_answer(m, p, set(refs))
        n += 1
        if (float(ours[0]), float(ours[1])) != (float(m["em"]), float(m["f1"])):
            mism += 1
            if len(examples) < 20: examples.append({"source": src, "id": qid, "pred": p, "refs": refs, "ours": ours, "evaluator": [m["em"], m["f1"]]})
    synth = [("The U.S.", ["United States", "U.S.", "USA"]), ("yes", ["yes"]), ("no", ["yes"]), ("an apple pie", ["Apple pie", "pie"]),
             ("Paris, France", ["Paris", "Paris France"]), ("Jean-Luc", ["Jean Luc", "Jean-Luc Picard"]), ("noanswer", ["noanswer"]),
             ("British", ["United Kingdom", "British", "UK"]), ("1999", ["1 January 1999", "1999"]), ("Ångström", ["Angstrom", "Ångström"])]
    smism = 0
    g0 = next(iter(gold.values()))[0]; k0 = ("2wiki", next(iter(gold)))
    for p, refs in synth:
        saved = g0.refs[k0]; g0.refs[k0] = refs; ours = g0.score(k0, p, "official"); g0.refs[k0] = saved
        m = {"em": 0, "f1": 0, "prec": 0, "recall": 0}; ev.update_answer(m, p, set(refs))
        if (float(ours[0]), float(ours[1])) != (float(m["em"]), float(m["f1"])): smism += 1; examples.append({"synthetic": p, "refs": refs, "ours": ours, "evaluator": [m["em"], m["f1"]]})
    res = {"reference_sets": "frozen answer + official extra references" if a.alias_refs else "frozen answer only (existing references)",
           "predictions_compared": n, "abstentions_excluded": abst, "mismatches": mism, "synthetic_cases": len(synth), "synthetic_mismatches": smism,
           "status": "PASS" if mism == 0 and smism == 0 else "FAIL", "examples": examples,
           "evaluator": "2wikimultihop_evaluate_v1.1.py update_answer (answer task only; supporting-fact and evidence tasks not used)"}
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False)); print(json.dumps({k: res[k] for k in ("predictions_compared", "mismatches", "synthetic_mismatches", "status")}))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
