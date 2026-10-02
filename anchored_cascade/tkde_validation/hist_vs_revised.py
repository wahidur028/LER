"""Historical (LER-v1) versus revised (LER-v2) runs, question by question, per cohort.

Splits questions by whether the backbone's selected evidence is identical in both versions (same titles in
the same order -- true wherever titles are unique) or changed by the passage-identity correction. On the
identical-input split any answer difference is serving non-determinism, which calibrates how much of the
changed-input split is a correction effect. Labels everything descriptive: several components changed at
once, so differences are correction effects, not proof of one causal mechanism.

    python tkde_validation/hist_vs_revised.py --root . --cohort-seed 101
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--cohort-seed", type=int, required=True)
    ap.add_argument("--run", type=Path, default=None); ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true", help="print only the output keys (smoke tests on partial runs)")
    a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    from score_v2 import GoldV2, jl, nf, macro
    s = a.cohort_seed; U = root / "reports/recover_untouched_test_v1"; V = a.run or root / f"reports/ler_tkde_validation_v1/AV2_AV3/cohort{s}"
    gold = GoldV2([(ds, U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl") for ds in ("hotpotqa", "2wiki", "musique")])
    hb = {(r["dataset"], r["example_id"]): r for r in jl(U / f"seed{s}/backbone/backbone_rows.jsonl")}
    hc = {(r["dataset"], r["example_id"]): r for r in jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl")}
    vb = {(r["dataset"], r["example_id"]): r for r in jl(V / "backbone.jsonl")}
    vr = {(r["dataset"], r["example_id"]): r for r in jl(V / "repair.jsonl")}
    ledger = {}
    led = root / "reports/ler_tkde_validation_v1/AV1/AV1_CASE_LEDGER.csv"
    if led.exists():
        import csv
        ledger = {(r["dataset"], r["example_id"]): r["ledger_class"] for r in csv.DictReader(led.open()) if int(r["cohort"]) == s}
    res = {"cohort": s}
    split = {}
    for k, v in vb.items():
        title = {p["pid"]: p["title"] for p in v["pool"]}
        split[k] = "identical_E0" if [title[x] for x in v["e0"]] == hb[k]["selected_doc_ids"] else "changed_E0"
    res["questions_by_split"] = dict(Counter(split.values()))
    agree = Counter()
    for k in vb:
        agree[(split[k], vb[k]["answer"] == hb[k]["predicted_answer"])] += 1
    res["backbone_answer_agreement"] = {sp: {"same": agree[(sp, True)], "different": agree[(sp, False)],
                                             "same_rate": agree[(sp, True)] / max(1, agree[(sp, True)] + agree[(sp, False)])}
                                        for sp in ("identical_E0", "changed_E0")}
    ht = {k for k, r in hb.items() if nf(r["predicted_answer"])}; vt = {k for k, r in vb.items() if r["trigger"]}
    res["trigger_sets"] = {"historical": len(ht), "revised": len(vt), "both": len(ht & vt),
                           "historical_only": len(ht - vt), "revised_only": len(vt - ht)}
    common = sorted(ht & vt & set(vr))
    same = Counter()
    for k in common:
        same[(ledger.get(k, "?"), hc[k]["final_answer"] == vr[k]["arms"]["LER_MATCHED"]["answer"])] += 1
    res["repair_answer_agreement_on_common_triggers"] = {c: {"same": same[(c, True)], "different": same[(c, False)]}
                                                         for c in sorted({c for c, _ in same})}
    def e2e(bmap, rmap, getb, getr):
        f = {}
        for k, b in bmap.items():
            a_ = getb(b)
            if nf(a_) and k in rmap: a_ = getr(rmap[k])
            f[k] = gold.score(k, a_)[1]
        return macro(f)
    hist = e2e(hb, hc, lambda b: b["predicted_answer"], lambda r: r["final_answer"])
    rev = e2e(vb, vr, lambda b: b["answer"], lambda r: r["arms"]["LER_MATCHED"]["answer"])
    hb_only = macro({k: gold.score(k, b["predicted_answer"])[1] for k, b in hb.items()})
    vb_only = macro({k: gold.score(k, b["answer"])[1] for k, b in vb.items()})
    res["macro_f1"] = {"historical_backbone": hb_only[1], "revised_backbone": vb_only[1],
                       "historical_LER_v1": hist[1], "revised_LER_v2": rev[1],
                       "historical_gain": hist[1] - hb_only[1], "revised_gain": rev[1] - vb_only[1],
                       "per_dataset": {ds: {"hist_bb": hb_only[0].get(ds), "rev_bb": vb_only[0].get(ds), "hist_ler": hist[0].get(ds), "rev_ler": rev[0].get(ds)}
                                       for ds in hb_only[0]}}
    out = a.out or root / f"reports/ler_tkde_validation_v1/AV6/hist_vs_revised_cohort{s}.json"
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(res, indent=1))
    print(list(res) if a.quiet else json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
