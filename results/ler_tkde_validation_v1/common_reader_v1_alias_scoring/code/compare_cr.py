"""Checks and comparisons for the CR-v1 scoring update (CPU only; reads outputs and frozen records; writes ../checks/).

  1 reproduction    outputs/existing/analysis == frozen common_reader_v1/analysis (validation.json: runtime_s only)
  2 resources       resource, cache, memory and displayed-passage files, and every resource contrast row, identical
                    under A and B
  3 independent     every saved answer in policy_scores.csv rescored outside the harness (score_v2.GoldV2, references
                    extended in place from alias_refs.json): equals the B (project) and D (official) columns
  4 evaluator       D's 2Wiki EM/F1 == the authors' update_answer() on every non-abstained 2Wiki answer
  5 timing          on every triggered question-execution, LER's measured unit time >= TOP4 unit time + selection time
                    (which contains the cross-encoder time) + repair read time
  6 changes         every accuracy contrast (95% and 97.5%), per-execution contrast, execution-variation value,
                    policy level and transition count, A -> B (primary) and C -> D (alternative normaliser)

    python compare_cr.py   -> ../checks/*.json, ../checks/*.csv
"""
from __future__ import annotations
import csv, importlib.util, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"
CR = V / "common_reader_v1"
BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "outputs"; CHK = BASE / "checks"; CHK.mkdir(exist_ok=True)
FROZEN = CR / "analysis"; A_ = OUT / "existing/analysis"; B_ = OUT / "aliases/analysis"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
for p in (str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
EXECS = [(c, e) for c in ("101", "102", "103") for e in (1, 2, 3)]


def rd(p): return list(csv.DictReader(open(p, encoding="utf-8")))
def status(lo, hi): return "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"
def wj(name, o): (CHK / name).write_text(json.dumps(o, indent=1, default=str))


def wc(name, rows):
    if not rows: (CHK / name).write_text(""); return
    with open(CHK / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def reproduction():
    res = {}
    for p in sorted(FROZEN.iterdir()):
        q = A_ / p.name
        if p.name == "validation.json":
            a, b = json.loads(p.read_text()), json.loads(q.read_text())
            res[p.name] = {"differing_keys": [k for k in a if a[k] != b.get(k)]}
            res[p.name]["pass"] = res[p.name]["differing_keys"] == ["runtime_s"]
        else:
            res[p.name] = {"identical": p.read_bytes() == q.read_bytes()}; res[p.name]["pass"] = res[p.name]["identical"]
    vb = json.loads((B_ / "validation.json").read_text())
    out = {"files": res, "pass": all(v["pass"] for v in res.values()),
           "aliases_validation": {"status": vb["status"], "checks_passed": sum(1 for c in vb["checks"] if c.get("pass")), "checks": len(vb["checks"])}}
    wj("1_reproduction.json", out); return out


def resources():
    files = {f: (A_ / f).read_bytes() == (B_ / f).read_bytes() for f in ("resources.csv", "cache.csv", "memory.csv", "displayed_passages.csv")}
    ra = [r for r in rd(A_ / "paired_contrasts.csv") if r["kind"] == "resource"]; rb = [r for r in rd(B_ / "paired_contrasts.csv") if r["kind"] == "resource"]
    out = {"files_identical": files, "resource_contrast_rows": len(ra), "resource_contrast_rows_identical": ra == rb}
    out["pass"] = all(files.values()) and out["resource_contrast_rows_identical"]
    wj("2_resources.json", out); return out


def independent():
    from score_v2 import GoldV2
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(V / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
    G = {}
    for c in ("101", "102", "103"):
        g = GoldV2([(ds, ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl") for ds in ("hotpotqa", "2wiki", "musique")])
        for (ds, qid), refs in g.refs.items():
            if ds == "2wiki":
                for x in extra.get(qid, []):
                    if x not in refs: refs.append(x)
        G[c] = g
    n = bad = 0; ex = []
    for r in rd(B_ / "policy_scores.csv"):
        g = G[r["cohort"]]; k = (r["dataset"], r["example_id"])
        p = g.score(k, r["answer"], "project"); o = g.score(k, r["answer"], "official"); n += 1
        got = (float(r["em"]), float(r["f1"]), float(r["em_official"]), float(r["f1_official"]))
        if any(abs(x - y) > 1e-12 for x, y in zip(got, (p[0], p[1], o[0], o[1]))):
            bad += 1
            if len(ex) < 10: ex.append({**r, "independent": [p, o]})
    out = {"rows": n, "mismatches": bad, "examples": ex, "pass": bad == 0}
    wj("3_independent_rescoring.json", out); return out


def evaluator():
    sys.modules.setdefault("ujson", json)   # the evaluator uses ujson only for file I/O; as in alias_sensitivity_v1/code/validate_vs_evaluator.py
    spec = importlib.util.spec_from_file_location("wiki_eval_v11", V / "alias_sensitivity_v1/downloads/2wikimultihop_evaluate_v1.1.py")
    ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
    from score_v2 import GoldV2, nf
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(V / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
    refs = {}
    for c in ("101", "102", "103"):
        g = GoldV2([("2wiki", ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/2wiki_test500_seed{c}.jsonl")])
        for (ds, qid), rr in g.refs.items(): refs[qid] = list(rr) + [x for x in extra.get(qid, []) if x not in rr]
    n = bad = abst = 0; ex = []
    for r in rd(B_ / "policy_scores.csv"):
        if r["dataset"] != "2wiki": continue
        if nf(r["answer"]): abst += 1; continue
        m = {"em": 0, "f1": 0, "prec": 0, "recall": 0}; ev.update_answer(m, r["answer"], set(refs[r["example_id"]])); n += 1
        if (float(r["em_official"]), float(r["f1_official"])) != (float(m["em"]), float(m["f1"])):
            bad += 1
            if len(ex) < 10: ex.append({"id": r["example_id"], "answer": r["answer"], "ours": [r["em_official"], r["f1_official"]], "evaluator": [m["em"], m["f1"]]})
    out = {"answers_compared": n, "abstentions_skipped": abst, "mismatches": bad, "examples": ex, "pass": bad == 0}
    wj("4_evaluator_identity.json", out); return out


def timing():
    n = viol = 0; gaps = []; worst = None
    for c, e in EXECS:
        for l in open(CR / f"c{c}_e{e}/rows.jsonl", encoding="utf-8"):
            r = json.loads(l)
            if not r["LER"]["triggered"]: continue
            rp = r["steps"]["LER_REPAIR"]; ut = r["unit_wall_s"]
            inner = ut["TOP4"] + rp["selection_s"] + rp["read_wall_s"]
            gap = ut["LER"] - inner; n += 1; gaps.append(gap)
            ok = gap >= -1e-6 and rp["ce_score_s"] <= rp["selection_s"] + 1e-9
            if not ok:
                viol += 1; worst = worst or {"exec": f"c{c}_e{e}", "id": r["example_id"], "LER": ut["LER"], "TOP4": ut["TOP4"], "sel": rp["selection_s"], "read": rp["read_wall_s"]}
    gaps.sort()
    out = {"triggered_question_executions": n, "violations": viol, "first_violation": worst,
           "residual_s (LER unit - TOP4 unit - selection - repair read)": {"min": gaps[0], "median": gaps[len(gaps) // 2], "max": gaps[-1]},
           "statement": "LER's measured unit time starts at TOP4's first request and ends at its final answer; it contains TOP4, "
                        "the transition, ler_select (selection_s, which contains the cross-encoder time ce_score_s) and the repair read.",
           "pass": viol == 0}
    wj("5_timing_inclusion.json", out); return out


def changes():
    VAR = {"f1": "A->B", "em": "A->B", "f1_official": "C->D"}
    ka = lambda r: (r["contrast"], r["metric"], r["population"])
    A = {ka(r): r for r in rd(A_ / "paired_contrasts.csv") if r["kind"] == "accuracy"}
    B = {ka(r): r for r in rd(B_ / "paired_contrasts.csv") if r["kind"] == "accuracy"}
    rows = []
    for k, a in A.items():
        b = B[k]; d0, d1 = float(a["delta"]), float(b["delta"])
        row = {"contrast": k[0], "metric": k[1], "population": k[2], "variants": VAR.get(k[1], "?"), "role": a["role"],
               "delta_before": d0, "delta_after": d1, "delta_change": d1 - d0}
        ch = []
        for lvl in ("95", "97.5"):
            lo0, hi0, lo1, hi1 = (float(a[f"ci{lvl}_lo"]), float(a[f"ci{lvl}_hi"]), float(b[f"ci{lvl}_lo"]), float(b[f"ci{lvl}_hi"]))
            row[f"ci{lvl}_before"] = f"[{lo0:+.4f}, {hi0:+.4f}]"; row[f"ci{lvl}_after"] = f"[{lo1:+.4f}, {hi1:+.4f}]"
            row[f"status{lvl}_before"], row[f"status{lvl}_after"] = status(lo0, hi0), status(lo1, hi1)
            if status(lo0, hi0) != status(lo1, hi1): ch.append(f"{lvl}% status")
        if (d0 > 0) != (d1 > 0): ch.append("sign")
        row["decision_before"], row["decision_after"] = a["decision_97.5"], b["decision_97.5"]
        if a["decision_97.5"] != b["decision_97.5"]: ch.append("decision")
        row["changed"] = "; ".join(ch); rows.append(row)
    wc("6a_contrast_changes.csv", rows)
    kp = lambda r: (r["contrast"], r["metric"], r["kind"], r["cohort"], r["execution"])
    PA = {kp(r): r for r in rd(A_ / "per_execution_contrasts.csv") if r["kind"] == "accuracy"}
    PB = {kp(r): r for r in rd(B_ / "per_execution_contrasts.csv") if r["kind"] == "accuracy"}
    prow = []
    for k, a in PA.items():
        b = PB[k]; ch = []
        for lvl in ("95", "97.5"):
            if status(float(a[f"ci{lvl}_lo"]), float(a[f"ci{lvl}_hi"])) != status(float(b[f"ci{lvl}_lo"]), float(b[f"ci{lvl}_hi"])): ch.append(f"{lvl}% status")
        if (float(a["delta"]) > 0) != (float(b["delta"]) > 0): ch.append("sign")
        prow.append({"contrast": k[0], "metric": k[1], "cohort": k[3], "execution": k[4], "variants": VAR.get(k[1], "?"),
                     "delta_before": float(a["delta"]), "delta_after": float(b["delta"]),
                     "ci95_before": f"[{float(a['ci95_lo']):+.4f}, {float(a['ci95_hi']):+.4f}]", "ci95_after": f"[{float(b['ci95_lo']):+.4f}, {float(b['ci95_hi']):+.4f}]",
                     "changed": "; ".join(ch)})
    wc("6b_per_execution_changes.csv", prow)
    ea, eb = json.loads((A_ / "execution_variation.json").read_text()), json.loads((B_ / "execution_variation.json").read_text())
    erows = []
    for x, y in zip(ea, eb):
        for k in x:
            if x[k] != y[k]: erows.append({"item": json.dumps({kk: x[kk] for kk in ("contrast", "metric", "cohort", "policy") if kk in x}), "field": k,
                                           "before": json.dumps(x[k]), "after": json.dumps(y[k])})
    wc("6c_execution_variation_changes.csv", erows)
    la = {(r["policy"], r["metric"]): r for r in rd(A_ / "policy_levels.csv")}; lb = {(r["policy"], r["metric"]): r for r in rd(B_ / "policy_levels.csv")}
    lrows = []
    for k, a in la.items():
        for col, v in a.items():
            if col in ("policy", "metric"): continue
            lrows.append({"policy": k[0], "metric": k[1], "column": col, "before": v, "after": lb[k][col],
                          "variants": "A->B" if k[1] in ("f1", "em") else "C->D", "changed": v != lb[k][col]})
    wc("6d_policy_level_changes.csv", lrows)
    ta = {(r["policy"], r["unit"]): r for r in rd(A_ / "transitions_vs_top4.csv")}; tb = {(r["policy"], r["unit"]): r for r in rd(B_ / "transitions_vs_top4.csv")}
    trows = [{"policy": k[0], "unit": k[1], "category": col, "before": v, "after": tb[k][col], "change": (int(tb[k][col] or 0) - int(v or 0))}
             for k, a in ta.items() for col, v in a.items() if col not in ("policy", "unit") and v != tb[k][col]]
    wc("6e_transition_changes.csv", trows)
    summ = {"accuracy_contrasts": len(rows), "with_any_change": sum(1 for r in rows if r["changed"]),
            "changes": [{k: r[k] for k in ("contrast", "metric", "population", "variants", "role", "delta_before", "delta_after", "ci95_before", "ci95_after",
                                           "ci97.5_before", "ci97.5_after", "decision_before", "decision_after", "changed")} for r in rows if r["changed"]],
            "primary": [{k: r[k] for k in ("contrast", "delta_before", "delta_after", "ci97.5_before", "ci97.5_after", "decision_before", "decision_after")}
                        for r in rows if r["role"] == "PRIMARY"],
            "per_execution_contrasts": len(prow), "per_execution_with_change": [r for r in prow if r["changed"]],
            "execution_variation_fields_changed": len(erows), "policy_level_cells_changed": sum(1 for r in lrows if r["changed"]),
            "transition_cells_changed": len(trows)}
    wj("6_changes_summary.json", summ); return summ


def main() -> int:
    r = {"1_reproduction": reproduction(), "2_resources": resources(), "3_independent": independent(), "4_evaluator": evaluator(), "5_timing": timing()}
    s = changes()
    allp = all(v["pass"] for v in r.values())
    wj("checks_summary.json", {**{k: v["pass"] for k, v in r.items()}, "all_pass": allp})
    print(json.dumps({k: v["pass"] for k, v in r.items()}), "all_pass", allp)
    print(json.dumps({k: s[k] for k in ("accuracy_contrasts", "with_any_change", "per_execution_contrasts", "execution_variation_fields_changed",
                                        "policy_level_cells_changed", "transition_cells_changed")}))
    return 0 if allp else 1


if __name__ == "__main__":
    raise SystemExit(main())
