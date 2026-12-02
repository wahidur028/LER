#!/usr/bin/env python3
"""CAO-v1 part 1 analysis (PROTOCOL_U.md section 9): always-on LER selection U1 (no retry) and U2 (with retry)
against conditional LER (policy C = the CR-v1 LER unit), paired by question on the same 4,500 questions.

Scoring: project EM/F1 with variant-B references (2Wiki references extended from alias_refs.json), abstention = 0.
Each policy's three executions are averaged per question; aggregates are the mean of the 9 cohort x dataset strata.
Bootstrap: one paired stratified question bootstrap (20,000 replicates, seed 20261002, the CR-v1 draw stream).
Read-only on every input; writes reports/ler_tkde_validation_v1/conditional_vs_always_on_v1/analysis/.

    /home/jovyan/anaconda3/envs/care/bin/python -I RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/analyze_cao_u.py
"""
from __future__ import annotations
import csv, json, os, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; TV = HERE.parent
for p in (str(TV / "common_reader_v1"), str(TV / "review_closure_v1"), str(TV), str(TV.parent)):
    if p not in sys.path: sys.path.insert(0, p)
from rc_common import ROOT, V, gold, jl, sha, write_csv, write_json, nf   # noqa: E402
from analyze_common_reader import stratified_draws, quant                  # noqa: E402  (CR-v1 draw stream)

STUDY = V / "conditional_vs_always_on_v1"; RUNS = STUDY / "runs/U"; CR = V / "common_reader_v1"; OUT = STUDY / "analysis"
ALIAS = V / "alias_sensitivity_v1/mapping/alias_refs.json"
CR_ALIAS_LEVELS = V / "common_reader_v1_alias_scoring/outputs/aliases/analysis/policy_levels.csv"
UI_LOG = V / "policy_inference_nov24/ui_server.log"; UI_LOG_DATE = "2026-11-25"
FROZEN = {"protocol": "77571e9d2687ed4e5a719cbf6eb003be70f60e891808c8afcc064bde625e1ed3",
          "aon_runner": "c48556a538618bcc0c776b291c095cb45390e0b5188446ea70ee1be44264928e"}
DIGEST = "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb"
REP, SEED = int(os.environ.get("CAO_REPLICATES", "20000")), 20261002
COHORTS, EXECS, DATASETS = ("101", "102", "103"), (1, 2, 3), ("hotpotqa", "2wiki", "musique")
POLICIES = ("C", "U1", "U2")
CONTRASTS = [("C", "U2"), ("C", "U1"), ("U2", "U1")]          # primary: C - U2 on F1
PENALTIES = (0.5, 1.0, 2.0)
ACC = ("f1", "em", "coverage") + tuple(f"utility_c{c:g}" for c in PENALTIES)
RES = ("total_tokens", "input_tokens", "output_tokens", "reader_calls", "ce_pairs", "policy_s")
LEVELS = (("95", 0.05), ("97.5", 0.025), ("98.33", 0.05 / 3))
OVERLAP_MARGIN_S = 30.0
strata = [(c, ds) for c in COHORTS for ds in DATASETS]


def main() -> int:
    t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True)
    checks = []
    def check(name, ok, detail=None): checks.append({"check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})

    # ------------------------------------------------------------------ load
    U, C = {}, {}
    for c in COHORTS:
        for e in EXECS:
            d = RUNS / f"c{c}_e{e}"
            st = dict(l.split("=", 1) for l in (d / "status.txt").read_text().splitlines() if "=" in l)
            U[(c, e)] = {"rows": sorted(jl(d / "rows.jsonl"), key=lambda r: r["position"]), "reqs": jl(d / "requests.jsonl"),
                         "manifest": json.loads((d / "run_manifest.json").read_text()), "status": st}
            C[(c, e)] = {r_k(r): r for r in jl(CR / f"c{c}_e{e}/rows.jsonl")}
    BB = {c: {r_k(b): b for b in jl(V / f"AV2_AV3/cohort{c}/backbone.jsonl")} for c in COHORTS}

    # ------------------------------------------------------------------ validation of the U run
    check("nine U executions STATUS=COMPLETE, SCORED=True, 1,500 rows",
          all(x["status"].get("STATUS") == "COMPLETE" and x["status"].get("SCORED") == "True" and len(x["rows"]) == 1500 for x in U.values()))
    man = [x["manifest"] for x in U.values()]
    check("one Ollama version (0.34.2) and the frozen model digest", {m["ollama_version"] for m in man} == {"0.34.2"} and {m["model_digest"] for m in man} == {DIGEST})
    check("identical code hashes across executions", len({json.dumps(m["code"], sort_keys=True) for m in man}) == 1)
    runner_hash = man[0]["code"].get("RECOVER_ANCHORED_CASCADE_V1/tkde_validation/conditional_vs_always_on_v1/aon_runner.py")
    check("runner hash = frozen hash = current file", runner_hash == FROZEN["aon_runner"] == sha(HERE / "aon_runner.py"))
    check("protocol hash in every manifest = frozen PROTOCOL_U.md = current file",
          {m["inputs"]["protocol"] for m in man} == {FROZEN["protocol"]} and sha(STUDY / "PROTOCOL_U.md") == FROZEN["protocol"])
    check("no gold used at run time", {m["gold_use"] for m in man} == {"none"})
    cfg = lambda m: json.dumps({k: v for k, v in m["config"].items() if k not in ("cohort", "execution", "backbone_run", "dataset_file", "out", "question_ids")}, sort_keys=True)
    check("identical fixed configuration across executions", len({cfg(m) for m in man}) == 1)
    for c in COHORTS:
        check(f"c{c}: backbone hash = frozen AV2/AV3 rows", {U[(c, e)]["manifest"]["inputs"]["backbone"] for e in EXECS} == {sha(V / f"AV2_AV3/cohort{c}/backbone.jsonl")})
    check("one invocation per execution (no resume was needed)", all(len({r["invocation"] for r in x["rows"]}) == 1 for x in U.values()))
    ok = defaultdict(lambda: True); det = Counter()
    for (c, e), x in U.items():
        keys = [r_k(r) for r in x["rows"]]
        ok["unique question per execution"] &= len(keys) == len(set(keys))
        ok["question set = CR-v1 question set of the same cohort and execution"] &= set(keys) == set(C[(c, e)])
        ok["positions 0..1499"] &= [r["position"] for r in x["rows"]] == list(range(1500))
        ref = {}
        byid = {q["request_id"]: q for q in x["reqs"] if q.get("role") != "warmup"}
        for r in x["rows"]:
            b = BB[c][r_k(r)]; s = r["steps"]["U"]; u1, u2 = r["U1"], r["U2"]; ev = [y["pid"] for y in s["evidence"]]
            ok["E0 = recorded first 4 of the question-only ranking"] &= r["e0"] == b["e0"] == [y["pid"] for y in b["ranking"]][:4]
            ok["evidence = E0 + added (<= 2, outside E0)"] &= ev == r["e0"] + s["added"] and len(s["added"]) <= 2 and not set(s["added"]) & set(r["e0"])
            ok["added = min(2, max(0, pool - 4))"] &= len(s["added"]) == min(2, max(0, len(b["ranking"]) - 4))
            det["pools_with_nothing_to_add"] += len(b["ranking"]) <= 4
            n = s["cost"]["generation_calls"]
            ok["reader calls 1 or 2"] &= n in (1, 2)
            ok["U2 = the step (answer, tokens, calls, retried)"] &= (u2["answer"] == s["answer"] and u2["prompt_tokens"] == s["cost"]["prompt_tokens"]
                                                                    and u2["completion_tokens"] == s["cost"]["completion_tokens"] and u2["generation_calls"] == n and u2["retried"] == (n == 2))
            f = byid[s["cost"]["request_ids"][0]]
            ok["U1 = the first request (tokens)"] &= u1["prompt_tokens"] == f["prompt_eval_count"] and u1["completion_tokens"] == f["eval_count"] and u1["generation_calls"] == 1
            ok["U1 answer = U2 answer if no retry, NOT_FOUND if retried"] &= u1["answer"] == (u2["answer"] if n == 1 else "NOT_FOUND")
            ok["policy times positive; U1 <= U2"] &= 0 < u1["policy_time_s"] <= u2["policy_time_s"] + 1e-9
            for rid in s["cost"]["request_ids"]: ref[rid] = ref.get(rid, 0) + 1
            det["retried"] += n == 2; det["recovered_by_retry"] += bool(u2["recovered_by_retry"])
            det["retry_admitted"] += n == 2 and not nf(u2["answer"])
        ok["every referenced request exists, referenced once"] &= all(v == 1 for v in ref.values()) and set(ref) <= set(byid)
        disc = set(byid) - set(ref); det[f"c{c}_e{e}_discarded_requests"] = len(disc)
        used = [byid[i] for i in ref]
        ok["referenced requests: no error, done_reason stop, no overflow risk"] &= all("error" not in q and q.get("done_reason") == "stop" and not q.get("context_overflow_risk") for q in used)
        ok["row tokens reconcile with the request log"] &= sum(r["U2"]["prompt_tokens"] + r["U2"]["completion_tokens"] for r in x["rows"]) == sum(q["prompt_eval_count"] + q["eval_count"] for q in used)
        ok["status READER_CALLS = referenced requests"] &= int(x["status"]["READER_CALLS"]) == len(used)
    for k, v in ok.items(): check(k, v)
    check("no discarded scored request", all(v == 0 for k, v in det.items() if k.endswith("_discarded_requests")), dict(det))

    # ------------------------------------------------------------------ selector equivalence with C's repair (all CR-v1 triggers)
    sel = Counter(); dmax = 0.0
    for (c, e), x in U.items():
        for r in x["rows"]:
            rp = C[(c, e)][r_k(r)]["steps"]["LER_REPAIR"]; s = r["steps"]["U"]
            if not rp["triggered"]: continue
            sel["compared"] += 1
            sel["query equal"] += s["query"] == rp["query"]
            sel["added equal"] += s["added"] == rp["added"]
            sel["link flags of added equal"] += s["added_linked"] == rp["added_linked"]
            sel["ranking order and link flags equal"] += [(y["pid"], y["linked"]) for y in s["ler_ranking"]] == [(y["pid"], y["linked"]) for y in rp["ler_ranking"]]
            sel["reader evidence equal"] += [y["pid"] for y in s["evidence"]] == [y["pid"] for y in rp["evidence"]]
            sel["prompt characters equal"] += s["prompt_chars"] == rp["prompt_chars"]
            if len(s["ler_ranking"]) == len(rp["ler_ranking"]):
                dmax = max([dmax] + [abs(a["score"] - b["score"]) for a, b in zip(s["ler_ranking"], rp["ler_ranking"])])
    idx ={ce: {r_k(r): r for r in U[ce]["rows"]} for ce in U}
    stable = sum(len({tuple(idx[(c, e)][k]["steps"]["U"]["added"]) for e in EXECS}) == 1 for c in COHORTS for k in C[(c, 1)])
    sel["max |score difference|"] = dmax; sel["questions with the same added passages in all 3 U executions"] = stable
    check("selector: U selection = C repair selection on every CR-v1 trigger", all(sel[k] == sel["compared"] for k in ("query equal", "added equal", "link flags of added equal", "ranking order and link flags equal", "reader evidence equal", "prompt characters equal")), dict(sel))

    # ------------------------------------------------------------------ scoring (variant B)
    extra = {str(k): [str(a) for a in v] for k, v in json.loads(ALIAS.read_text()).items()}
    G = {}
    for c in COHORTS:
        g = gold({ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DATASETS})
        for (ds, q), refs in g.refs.items():
            if ds == "2wiki" and q in extra: refs.extend(a for a in extra[q] if a not in refs)
        G[c] = g
    S, R, T4 = {}, {}, {}
    for (c, e), x in U.items():
        for r in x["rows"]:
            k = r_k(r); cr = C[(c, e)][k]; st = cr["steps"]; rp = st["LER_REPAIR"]; s = r["steps"]["U"]
            ans = {"C": cr["LER"]["answer"], "U1": r["U1"]["answer"], "U2": r["U2"]["answer"]}
            for p, a in ans.items():
                em, f1 = G[c].score(k, a, "project"); adm = 0.0 if nf(a) else 1.0
                S[(p, c, e, k)] = {"f1": f1, "em": em, "coverage": adm, "zero_overlap": float(adm and f1 == 0),
                                   **{f"utility_c{pc:g}": (1 + pc) * em - pc * adm for pc in PENALTIES}}
            em4, _ = G[c].score(k, st["TOP4"]["answer"], "project")
            T4[(c, e, k)] = "abstention" if nf(st["TOP4"]["answer"]) else "exact" if em4 == 1 else "non-exact"
            ci, co = st["TOP4"]["cost"]["prompt_tokens"], st["TOP4"]["cost"]["completion_tokens"]; n = st["TOP4"]["cost"]["generation_calls"]
            if rp["triggered"]: ci += rp["cost"]["prompt_tokens"]; co += rp["cost"]["completion_tokens"]; n += rp["cost"]["generation_calls"]
            R[("C", c, e, k)] = {"input_tokens": ci, "output_tokens": co, "total_tokens": ci + co, "reader_calls": n,
                                 "ce_pairs": rp["ce_pairs"] if rp["triggered"] else 0, "policy_s": cr["unit_wall_s"]["LER"], "triggered": int(rp["triggered"])}
            for p in ("U1", "U2"):
                u = r[p]
                R[(p, c, e, k)] = {"input_tokens": u["prompt_tokens"], "output_tokens": u["completion_tokens"], "total_tokens": u["prompt_tokens"] + u["completion_tokens"],
                                   "reader_calls": u["generation_calls"], "ce_pairs": s["ce_pairs"], "policy_s": u["policy_time_s"], "triggered": 1}
    QK = {c: sorted(C[(c, 1)]) for c in COHORTS}
    qm = lambda D, p, c, k, m: float(np.mean([D[(p, c, e, k)][m] for e in EXECS]))

    # reproduction: C must equal the published alias-scored CR-v1 LER unit
    ref = {r["metric"]: float(r["aggregate_execution_mean"]) for r in csv.DictReader(CR_ALIAS_LEVELS.open()) if r["policy"] == "LER"}
    agg = lambda D, p, m, sel_=None: float(np.mean([np.mean([qm(D, p, c, k, m) for k in QK[c] if k[0] == ds]) for c, ds in (sel_ or strata)]))
    repro = {"C_f1": agg(S, "C", "f1"), "published_f1": ref["f1"], "C_em": agg(S, "C", "em"), "published_em": ref["em"]}
    check("scorer reproduces the published alias-scored CR-v1 LER unit (F1, EM)", abs(repro["C_f1"] - ref["f1"]) < 1e-12 and abs(repro["C_em"] - ref["em"]) < 1e-12, repro)

    # ------------------------------------------------------------------ page-server overlap (timing sensitivity only)
    jobs = page_jobs()
    flagged = set(); tl = {}
    for (c, e), x in U.items():
        end = datetime.strptime(x["status"]["FINISHED"], "%Y-%m-%dT%H:%M:%S%z"); wall = float(x["status"]["JOB_WALL_S_THIS_INVOCATION"])
        start = end - timedelta(seconds=wall)
        warm = sum(q["wall_s"] for q in x["reqs"] if q.get("role") == "warmup")
        dur = [r["shared"]["prep_s"] + r["shared"]["qrank_s"] + r["unit_wall_s"]["U"] for r in x["rows"]]
        scale = wall / (warm + sum(dur)); tl[f"c{c}_e{e}"] = {"start": start.isoformat(), "end": end.isoformat(), "scale": scale}
        t = warm
        for r, d in zip(x["rows"], dur):
            a, b = start + timedelta(seconds=scale * t), start + timedelta(seconds=scale * (t + d)); t += d
            if any(a - timedelta(seconds=OVERLAP_MARGIN_S) < j1 and j0 < b + timedelta(seconds=OVERLAP_MARGIN_S) for j0, j1 in jobs):
                flagged.add((c, r_k(r)))
    check("timeline reconstruction scale within 1% of the measured wall", all(abs(v["scale"] - 1) < 0.01 for v in tl.values()), tl)

    # ------------------------------------------------------------------ one shared paired bootstrap
    labels = [(f"{a} - {b}", m, "accuracy") for a, b in CONTRASTS for m in ACC] + [(f"{a} - {b}", m, "resource") for a, b in CONTRASTS for m in RES]
    def row_vals(c, k):
        v = [qm(S, a, c, k, m) - qm(S, b, c, k, m) for a, b in CONTRASTS for m in ACC]
        return v + [qm(R, a, c, k, m) - qm(R, b, c, k, m) for a, b in CONTRASTS for m in RES]
    groups = [np.asarray([row_vals(c, k) for k in QK[c] if k[0] == ds], dtype=float) for c, ds in strata]
    draws = stratified_draws(groups, REP, SEED)
    pops = [("aggregate", list(range(9)))] + [(f"cohort_{c}", [i for i, s in enumerate(strata) if s[0] == c]) for c in COHORTS] + \
           [(f"dataset_{ds}", [i for i, s in enumerate(strata) if s[1] == ds]) for ds in DATASETS]
    contrasts = summarize(draws, groups, pops, labels)
    del draws
    # timing sensitivity: questions whose U requests overlap a page job are removed from every policy
    tlab = [(f"{a} - {b}", "policy_s", "resource (excluding page-overlap questions)") for a, b in CONTRASTS]
    g2 = [np.asarray([[qm(R, a, c, k, "policy_s") - qm(R, b, c, k, "policy_s") for a, b in CONTRASTS] for k in QK[c] if k[0] == ds and (c, k) not in flagged], dtype=float) for c, ds in strata]
    d2 = stratified_draws(g2, REP, SEED); contrasts += summarize(d2, g2, pops[:1], tlab); del d2
    for r in contrasts:
        r["role"] = "PRIMARY" if (r["population"] == "aggregate" and r["contrast"] == "C - U2" and r["metric"] == "f1" and r["kind"] == "accuracy") else \
                    "pre-specified resource" if (r["population"] == "aggregate" and r["contrast"] == "C - U2" and r["metric"] in ("total_tokens", "policy_s")) else \
                    "error penalty" if r["metric"].startswith("utility") else "secondary"
        r["status_95"] = sign(r["ci95_lo"], r["ci95_hi"])
        r["status_main_level"] = sign(*((r["ci98.33_lo"], r["ci98.33_hi"]) if r["role"] == "error penalty" else (r["ci97.5_lo"], r["ci97.5_hi"]) if r["role"] == "pre-specified resource" else (r["ci95_lo"], r["ci95_hi"])))
        r["main_level"] = "98.33" if r["role"] == "error penalty" else "97.5" if r["role"] == "pre-specified resource" else "95"
    write_csv(OUT / "PAIRED_CONTRASTS.csv", [r for r in contrasts if r["kind"] == "accuracy" and not r["metric"].startswith("utility")])
    write_csv(OUT / "ERROR_PENALTY_RESULTS.csv", [r for r in contrasts if r["metric"].startswith("utility")])

    # ------------------------------------------------------------------ levels: aggregate, dataset, cohort, execution
    lv = []
    for p in POLICIES:
        for scope, sel_ in [("aggregate", strata)] + [(f"cohort_{c}", [(c, ds) for ds in DATASETS]) for c in COHORTS] + [(f"dataset_{ds}", [(c, ds) for c in COHORTS]) for ds in DATASETS]:
            row = {"policy": p, "scope": scope, **{m: agg(S, p, m, sel_) for m in ACC + ("zero_overlap",)}, **{m: agg(R, p, m, sel_) for m in RES + ("triggered",)}}
            ks = [(c, e, k) for c, ds in sel_ for e in EXECS for k in QK[c] if k[0] == ds]
            row["abstentions_per_execution"] = sum(1 - S[(p, *x)]["coverage"] for x in ks) / 3
            row["exact_per_execution"] = sum(S[(p, *x)]["em"] == 1 for x in ks) / 3
            row["non_exact_admitted_per_execution"] = sum(S[(p, *x)]["coverage"] == 1 and S[(p, *x)]["em"] < 1 for x in ks) / 3
            row["zero_overlap_admitted_per_execution"] = sum(S[(p, *x)]["zero_overlap"] for x in ks) / 3
            if scope == "aggregate":
                row["policy_s_excluding_page_overlap"] = float(np.mean([np.mean([qm(R, p, c, k, "policy_s") for k in QK[c] if k[0] == ds and (c, k) not in flagged]) for c, ds in strata]))
            lv.append(row)
        for c in COHORTS:
            for e in EXECS:
                lv.append({"policy": p, "scope": f"c{c}_e{e}", **{m: float(np.mean([np.mean([S[(p, c, e, k)][m] for k in QK[c] if k[0] == ds]) for ds in DATASETS])) for m in ACC},
                           **{m: float(np.mean([R[(p, c, e, k)][m] for k in QK[c]])) for m in RES}})
    write_csv(OUT / "DATASET_RESULTS.csv", lv)
    L = {(r["policy"], r["scope"]): r for r in lv}
    res_rows = []
    for p in POLICIES:
        a = L[(p, "aggregate")]
        res_rows.append({"policy": p, **{f"{m}_per_question": a[m] for m in RES}, "policy_s_excluding_page_overlap": a["policy_s_excluding_page_overlap"],
                         "reads_with_selection_share": a["triggered"], "f1": a["f1"], "exact_per_execution": a["exact_per_execution"],
                         "total_tokens_per_exact_answer": a["total_tokens"] * 4500 / a["exact_per_execution"]})
    res_rows += [{"policy": r["contrast"], "metric": r["metric"], "scope": r["kind"], "delta": r["delta"], "ci95": [r["ci95_lo"], r["ci95_hi"]], "ci97.5": [r["ci97.5_lo"], r["ci97.5_hi"]], "role": r["role"]}
                 for r in contrasts if r["kind"].startswith("resource") and r["population"] == "aggregate"]
    write_csv(OUT / "RESOURCE_COMPARISON.csv", res_rows)

    # ------------------------------------------------------------------ answer transitions (execution e of C with execution e of U)
    cls = lambda p, c, e, k: "abstention" if S[(p, c, e, k)]["coverage"] == 0 else "exact" if S[(p, c, e, k)]["em"] == 1 else "non-exact"
    tr = Counter()
    for c in COHORTS:
        for e in EXECS:
            for k in QK[c]:
                for a, b in CONTRASTS:
                    tr[(f"{a} vs {b}", T4[(c, e, k)], cls(a, c, e, k), cls(b, c, e, k))] += 1
    write_csv(OUT / "ANSWER_TRANSITIONS.csv", [{"comparison": a, "C_TOP4_outcome": t, "first_policy_outcome": x, "second_policy_outcome": y, "question_executions": n}
                                              for (a, t, x, y), n in sorted(tr.items())])

    # ------------------------------------------------------------------ per-execution observed deltas
    pe = [{"unit": f"c{c}_e{e}", "contrast": f"{a} - {b}", "metric": m, "delta": L[(a, f"c{c}_e{e}")][m] - L[(b, f"c{c}_e{e}")][m]}
          for c in COHORTS for e in EXECS for a, b in CONTRASTS for m in ("f1", "em", "coverage")]
    write_csv(OUT / "PER_EXECUTION_DELTAS.csv", pe)
    write_json(OUT / "validation.json", {"checks": checks, "all_pass": all(x["pass"] for x in checks), "selector": dict(sel), "details": dict(det),
                                        "page_jobs": [[a.isoformat(), b.isoformat()] for a, b in jobs], "page_overlap_questions": len(flagged),
                                        "overlap_margin_s": OVERLAP_MARGIN_S, "replicates": REP, "seed": SEED, "elapsed_s": time.time() - t0})
    print(json.dumps({"all_pass": all(x["pass"] for x in checks), "failed": [x["check"] for x in checks if not x["pass"]], "selector": dict(sel),
                      "retries": det["retried"], "page_overlap_questions": len(flagged), "elapsed_s": round(time.time() - t0)}, indent=1))
    for p in POLICIES:
        a = L[(p, "aggregate")]; print(p, {m: round(a[m], 4) for m in ("f1", "em", "coverage", "total_tokens", "reader_calls", "policy_s", "policy_s_excluding_page_overlap")})
    for r in contrasts:
        if r["population"] == "aggregate" and r["metric"] in ("f1", "em", "coverage", "total_tokens", "policy_s"):
            print(f"{r['contrast']:8s} {r['metric']:12s} {r['kind'][:8]:8s} {r['delta']:+.4f} [{r['ci95_lo']:+.4f}, {r['ci95_hi']:+.4f}]")
    return 0 if all(x["pass"] for x in checks) else 1


def r_k(r): return (r["dataset"], r["example_id"])


def sign(lo, hi): return "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"


def summarize(draws, groups, pops, labels):
    out = []
    for pop, idx in pops:
        means = draws[:, idx, :].mean(axis=1)
        for j, (con, m, kind) in enumerate(labels):
            s = np.sort(means[:, j]); r = {"population": pop, "contrast": con, "metric": m, "kind": kind,
                                           "n_questions": int(sum(len(groups[i]) for i in idx)), "delta": float(np.mean([groups[i][:, j].mean() for i in idx]))}
            for name, a in LEVELS: r[f"ci{name}_lo"], r[f"ci{name}_hi"] = quant(s, a)
            out.append(r)
    return out


def page_jobs():
    """(start, end) UTC of every page job in this server instance's log (restarted 2026-11-25 02:20:05Z; times are UTC)."""
    assert datetime.fromtimestamp(UI_LOG.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d") == UI_LOG_DATE
    st, out = {}, []
    for line in UI_LOG.read_text().splitlines():
        w = line.split()
        if len(w) > 3 and w[1] == "job":
            t = datetime.strptime(f"{UI_LOG_DATE} {w[0]}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            if w[3] == "started": st[w[2]] = t
            elif w[3] == "done": out.append((st.pop(w[2]), t))
    assert not st, f"page jobs without an end: {st}"
    return out


if __name__ == "__main__":
    raise SystemExit(main())
