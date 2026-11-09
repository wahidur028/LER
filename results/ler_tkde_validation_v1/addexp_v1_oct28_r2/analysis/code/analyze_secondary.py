"""Secondary analysis and validation for the additional-experiment campaign (post-run, CPU only, saved outputs only).

Writes analysis/secondary/: validation.json, per_question_study12.csv, per_question_study3.csv, execution_level.csv,
class_contrasts.csv, class_outcomes.csv, class_contributions.csv, per_dataset_contrasts.csv, support_by_arm.csv, admissions.csv, bridge_exclusion.csv,
resources_study12.csv, resources_study3.csv, resource_differences.csv, determinism.csv.

Definitions follow the brief and classAB_v2_oct26/work/classAB_analysis.py: class labels from reconciliation/
CLASSES_eval_only.json, within-class macro over the nine strata, pooled = trigger-weighted, L3 = all annotated support text
found in the rendered prompt. The six-contrast class family is enumerated here, after the primary results were visible
(the brief requires it; PROTOCOL.md does not restate it). Resource intervals are descriptive.
"""
from __future__ import annotations
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, pstdev
import numpy as np

HERE = Path(__file__).resolve().parent; C = HERE.parents[1]
sys.path.insert(0, str(C / "code"))
import score_addexp as S  # noqa: E402
from score_addexp import V, ROOT, DS, COHORTS, S12, jl, gold, cohort_files, S5_FILES, boot  # noqa: E402
from score_v2 import nf, rnorm  # noqa: E402
OUT = C / "analysis/secondary"; OUT.mkdir(parents=True, exist_ok=True)
EXECS = (1, 2, 3); CHECK: list = []
CLS = json.load(open(C / "reconciliation/CLASSES_eval_only.json"))["classes_eval_only"]
TYPES = {(r["cohort"], r["dataset"], r["example_id"]): r["question_type"] for r in csv.DictReader(open(V / "review_closure_v1/question_types/question_type_map.csv"))}
CLASS_C = {"LER_minus_ICRQ": S.PRIMARY["LER_minus_ICRQ"], "d_removed": S.PRIMARY["d_removed"], "change": S.PRIMARY["change"]}


def check(name, ok, detail=""): CHECK.append({"check": name, "pass": bool(ok), "detail": detail}); print("PASS" if ok else "FAIL", name, detail, flush=True)
def write(name, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
def outcome(em, f1, ans): return "abstain" if (nf(ans) or not str(ans).strip()) else ("exact" if em == 1 else "partial" if f1 > 0 else "zero")
def ledger(p): return {q["request_id"]: q for q in jl(p)}
def visible(g, k, reqs):
    prompt = rnorm(" ".join(q["prompt"] for q in reqs)); sents = g.sents[k]
    return bool(sents) and sum(1 for _, s in sents if rnorm(s) and rnorm(s) in prompt) == len(sents)


def independent_refs():
    """Reference lists read directly, without GoldV2 or the alias patch."""
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(V / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
    out = {}
    for tag, files in [*[(c, cohort_files(c)) for c in COHORTS], ("s5", S5_FILES)]:
        for ds, f in files.items():
            for l in open(f, encoding="utf-8"):
                if l.strip():
                    r = json.loads(l); q = str(r.get("_id") or r.get("id"))
                    out[(ds, q)] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])] + (extra.get(q, []) if ds == "2wiki" else [])
    return out
def ind_norm(t):
    t = re.sub(r"\b(a|an|the)\b", " ", str(t).lower().strip())
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", t).split())
def ind_score(pred, refs):
    if pred is None or str(pred).strip().upper() == "NOT_FOUND": return 0.0, 0.0
    p = ind_norm(pred); em = f1 = 0.0
    for g in map(ind_norm, refs):
        em = max(em, float(p == g)); pt, gt = p.split(), g.split()
        if not pt and not gt: f1 = max(f1, 1.0); continue
        if not pt or not gt: continue
        n = sum((Counter(pt) & Counter(gt)).values())
        if n: f1 = max(f1, 2 * n / (len(pt) + len(gt)))
    return em, f1


def study12():
    Q = {}; rows = []; IR = independent_refs(); bad = Counter(); perq = {m: {p: {} for p in S12} for m in ("f1", "em")}; G = {}
    for c in COHORTS:
        g = G[c] = gold(list(cohort_files(c).items()))
        bb = jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl"); B = {(b["dataset"], b["example_id"]): b for b in bb}
        trig = {k for k, b in B.items() if b["trigger"]}; check(f"c{c}: 1,500 backbone rows", len(bb) == 1500, len(bb))
        for e in EXECS:
            d = C / f"runs/study12/exec{e}/cohort{c}"; reps = jl(d / "repair.jsonl"); L = ledger(d / "requests.jsonl")
            keys = [(r["dataset"], r["example_id"]) for r in reps]
            check(f"c{c} e{e}: repair keys == triggers, no duplicates", set(keys) == trig and len(keys) == len(trig), len(keys))
            for r in reps:
                k = (r["dataset"], r["example_id"]); b = B[k]; pool = [x["pid"] for x in b["pool"]]; e0 = b["e0"]
                if sorted(r["arms"]) != sorted(S12): bad["arm_set"] += 1
                if r["e0"] != e0: bad["e0_changed"] += 1
                for p in S12:
                    a = r["arms"][p]; ev = [x["pid"] for x in a["evidence"]]; add = a["added"]
                    if ev != e0 + add: bad["evidence_not_e0_plus_added"] += 1
                    if len(add) > 2 or len(set(add)) != len(add): bad["budget"] += 1
                    if any(x not in pool or x in e0 for x in add): bad["outside_candidates"] += 1
                    if a["cost"]["any_error"]: bad["request_error"] += 1
                    if a["cost"]["any_context_overflow_risk"]: bad["overflow"] += 1
                    em, f1 = g.score(k, a["answer"], "project"); emo, f1o = g.score(k, a["answer"], "official"); iem, if1 = ind_score(a["answer"], IR[k])
                    if abs(iem - em) > 1e-12 or abs(if1 - f1) > 1e-12: bad["independent_rescore"] += 1
                    reqs = [L[i] for i in a["cost"]["request_ids"]]
                    if len(reqs) != len(a["cost"]["request_ids"]): bad["ledger_missing"] += 1
                    rows.append({"study": "12", "cohort": c, "dataset": k[0], "example_id": k[1], "exec": e, "policy": p, "class": CLS[f"{c}|{k[0]}|{k[1]}"],
                                 "question_type": TYPES.get((str(c), k[0], k[1]), ""), "answer": a["answer"], "outcome": outcome(em, f1, a["answer"]), "em": em, "f1": round(f1, 6), "em_official": emo, "f1_official": round(f1o, 6),
                                 "added": "|".join(add), "support_complete": int(g.cov_class(k, ev) == "full"), "support_visible": int(visible(g, k, reqs)), "reason": a["reason"],
                                 "selection_s": a["selection_s"], "selector_forward_s": a["selector_forward_s"], "reader_s": a["reader_s"], "read_wall_s": a["read_wall_s"], "total_repair_latency_s": a["total_repair_latency_s"],
                                 "prompt_tokens": a["cost"]["prompt_tokens"], "completion_tokens": a["cost"]["completion_tokens"], "generation_calls": a["cost"]["generation_calls"], "selector_items": a["selector_items"],
                                 "selector_tokens": (a.get("n_tokens") or 0) + (a.get("n_tokens_calib") or 0), "selector_forwards": 2 if a.get("n_tokens") else 0, "rotation": r["schedule_rotation"]})
        for k, b in B.items():
            st = (f"c{c}|{k[0]}", k[1])
            for p in S12:
                for m, i in (("em", 0), ("f1", 1)): perq[m][p][st] = g.score(k, b["answer"], "project")[i]
    check("Studies 1/2: row-level structural checks", not bad, dict(bad))
    agg = defaultdict(list)
    for r in rows: agg[(r["policy"], f"c{r['cohort']}|{r['dataset']}", r["example_id"])].append(r)
    for (p, st, q), v in agg.items():
        assert len(v) == 3; perq["f1"][p][(st, q)] = fmean(x["f1"] for x in v); perq["em"][p][(st, q)] = fmean(x["em"] for x in v)
    return rows, perq


def study3():
    g = gold(list(S5_FILES.items())); IR = independent_refs(); rows = []; bad = Counter(); trig = {}
    types = {}
    for ds, f in S5_FILES.items():
        for l in open(f, encoding="utf-8"):
            if l.strip():
                r = json.loads(l); types[(ds, str(r.get("_id") or r.get("id")))] = r.get("type", "")
    for e in EXECS:
        d = C / f"runs/study3/exec{e}"; bb = {(b["dataset"], b["example_id"]): b for b in jl(d / "ler_backbone/backbone.jsonl")}
        rp = {(r["dataset"], r["example_id"]): r for r in jl(d / "ler_repair/repair.jsonl")}; it = {(r["dataset"], r["example_id"]): r for r in jl(d / "iterretgen/iterretgen.jsonl")}
        LB, LR = ledger(d / "ler_backbone/requests.jsonl"), ledger(d / "ler_repair/requests.jsonl"); LI = ledger(d / "iterretgen/requests.jsonl")
        check(f"s3 e{e}: 300 rows in backbone and Iter-RetGen; repairs == triggers", len(bb) == 300 and len(it) == 300 and set(rp) == {k for k, b in bb.items() if b["trigger"]}, [len(bb), len(it), len(rp)])
        trig[e] = dict(Counter(k[0] for k, b in bb.items() if b["trigger"]))
        for k, b in bb.items():
            t = b["trigger"]; a = rp[k]["arms"]["LER_k2"] if t else None; ans = a["answer"] if t else b["answer"]
            ev = [x["pid"] for x in a["evidence"]] if t else b["e0"]; reqs = [LB[i] for i in b["cost"]["request_ids"]] + ([LR[i] for i in a["cost"]["request_ids"]] if t else [])
            if t and (ev != b["e0"] + a["added"] or len(a["added"]) > 2): bad["ler_evidence"] += 1
            if b["cost"]["any_error"] or (t and a["cost"]["any_error"]): bad["request_error"] += 1
            base = {"study": "3", "dataset": k[0], "example_id": k[1], "exec": e, "question_type": types.get(k, "")}
            def add(pol, answer, evidence, reqs, lat, ptok, ctok, calls, extra):
                em, f1 = g.score(k, answer, "project"); emo, f1o = g.score(k, answer, "official"); iem, if1 = ind_score(answer, IR[k])
                if abs(iem - em) > 1e-12 or abs(if1 - f1) > 1e-12: bad["independent_rescore"] += 1
                rows.append({**base, "policy": pol, "answer": answer, "outcome": outcome(em, f1, answer), "em": em, "f1": round(f1, 6), "em_official": emo, "f1_official": round(f1o, 6), "support_complete": int(g.cov_class(k, evidence) == "full"), "support_visible": int(visible(g, k, reqs)),
                             "latency_s": lat, "prompt_tokens": ptok, "completion_tokens": ctok, "generation_calls": calls, **extra})
            add("LER", ans, ev, reqs, b["cost"]["ce_s"] + b["cost"]["summed_request_latency_s"] + (a["total_repair_latency_s"] if t else 0), b["cost"]["prompt_tokens"] + (a["cost"]["prompt_tokens"] if t else 0),
                b["cost"]["completion_tokens"] + (a["cost"]["completion_tokens"] if t else 0), b["cost"]["generation_calls"] + (a["cost"]["generation_calls"] if t else 0), {"trigger": int(t)})
            R = it[k]; ce = pt = ct = rd = 0.0; seen: set = set()
            pids = {x["pid"] for x in b["pool"]}
            for i, step in enumerate(R["iterations"], 1):
                if step["t"] != i or not set(step["top5"]) <= pids or len(step["top5"]) != min(5, R["pool_size"]) : bad["irg_iteration"] += 1
                if step["request"]["any_error"]: bad["request_error"] += 1
                ce += step["ce_s"]; rd += step["request"]["summed_request_latency_s"]; pt += step["request"]["prompt_tokens"]; ct += step["request"]["completion_tokens"]
                ep = R["endpoints"][f"T{i}"]; cu = ep["cumulative"]
                if ep["answer"] != step["answer"]: bad["irg_endpoint_answer"] += 1
                if abs(cu["ce_s"] - ce) > 1e-6 or abs(cu["reader_s"] - rd) > 1e-6 or cu["prompt_tokens"] != pt or cu["output_tokens"] != ct: bad["irg_cumulative"] += 1
                ids = sum((R["iterations"][j]["request"]["request_ids"] for j in range(i)), [])
                if abs(sum(LI[x]["eval_count"] for x in ids) - ct) > 0 or len(ids) != i: bad["irg_ledger_prefix"] += 1
                add(f"IRG_T{i}", step["answer"], step["top5"], [LI[x] for x in step["request"]["request_ids"]], ce + rd, pt, ct, i, {"trigger": ""})
    check("Study 3: row-level, prefix and ledger checks", not bad, dict(bad))
    return rows, trig


def execution_level(r12, r3):
    out = []
    def est(rows, pol, e, key):
        st = defaultdict(list)
        for r in rows:
            if r["policy"] == pol and r["exec"] == e: st[key(r)].append(r)
        return st
    base = {}
    for c in COHORTS:
        gg = gold(list(cohort_files(c).items()))
        for b in jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl"):
            if not b["trigger"]: base.setdefault(f"c{c}|{b['dataset']}", []).append(gg.score((b["dataset"], b["example_id"]), b["answer"], "project")[1])
    for e in EXECS:
        f = {}
        for p in S12:
            st = defaultdict(list)
            for r in r12:
                if r["policy"] == p and r["exec"] == e: st[f"c{r['cohort']}|{r['dataset']}"].append(r["f1"])
            f[p] = fmean(fmean(v + base[s]) for s, v in st.items())
        for p in S.S3:
            st = defaultdict(list)
            for r in r3:
                if r["policy"] == p and r["exec"] == e: st[r["dataset"]].append(r["f1"])
            f[p] = fmean(fmean(v) for v in st.values())
        for n, w in {**S.PRIMARY, **S.SECONDARY}.items():
            out.append({"contrast": n, "exec": e, "delta_f1": sum(x * f[p] for p, x in w.items())})
    rows = []
    for n in {**S.PRIMARY, **S.SECONDARY}:
        v = [x["delta_f1"] for x in out if x["contrast"] == n]
        rows.append({"contrast": n, "exec1": v[0], "exec2": v[1], "exec3": v[2], "mean": fmean(v), "sd_between_exec_pop": pstdev(v), "range": max(v) - min(v)})
    write("execution_level.csv", rows)


def class_analyses(r12, perq):
    trig = {(f"c{r['cohort']}|{r['dataset']}", r["example_id"]): r["class"] for r in r12}
    rows, outs, contrib = [], [], []
    for cl in ("A", "B"):
        ks = {k for k, v in trig.items() if v == cl}
        for metric in ("f1", "em"):
            sc = {p: {k: v for k, v in perq[metric][p].items() if k in ks} for p in S12}
            res = boot(sc, CLASS_C, 6)
            for n, r in res.items():
                pooled = fmean(sum(w * sc[p][k] for p, w in CLASS_C[n].items()) for k in ks)
                rows.append({"class": cl, "contrast": n, "metric": metric, "n": r["n"], "macro9": r["delta"], "pooled": pooled, "ci95_lo": r["ci95"][0], "ci95_hi": r["ci95"][1], "bonf6_lo": r["ci_bonferroni"][0], "bonf6_hi": r["ci_bonferroni"][1], "p_boot": r["p_two_sided_boot"], "family": "class_m6" if metric == "f1" else "secondary_em"})
    write("class_contrasts.csv", rows)
    for n, w in {**CLASS_C, "d_full": S.SECONDARY["d_full_LER_minus_Append2"]}.items():
        st = defaultdict(lambda: defaultdict(float)); 
        for k, cl in trig.items():
            st[k[0]][cl] += sum(x * perq["f1"][p][k] for p, x in w.items())
        a = fmean(v["A"] / 500 for v in st.values()); b = fmean(v["B"] / 500 for v in st.values())
        tot = fmean(fmean(sum(x * perq["f1"][p][k] for p, x in w.items()) for k in perq["f1"]["S_LER"] if k[0] == s) for s in st)
        contrib.append({"contrast": n, "overall": tot, "class_A_contribution": a, "class_B_contribution": b, "share_B": b / tot if tot else None})
        check(f"class contributions sum to overall: {n}", abs(a + b - tot) < 1e-12, tot)
    write("class_contributions.csv", contrib)


def tables(r12, r3):
    rows = []
    for study, data, pols, groups in (("12", r12, S12, ("dataset", "class")), ("3", r3, S.S3, ("dataset",))):
        for p in pols:
            v = [r for r in data if r["policy"] == p]
            for g in ("all", *groups):
                for lv in (["all"] if g == "all" else sorted({r[g] for r in v})):
                    w = [r for r in v if g == "all" or r[g] == lv]; c = Counter(r["outcome"] for r in w); n = len(w)
                    rows.append({"study": study, "policy": p, "group": g, "level": lv, "n_question_exec": n, "answered_rate": 1 - c["abstain"] / n, "exact": c["exact"] / n, "partial": c["partial"] / n, "zero": c["zero"] / n, "abstain": c["abstain"] / n, "mean_f1_over_group": fmean(r["f1"] for r in w), "support_complete": fmean(r["support_complete"] for r in w), "support_visible": fmean(r["support_visible"] for r in w)})
    write("admissions.csv", rows)
    x = []
    for p in S12:
        for cl in ("A", "B", "all"):
            v = [r for r in r12 if r["policy"] == p and (cl == "all" or r["class"] == cl)]
            for sc in (1, 0):
                w = [r for r in v if r["support_complete"] == sc]
                if w: x.append({"policy": p, "class": cl, "support_complete": sc, "n": len(w), "answered": sum(r["outcome"] != "abstain" for r in w) / len(w), "exact": sum(r["outcome"] == "exact" for r in w) / len(w), "complete_not_visible": sum(not r["support_visible"] for r in w) / len(w)})
    write("support_by_arm.csv", x)
    d = []
    for lab, data, pols, key in (("12", r12, S12, ("cohort", "dataset", "example_id")), ("3", r3, S.S3, ("dataset", "example_id"))):
        for p in pols:
            by = defaultdict(list)
            for r in data:
                if r["policy"] == p: by[tuple(r[k] for k in key)].append(r["answer"])
            same = sum(len(set(v)) == 1 for v in by.values())
            d.append({"study": lab, "policy": p, "questions": len(by), "identical_answer_all_exec": same, "share": same / len(by)})
    write("determinism.csv", d)


def boot_mean(diff: dict, n=20000, seed=20261002):
    """Descriptive paired interval on a stratified macro mean of per-question differences."""
    rng = np.random.default_rng(seed); arrs = [np.array(v) for v in diff.values()]
    obs = float(np.mean([a.mean() for a in arrs])); s = np.zeros(n)
    for a in arrs: s += a[rng.integers(0, len(a), (n, len(a)))].mean(1)
    s = np.sort(s / len(arrs)); return obs, float(s[int(.025 * (n - 1))]), float(s[int(.975 * (n - 1))])


def resources(r12, r3):
    m12 = ["selection_s", "selector_forward_s", "reader_s", "read_wall_s", "total_repair_latency_s", "prompt_tokens", "completion_tokens", "generation_calls", "selector_items", "selector_tokens", "selector_forwards"]
    rows = []
    for p in S12:
        v = [r for r in r12 if r["policy"] == p]
        row = {"policy": p, "n_trigger_exec": len(v)}
        for m in m12: row[f"{m}_per_abstention"] = fmean(float(r[m]) for r in v)
        row["total_repair_latency_s_per_original_question"] = row["total_repair_latency_s_per_abstention"] * 1462 / 4500
        row["reader_tokens_per_original_question"] = (row["prompt_tokens_per_abstention"] + row["completion_tokens_per_abstention"]) * 1462 / 4500
        rows.append(row)
    write("resources_study12.csv", rows)
    rows = []
    for p in S.S3:
        v = [r for r in r3 if r["policy"] == p]
        row = {"policy": p, "n_question_exec": len(v)}
        for m in ("latency_s", "prompt_tokens", "completion_tokens", "generation_calls"): row[m + "_per_question"] = fmean(float(r[m]) for r in v)
        for ds in DS: row[f"latency_s_{ds}"] = fmean(float(r["latency_s"]) for r in v if r["dataset"] == ds)
        rows.append(row)
    write("resources_study3.csv", rows)
    diffs = []
    def q(data, key, m):
        t = defaultdict(list)
        for r in data: t[(r["policy"], *[r[k] for k in key])].append(float(r[m]))
        return {k: fmean(v) for k, v in t.items()}
    for m in ("total_repair_latency_s", "prompt_tokens", "completion_tokens", "generation_calls"):
        t = q(r12, ("cohort", "dataset", "example_id"), m)
        for o in ("S_APPEND2", "S_ICR_Q", "T_COND", "T_QONLY"):
            st = defaultdict(list)
            for k, v in t.items():
                if k[0] == "S_LER": st[k[1:3]].append(v - t[(o, *k[1:])])
            d, lo, hi = boot_mean(st); diffs.append({"study": "12", "contrast": f"S_LER-{o}", "metric": m, "unit": "per abstention, macro9", "delta": d, "ci95_lo": lo, "ci95_hi": hi})
    for m in ("latency_s", "prompt_tokens", "completion_tokens", "generation_calls"):
        t = q(r3, ("dataset", "example_id"), m)
        for o in ("IRG_T1", "IRG_T2", "IRG_T3"):
            st = defaultdict(list)
            for k, v in t.items():
                if k[0] == "LER": st[k[1]].append(v - t[(o, *k[1:])])
            d, lo, hi = boot_mean(st); diffs.append({"study": "3", "contrast": f"LER-{o}", "metric": m, "unit": "per question, macro3", "delta": d, "ci95_lo": lo, "ci95_hi": hi})
    write("resource_differences.csv", diffs)


def bridge(r12, r3, perq):
    types = {(f"c{c}|{ds}", q): t for (c, ds, q), t in TYPES.items() if ds == "2wiki"}
    excl = {k for k, t in types.items() if t == "bridge_comparison"}
    check("bridge exclusion removes 329 2Wiki questions", len(excl) == 329, len(excl))
    res = []
    for metric in ("f1",):
        sc = {p: {k: v for k, v in perq[metric][p].items() if k not in excl} for p in S12}
        c = {**S.PRIMARY, **S.SECONDARY}; c = {n: w for n, w in c.items() if set(w) <= set(S12)}
        for n, r in boot(sc, c, 5).items():
            res.append({"study": "12", "contrast": n, "metric": metric, "n_full": 4500, "n_retained": r["n"], "n_excluded": 4500 - r["n"], "delta": r["delta"], "ci95_lo": r["ci95"][0], "ci95_hi": r["ci95"][1], "bonf_lo": r["ci_bonferroni"][0], "bonf_hi": r["ci_bonferroni"][1]})
    t3 = defaultdict(list); ty = {}
    for r in r3: t3[(r["policy"], r["dataset"], r["example_id"])].append(r["f1"]); ty[(r["dataset"], r["example_id"])] = r["question_type"]
    sc = defaultdict(dict)
    for (p, ds, q), v in t3.items():
        if ty[(ds, q)] != "bridge_comparison": sc[p][(ds, q)] = fmean(v)
    c = {n: w for n, w in {**S.PRIMARY, **S.SECONDARY}.items() if set(w) <= set(S.S3)}
    for n, r in boot(sc, c, 5).items():
        res.append({"study": "3", "contrast": n, "metric": "f1", "n_full": 300, "n_retained": r["n"], "n_excluded": 300 - r["n"], "delta": r["delta"], "ci95_lo": r["ci95"][0], "ci95_hi": r["ci95"][1], "bonf_lo": r["ci_bonferroni"][0], "bonf_hi": r["ci_bonferroni"][1]})
    write("bridge_exclusion.csv", res)


def per_dataset(r3, perq):
    """Secondary per-dataset contrasts, nominal 95 % only; never part of the primary family."""
    rows = []
    c12 = {n: w for n, w in {**S.PRIMARY, **S.SECONDARY}.items() if set(w) <= set(S12)}
    c3 = {n: w for n, w in {**S.PRIMARY, **S.SECONDARY}.items() if set(w) <= set(S.S3)}
    t3 = defaultdict(list)
    for r in r3: t3[(r["policy"], r["dataset"], r["example_id"])].append(r["f1"])
    for ds in DS:
        sc = {p: {k: v for k, v in perq["f1"][p].items() if k[0].endswith("|" + ds)} for p in S12}
        for n, r in boot(sc, c12, 5).items(): rows.append({"study": "12", "dataset": ds, "contrast": n, "n": r["n"], "delta": r["delta"], "ci95_lo": r["ci95"][0], "ci95_hi": r["ci95"][1]})
        sc = defaultdict(dict)
        for (p, d, q), v in t3.items():
            if d == ds: sc[p][(d, q)] = fmean(v)
        for n, r in boot(sc, c3, 5).items(): rows.append({"study": "3", "dataset": ds, "contrast": n, "n": r["n"], "delta": r["delta"], "ci95_lo": r["ci95"][0], "ci95_hi": r["ci95"][1]})
    write("per_dataset_contrasts.csv", rows)


def main():
    r12, perq = study12(); r3, trig = study3()
    prim = json.load(open(C / "analysis/B/results.json"))
    for p in S12:
        ours = S.macro(perq["f1"][p]); check(f"per-question rows reproduce primary macro F1: {p}", abs(ours - prim["policies"][p]["macro_f1"]) < 2e-6, ours)
    write("per_question_study12.csv", r12); write("per_question_study3.csv", r3)
    execution_level(r12, r3); tables(r12, r3); resources(r12, r3); class_analyses(r12, perq); bridge(r12, r3, perq); per_dataset(r3, perq)
    json.dump({"all_pass": all(c["pass"] for c in CHECK), "n": len(CHECK), "study3_fresh_triggers": trig, "checks": CHECK}, open(OUT / "validation.json", "w"), indent=1)
    print("ALL_PASS", all(c["pass"] for c in CHECK), len(CHECK), trig)


if __name__ == "__main__":
    raise SystemExit(main())
