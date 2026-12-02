#!/usr/bin/env python3
"""CAO-v1 post hoc diagnostic (exploratory, not in PROTOCOL_U): why C - U2 is positive.

A. Contribution of each C Top-4 outcome block to the aggregate C - U2 F1/EM difference (blocks sum to the total).
B. Run-to-run baselines for identical prompts. Grouping by C's own Top-4 outcome selects on C's noise
   (regression to the mean), so the U2 loss/gain rates in each block are compared with the rates seen when the
   same prompt is simply read again:
   B1 CR-v1 TOP4 read in execution e versus e+1 (October sessions);
   B2 U2 in execution e versus e+1 (November sessions);
   B3 C repair versus U2 on C's Top-4 abstentions (identical prompt, October versus November).
C. Broken answers (C Top-4 exact, U2 non-exact): does U2's answer occur in an added passage and not in E0?
Read-only; writes analysis/MECHANISM_DIAGNOSTIC.json.
"""
from __future__ import annotations
import json, re, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "common_reader_v1"), str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import ROOT, V, gold, jl, nf, write_json   # noqa: E402
sys.path.insert(0, str(V / "policy_inference_nov24"))
from policy_engine import load_cohort                    # noqa: E402

COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"
OUT = V / "conditional_vs_always_on_v1/analysis/MECHANISM_DIAGNOSTIC.json"
norm = lambda s: " ".join(re.sub(r"[^0-9a-z]+", " ", str(s).lower()).split())


def main() -> int:
    extra = {str(k): [str(a) for a in v] for k, v in json.loads(ALIAS.read_text()).items()}
    G = {}
    for c in COHORTS:
        g = gold({ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DATASETS})
        for (ds, q), refs in g.refs.items():
            if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
        G[c] = g
    cls = lambda c, k, a: ("abstention", 0.0, 0.0) if nf(a) else (lambda em, f1: ("exact" if em == 1 else "non-exact", em, f1))(*G[c].score(k, a, "project"))
    CRr = {(c, e): {(r["dataset"], r["example_id"]): r for r in jl(V / f"common_reader_v1/c{c}_e{e}/rows.jsonl")} for c in COHORTS for e in EXECS}
    Ur = {(c, e): {(r["dataset"], r["example_id"]): r for r in jl(V / f"conditional_vs_always_on_v1/runs/U/c{c}_e{e}/rows.jsonl")} for c in COHORTS for e in EXECS}
    pools = {c: {ds: load_cohort(c, ds) for ds in DATASETS} for c in COHORTS}
    N = 13500
    A = Counter(); n_blk = Counter(); B = {k: Counter() for k in ("B1_TOP4_e_vs_e+1", "B2_U2_e_vs_e+1", "B3_repair_C_vs_U2")}
    D = Counter(); blk_rates = Counter(); E_ = Counter()
    PQ = {(c, k): [0.0, 0.0] for c in COHORTS for k in CRr[(c, 1)]}   # per question, answered runs only, /3 executions
    for c in COHORTS:
        for e in EXECS:
            e2 = e % 3 + 1
            for k, cr in CRr[(c, e)].items():
                u = Ur[(c, e)][k]
                t4, _, _ = cls(c, k, cr["steps"]["TOP4"]["answer"])
                oc, emc, f1c = cls(c, k, cr["LER"]["answer"]); ou, emu, f1u = cls(c, k, u["U2"]["answer"])
                n_blk[t4] += 1; A[(t4, "f1")] += (f1c - f1u) / N; A[(t4, "em")] += (emc - emu) / N
                blk_rates[(t4, oc, ou)] += 1
                # B1: same TOP4 prompt, next execution (October)
                b1, _, _ = cls(c, k, CRr[(c, e2)][k]["steps"]["TOP4"]["answer"])
                B["B1_TOP4_e_vs_e+1"][(t4, b1)] += 1
                # B2: same U2 prompt, next execution (November)
                b2, _, _ = cls(c, k, Ur[(c, e2)][k]["U2"]["answer"])
                B["B2_U2_e_vs_e+1"][(ou, b2)] += 1
                if t4 == "abstention": B["B3_repair_C_vs_U2"][(oc, ou)] += 1
                # E: questions Top-4 answered in execution e. C keeps that answer; compare with U2 (6 passages) and
                # with a fresh read of the same Top-4 prompt (execution e+1, October) as the noise-only reference
                if t4 != "abstention":
                    _, emf, f1f = cls(c, k, CRr[(c, e2)][k]["steps"]["TOP4"]["answer"])
                    E_["runs"] += 1
                    E_["C - U2 f1"] += (f1c - f1u) / N; E_["C - U2 em"] += (emc - emu) / N
                    E_["C - fresh Top-4 f1"] += (f1c - f1f) / N; E_["C - fresh Top-4 em"] += (emc - emf) / N
                    E_["U2 abstains"] += ou == "abstention"; E_["fresh Top-4 abstains"] += b1 == "abstention"
                    PQ[(c, k)][0] += (f1c - f1u) / 3; PQ[(c, k)][1] += (f1f - f1u) / 3
                # C: broken answers
                if t4 == "exact" and oc == "exact" and ou != "exact":
                    s = u["steps"]["U"]; pool = {p.pid: p for p in pools[c][k[0]][k[1]]["pool"]}
                    a = norm(u["U2"]["answer"]); D[f"broken_to_{ou}"] += 1
                    D[f"broken_to_{ou}: added passages linked (both / one / none)"] += 0
                    nl = sum(s["added_linked"]); D[f"broken_to_{ou}: {['no', 'one', 'both'][nl] if len(s['added']) == 2 else 'fewer than 2'} added linked"] += 1
                    gp = pools[c][k[0]][k[1]]["gold_pids"]
                    D[f"broken_to_{ou}: E0 holds every supporting passage"] += gp <= set(u["e0"])
                    if ou == "non-exact" and a:
                        in_add = any(a in norm(pool[pid].title + " " + pool[pid].text) for pid in s["added"])
                        in_e0 = any(a in norm(pool[pid].title + " " + pool[pid].text) for pid in u["e0"])
                        D["non-exact: answer in an added passage only"] += in_add and not in_e0
                        D["non-exact: answer in E0 only"] += in_e0 and not in_add
                        D["non-exact: answer in both"] += in_add and in_e0
                        D["non-exact: answer in neither"] += not in_add and not in_e0
    rate = lambda C_, frm, to: sum(v for (x, y), v in C_.items() if x == frm and y in to) / max(1, sum(v for (x, y), v in C_.items() if x == frm))
    res = {"A_contribution_to_C_minus_U2": {t: {"question_executions": n_blk[t], "f1": A[(t, "f1")], "em": A[(t, "em")]} for t in n_blk},
           "A_total": {"f1": sum(A[(t, "f1")] for t in n_blk), "em": sum(A[(t, "em")] for t in n_blk)},
           "U2_rates_by_C_top4_block": {
               "exact: U2 not exact (C exact)": sum(v for (t, oc, ou), v in blk_rates.items() if t == "exact" and ou != "exact") / n_blk["exact"],
               "non-exact: U2 exact": sum(v for (t, oc, ou), v in blk_rates.items() if t == "non-exact" and ou == "exact") / n_blk["non-exact"]},
           "B_rereading_baselines": {k: {"P(not exact | exact)": rate(v, "exact", ("non-exact", "abstention")),
                                         "P(exact | non-exact)": rate(v, "non-exact", ("exact",)),
                                         "P(exact | abstention)": rate(v, "abstention", ("exact",)), "counts": {f"{a}->{b}": n for (a, b), n in sorted(v.items())}}
                                     for k, v in B.items()},
           "C_broken_answers": {k: v for k, v in D.items() if v or "linked (both" not in k},
           "E_top4_answered_block": dict(E_)}
    # paired stratified question bootstrap of the answered-block contributions (exploratory; numpy stream, seed 20261002)
    import numpy as np
    rng = np.random.default_rng(20261002); REP = 20000; names = ("C - U2 (answered runs)", "fresh Top-4 - U2 (answered runs)")
    groups = [np.asarray([PQ[(c, k)] for k in sorted(CRr[(c, 1)]) if k[0] == ds]) for c in COHORTS for ds in DATASETS]
    means = np.zeros((REP, 2))
    for g in groups: means += g[rng.integers(0, len(g), size=(REP, len(g)))].mean(axis=1) / len(groups)
    res["E_bootstrap_contribution_to_aggregate_f1"] = {n: {"delta": float(np.mean([g[:, j].mean() for g in groups])),
                                                           "ci95": [float(np.quantile(means[:, j], 0.025)), float(np.quantile(means[:, j], 0.975))]}
                                                       for j, n in enumerate(names)}
    write_json(OUT, res); print(json.dumps(res, indent=1)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
