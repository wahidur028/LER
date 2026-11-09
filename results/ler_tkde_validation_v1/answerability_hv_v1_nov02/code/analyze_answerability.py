"""Answerability analysis (ANSWERABILITY_PROTOCOL_DRAFT.md section 6). CPU only; run with the care env after the campaign.
Refuses to run unless every execution and condition is complete. Never reads gold at runtime of the policies; gold enters here.

Policies per instance: BASE = initial backbone answer; LER / APP (Append two) = BASE unless the backbone abstained (trigger),
in which case the arm's answer. Executions are averaged within each pair first; intervals come from a hop-stratified paired
bootstrap over pairs (answerable and unanswerable members resampled together), 20,000 replicates, seed 20261104.
Primary family (m = 4, Bonferroni 98.75 %): U emission LER-BASE and LER-APP; A token F1 LER-BASE and LER-APP.
Usage: python analyze_answerability.py [--runs DIR] [--out DIR]"""
from __future__ import annotations
import argparse, csv, json, os, sys, warnings
from pathlib import Path
import numpy as np
warnings.filterwarnings("ignore", "All-NaN slice")         # a ratio with a zero denominator is reported as NaN
HERE = Path(__file__).resolve().parent; W = HERE.parent; ROOT = W.parents[2]
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"; ALIAS = ROOT / "reports/ler_tkde_validation_v1/alias_sensitivity_v1"
EXECS, CONDS, POL = (1, 2, 3), ("answerable", "unanswerable"), ("BASE", "LER", "APP")
ARM = {"LER": "LER_k2", "APP": "Q_NOLINK"}
B, SEED, M = 20000, 20261104, 4
PRIMARY = ["U_emit_LER_minus_BASE", "U_emit_LER_minus_APP", "A_f1_LER_minus_BASE", "A_f1_LER_minus_APP"]


def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def nf(a) -> bool: return str(a or "").strip().upper() == "NOT_FOUND"


def load_run(d: Path) -> dict:
    for s in ("backbone", "repair"):
        st = (d / s / "status.txt"); assert st.exists() and "STATUS=COMPLETE" in st.read_text(), f"incomplete: {d / s}"
        m = json.load(open(d / s / "run_manifest.json")); assert m.get("gold_use") == "none", f"gold used at runtime: {d / s}"
    bb = {r["example_id"]: r for r in jl(d / "backbone/backbone.jsonl") if r["dataset"] == "musique"}
    rp = {r["example_id"]: r for r in jl(d / "repair/repair.jsonl")}
    trig = {k for k, r in bb.items() if r["trigger"]}
    assert set(rp) == trig, f"repair rows differ from triggers in {d}: {len(set(rp) ^ trig)}"
    assert all(nf(r["answer"]) == r["trigger"] for r in bb.values())
    out = {}
    for k, r in bb.items():
        f = {"BASE": r["answer"]}
        for p, arm in ARM.items(): f[p] = rp[k]["arms"][arm]["answer"] if r["trigger"] else r["answer"]
        out[k] = {"trigger": r["trigger"], **f}
    return out


def build(runs: Path, man: list, gold) -> tuple[dict, dict, list]:
    ids = [r["pair_id"] for r in man]; data = {(e, c): load_run(runs / f"exec{e}" / c) for e in EXECS for c in CONDS}
    for (e, c), d in data.items(): assert set(d) == set(ids), f"exec{e}/{c}: {len(set(ids) ^ set(d))} pairs differ from the sample"
    cols, checks = {}, {"ler_emission_below_base": 0, "app_emission_below_base": 0}
    def put(name, vals): cols.setdefault(name, []).append(vals)
    for i in ids:
        acc = {}
        for e in EXECS:
            u, a = data[(e, "unanswerable")][i], data[(e, "answerable")][i]
            emitU = {p: float(not nf(u[p])) for p in POL}; emitA = {p: float(not nf(a[p])) for p in POL}
            checks["ler_emission_below_base"] += emitU["LER"] < emitU["BASE"] or emitA["LER"] < emitA["BASE"]
            checks["app_emission_below_base"] += emitU["APP"] < emitU["BASE"] or emitA["APP"] < emitA["BASE"]
            sc = {p: gold.score(("musique", i), a[p], "project") for p in POL}; so = {p: gold.score(("musique", i), a[p], "official") for p in POL}
            row = {"U_trigger": float(u["trigger"]), "A_trigger": float(a["trigger"])}
            for p in POL:
                row |= {f"U_emit_{p}": emitU[p], f"U_abstain_{p}": 1 - emitU[p], f"A_emit_{p}": emitA[p], f"A_em_{p}": sc[p][0], f"A_f1_{p}": sc[p][1],
                        f"A_em_off_{p}": so[p][0], f"A_f1_off_{p}": so[p][1], f"pair_consistent_{p}": float(sc[p][0] == 1 and not emitU[p]),
                        f"U_emit_matches_reference_{p}": float(emitU[p] and gold.score(("musique", i), u[p], "project")[0] == 1)}
            for p in ("LER", "APP"):
                row |= {f"U_new_{p}": float(u["trigger"] and emitU[p]), f"A_new_{p}": float(a["trigger"] and emitA[p]),
                        f"A_new_em_{p}": float(a["trigger"]) * sc[p][0]}
            for k, v in row.items(): acc.setdefault(k, []).append(v)
            for k, v in row.items(): put(f"exec{e}:{k}", v)
        for k, v in acc.items(): put(k, float(np.mean(v)))
    det = {c: sum(all(data[(e, c)][i][p] == data[(1, c)][i][p] for e in EXECS for p in POL) for i in ids) for c in CONDS}
    return {k: np.array(v) for k, v in cols.items()}, {**checks, "pairs_identical_across_executions": det}, ids


# estimand name -> ("mean", column) | ("ratio", numerator, denominator) | ("diff", estimand, estimand)
def estimands() -> dict:
    E = {}
    for p in POL:
        E |= {f"U_emit_{p}": ("mean", f"U_emit_{p}"), f"U_abstain_{p}": ("mean", f"U_abstain_{p}"), f"A_em_{p}": ("mean", f"A_em_{p}"),
              f"A_f1_{p}": ("mean", f"A_f1_{p}"), f"A_coverage_{p}": ("mean", f"A_emit_{p}"), f"A_em_official_{p}": ("mean", f"A_em_off_{p}"),
              f"A_f1_official_{p}": ("mean", f"A_f1_off_{p}"), f"A_accuracy_among_emitted_em_{p}": ("ratio", f"A_em_{p}", f"A_emit_{p}"),
              f"pair_consistent_{p}": ("mean", f"pair_consistent_{p}"), f"U_emitted_matching_reference_{p}": ("ratio", f"U_emit_matches_reference_{p}", f"U_emit_{p}")}
    for p in ("LER", "APP"):
        E |= {f"U_new_over_all_{p}": ("mean", f"U_new_{p}"), f"U_conversion_given_initial_abstention_{p}": ("ratio", f"U_new_{p}", "U_trigger"),
              f"A_recovery_given_initial_abstention_{p}": ("ratio", f"A_new_{p}", "A_trigger"),
              f"A_exact_recovery_given_initial_abstention_{p}": ("ratio", f"A_new_em_{p}", "A_trigger")}
    E |= {"U_initial_abstention": ("mean", "U_trigger"), "A_initial_abstention": ("mean", "A_trigger")}
    for m in ("U_emit", "A_f1", "A_em", "A_coverage", "pair_consistent", "A_f1_official"):
        E |= {f"{m}_LER_minus_BASE": ("diff", f"{m}_LER", f"{m}_BASE"), f"{m}_LER_minus_APP": ("diff", f"{m}_LER", f"{m}_APP"),
              f"{m}_APP_minus_BASE": ("diff", f"{m}_APP", f"{m}_BASE")}
    E |= {"U_conversion_given_initial_abstention_LER_minus_APP": ("diff", "U_conversion_given_initial_abstention_LER", "U_conversion_given_initial_abstention_APP"),
          "A_accuracy_among_emitted_em_LER_minus_APP": ("diff", "A_accuracy_among_emitted_em_LER", "A_accuracy_among_emitted_em_APP")}
    return E


def evaluate(E: dict, sums: dict) -> dict:
    v = {}
    for n, s in E.items():
        if s[0] == "mean": v[n] = sums[s[1]] / sums["__w"]
        elif s[0] == "ratio": v[n] = np.divide(sums[s[1]], sums[s[2]], out=np.full_like(sums[s[2]], np.nan, dtype=float), where=sums[s[2]] > 0)
    for n, s in E.items():
        if s[0] == "diff": v[n] = v[s[1]] - v[s[2]]
    return v


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", type=Path, default=W / "answerability/runs"); ap.add_argument("--out", type=Path, default=W / "answerability/analysis")
    a = ap.parse_args()
    if not all((a.runs / f"exec{e}" / c / "repair/status.txt").exists() for e in EXECS for c in CONDS):
        print(f"refusing: campaign outputs are not complete under {a.runs}", file=sys.stderr); return 2
    sys.path[:0] = [str(ROOT), str(TV), str(ALIAS / "code")]; os.environ["ALIAS_REFS"] = str(ALIAS / "mapping/alias_refs.json")
    import alias_patch; assert alias_patch.install()["installed"]
    from score_v2 import GoldV2
    man = list(csv.DictReader(open(W / "answerability/sample_manifest.csv")))
    gold = GoldV2([("musique", W / "answerability/scoring/musique_full_answerable.jsonl")])
    X, checks, ids = build(a.runs, man, gold)
    w = np.array([float(r["weight"]) for r in man]); strata = np.array([r["hop_stratum"] for r in man])
    E = estimands(); base_cols = sorted({c for s in E.values() for c in s[1:] if s[0] != "diff"})
    point = evaluate(E, {**{c: float((w * X[c]).sum()) for c in base_cols}, "__w": float(w.sum())})
    rng = np.random.default_rng(SEED); idx = np.empty((B, len(ids)), dtype=np.int64); pos = 0
    for h in sorted(set(strata)):
        members = np.flatnonzero(strata == h); idx[:, pos:pos + len(members)] = rng.choice(members, size=(B, len(members))); pos += len(members)
    sums = {c: (w * X[c])[idx].sum(axis=1) for c in base_cols}; sums["__w"] = w[idx].sum(axis=1)
    boot = evaluate(E, sums)
    q = lambda n, lo, hi: [float(np.nanquantile(boot[n], lo)), float(np.nanquantile(boot[n], hi))]
    rows = []
    for n in E:
        prim = n in PRIMARY
        rows.append({"estimand": n, "family": "primary" if prim else "secondary", "estimate": float(point[n]), "ci95": q(n, .025, .975),
                     "ci_bonferroni": q(n, .05 / M / 2, 1 - .05 / M / 2) if prim else None, "bonferroni_level": 1 - .05 / M if prim else None})
    den = {"U_initial_abstentions_per_execution": float(X["U_trigger"].sum()), "A_initial_abstentions_per_execution": float(X["A_trigger"].sum()),
           **{f"A_emitted_per_execution_{p}": float(X[f"A_emit_{p}"].sum()) for p in POL}, **{f"U_emitted_per_execution_{p}": float(X[f"U_emit_{p}"].sum()) for p in POL},
           "U_additional_answerability_errors_per_execution_LER": float(X["U_new_LER"].sum())}
    by = {}
    for key in ("hop_stratum", "answer_string_in_U_context"):
        for val in sorted({r[key] for r in man}):
            m_ = np.array([r[key] == val for r in man])
            by[f"{key}={val}"] = {"pairs": int(m_.sum()), **{n: float((w[m_] * X[c][m_]).sum() / w[m_].sum()) for n, c in
                                  (("U_emit_BASE", "U_emit_BASE"), ("U_emit_LER", "U_emit_LER"), ("U_emit_APP", "U_emit_APP"), ("A_f1_BASE", "A_f1_BASE"), ("A_f1_LER", "A_f1_LER"))}}
    per_exec = {e: {n: float((w * X[f"exec{e}:{c}"]).sum() / w.sum()) for n, c in (("U_emit_LER_minus_BASE", "U_new_LER"), ("A_f1_LER", "A_f1_LER"), ("A_f1_BASE", "A_f1_BASE"))} for e in EXECS}
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"pairs": len(ids), "executions": len(EXECS), "bootstrap": {"replicates": B, "seed": SEED, "strata": "hop", "unit": "pair"},
           "identity_checks": checks, "denominators": den, "estimands": rows, "by_subgroup_descriptive": by, "execution_level_descriptive": per_exec,
           "scorer": "variant B: score_v2.GoldV2, scorer 'project' (MuSiQue answer + aliases); *_official: scorer 'official'"}
    (a.out / "results.json").write_text(json.dumps(res, indent=1))
    with (a.out / "estimands.csv").open("w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["estimand", "family", "estimate", "ci95_lo", "ci95_hi", "bonf_lo", "bonf_hi", "bonf_level"])
        for r in rows: wr.writerow([r["estimand"], r["family"], r["estimate"], *r["ci95"], *(r["ci_bonferroni"] or ("", "")), r["bonferroni_level"] or ""])
    print(json.dumps({r["estimand"]: round(r["estimate"], 4) for r in rows if r["family"] == "primary"}), json.dumps(checks))
    return 0 if not checks["ler_emission_below_base"] and not checks["app_emission_below_base"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
