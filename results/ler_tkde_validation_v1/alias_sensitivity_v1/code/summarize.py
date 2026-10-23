"""Summaries for the post hoc 2Wiki alias sensitivity (variants A-D). Reads only outputs/ and archived files.

    python summarize.py      -> outputs/summary/*.csv, summary.json

contrast_changes.csv    every contrast found in any output (JSON: dicts with "delta" and ci* intervals; CSV: delta or
                        difference with *_lo/*_hi or *_low/*_high columns), existing -> aliases (A->B for project rows,
                        C->D for official rows; S17 tables C->D from tables_C/tables_D), with the zero-exclusion status
                        before and after and a flag when the sign or the status changes.
main_recovery.csv       E1 per cohort and mean: B/L/W macro F1/EM, 2Wiki F1, contrasts, relative gains, whole-pool retention.
four_policy_levels.csv  E2 policy levels per cohort (A-D).
trigger_outcomes.csv    E1 and E2 exact / partial / zero / abstained trigger counts, before and after.
s17_variants.csv        E4 24 penalty contrasts for A, B, C, D.
changed_predictions.csv every scored prediction whose (EM, F1) changed, with old and new values and its category move.
"""
from __future__ import annotations
import csv, json, statistics
from collections import Counter, defaultdict
from pathlib import Path

A = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1"); O = A / "outputs"; S = O / "summary"
V = A.parent


def status(lo, hi): return "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"


def json_contrasts(o, path="", out=None):
    out = {} if out is None else out
    if isinstance(o, dict):
        if "delta" in o and isinstance(o["delta"], (int, float)):
            ci = {k: v for k, v in o.items() if k.startswith("ci") and isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v)}
            if ci: out[path] = {"delta": o["delta"], "ci": ci}
        for k, v in o.items(): json_contrasts(v, f"{path}/{k}", out)
    elif isinstance(o, list):
        for i, v in enumerate(o): json_contrasts(v, f"{path}[{i}]", out)
    return out


def csv_contrasts(p: Path) -> dict:
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    if not rows: return {}
    cols = list(rows[0]); val = "delta" if "delta" in cols else "difference" if "difference" in cols else None
    if not val: return {}
    pairs = []
    for c in cols:
        for lo, hi in (("_lo", "_hi"), ("_low", "_high")):
            if c.endswith(lo) and c[: -len(lo)] + hi in cols: pairs.append((c[: -len(lo)], c, c[: -len(lo)] + hi))
    if not pairs: return {}
    num = lambda x: x.replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).isdigit()
    keycols = [c for c in cols if c not in {val} | {x for _, a, b in pairs for x in (a, b)} and not all(num(r[c]) for r in rows if r[c])] or []
    keycols += [c for c in ("penalty", "cohort", "execution") if c in cols and c not in keycols]
    out = {}
    for r in rows:
        try: out["|".join(f"{c}={r[c]}" for c in keycols)] = {"delta": float(r[val]), "ci": {n: [float(r[a]), float(r[b])] for n, a, b in pairs if r[a] != ""}}
        except ValueError: pass
    return out


def contrasts_of(p: Path) -> dict:
    if p.suffix == ".json": return json_contrasts(json.loads(p.read_text()))
    if p.suffix == ".csv": return csv_contrasts(p)
    return {}


def variant_of(key: str, default_pair: str) -> str:
    k = key.lower()
    if default_pair != "auto": return default_pair
    return "C->D" if "official" in k else "A->B"


def compare_contrasts(old: Path, new: Path, label: str, pair: str = "auto") -> list[dict]:
    a, b = contrasts_of(old), contrasts_of(new); rows = []
    for k in sorted(set(a) & set(b)):
        for lvl in sorted(set(a[k]["ci"]) & set(b[k]["ci"])):
            (lo0, hi0), (lo1, hi1) = a[k]["ci"][lvl], b[k]["ci"][lvl]
            s0, s1 = status(lo0, hi0), status(lo1, hi1); d0, d1 = a[k]["delta"], b[k]["delta"]
            rows.append({"source": label, "contrast": k, "variants": variant_of(k, pair), "interval": lvl, "delta_before": d0, "ci_before": f"[{lo0:+.4f}, {hi0:+.4f}]",
                         "status_before": s0, "delta_after": d1, "ci_after": f"[{lo1:+.4f}, {hi1:+.4f}]", "status_after": s1, "delta_change": d1 - d0,
                         "sign_changed": (d0 > 0) != (d1 > 0) and d0 != 0 and d1 != 0, "status_changed": s0 != s1})
    return rows


def write(name, rows):
    if not rows: return
    S.mkdir(parents=True, exist_ok=True)
    with open(S / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))); w.writeheader(); w.writerows(rows)


def cat(em, f1, answered): return "abstained" if not answered else "exact" if em == 1 else "partial" if f1 > 0 else "zero"


def main() -> int:
    ex, al = O / "existing", O / "aliases"
    # ---- every contrast in every output file -------------------------------------------------------------------
    cc = []
    for p in sorted(ex.rglob("*")):
        if not p.is_file() or p.suffix not in (".json", ".csv") or "logs" in p.parts or p.name in ("run_log.jsonl",): continue
        q = al / p.relative_to(ex)
        if q.exists() and not p.is_symlink(): cc += compare_contrasts(p, q, str(p.relative_to(ex)))
    for pair, (x, y) in {"A->B": ("tables_A", "tables_B"), "C->D": ("tables_C", "tables_D")}.items():
        for sub in ("s17_results/penalized_contrasts.csv", "exclusion_results/paired_contrasts.csv"):
            if (O / x / sub).exists() and (O / y / sub).exists():
                cc += compare_contrasts(O / x / sub, O / y / sub, f"{x}->{y}:{sub}", pair if "s17" in sub else "auto")
    write("contrast_changes.csv", cc)
    # ---- E1 main answer recovery ----------------------------------------------------------------------------
    mr = []; means = defaultdict(list)
    for c in ("101", "102", "103"):
        for refs, root in (("existing", ex), ("aliases", al)):
            s = json.loads((root / f"E1/cohort{c}/scores.json").read_text())
            for sc in ("project", "official"):
                var = {("existing", "project"): "A", ("aliases", "project"): "B", ("existing", "official"): "C", ("aliases", "official"): "D"}[(refs, sc)]
                e2e = s["end_to_end"]; row = {"cohort": c, "variant": var}
                for pol in ("BACKBONE", "LER", "POOL"):
                    row[f"{pol}_f1"] = e2e[f"{pol}/{sc}"]["macro_f1"]; row[f"{pol}_em"] = e2e[f"{pol}/{sc}"]["macro_em"]
                    row[f"{pol}_2wiki_f1"] = e2e[f"{pol}/{sc}"]["per_dataset_f1"]["2wiki"]; row[f"{pol}_2wiki_em"] = e2e[f"{pol}/{sc}"]["per_dataset_em"]["2wiki"]
                for ct in ("LER_minus_BACKBONE", "LER_minus_POOL", "POOL_minus_BACKBONE"):
                    for m in ("f1", "em"):
                        x = s["contrasts"][f"{ct}/{sc}/{m}"]; row[f"{ct}_{m}"] = x["delta"]; row[f"{ct}_{m}_ci95"] = f"[{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}]"
                        row[f"{ct}_{m}_status"] = status(*x["ci95"])
                mr.append(row)
                for k in ("BACKBONE_f1", "LER_f1", "POOL_f1", "BACKBONE_em", "LER_em", "POOL_em"): means[(var, k)].append(row[k])
    for var in "ABCD":
        m = {k: statistics.mean(means[(var, k)]) for k in ("BACKBONE_f1", "LER_f1", "POOL_f1", "BACKBONE_em", "LER_em", "POOL_em")}
        mr.append({"cohort": "mean", "variant": var, **m, "gain_f1": m["LER_f1"] - m["BACKBONE_f1"], "relative_gain_f1": (m["LER_f1"] - m["BACKBONE_f1"]) / m["BACKBONE_f1"],
                   "gain_em": m["LER_em"] - m["BACKBONE_em"], "relative_gain_em": (m["LER_em"] - m["BACKBONE_em"]) / m["BACKBONE_em"],
                   "whole_pool_gain_f1": m["POOL_f1"] - m["BACKBONE_f1"], "LER_retention_of_whole_pool_gain_f1": (m["LER_f1"] - m["BACKBONE_f1"]) / (m["POOL_f1"] - m["BACKBONE_f1"])})
    write("main_recovery.csv", mr)
    # ---- trigger outcomes: E1 (score_v2 trigger_conditional, project) and E2 (policy_scores) ------------------
    to = []
    for c in ("101", "102", "103"):
        for refs, root in (("existing", ex), ("aliases", al)):
            tc = json.loads((root / f"E1/cohort{c}/scores.json").read_text())["trigger_conditional"]
            for arm, v in tc.items():
                to.append({"experiment": "E1 main", "cohort": c, "policy": arm, "variant": "A" if refs == "existing" else "B", "exact": v["exact"], "partial": v["partial"],
                           "zero": v["zero_f1"], "admitted": v["admitted"], "trigger_macro_f1": v["trigger_macro_f1"]})
    pol = {}
    for refs, root in (("existing", ex), ("aliases", al)):
        pol[refs] = list(csv.DictReader(open(root / "E2/four_policy/analysis/policy_scores.csv", encoding="utf-8")))
    for refs, rows in pol.items():
        for sc, (emk, f1k) in (("project", ("em", "f1")), ("official", ("em_official", "f1_official"))):
            var = {("existing", "project"): "A", ("aliases", "project"): "B", ("existing", "official"): "C", ("aliases", "official"): "D"}[(refs, sc)]
            cnt = Counter()
            for r in rows:
                if r["source"] == "recorded_backbone_answer": continue
                cnt[(r["cohort"], r["policy"], cat(float(r[emk]), float(r[f1k]), r["answer"] != "NOT_FOUND"))] += 1
            for (c, p) in sorted({(k[0], k[1]) for k in cnt}):
                to.append({"experiment": "E2 four-policy", "cohort": c, "policy": p, "variant": var, **{x: cnt[(c, p, x)] for x in ("exact", "partial", "zero", "abstained")}})
    write("trigger_outcomes.csv", to)
    # ---- E2 four-policy levels -----------------------------------------------------------------------------------
    lv = []
    for refs, root in (("existing", ex), ("aliases", al)):
        for r in csv.DictReader(open(root / "E2/four_policy/analysis/cohort_accuracy.csv", encoding="utf-8")):
            lv.append({"variant": "A/C" if refs == "existing" else "B/D", **r})
    write("four_policy_levels.csv", lv)
    # ---- E4 S17 for A, B, C, D ---------------------------------------------------------------------------------------
    s17 = []
    for v in "ABCD":
        p = O / f"tables_{v}/s17_results/penalized_contrasts.csv"
        if p.exists():
            for r in csv.DictReader(open(p, encoding="utf-8")): s17.append({"variant": v, **r})
    write("s17_variants.csv", s17)
    # ---- changed predictions ------------------------------------------------------------------------------------------
    ch = []
    for logf in ("changed_scores.jsonl", "changed_scores_hist.jsonl"):
      if not (al / logf).exists(): continue
      for l in open(al / logf, encoding="utf-8"):
            r = json.loads(l)
            ch.append({**r, "variants": "A->B" if r["scorer"] == "project" else "C->D", "category_before": cat(r["old_em"], r["old_f1"], True),
                       "category_after": cat(r["new_em"], r["new_f1"], True)})
    old = {(r["cohort"], r["dataset"], r["example_id"], r["policy"]): r for r in pol.get("existing", [])}
    for r in pol.get("aliases", []):
        o = old[(r["cohort"], r["dataset"], r["example_id"], r["policy"])]
        assert o["answer"] == r["answer"], "prediction changed"
        for sc, (emk, f1k) in (("project", ("em", "f1")), ("official", ("em_official", "f1_official"))):
            if (o[emk], o[f1k]) != (r[emk], r[f1k]):
                ch.append({"step": "E2_four_policy (policy-labelled)", "dataset": r["dataset"], "example_id": r["example_id"], "cohort": r["cohort"], "policy": r["policy"],
                           "source": r["source"], "prediction": r["answer"], "scorer": sc, "old_em": float(o[emk]), "old_f1": float(o[f1k]), "new_em": float(r[emk]),
                           "new_f1": float(r[f1k]), "variants": "A->B" if sc == "project" else "C->D",
                           "category_before": cat(float(o[emk]), float(o[f1k]), True), "category_after": cat(float(r[emk]), float(r[f1k]), True)})
    write("changed_predictions.csv", ch)
    summ = {"contrasts_compared": len(cc), "status_changes": sum(r["status_changed"] for r in cc), "sign_changes": sum(r["sign_changed"] for r in cc),
            "changed_prediction_records": len(ch),
            "category_moves": dict(Counter(f"{r['variants']} {r['category_before']}->{r['category_after']}" for r in ch if r["step"].startswith("E2_four_policy (policy"))),
            "e1_mean": [r for r in mr if r["cohort"] == "mean"]}
    (S / "summary.json").write_text(json.dumps(summ, indent=1, default=str)); print(json.dumps({k: summ[k] for k in ("contrasts_compared", "status_changes", "sign_changes", "changed_prediction_records")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
