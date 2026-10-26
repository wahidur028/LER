"""Frozen analysis of the CR-v1 common-reader study (common_reader_v1/PROTOCOL.md). CPU only, no model calls.

Reads the nine scored executions c10{1,2,3}_e{1,2,3} (never the smoke runs), the frozen AV2/AV3 backbone rows and the cohort files; writes common_reader_v1/analysis/.

  validation   section-6 gates (completeness, displayed passages, trigger and preservation, request ledger,
               no flush, schedule, Ollama version, model and code identity, selection agreement with the four-policy LER_k2)
  scores       project and official scorers; NOT_FOUND = 0; per question, the mean over its three executions
  contrasts    one paired stratified bootstrap over questions (9 cohort x dataset strata, equal weight; 20,000
               replicates; seed 20261002; index quantiles) shared by every contrast, metric and population;
               primary = LER - TOP6 and LER - TOP8 on project F1, Bonferroni 97.5%; everything else secondary
  executions   every execution's contrasts (dataset strata, own draws, same seed); execution-index aggregates;
               within-cohort SD and sign agreement; per-question answer agreement; exploratory two-stage
               bootstrap (executions within cohort, then questions; 5,000 replicates, seed 20261003)
  transitions  each policy against the same execution's TOP4
  resources    per question over the complete workload (LER counts its TOP4 once): reader input / output tokens,
               reader calls, retries, conditioned cross-encoder pairs and seconds, measured uninterrupted policy
               time and the reconstructed component sum (separately), prompt-evaluation and generation seconds;
               shared preparation and the separately measured question-only ranking are reported apart
  memory       shared provisioning per execution (device GPU, process RSS) and the per-call cross-encoder
               allocation of LER's conditioned scoring; no whole-job peak is attributed to a policy

    python tkde_validation/common_reader_v1/analyze_common_reader.py
Test-only environment overrides: CR_DIR, CR_REPLICATES, CR_TWO_STAGE_REPLICATES, CR_ALLOW_LIMITED=1.
"""
from __future__ import annotations
import csv, json, os, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import random
import numpy as np

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(HERE), str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import ROOT, V, gold, jl, sha, write_csv, write_json   # noqa: E402

STUDY = Path(os.environ["CR_DIR"]) if os.environ.get("CR_DIR") else V / "common_reader_v1"; AN = STUDY / "analysis"
REP, SEED = int(os.environ.get("CR_REPLICATES", "20000")), 20261002
REP2, SEED2 = int(os.environ.get("CR_TWO_STAGE_REPLICATES", "5000")), 20261003
ALLOW_LIMITED = os.environ.get("CR_ALLOW_LIMITED") == "1"
COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
POLICIES = ("TOP4", "TOP6", "TOP8", "LER")
CONTRASTS = [("LER", "TOP6"), ("LER", "TOP8"), ("LER", "TOP4"), ("TOP6", "TOP4"), ("TOP8", "TOP4"), ("TOP8", "TOP6")]
PRIMARY = CONTRASTS[:2]
METRICS = ("f1", "em", "f1_official")
RES_METRICS = ("input_tokens", "output_tokens", "reader_calls", "measured_s", "diag_component_exclusion_s")
# diag_component_exclusion_s = measured policy wall time minus the policy's prompt-evaluation seconds: a
# component-exclusion diagnostic on a shared server with prompt caching enabled; never cache-free or corrected latency
LEVELS = (("95", 0.05), ("97.5", 0.025))
SCORED_ROLES = ("TOP4", "TOP6", "TOP8", "LER_REPAIR")
UNITS = ("LER_UNIT", "TOP6", "TOP8")
QTYPE = V / "review_closure_v1/question_types/question_type_map.csv"
FOURPOL = V / "review_closure_v1/four_policy"


def cname(a, b): return f"{a} - {b}"


def jlx(p): return jl(p) if p.exists() else []     # optional files (flush.jsonl absent in v1.1 scored executions)


def quant(s, alpha):
    n = len(s); return [float(s[max(0, int(alpha / 2 * (n - 1)))]), float(s[min(n - 1, int((1 - alpha / 2) * (n - 1)))])]


def stratified_draws(groups: list[np.ndarray], reps: int, seed: int) -> np.ndarray:
    """groups: per stratum an (n, C) array of paired values. Returns (reps, strata, C) stratum means on the
    campaign's draw stream (random.Random(seed), randrange per draw, strata in the given order)."""
    rng = random.Random(seed); out = np.empty((reps, len(groups), groups[0].shape[1]))
    for b in range(reps):
        for i, g in enumerate(groups):
            n = len(g); out[b, i] = g[[rng.randrange(n) for _ in range(n)]].mean(axis=0)
    return out


def summarize_draws(draws, groups, idx, cols, labels, extra=None):
    """mean over the strata idx of the stratum means, observed and bootstrap, for every column."""
    rows = []
    means = draws[:, idx, :].mean(axis=1)
    for j, lab in zip(cols, labels):
        obs = float(np.mean([groups[i][:, j].mean() for i in idx])); s = np.sort(means[:, j])
        r = {**lab, **(extra or {}), "n": int(sum(len(groups[i]) for i in idx)), "strata": len(idx), "delta": obs}
        for name, a in LEVELS: r[f"ci{name}_lo"], r[f"ci{name}_hi"] = quant(s, a)
        rows.append(r)
    return rows


def decision(r):
    lo, hi = r["ci97.5_lo"], r["ci97.5_hi"]
    return "LER higher" if lo > 0 else "LER lower" if hi < 0 else "not established"


def main() -> int:
    t_start = time.time(); AN.mkdir(parents=True, exist_ok=True)
    checks = []
    def check(name, ok, detail=None): checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})

    # ------------------------------------------------------------------ load
    E = {}
    for c in COHORTS:
        for e in EXECS:
            d = STUDY / f"c{c}_e{e}"
            E[(c, e)] = {"dir": d, "rows": jl(d / "rows.jsonl"), "reqs": jl(d / "requests.jsonl"), "flush": jlx(d / "flush.jsonl"),
                         "manifest": json.loads((d / "run_manifest.json").read_text()) if (d / "run_manifest.json").exists() else {},
                         "status": (d / "status.txt").read_text() if (d / "status.txt").exists() else ""}
    check("all nine executions present and STATUS=COMPLETE", all("STATUS=COMPLETE" in x["status"] for x in E.values()),
          {f"c{c}_e{e}": x["status"].split("\n")[0] for (c, e), x in E.items()})
    limited = any(x["manifest"].get("limited") for x in E.values())
    check("no limited execution (functional tests excepted)", not limited or ALLOW_LIMITED, {"limited": limited})
    man = [x["manifest"] for x in E.values()]
    check("one Ollama version across executions", len({m.get("ollama_version") for m in man}) == 1, sorted({str(m.get("ollama_version")) for m in man}))
    check("one model digest across executions", len({m.get("model_digest") for m in man}) == 1, sorted({str(m.get("model_digest")) for m in man}))
    check("identical code hashes across executions", len({json.dumps(m.get("code"), sort_keys=True) for m in man}) == 1)
    check("one protocol hash across executions", len({m.get("inputs", {}).get("protocol") for m in man}) == 1)
    fixed = ("k", "snippet_chars", "clip", "num_ctx", "ollama_model", "expected_digest", "reranker_model", "question_ce_batch",
             "repair_ce_batch", "warmup", "request_timeout", "max_reader_calls")
    check("identical fixed configuration across executions", len({json.dumps({k: m.get("config", {}).get(k) for k in fixed}, sort_keys=True) for m in man}) == 1)
    BB = {c: {(b["dataset"], b["example_id"]): b for b in jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl")} for c in COHORTS}
    for c in COHORTS:
        m = E[(c, 1)]["manifest"]
        check(f"c{c}: backbone hash matches the frozen AV2/AV3 rows", m.get("inputs", {}).get("backbone") == sha(V / f"AV2_AV3/cohort{c}/backbone.jsonl"))

    # ------------------------------------------------------------------ structural gates
    from cr_runner import ORDERS
    ok = defaultdict(lambda: True); detail = Counter()
    for (c, e), x in E.items():
        keys = [(r["dataset"], r["example_id"]) for r in x["rows"]]
        ok["unique question per execution"] &= len(keys) == len(set(keys))
        ok["question set identical across a cohort's executions"] &= set(keys) == {(r["dataset"], r["example_id"]) for r in E[(c, 1)]["rows"]}
        if not limited: ok["1,500 questions per execution"] &= len(keys) == 1500
        ref = {}
        for r in x["rows"]:
            b = BB[c][(r["dataset"], r["example_id"])]; rk = [y["pid"] for y in b["ranking"]]; st = r["steps"]
            for s, K in (("TOP4", 4), ("TOP6", 6), ("TOP8", 8)):
                ok["TOP-K displayed = recorded ranking[:K], count min(K, pool)"] &= [y["pid"] for y in st[s]["evidence"]] == rk[:K] and st[s]["displayed_passages"] == min(K, len(rk))
            rp = st["LER_REPAIR"]
            ok["repair iff TOP4 final answer is NOT_FOUND"] &= rp["triggered"] == (st["TOP4"]["answer"] == "NOT_FOUND")
            if rp["triggered"]:
                ev = [y["pid"] for y in rp["evidence"]]
                ok["repair evidence = E0 first + <=2 added outside E0"] &= ev[:len(b["e0"])] == b["e0"] and not set(rp["added"]) & set(b["e0"]) and len(rp["added"]) <= 2 and ev[len(b["e0"]):] == rp["added"]
                ok["LER answer = repair answer when triggered"] &= r["LER"]["answer"] == rp["answer"]
            else:
                ok["LER answer = TOP4 answer when not triggered"] &= r["LER"]["answer"] == st["TOP4"]["answer"]
            ok["schedule: order index and order as frozen"] &= r["order_index"] == (r["position"] + 2 * (e - 1)) % 6 and r["order"] == ORDERS[r["order_index"]]
            ok["unit positions match the order"] &= r.get("unit_positions") == {u: r["order"].index(u) + 1 for u in r["order"]}
            ok["unit clocks positive; LER unit covers its TOP4"] &= all(r["unit_wall_s"][u] > 0 for u in ("TOP4", "TOP6", "TOP8", "LER")) and r["unit_wall_s"]["LER"] >= r["unit_wall_s"]["TOP4"]
            for s in SCORED_ROLES:
                if "cost" in st.get(s, {}):
                    for rid in st[s]["cost"]["request_ids"]: ref[rid] = ref.get(rid, 0) + 1
                    ok["reader calls = 1 or 2 per read"] &= st[s]["cost"]["generation_calls"] in (1, 2)
        scored = [q for q in x["reqs"] if q.get("role") in SCORED_ROLES]
        byid = {q["request_id"]: q for q in scored}
        ok["every referenced request exists, referenced once"] &= all(v == 1 for v in ref.values()) and set(ref) <= set(byid)
        disc = [q for q in scored if q["request_id"] not in ref]; detail[f"c{c}_e{e}_discarded_requests"] = len(disc)
        used = [byid[i] for i in ref if i in byid]
        ok["referenced requests: no error"] &= not any("error" in q for q in used)
        ok["referenced requests: server metadata recorded"] &= all("response_meta" in q for q in used)
        ok["referenced requests: done_reason stop"] &= all(q.get("done_reason") == "stop" for q in used)
        ok["referenced requests: no context-overflow risk"] &= not any(q.get("context_overflow_risk") for q in used)
        tok_rows = sum(st[s]["cost"]["prompt_tokens"] + st[s]["cost"]["completion_tokens"] for r in x["rows"] for st in [r["steps"]] for s in SCORED_ROLES if "cost" in st.get(s, {}))
        ok["row tokens reconcile with the request log"] &= tok_rows == sum((q.get("prompt_eval_count") or 0) + (q.get("eval_count") or 0) for q in used)
        ok["no unit flush in scored executions (protocol v1.1)"] &= not x["flush"]
        oc = Counter(r["order_index"] for r in x["rows"]); detail[f"c{c}_e{e}_order_use"] = dict(sorted(oc.items()))
        detail[f"c{c}_e{e}_qrank_order_agreement"] = sum(r["shared"]["qrank_order_agrees"] for r in x["rows"])
        detail[f"c{c}_e{e}_qrank_top8_agreement"] = sum(r["shared"]["qrank_top8_agrees"] for r in x["rows"])
    for k, v in ok.items(): check(k, v)
    # selection agreement with the four-policy LER_k2 on questions that were primary triggers there
    agree = total = 0
    for c in COHORTS:
        fp = FOURPOL / f"cohort{c}/repair.jsonl"
        if not fp.exists(): continue
        prev = {(r["dataset"], r["example_id"]): r["arms"]["LER_k2"]["added"] for r in jl(fp) if "LER_k2" in r.get("arms", {})}
        for e in EXECS:
            for r in E[(c, e)]["rows"]:
                k = (r["dataset"], r["example_id"]); rp = r["steps"]["LER_REPAIR"]
                if rp["triggered"] and k in prev: total += 1; agree += rp["added"] == prev[k]
    check("LER selection agrees with the four-policy LER_k2 where both selected", agree == total, {"agree": agree, "compared": total})

    # ------------------------------------------------------------------ scores
    files = {c: {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DATASETS} for c in COHORTS}
    G = {c: gold(files[c]) for c in COHORTS}
    S = {}   # (c, e, ds, qid, policy) -> metrics
    rows_out = []
    for (c, e), x in E.items():
        for r in x["rows"]:
            k = (r["dataset"], r["example_id"])
            ans = {"TOP4": r["steps"]["TOP4"]["answer"], "TOP6": r["steps"]["TOP6"]["answer"], "TOP8": r["steps"]["TOP8"]["answer"], "LER": r["LER"]["answer"]}
            for p, a_ in ans.items():
                em, f1 = G[c].score(k, a_, "project"); emo, f1o = G[c].score(k, a_, "official")
                S[(c, e, k[0], k[1], p)] = {"f1": f1, "em": em, "f1_official": f1o, "em_official": emo, "answer": a_}
                rows_out.append({"cohort": c, "execution": e, "dataset": k[0], "example_id": k[1], "policy": p, "answer": a_,
                                 "f1": f1, "em": em, "f1_official": f1o, "em_official": emo,
                                 "source": (r["LER"]["source"] if p == "LER" else p)})
    write_csv(AN / "policy_scores.csv", rows_out)
    QK = {c: sorted({(r["dataset"], r["example_id"]) for r in E[(c, 1)]["rows"]}) for c in COHORTS}
    def qmean(c, k, p, m): return float(np.mean([S[(c, e, k[0], k[1], p)][m] for e in EXECS]))

    # resources per (c, e, question, policy)
    R = {}
    for (c, e), x in E.items():
        for r in x["rows"]:
            k = (r["dataset"], r["example_id"]); st = r["steps"]; ut = r["unit_wall_s"]; rp = st["LER_REPAIR"]
            def base(s): return {"input_tokens": st[s]["cost"]["prompt_tokens"], "output_tokens": st[s]["cost"]["completion_tokens"],
                                 "reader_calls": st[s]["cost"]["generation_calls"], "retries": st[s]["cost"]["generation_calls"] - 1,
                                 "prompt_eval_s": st[s]["prompt_eval_s"], "eval_s": st[s]["eval_s"], "component_s": st[s]["reader_request_s"],
                                 "ce_pairs": 0, "selection_s": 0.0, "ce_score_s": 0.0, "displayed": st[s]["displayed_passages"],
                                 "clipped_displayed": sum(y["clipped"] for y in st[s]["evidence"])}
            for p, unit in (("TOP4", "TOP4"), ("TOP6", "TOP6"), ("TOP8", "TOP8")):
                R[(c, e, k, p)] = {**base(p), "measured_s": ut[unit]}
                R[(c, e, k, p)]["diag_component_exclusion_s"] = ut[unit] - R[(c, e, k, p)]["prompt_eval_s"]
            L = dict(base("TOP4")); L["measured_s"] = ut["LER"]
            if rp["triggered"]:
                b2 = base("LER_REPAIR")
                for f in ("input_tokens", "output_tokens", "reader_calls", "retries", "prompt_eval_s", "eval_s", "component_s"): L[f] += b2[f]
                L.update({"ce_pairs": rp["ce_pairs"], "selection_s": rp["selection_s"], "ce_score_s": rp["ce_score_s"],
                          "displayed_repair": b2["displayed"], "clipped_displayed_repair": b2["clipped_displayed"]})
                L["component_s"] += rp["selection_s"]
            L["triggered"] = int(rp["triggered"])
            L["diag_component_exclusion_s"] = L["measured_s"] - L["prompt_eval_s"]
            R[(c, e, k, "LER")] = L
            R[(c, e, k, "shared")] = {"prep_s": r["shared"]["prep_s"], "qrank_s": r["shared"]["qrank_s"], "qrank_ce_pairs": r["shared"]["qrank_ce_pairs"]}

    # ------------------------------------------------------------------ one shared bootstrap over questions
    strata = [(c, ds) for c in COHORTS for ds in DATASETS]
    cols, labels = [], []
    for a_, b_ in CONTRASTS:
        for m in METRICS: labels.append({"contrast": cname(a_, b_), "metric": m, "kind": "accuracy"})
    for a_, b_ in PRIMARY:
        for m in RES_METRICS: labels.append({"contrast": cname(a_, b_), "metric": m, "kind": "resource"})
    def stratum_matrix(c, ds, exclude=None):
        rows_ = []
        for k in QK[c]:
            if k[0] != ds or (exclude and exclude(c, k)): continue
            v = [qmean(c, k, a_, m) - qmean(c, k, b_, m) for a_, b_ in CONTRASTS for m in METRICS]
            v += [float(np.mean([R[(c, e, k, a_)][m] for e in EXECS])) - float(np.mean([R[(c, e, k, b_)][m] for e in EXECS]))
                  for a_, b_ in PRIMARY for m in RES_METRICS]
            rows_.append(v)
        return np.asarray(rows_, dtype=float).reshape(-1, len(labels))
    groups = [stratum_matrix(c, ds) for c, ds in strata]
    draws = stratified_draws(groups, REP, SEED)
    cols = list(range(len(labels)))
    pops = [("aggregate", list(range(9)))] + [(f"cohort_{c}", [i for i, s in enumerate(strata) if s[0] == c]) for c in COHORTS] + \
           [(f"dataset_{ds}", [i for i, s in enumerate(strata) if s[1] == ds]) for ds in DATASETS]
    contrasts = []
    for pop, idx in pops:
        for r in summarize_draws(draws, groups, idx, cols, labels, {"population": pop}):
            r["role"] = ("PRIMARY" if pop == "aggregate" and r["kind"] == "accuracy" and r["metric"] == "f1" and r["contrast"] in [cname(*x) for x in PRIMARY]
                         else "secondary" if r["kind"] == "accuracy" else "descriptive")
            if r["role"] == "PRIMARY": r["decision_97.5"] = decision(r)
            contrasts.append(r)
    del draws
    # prespecified sensitivity: exclude the 2Wiki bridge_comparison questions (own draw stream, same seed)
    qt = {(r["cohort"], r["dataset"], r["example_id"]): r["question_type"] for r in csv.DictReader(QTYPE.open())}
    excl = lambda c, k: qt.get((c, k[0], k[1])) == "bridge_comparison"
    g2 = [stratum_matrix(c, ds, excl) for c, ds in strata]
    if all(len(g) for g in g2):
        d2 = stratified_draws(g2, REP, SEED)
        for r in summarize_draws(d2, g2, list(range(9)), cols[: len(CONTRASTS) * len(METRICS)], labels[: len(CONTRASTS) * len(METRICS)],
                                 {"population": "aggregate_excluding_2wiki_bridge_comparison"}):
            r["role"] = "secondary (prespecified sensitivity)"; contrasts.append(r)
        del d2
    else:      # only possible on limited test data: a stratum loses every question
        contrasts.append({"population": "aggregate_excluding_2wiki_bridge_comparison", "role": "secondary (prespecified sensitivity)",
                          "contrast": "not computable", "metric": "", "kind": "accuracy",
                          "note": f"empty strata: {[f'{c}|{ds}' for (c, ds), g in zip(strata, g2) if not len(g)]}"})
    check("bridge_comparison sensitivity computable (no empty stratum)", all(len(g) for g in g2) or limited)
    write_csv(AN / "paired_contrasts.csv", contrasts)

    # ------------------------------------------------------------------ levels
    levels = []
    for p in POLICIES:
        for m in METRICS + ("em_official",):
            agg = float(np.mean([np.mean([qmean(c, k, p, m) for k in QK[c] if k[0] == ds]) for c, ds in strata]))
            row = {"policy": p, "metric": m, "aggregate_execution_mean": agg}
            for c in COHORTS:
                row[f"cohort_{c}"] = float(np.mean([np.mean([qmean(c, k, p, m) for k in QK[c] if k[0] == ds]) for ds in DATASETS]))
                for e in EXECS:
                    row[f"c{c}_e{e}"] = float(np.mean([np.mean([S[(c, e, k[0], k[1], p)][m] for k in QK[c] if k[0] == ds]) for ds in DATASETS]))
            for ds in DATASETS:
                row[f"dataset_{ds}"] = float(np.mean([np.mean([qmean(c, k, p, m) for k in QK[c] if k[0] == ds]) for c in COHORTS]))
            row["abstentions_per_execution_mean"] = float(np.mean([sum(S[(c, e, k[0], k[1], p)]["answer"] == "NOT_FOUND" for c in COHORTS for k in QK[c]) for e in EXECS]))
            levels.append(row)
    write_csv(AN / "policy_levels.csv", levels)

    # ------------------------------------------------------------------ executions
    per_exec = []
    acc_labels = labels[: len(CONTRASTS) * len(METRICS)]; acc_cols = list(range(len(acc_labels)))
    def exec_matrix(c, e, ds):
        return np.asarray([[S[(c, e, k[0], k[1], a_)][m] - S[(c, e, k[0], k[1], b_)][m] for a_, b_ in CONTRASTS for m in METRICS]
                           for k in QK[c] if k[0] == ds], dtype=float)
    for c in COHORTS:
        for e in EXECS:
            g = [exec_matrix(c, e, ds) for ds in DATASETS]; dd = stratified_draws(g, REP, SEED)
            per_exec += summarize_draws(dd, g, [0, 1, 2], acc_cols, acc_labels, {"unit": f"c{c}_e{e}", "cohort": c, "execution": e})
    for e in EXECS:
        g = [exec_matrix(c, e, ds) for c, ds in strata]; dd = stratified_draws(g, REP, SEED)
        per_exec += summarize_draws(dd, g, list(range(9)), acc_cols, acc_labels, {"unit": f"execution_index_{e}", "cohort": "all", "execution": e})
    write_csv(AN / "per_execution_contrasts.csv", per_exec)
    var = []
    for a_, b_ in PRIMARY:
        for c in COHORTS:
            ds_ = [r["delta"] for r in per_exec if r["cohort"] == c and r["contrast"] == cname(a_, b_) and r["metric"] == "f1"]
            var.append({"contrast": cname(a_, b_), "metric": "f1", "cohort": c, "deltas_e1_e2_e3": ds_,
                        "sd_ddof1": statistics.stdev(ds_) if len(ds_) > 1 else None,
                        "positive": sum(x > 0 for x in ds_), "negative": sum(x < 0 for x in ds_)})
    for p in POLICIES:
        same = [len({S[(c, e, k[0], k[1], p)]["answer"] for e in EXECS}) == 1 for c in COHORTS for k in QK[c]]
        var.append({"policy": p, "answer_identical_in_all_three_executions": sum(same), "questions": len(same)})
    # exploratory two-stage bootstrap (executions within cohort, then questions), primary F1 contrasts
    rng = random.Random(SEED2); ts = {cname(*x): [] for x in PRIMARY}
    arr = {(c, ds): np.asarray([[[S[(c, e, k[0], k[1], a_)]["f1"] - S[(c, e, k[0], k[1], b_)]["f1"] for a_, b_ in PRIMARY] for e in EXECS]
                                 for k in QK[c] if k[0] == ds], dtype=float) for c, ds in strata}      # (n, 3 exec, 2)
    for _ in range(REP2):
        pick = {c: [rng.randrange(3) for _ in EXECS] for c in COHORTS}
        sm = []
        for c, ds in strata:
            a2 = arr[(c, ds)][:, pick[c], :].mean(axis=1); n = len(a2)
            sm.append(a2[[rng.randrange(n) for _ in range(n)]].mean(axis=0))
        sm = np.mean(sm, axis=0)
        for j, x in enumerate(PRIMARY): ts[cname(*x)].append(float(sm[j]))
    for name, s in ts.items():
        s.sort(); var.append({"contrast": name, "metric": "f1", "two_stage_bootstrap_replicates": REP2, "seed": SEED2,
                              "ci95": quant(s, 0.05), "ci97.5": quant(s, 0.025), "role": "exploratory"})
    write_json(AN / "execution_variation.json", var)

    # ------------------------------------------------------------------ transitions against the same execution's TOP4
    trans = []
    for p in ("TOP6", "TOP8", "LER"):
        tot = Counter()
        for (c, e), x in E.items():
            cnt = Counter()
            for k in QK[c]:
                t4, pp = S[(c, e, k[0], k[1], "TOP4")], S[(c, e, k[0], k[1], p)]
                a4, ap = t4["answer"] == "NOT_FOUND", pp["answer"] == "NOT_FOUND"
                if a4 and ap: cat = "both abstain"
                elif a4: cat = "abstain -> exact" if pp["em"] == 1 else "abstain -> partial" if pp["f1"] > 0 else "abstain -> zero-overlap"
                elif ap: cat = "exact -> abstain" if t4["em"] == 1 else "non-exact -> abstain"
                elif pp["answer"] == t4["answer"]: cat = "unchanged answer"
                elif t4["em"] == 1 and pp["em"] == 0: cat = "exact -> non-exact"
                elif t4["em"] == 0 and pp["em"] == 1: cat = "non-exact -> exact"
                elif pp["f1"] > t4["f1"]: cat = "changed, F1 up"
                elif pp["f1"] < t4["f1"]: cat = "changed, F1 down"
                else: cat = "changed, same F1"
                cnt[cat] += 1
            tot += cnt
            trans.append({"policy": p, "unit": f"c{c}_e{e}", **cnt})
        trans.append({"policy": p, "unit": "sum over executions", **tot})
    write_csv(AN / "transitions_vs_top4.csv", trans)

    # ------------------------------------------------------------------ resources
    res = []
    for p in POLICIES:
        for scope, ck in [("all", COHORTS)] + [(f"cohort_{c}", (c,)) for c in COHORTS]:
            vals = [R[(c, e, k, p)] for c in ck for e in EXECS for k in QK[c]]
            row = {"policy": p, "scope": scope, "question_executions": len(vals)}
            for f in ("input_tokens", "output_tokens", "reader_calls", "retries", "ce_pairs", "selection_s", "ce_score_s",
                      "measured_s", "diag_component_exclusion_s", "component_s", "prompt_eval_s", "eval_s"):
                row[f"{f}_per_question"] = float(np.mean([v[f] for v in vals]))
            row["total_tokens_per_question"] = row["input_tokens_per_question"] + row["output_tokens_per_question"]
            if p == "LER":
                tv = [v for v in vals if v["triggered"]]
                row["trigger_rate"] = len(tv) / len(vals)
                row["ce_pairs_per_trigger"] = float(np.mean([v["ce_pairs"] for v in tv])) if tv else 0.0
                row["selection_s_per_trigger"] = float(np.mean([v["selection_s"] for v in tv])) if tv else 0.0
            res.append(row)
    sh = [R[(c, e, k, "shared")] for c in COHORTS for e in EXECS for k in QK[c]]
    res.append({"policy": "shared (outside every policy boundary, separately measured)", "scope": "all", "question_executions": len(sh),
                "prep_s_per_question": float(np.mean([v["prep_s"] for v in sh])), "qrank_s_per_question": float(np.mean([v["qrank_s"] for v in sh])),
                "qrank_ce_pairs_per_question": float(np.mean([v["qrank_ce_pairs"] for v in sh]))})
    write_csv(AN / "resources.csv", res)

    # ------------------------------------------------------------------ displayed passages, truncation, cache, memory
    disp = []
    for p in POLICIES:
        vals = [R[(c, e, k, p)] for c in COHORTS for e in EXECS for k in QK[c]]
        K = {"TOP4": 4, "TOP6": 6, "TOP8": 8, "LER": 4}[p]
        disp.append({"policy": p, "mean_displayed_initial": float(np.mean([v["displayed"] for v in vals])),
                     "question_executions_below_K": sum(v["displayed"] < K for v in vals),
                     "clipped_share_of_displayed": sum(v["clipped_displayed"] for v in vals) / max(1, sum(v["displayed"] for v in vals)),
                     **({"mean_displayed_repair": float(np.mean([v["displayed_repair"] for v in vals if v["triggered"]])) if any(v["triggered"] for v in vals) else None,
                         "repairs_with_fewer_than_2_added": sum(1 for v in vals if v["triggered"] and v["displayed_repair"] - v["displayed"] < 2)} if p == "LER" else {})})
    used = [q for x in E.values() for q in x["reqs"] if q.get("role") in SCORED_ROLES]
    for row in disp:
        role = "LER_REPAIR" if row["policy"] == "LER" else row["policy"]
        ps = [q["prompt_eval_count"] or 0 for q in used if q["role"] == role]
        row["max_prompt_tokens"] = max(ps) if ps else None
    write_csv(AN / "displayed_passages.csv", disp)
    cache = []
    for role in SCORED_ROLES:
        for kind in ("first", "retry"):
            q = [x for x in used if x["role"] == role and x["req_kind"] == kind and (x.get("prompt_eval_count") or 0) > 0]
            if not q: continue
            cache.append({"role": role, "req_kind": kind, "requests": len(q),
                          "prompt_eval_s_mean": float(np.mean([(x["prompt_eval_duration_ns"] or 0) / 1e9 for x in q])),
                          "prompt_eval_ms_per_token": float(np.mean([(x["prompt_eval_duration_ns"] or 0) / 1e6 / x["prompt_eval_count"] for x in q])),
                          "prompt_tokens_mean": float(np.mean([x["prompt_eval_count"] for x in q])),
                          "wall_s_mean": float(np.mean([x["wall_s"] for x in q])),
                          "prompt_eval_share_of_wall": float(np.mean([(x["prompt_eval_duration_ns"] or 0) / 1e9 / x["wall_s"] for x in q]))})
    # prefix reuse between units of one question (protocol v1.1): first-attempt prompt evaluation by unit position
    byid = {q["request_id"]: q for q in used}
    for pol in ("TOP4", "TOP6", "TOP8", "all"):
        for posn in (1, 2, 3):
            v = []
            for x in E.values():
                for r in x["rows"]:
                    for unit, step in (("LER_UNIT", "TOP4"), ("TOP6", "TOP6"), ("TOP8", "TOP8")):
                        if pol not in ("all", step) or r["unit_positions"][unit] != posn: continue
                        q = byid.get(r["steps"][step]["cost"]["request_ids"][0])
                        if q and q.get("prompt_eval_count"):
                            v.append(((q["prompt_eval_duration_ns"] or 0) / 1e6 / q["prompt_eval_count"], q.get("prompt_eval_cached_count"),
                                      (q.get("eval_duration_ns") or 0) / 1e9, q["wall_s"]))
            if v: cache.append({"role": f"first attempt by unit position ({pol})", "req_kind": f"position {posn}", "requests": len(v),
                                "prompt_eval_ms_per_token": float(np.mean([x[0] for x in v])),
                                "cached_field_returned": sum(x[1] is not None for x in v),
                                "cached_tokens_mean_where_returned": float(np.mean([x[1] for x in v if x[1] is not None])) if any(x[1] is not None for x in v) else None,
                                "generation_s_mean": float(np.mean([x[2] for x in v])), "wall_s_mean": float(np.mean([x[3] for x in v]))})
    # cached-token counts as returned by the server (prompt_eval_cached_count; null when the server omits it)
    for role in SCORED_ROLES:
        for kind in ("first", "retry"):
            q = [x for x in used if x["role"] == role and x["req_kind"] == kind]
            cc = [x.get("prompt_eval_cached_count") for x in q]
            if q: cache.append({"role": f"cached tokens: {role}", "req_kind": kind, "requests": len(q),
                                "cached_field_returned": sum(c is not None for c in cc),
                                "cached_tokens_mean_where_returned": float(np.mean([c for c in cc if c is not None])) if any(c is not None for c in cc) else None,
                                "prompt_tokens_mean": float(np.mean([x.get("prompt_eval_count") or 0 for x in q]))})
    write_csv(AN / "cache.csv", cache)
    mem = []
    for c in COHORTS:
        for e in EXECS:
            pf = STUDY / f"profile/cr_c{c}_e{e}_resources.json"
            if pf.exists():
                d = json.loads(pf.read_text())
                mem.append({"scope": f"c{c}_e{e}", "label": "shared provisioning (all four policies, one process pair)",
                            "baseline_device_gpu_mb": d.get("baseline_device_gpu_mb"), "peak_device_gpu_mb": d["peak"].get("device_gpu_mb"),
                            "peak_runner_rss_mb": d["peak"].get("runner_rss_mb"), "peak_ollama_rss_mb": d["peak"].get("ollama_rss_mb"),
                            "elapsed_s": d.get("elapsed_s")})
    ce = [(r["steps"]["LER_REPAIR"]["ce_mem_peak"] or 0) - (r["steps"]["LER_REPAIR"]["ce_mem_base"] or 0)
          for x in E.values() for r in x["rows"] if r["steps"]["LER_REPAIR"].get("triggered") and r["steps"]["LER_REPAIR"].get("ce_mem_peak") is not None]
    qr = [(r["shared"]["qrank_ce_mem_peak"] or 0) - (r["shared"]["qrank_ce_mem_base"] or 0) for x in E.values() for r in x["rows"]
          if r["shared"].get("qrank_ce_mem_peak") is not None]
    mem.append({"scope": "LER conditioned scoring, per call", "label": "attributable: cross-encoder allocation above its resident weights",
                "calls": len(ce), "mean_mb": float(np.mean(ce)) / 2 ** 20 if ce else None, "max_mb": float(np.max(ce)) / 2 ** 20 if ce else None})
    mem.append({"scope": "question-only re-ranking, per question (shared)", "label": "shared, outside every policy boundary",
                "calls": len(qr), "mean_mb": float(np.mean(qr)) / 2 ** 20 if qr else None, "max_mb": float(np.max(qr)) / 2 ** 20 if qr else None})
    write_csv(AN / "memory.csv", mem)

    allpass = all(x["pass"] for x in checks)
    write_json(AN / "validation.json", {"study": "CR-v1", "status": "PASS" if allpass else "FAIL", "checks": checks,
                                        "details": dict(detail), "replicates": REP, "seed": SEED, "two_stage": {"replicates": REP2, "seed": SEED2},
                                        "limited_test_mode": limited, "script_sha256": sha(Path(__file__)),
                                        "inputs": {f"c{c}_e{e}": {"rows": sha(x["dir"] / "rows.jsonl"), "requests": sha(x["dir"] / "requests.jsonl")}
                                                   for (c, e), x in E.items() if (x["dir"] / "rows.jsonl").exists()},
                                        "runtime_s": time.time() - t_start})
    prim = [r for r in contrasts if r["role"] == "PRIMARY"]
    print("VALIDATION", "PASS" if allpass else "FAIL", f"{sum(x['pass'] for x in checks)}/{len(checks)}")
    for r in prim: print(r["contrast"], f"{r['delta']:+.4f}", f"95% [{r['ci95_lo']:+.4f}, {r['ci95_hi']:+.4f}]", f"97.5% [{r['ci97.5_lo']:+.4f}, {r['ci97.5_hi']:+.4f}]", r["decision_97.5"])
    return 0 if allpass else 1


if __name__ == "__main__":
    raise SystemExit(main())
