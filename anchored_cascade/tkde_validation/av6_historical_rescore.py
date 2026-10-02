"""AV6 (historical part): re-score archived records for the Track A round-2 corrections.

Three outputs, all computed from historical raw records with the AV0 scorer; no inference:
  four_arm_contrasts_historical.json   cohort-101 four-arm ranking contrasts (question-only/conditioned x
                                       link/no-link), trigger macro F1, paired stratified bootstrap
  cost_clean_reference_rescored.json   E10/E11 matched cost arms: exact answers (project and official
                                       scorer), tokens, marginal tokens per extra exact answer over ONE
                                       reference (rerank K=4, unconstrained)
  cost_table_rescored_all_arms.json    the same accounting for all ten supplement cost rows
  swap_inflation_bound.json            upper bound on how much of each cohort's historical gain the
                                       same-title swap defect (AV1 replay) could have produced: repair
                                       answers on triggers where the swap supplied a gold passage the
                                       backbone never read are reverted to abstentions

    python tkde_validation/av6_historical_rescore.py --root /home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER [--out DIR]
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))

DATASETS = ("hotpotqa", "2wiki", "musique")


def four_arm(root, out):
    from common import stratified_bootstrap_delta as boot
    from av0_rescore import Gold, jl, trig, macro
    U = root / "reports/recover_untouched_test_v1"
    g = Gold([(ds, str(U / f"cohorts/seed101/{ds}_test500_seed101.jsonl")) for ds in DATASETS])
    arm = {"q_nolink (plain reranker)": U / "ablations/rank_ce_question", "q_link": U / "ablations/rank_ce_question_link",
           "cond_nolink": U / "ablations/rank_ce_evidence_nolink", "cond_link (LER)": U / "seed101/main_stage2"}
    F = {n: trig(g, jl(str(p / "cascade_rows.jsonl")), "project")[0] for n, p in arm.items()}
    for n, f in F.items(): print(f"{n:28s} trigger macro F1 = {macro(f)[1]:.4f}")
    res = {}
    for name, (a, b) in {"link alone (q_link - q_nolink)": ("q_nolink (plain reranker)", "q_link"),
                         "conditioning alone (cond_nolink - q_nolink)": ("q_nolink (plain reranker)", "cond_nolink"),
                         "conditioning given link (cond_link - q_link)": ("q_link", "cond_link (LER)"),
                         "link given conditioning (cond_link - cond_nolink)": ("cond_nolink", "cond_link (LER)"),
                         "both (cond_link - q_nolink)": ("q_nolink (plain reranker)", "cond_link (LER)")}.items():
        r = boot(F[a], F[b], replicates=20000, seed=20261002)
        lo, hi = r["ci95"]; res[name] = {"delta": r["delta_right_minus_left"], "ci95": [lo, hi]}
        print(f"{name:52s} {r['delta_right_minus_left']:+.4f}  [{lo:+.4f}, {hi:+.4f}]  {'sig' if lo > 0 or hi < 0 else 'n.s.'}")
    json.dump(res, open(out / "four_arm_contrasts_historical.json", "w"), indent=1)


def _cost_helpers(root):
    from av0_rescore import Gold, jl, nf
    R = root / "reports"
    g = Gold([(ds, str(R / f"exp_e1_efficiency/cohort/{ds}_e1.jsonl")) for ds in DATASETS])
    def toks(r): return (r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0)
    def run(bbp, cp=None):
        """Backbone rows, with the repair's final answer and tokens substituted on NOT_FOUND."""
        bb = jl(str(R / bbp / "backbone_rows.jsonl"))
        cs = {(r["dataset"], r["example_id"]): r for r in jl(str(R / cp / "cascade_rows.jsonl"))} if cp else {}
        ex = exo = 0; t = 0
        for r in bb:
            k = (r["dataset"], r["example_id"]); a = r["predicted_answer"]; t += toks(r)
            if nf(a) and k in cs: a = cs[k]["final_answer"]; t += cs[k].get("total_tokens", 0)
            ex += g.score(k, a, "project")[0] == 1; exo += g.score(k, a, "official")[0] == 1
        return len(bb), ex, exo, t
    return run


def cost_clean_reference(root, out):
    run = _cost_helpers(root)
    E9, E10 = "exp_e9_why_context_fails", "exp_e10_fair_comparison"
    A = {"LER k=2 (unconstrained)": run(f"{E10}/bb_k4_unconstrained", f"{E10}/ler_k2_unconstrained"),
         "rerank K=16 (unconstrained)": run(f"{E9}/d_K16_unconstrained"),
         "whole pool (unconstrained)": run(f"{E9}/b4_all_constraints"),
         "rerank K=4 (unconstrained, reference)": run(f"{E9}/d_K4_unconstrained")}
    ref = A["rerank K=4 (unconstrained, reference)"]
    res = {}
    for k, (n, ex, exo, t) in A.items():
        mc = (t - ref[3]) / (ex - ref[1]) if ex > ref[1] else None
        mco = (t - ref[3]) / (exo - ref[2]) if exo > ref[2] else None
        res[k] = {"n": n, "exact_correct": ex, "exact_correct_official": exo, "total_tokens": t,
                  "marginal_tokens_per_extra_exact": mc, "marginal_official": mco}
        print(f"{k:40s} n={n} exact={ex} (official {exo}) tokens={t:,} marginal={mc and round(mc, 1)} (official {mco and round(mco, 1)})")
    json.dump(res, open(out / "cost_clean_reference_rescored.json", "w"), indent=1)


def cost_all_arms(root, out):
    run = _cost_helpers(root)
    E1, E9, E10 = "exp_e1_efficiency", "exp_e9_why_context_fails", "exp_e10_fair_comparison"
    rows = [("LER k=2, unconstrained", run(f"{E10}/bb_k4_unconstrained", f"{E10}/ler_k2_unconstrained")),
            ("Rerank K=16, unconstrained", run(f"{E9}/d_K16_unconstrained")),
            ("LER k=2, shipped", run(f"{E1}/ctx_top4", f"{E1}/ler_k2")),
            ("Whole pool, unconstrained", run(f"{E9}/b4_all_constraints")),
            ("LER k=4, unconstrained", run(f"{E10}/bb_k4_unconstrained", f"{E10}/ler_k4_unconstrained")),
            ("Rerank K=8, unconstrained", run(f"{E9}/d_K8_unconstrained")),
            ("Rerank K=8, shipped", run(f"{E1}/ctx_top8")),
            ("Rerank K=4, shipped", run(f"{E1}/ctx_top4")),
            ("Rerank K=4, unconstrained (reference)", run(f"{E9}/d_K4_unconstrained")),
            ("Whole pool, shipped", run(f"{E1}/ctx_all"))]
    ref = dict(rows)["Rerank K=4, unconstrained (reference)"]
    res = {}
    for name, (_, ex, _, t) in rows:
        d_ex, d_t = ex - ref[1], t - ref[3]
        mc = round(d_t / d_ex) if d_ex > 0 and d_t > 0 else None
        res[name] = {"exact": ex, "tokens": t, "marginal_vs_unconstrained_K4": mc}
        print(f"{name:40s} exact={ex:4d} tokens={t:>9,d} marginal={mc}")
    json.dump(res, open(out / "cost_table_rescored_all_arms.json", "w"), indent=1)


def swap_bound(root, out):
    from av0_rescore import Gold, jl, nf, macro
    U = root / "reports/recover_untouched_test_v1"
    rep = json.load(open(root / "reports/ler_tkde_validation_v1/AV1/av1_replay.json"))["rows"]
    res = {}
    for s in (101, 102, 103):
        g = Gold([(ds, str(U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl")) for ds in DATASETS])
        bb = {(r["dataset"], r["example_id"]): r for r in jl(str(U / f"seed{s}/backbone/backbone_rows.jsonl"))}
        cs = {(r["dataset"], r["example_id"]): r for r in jl(str(U / f"seed{s}/main_stage2/cascade_rows.jsonl"))}
        gained = {(r["dataset"], r["example_id"]) for r in rep if r["cohort"] == s and r.get("gold_gained_by_swap")}
        lost = {(r["dataset"], r["example_id"]) for r in rep if r["cohort"] == s and r.get("gold_lost_by_swap")}
        def e2e(drop=frozenset()):
            f = {}
            for k, b in bb.items():
                a = b["predicted_answer"]
                if nf(a) and k in cs and k not in drop: a = cs[k]["final_answer"]
                f[k] = g.score(k, a, "project")[1]
            return macro(f)[1]
        def counts(ks):
            adm = [k for k in ks if not nf(cs[k]["final_answer"])]
            return {"triggers": len(ks), "admitted": len(adm),
                    "admitted_f1_pos": sum(g.score(k, cs[k]["final_answer"], "project")[1] > 0 for k in adm)}
        fb = macro({k: g.score(k, b["predicted_answer"], "project")[1] for k, b in bb.items()})[1]
        full, bound = e2e(), e2e(frozenset(gained))
        res[str(s)] = {"gain": full - fb, "gain_with_gold_gained_swaps_abstaining": bound - fb,
                       "max_inflation": full - bound, "gold_gained_swaps": counts(gained), "gold_lost_swaps": counts(lost)}
        print(f"cohort {s}: gain {full - fb:+.4f} -> {bound - fb:+.4f} with gold-gained swaps abstaining ({bound - full:+.4f})")
    json.dump(res, open(out / "swap_inflation_bound.json", "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None); a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root))
    out = a.out or root / "reports/ler_tkde_validation_v1/AV6"; out.mkdir(parents=True, exist_ok=True)
    four_arm(root, out); cost_clean_reference(root, out); cost_all_arms(root, out); swap_bound(root, out)


if __name__ == "__main__":
    main()
