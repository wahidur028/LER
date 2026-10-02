"""AV0: rescore every historical headline from raw prediction rows, under two scorers, against the
published values.

  project   cessa_phase1.evaluation.metrics_answer (what every published number used): lower-case, drop
            articles, REPLACE non-[a-z0-9] with a space, collapse; EM/F1 max over gold + aliases.
  official  SQuAD v1.1 normalize_answer (lower, DELETE string.punctuation, drop articles, collapse) as
            used by the HotpotQA / 2WikiMultihopQA evaluation scripts, whose F1 gives yes/no/noanswer no
            partial credit; MuSiQue: same normalisation, max over answer + aliases.
A NOT_FOUND prediction scores zero under both.

Writes AV0/AV0_SCORE_COMPARISON.csv and AV0/av0_rescore.json.
"""
from __future__ import annotations
import argparse, csv, json, re, string, sys
from collections import Counter, defaultdict
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
def jl(p): return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]

# ----------------------------------------------------------------------------- official scorer
def off_norm(s):
    s = str(s).lower(); exclude = set(string.punctuation)
    s = "".join(ch for ch in s if ch not in exclude)
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())

def off_f1(pred, gold, ds):
    p, g = off_norm(pred), off_norm(gold)
    if ds in ("hotpotqa", "2wiki"):                      # hotpot_evaluate_v1.f1_score special case
        if p in ("yes", "no", "noanswer") and p != g: return 0.0
        if g in ("yes", "no", "noanswer") and p != g: return 0.0
    pt, gt = p.split(), g.split()
    common = Counter(pt) & Counter(gt); ns = sum(common.values())
    if ns == 0: return 0.0
    pr, rc = ns / len(pt), ns / len(gt); return 2 * pr * rc / (pr + rc)

def off_em(pred, gold): return float(off_norm(pred) == off_norm(gold))


class Gold:
    def __init__(self, files):
        self.refs = {}
        for ds, f in files:
            for line in Path(f).open(encoding="utf-8"):
                if not line.strip(): continue
                r = json.loads(line); k = (ds, str(r.get("_id") or r.get("id")))
                self.refs[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
    def score(self, k, pred, scorer):
        if pred is None or nf(pred): return 0.0, 0.0
        from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
        refs = self.refs[k]
        if scorer == "project":
            return max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)
        return max(off_em(pred, g) for g in refs), max(off_f1(pred, g, k[0]) for g in refs)


def macro(vals: dict) -> tuple[dict, float]:
    by = defaultdict(list)
    for k, v in vals.items(): by[k[0]].append(v)
    per = {ds: sum(v) / len(v) for ds, v in by.items()}
    return per, sum(per.values()) / len(per)


def e2e(gold, bb_rows, casc_rows, scorer, bb_key="predicted_answer"):
    casc = {(r["dataset"], r["example_id"]): r["final_answer"] for r in casc_rows}
    f_bb, f_ler, e_bb, e_ler = {}, {}, {}, {}
    for r in bb_rows:
        k = (r["dataset"], r["example_id"]); a0 = r[bb_key]
        a1 = casc.get(k, a0) if nf(a0) else a0
        e_bb[k], f_bb[k] = gold.score(k, a0, scorer); e_ler[k], f_ler[k] = gold.score(k, a1, scorer)
    return f_bb, f_ler, e_bb, e_ler


def trig(gold, rows, scorer):
    f = {}; e = {}
    for r in rows:
        k = (r["dataset"], r["example_id"]); e[k], f[k] = gold.score(k, r["final_answer"], scorer)
    return f, e


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); a = ap.parse_args()
    root = a.root.resolve(); sys.path.insert(0, str(root)); sys.path.insert(0, str(root / "RECOVER_ANCHORED_CASCADE_V1"))
    from common import stratified_bootstrap_delta as boot
    U = root / "reports/recover_untouched_test_v1"; E = root / "reports/experiments"; OUT = root / "reports/ler_tkde_validation_v1/AV0"
    coh = lambda s: [(ds, U / f"cohorts/seed{s}/{ds}_test500_seed{s}.jsonl") for ds in DATASETS]
    rows = []; blob = {}

    def add(study, run_id, ds, n_exp, n_obs, reported, proj, off, status_note=""):
        diff = None if reported is None else round(proj - reported, 4)
        ok = reported is None or abs(proj - reported) < 5e-4
        rows.append({"study": study, "run_id": run_id, "dataset": ds, "expected_n": n_exp, "observed_n": n_obs,
                     "reported_metric": reported, "reproduced_metric": round(proj, 6), "difference": diff,
                     "official_scorer_metric": round(off, 6), "official_minus_project": round(off - proj, 4),
                     "input_hash_status": "MATCH (AV0_INPUT_MANIFEST)", "scorer_version": "project=metrics_answer; official=SQuAD-v1.1 + hotpot yes/no rule",
                     "verification_status": ("REPRODUCED" if ok else "DISCREPANCY") if reported is not None else "COMPUTED",
                     "explanation": status_note})

    # ---- main campaign T1
    REP = {101: (0.5068, 0.6104, 0.1036), 102: (0.4836, 0.6063, 0.1228), 103: (0.4999, 0.6261, 0.1262)}
    REP_DS = {(101, "hotpotqa"): (0.6932, 0.7552), (101, "2wiki"): (0.5007, 0.6772), (101, "musique"): (0.3265, 0.3987),
              (102, "hotpotqa"): (0.6698, 0.7290), (102, "2wiki"): (0.4656, 0.6950), (102, "musique"): (0.3153, 0.3951),
              (103, "hotpotqa"): (0.7001, 0.7426), (103, "2wiki"): (0.4997, 0.7568), (103, "musique"): (0.2999, 0.3790)}
    for s in (101, 102, 103):
        g = Gold(coh(s)); bb = jl(U / f"seed{s}/backbone/backbone_rows.jsonl"); cs = jl(U / f"seed{s}/main_stage2/cascade_rows.jsonl")
        P = e2e(g, bb, cs, "project"); O = e2e(g, bb, cs, "official")
        (pb, mb), (pl, ml) = macro(P[0]), macro(P[1]); (ob_, ob), (ol_, ol) = macro(O[0]), macro(O[1])
        ci_p = boot(P[0], P[1], replicates=20000); ci_o = boot(O[0], O[1], replicates=20000)
        add("main_T1", f"seed{s}/backbone", "macro", 1500, len(bb), REP[s][0], mb, ob)
        add("main_T1", f"seed{s}/LER-v1", "macro", 1500, len(bb), REP[s][1], ml, ol)
        add("main_T1", f"seed{s}/delta", "macro", 1500, len(bb), REP[s][2], ml - mb, ol - ob,
            f"project CI {[round(x,4) for x in ci_p['ci95']]}; official CI {[round(x,4) for x in ci_o['ci95']]}")
        for ds in DATASETS:
            add("main_T1_dataset", f"seed{s}/backbone", ds, 500, sum(1 for k in P[0] if k[0] == ds), REP_DS[(s, ds)][0], pb[ds], ob_[ds])
            add("main_T1_dataset", f"seed{s}/LER-v1", ds, 500, sum(1 for k in P[1] if k[0] == ds), REP_DS[(s, ds)][1], pl[ds], ol_[ds])
        blob[f"main_seed{s}"] = {"project": {"bb": mb, "ler": ml, "ci": ci_p["ci95"]}, "official": {"bb": ob, "ler": ol, "ci": ci_o["ci95"]}}

    # ---- seed101 ablations (trigger-subset macro F1)
    g = Gold(coh(101))
    ABL = {"MAIN": 0.3937, "rank_oracle": 0.4428, "k4": 0.4315, "k3": 0.4219, "rank_ce_question_link": 0.3889,
           "stages_1and2": 0.3879, "k4_noretry": 0.3762, "reader_noretry": 0.3712, "rank_ce_evidence_nolink": 0.3560,
           "rank_link_only": 0.3308, "k1": 0.3236, "reader_legacy": 0.3208, "rank_ce_question": 0.2683,
           "reader_verify": 0.2080, "rank_random": 0.1885, "stage1_only": 0.1177}
    for arm, rep in ABL.items():
        p = U / ("seed101/main_stage2" if arm == "MAIN" else f"ablations/{arm}") / "cascade_rows.jsonl"
        rr = jl(p); fp, _ = trig(g, rr, "project"); fo, _ = trig(g, rr, "official")
        add("ablation_T3", arm, "macro_trigger", 483, len(rr), rep, macro(fp)[1], macro(fo)[1])

    # ---- E2 second reader, E3 open domain, E6, E7
    g103 = Gold(coh(103))
    bb = jl(E / "e2_backbone_qwen/backbone_rows.jsonl"); cs = jl(E / "e2_ler_qwen/cascade_rows.jsonl")
    P = e2e(g103, bb, cs, "project"); O = e2e(g103, bb, cs, "official")
    add("E2_qwen", "backbone", "macro", 1500, len(bb), 0.5701, macro(P[0])[1], macro(O[0])[1])
    add("E2_qwen", "LER-v1", "macro", 1500, len(bb), 0.6797, macro(P[1])[1], macro(O[1])[1])
    for Pp, (rb, rl) in {20: (0.3436, 0.3756), 50: (0.3660, 0.4149)}.items():
        bb = jl(E / f"e3_backbone_P{Pp}/backbone_rows.jsonl"); cs = jl(E / f"e3_ler_P{Pp}/cascade_rows.jsonl")
        P = e2e(g, bb, cs, "project"); O = e2e(g, bb, cs, "official")
        add("E3_open", f"P{Pp}/backbone", "macro", 1500, len(bb), rb, macro(P[0])[1], macro(O[0])[1],
            "historical pool = BM25 top-P (AV1); corpus dropped distinct same-title passages")
        add("E3_open", f"P{Pp}/LER-v1", "macro", 1500, len(bb), rl, macro(P[1])[1], macro(O[1])[1])
    g102 = Gold(coh(102))
    for k_, rep in {2: 0.3918, 3: 0.3786, 4: 0.4196}.items():
        rr = jl(E / f"e6_k{k_}_seed102/cascade_rows.jsonl")
        add("E6_k_sweep", f"k{k_}", "macro_trigger", 529, len(rr), rep, macro(trig(g102, rr, "project")[0])[1], macro(trig(g102, rr, "official")[0])[1])
    rr = jl(E / "e7_adaptive_seed101/cascade_rows.jsonl")
    add("E7_adaptive", "adaptive_k", "macro_trigger", 483, len(rr), 0.3197, macro(trig(g, rr, "project")[0])[1], macro(trig(g, rr, "official")[0])[1])

    # ---- E4 matched baselines (own 300-question cohort)
    g4 = Gold([(ds, E / f"e4_cohort/{ds}_e4.jsonl") for ds in DATASETS])
    for name, path, rep in (("IRCoT", "e4_ircot/baseline_rows.jsonl", 0.4528), ("Adaptive-RAG", "e4_adaptive_rag/baseline_rows.jsonl", 0.4841)):
        rr = jl(E / path); fp = {(r["dataset"], r["example_id"]): g4.score((r["dataset"], r["example_id"]), r["predicted_answer"], "project")[1] for r in rr}
        fo = {(r["dataset"], r["example_id"]): g4.score((r["dataset"], r["example_id"]), r["predicted_answer"], "official")[1] for r in rr}
        add("E4_baselines", name, "macro", 300, len(rr), rep, macro(fp)[1], macro(fo)[1], "adapted re-implementation")
    bb = jl(E / "e4_ours_backbone/backbone_rows.jsonl"); cs = jl(E / "e4_ours_ler/cascade_rows.jsonl")
    P = e2e(g4, bb, cs, "project"); O = e2e(g4, bb, cs, "official")
    add("E4_baselines", "backbone", "macro", 300, len(bb), 0.5284, macro(P[0])[1], macro(O[0])[1])
    add("E4_baselines", "backbone+LER-v1", "macro", 300, len(bb), 0.6230, macro(P[1])[1], macro(O[1])[1])

    # ---- E1 / E9 context studies (300-question cohort)
    R1 = root / "reports/exp_e1_efficiency"; g1 = Gold([(ds, R1 / f"cohort/{ds}_e1.jsonl") for ds in DATASETS])
    e1 = {a_["arm"]: a_["macro_f1"] for a_ in json.load(open(R1 / "e1_efficiency_scores.json"))["arms"]}
    for d, arm in (("ctx_all", "no reranking, whole pool"), ("ctx_top2", "rerank, K=2"), ("ctx_top4", "rerank, K=4 (backbone)"),
                   ("ctx_top6", "rerank, K=6"), ("ctx_top8", "rerank, K=8"), ("ctx_top10", "rerank, K=10")):
        rr = jl(R1 / d / "backbone_rows.jsonl")
        fp = {(r["dataset"], r["example_id"]): g1.score((r["dataset"], r["example_id"]), r["predicted_answer"], "project")[1] for r in rr}
        fo = {(r["dataset"], r["example_id"]): g1.score((r["dataset"], r["example_id"]), r["predicted_answer"], "official")[1] for r in rr}
        add("E1_context", d, "macro", 300, len(rr), e1[arm], macro(fp)[1], macro(fo)[1])
    bb = jl(R1 / "ctx_top4/backbone_rows.jsonl")
    for d, arm in (("ler_k2", "LER k=2 (ours)"), ("ler_k4", "LER k=4 (ours)")):
        cs = jl(R1 / d / "cascade_rows.jsonl"); P = e2e(g1, bb, cs, "project"); O = e2e(g1, bb, cs, "official")
        add("E1_context", d, "macro", 300, len(bb), e1[arm], macro(P[1])[1], macro(O[1])[1])
    R9 = root / "reports/exp_e9_why_context_fails"; e9 = json.load(open(R9 / "e9_scores.json"))
    E9MAP = {"a_ctx4096": "num_ctx =   4,096", "a_ctx32768": "num_ctx =  32,768 (default)", "a_ctx131072": "num_ctx = 131,072 (native max)",
             "b0_cap25": "+ cap raised to 25", "b1_nofilter": "+ no sentence filter", "b2_spans200": "+ candidate spans 45 -> 200",
             "b3_simpleprompt": "+ simple prompt (no span list)", "b4_all_constraints": "+ ALL constraints removed",
             "c1_gold_first": "gold documents placed FIRST", "c2_gold_last": "gold documents placed LAST", "c3_random": "random document order",
             "d_K4_unconstrained": "K=4,  unconstrained", "d_K8_unconstrained": "K=8,  unconstrained", "d_K16_unconstrained": "K=16, unconstrained"}
    for d, lab in E9MAP.items():
        p = R9 / d / "backbone_rows.jsonl"
        if not p.exists(): continue
        rr = jl(p)
        fp = {(r["dataset"], r["example_id"]): g1.score((r["dataset"], r["example_id"]), r["predicted_answer"], "project")[1] for r in rr}
        fo = {(r["dataset"], r["example_id"]): g1.score((r["dataset"], r["example_id"]), r["predicted_answer"], "official")[1] for r in rr}
        add("E9_context", d, "macro", 300, len(rr), e9[lab]["f1"], macro(fp)[1], macro(fo)[1])

    with (OUT / "AV0_SCORE_COMPARISON.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); [w.writerow(r) for r in rows]
    (OUT / "av0_rescore.json").write_text(json.dumps(blob, indent=1))
    st = Counter(r["verification_status"] for r in rows)
    print(f"{len(rows)} rows: {dict(st)}")
    for r in rows:
        if r["verification_status"] == "DISCREPANCY": print("  DISCREPANCY", r["study"], r["run_id"], r["dataset"], r["reported_metric"], r["reproduced_metric"])
    big = sorted(rows, key=lambda r: -abs(r["official_minus_project"]))[:8]
    print("largest official-minus-project gaps:"); [print(f"  {r['study']:16s} {r['run_id']:22s} {r['dataset']:14s} proj={r['reproduced_metric']:.4f} off={r['official_scorer_metric']:.4f} gap={r['official_minus_project']:+.4f}") for r in big]
    for s in (101, 102, 103):
        b_ = blob[f"main_seed{s}"]
        print(f"seed{s}: project delta {b_['project']['ler']-b_['project']['bb']:+.4f} {[round(x,4) for x in b_['project']['ci']]} | official delta {b_['official']['ler']-b_['official']['bb']:+.4f} {[round(x,4) for x in b_['official']['ci']]}")

if __name__ == "__main__":
    main()
