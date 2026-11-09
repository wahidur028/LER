"""Scoring and paired analysis for the additional-experiment campaign (CPU only; run after inference).
r1 metadata correction of the frozen code/score_addexp.py (see ERRATA.md): primary status now needs metric F1 AND a listed
contrast. Bootstrap, scoring and every number are unchanged.


Scoring (primary = variant B): score_v2.GoldV2 + the archived 2Wiki alias patch (alias_sensitivity_v1/code/
alias_patch.py with mapping/alias_refs.json), scorer 'project'; variant D = same references, scorer 'official'.
HotpotQA uses its reference answer, MuSiQue its supplied aliases (GoldV2), NOT_FOUND scores 0.
Studies 1/2: 4,500 end-to-end scores = fresh repaired answers on the 1,462 abstentions + recorded non-trigger
backbone answers; Study 3: every full-pipeline output on the S5 300. Each question's metric is averaged over its
executions first. Joint paired bootstrap over questions (all policies on the same draw), 20,000 replicates, seed
20261002, strata = 9 cohort x dataset (Studies 1/2) or 3 datasets (Study 3), stratum means macro-averaged; quantile
convention of common.stratified_bootstrap_delta (sorted replicates, index int(q * (n - 1))).
    python score_addexp.py --validate            # reproduce archived variant-B cohort-101 numbers
    python score_addexp.py --variant B|D --m 5   # full analysis -> analysis/<variant>/
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, random, sys
from pathlib import Path
from statistics import fmean
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]; C = HERE.parent; V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
ALIAS = V / "alias_sensitivity_v1"
for p in (str(TV), str(TV.parent), str(ROOT), str(ALIAS / "code")):
    sys.path.insert(0, p)
DS = ("hotpotqa", "2wiki", "musique"); COHORTS = (101, 102, 103)
S12 = ["S_LER", "S_APPEND2", "S_ICR_Q", "T_COND", "T_QONLY"]
S3 = ["LER", "IRG_T1", "IRG_T2", "IRG_T3"]
PRIMARY = {"LER_minus_ICRQ": {"S_LER": 1, "S_ICR_Q": -1},
           "d_removed": {"T_COND": 1, "T_QONLY": -1},
           "change": {"T_COND": 1, "T_QONLY": -1, "S_LER": -1, "S_APPEND2": 1},
           "LER_minus_IRG_T2": {"LER": 1, "IRG_T2": -1},
           "LER_minus_IRG_T3": {"LER": 1, "IRG_T3": -1}}
SECONDARY = {"d_full_LER_minus_Append2": {"S_LER": 1, "S_APPEND2": -1}, "ICRQ_minus_Append2": {"S_ICR_Q": 1, "S_APPEND2": -1},
             "LER_minus_IRG_T1": {"LER": 1, "IRG_T1": -1}, "IRG_T3_minus_T2": {"IRG_T3": 1, "IRG_T2": -1},
             "IRG_T2_minus_T1": {"IRG_T2": 1, "IRG_T1": -1}}


PRIMARY_VARIANT = "B"                             # PROTOCOL.md section 5: variant B is primary, variant D is sensitivity
PRIMARY_METRIC = "f1"                             # PROTOCOL.md section 5: macro F1 is primary, EM is secondary
BONF_PRIMARY = "primary_family_m5"
BONF_DESCRIPTIVE = "descriptive_m5_tail_quantiles_no_prespecified_family"
BONF_SENSITIVITY = "sensitivity_variant_D_primary_adjustment_repeated_not_primary_inference"
BONF_SENSITIVITY_DESCRIPTIVE = "sensitivity_variant_D_descriptive_m5_tail_quantiles_no_prespecified_family"
SCORER_ROLE = {"B": "primary", "D": "sensitivity"}


def family(variant: str, metric: str, contrast: str) -> str:
    if variant != PRIMARY_VARIANT: return "sensitivity"
    return "primary" if metric == PRIMARY_METRIC and contrast in PRIMARY else "secondary"


def bonferroni_status(variant: str, metric: str, contrast: str) -> str:
    in_five = metric == PRIMARY_METRIC and contrast in PRIMARY
    if variant != PRIMARY_VARIANT: return BONF_SENSITIVITY if in_five else BONF_SENSITIVITY_DESCRIPTIVE
    return BONF_PRIMARY if in_five else BONF_DESCRIPTIVE


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]


def gold(files: list[tuple[str, Path]]):
    os.environ["ALIAS_REFS"] = str(ALIAS / "mapping/alias_refs.json")
    import alias_patch
    info = alias_patch.install(); assert info["installed"], info
    from score_v2 import GoldV2
    return GoldV2(files)


def cohort_files(c: int) -> dict: return {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DS}
S5_FILES = {ds: ROOT / f"reports/experiments/e4_cohort/{ds}_e4.jsonl" for ds in DS}


def boot(scores: dict, contrasts: dict, m: int, replicates: int = 20000, seed: int = 20261002) -> dict:
    """scores: policy -> {(stratum, qid): value}; contrasts: name -> {policy: weight}. Joint stratified paired bootstrap."""
    pols = sorted({p for w in contrasts.values() for p in w})
    keys = sorted(set.intersection(*(set(scores[p]) for p in pols)))
    strata: dict = {}
    for k in keys: strata.setdefault(k[0], []).append(k)
    names = list(contrasts)
    val = {n: {k: sum(w * scores[p][k] for p, w in contrasts[n].items()) for k in keys} for n in names}
    obs = {n: fmean(fmean(val[n][k] for k in ks) for ks in strata.values()) for n in names}
    rng = random.Random(seed); samples = {n: [] for n in names}
    for _ in range(replicates):
        draws = [[ks[rng.randrange(len(ks))] for _ in ks] for ks in strata.values()]
        for n in names:
            samples[n].append(fmean(fmean(val[n][k] for k in d) for d in draws))
    out = {}
    for n in names:
        s = sorted(samples[n]); L = len(s) - 1
        q = lambda x: s[min(L, max(0, int(x * L)))]
        a = 0.05 / (2 * m)
        p_two = min(1.0, 2 * min(sum(1 for x in s if x <= 0), sum(1 for x in s if x >= 0)) / len(s))
        out[n] = {"delta": obs[n], "ci95": [q(0.025), q(0.975)], "ci_bonferroni": [q(a), q(1 - a)], "m": m,
                  "bonferroni_level": 1 - 0.05 / m, "p_two_sided_boot": p_two, "p_bonferroni": min(1.0, p_two * m),
                  "n": len(keys), "strata": {st: len(ks) for st, ks in strata.items()}, "weights": contrasts[n]}
    return out


def macro(d: dict) -> float:
    strata: dict = {}
    for k, v in d.items(): strata.setdefault(k[0], []).append(v)
    return fmean(fmean(v) for v in strata.values())


def validate() -> int:
    g = gold([(ds, f) for ds, f in cohort_files(101).items()])
    bb = jl(V / "AV2_AV3/cohort101/backbone.jsonl"); rp = {(r["dataset"], r["example_id"]): r for r in jl(V / "AV2_AV3/cohort101/repair.jsonl")}
    ref = json.load(open(ALIAS / "outputs/aliases/E1/cohort101/scores.json"))["end_to_end"]
    res = {}
    for name, arm in (("BACKBONE", None), ("LER", "LER_MATCHED")):
        f1 = {}
        for b in bb:
            k = (b["dataset"], b["example_id"])
            pred = rp[k]["arms"][arm]["answer"] if (arm and b["trigger"]) else b["answer"]
            f1[(b["dataset"], b["example_id"])] = g.score(k, pred, "project")[1]
        res[name] = {"ours": macro(f1), "archived": ref[f"{name}/project"]["macro_f1"]}
    ok = all(abs(v["ours"] - v["archived"]) < 1e-12 for v in res.values())
    print(json.dumps(res), "VALIDATE", "PASS" if ok else "FAIL"); return 0 if ok else 1


def study12(scorer: str, runs: Path) -> tuple[dict, dict]:
    sc = {p: {} for p in S12}; em = {p: {} for p in S12}; meta = {"executions": {}, "trigger_rows": 0}
    for c in COHORTS:
        g = gold([(ds, f) for ds, f in cohort_files(c).items()])
        bb = jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl")
        ex = sorted(runs.glob(f"exec*/cohort{c}/repair.jsonl"))
        reps = [{(r["dataset"], r["example_id"]): r for r in jl(p)} for p in ex]
        meta["executions"][c] = [str(p.relative_to(C)) for p in ex]
        for b in bb:
            k = (b["dataset"], b["example_id"]); st = (f"c{c}|{b['dataset']}", b["example_id"])
            for p in S12:
                vals = [g.score(k, (r[k]["arms"][p]["answer"] if b["trigger"] else b["answer"]), scorer) for r in reps] \
                    if b["trigger"] else [g.score(k, b["answer"], scorer)]
                sc[p][st] = fmean(v[1] for v in vals); em[p][st] = fmean(v[0] for v in vals)
            meta["trigger_rows"] += int(b["trigger"])
    return {"f1": sc, "em": em}, meta


def study3(scorer: str, runs: Path) -> tuple[dict, dict]:
    g = gold([(ds, f) for ds, f in S5_FILES.items()])
    execs = sorted(runs.glob("exec*"))
    per = {p: {} for p in S3}; pem = {p: {} for p in S3}
    for e in execs:
        bb = {(b["dataset"], b["example_id"]): b for b in jl(e / "ler_backbone/backbone.jsonl")}
        rp = {(r["dataset"], r["example_id"]): r for r in jl(e / "ler_repair/repair.jsonl")}
        it = {(r["dataset"], r["example_id"]): r for r in jl(e / "iterretgen/iterretgen.jsonl")}
        assert set(bb) == set(it) and len(bb) == 300, e
        for k, b in bb.items():
            preds = {"LER": rp[k]["arms"]["LER_k2"]["answer"] if b["trigger"] else b["answer"],
                     **{f"IRG_T{t}": it[k]["endpoints"][f"T{t}"]["answer"] for t in (1, 2, 3)}}
            for p, x in preds.items():
                em_, f1_ = g.score(k, x, scorer)
                per[p].setdefault((k[0], k[1]), []).append(f1_); pem[p].setdefault((k[0], k[1]), []).append(em_)
    f1 = {p: {k: fmean(v) for k, v in d.items()} for p, d in per.items()}
    em = {p: {k: fmean(v) for k, v in d.items()} for p, d in pem.items()}
    return {"f1": f1, "em": em}, {"executions": [str(e.relative_to(C)) for e in execs]}


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--validate", action="store_true")
    ap.add_argument("--variant", choices=["B", "D"], default="B"); ap.add_argument("--m", type=int, default=5)
    a = ap.parse_args()
    if a.validate: return validate()
    scorer = "project" if a.variant == "B" else "official"
    out = C / "analysis" / a.variant; out.mkdir(parents=True, exist_ok=True)
    s12, m12 = study12(scorer, C / "runs/study12"); s3, m3 = study3(scorer, C / "runs/study3")
    allc = {**PRIMARY, **SECONDARY}
    res = {"variant": a.variant, "scorer": scorer, "m": a.m, "scorer_role": SCORER_ROLE[a.variant],
           "in_primary_family": a.variant == PRIMARY_VARIANT,
           "primary_family": {"variant": PRIMARY_VARIANT, "metric": PRIMARY_METRIC, "contrasts": list(PRIMARY), "m": a.m, "bonferroni_level": 1 - 0.05 / a.m,
                              "source": "PROTOCOL.md section 5"},
           "hashes": {"alias_refs": sha(ALIAS / "mapping/alias_refs.json"), "alias_patch": sha(ALIAS / "code/alias_patch.py"),
                      "score_v2": sha(TV / "score_v2.py"), "this_script": sha(Path(__file__))},
           "meta": {"study12": m12, "study3": m3}, "policies": {}, "contrasts": {}}
    for metric in ("f1", "em"):
        for pol, d in {**s12[metric], **s3[metric]}.items():
            res["policies"].setdefault(pol, {})[f"macro_{metric}"] = macro(d)
            ds_ = {}
            for k, v in d.items(): ds_.setdefault(k[0].split("|")[-1], []).append(v)
            res["policies"][pol][f"per_dataset_{metric}"] = {x: fmean(v) for x, v in ds_.items()}
        c12 = {n: w for n, w in allc.items() if set(w) <= set(S12)}; c3 = {n: w for n, w in allc.items() if set(w) <= set(S3)}
        res["contrasts"][metric] = {**boot(s12[metric], c12, a.m), **boot(s3[metric], c3, a.m)}
        for n, r in res["contrasts"][metric].items():
            r["family"] = family(a.variant, metric, n); r["bonferroni_status"] = bonferroni_status(a.variant, metric, n)
    (out / "results.json").write_text(json.dumps(res, indent=1))
    with (out / "PRIMARY_CONTRASTS.csv").open("w", newline="") as f:
        w = csv.writer(f); w.writerow(["contrast", "family", "metric", "delta", "ci95_lo", "ci95_hi", "bonf_lo", "bonf_hi", "bonf_level", "p_boot", "p_bonf", "n", "scorer_role", "bonf_status"])
        for metric in ("f1", "em"):
            for n, r in res["contrasts"][metric].items():
                w.writerow([n, r["family"], metric, r["delta"], *r["ci95"], *r["ci_bonferroni"], r["bonferroni_level"], r["p_two_sided_boot"], r["p_bonferroni"], r["n"], res["scorer_role"], r["bonferroni_status"]])
    print(json.dumps({n: round(r["delta"], 4) for n, r in res["contrasts"]["f1"].items()})); return 0


if __name__ == "__main__":
    raise SystemExit(main())
