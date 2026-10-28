"""Reconstruct the development-stage evidence that motivated LER, from saved records only (CPU, single process).

Populations (LER-relevant development cohorts, all listed in the exposure registry of 2026-09-24):
  live300        300 questions = 100 per dataset (data/benchmarks/official/*_dev.jsonl); conditional run of 2026-09-11
                 (run_20260911_075449_XRMkMX); 94 abstentions ("live94").
  dev300_seed42  900 questions = 300 per dataset; cohort sampled 2026-06-13; backbone outcome from the seed-42 reference
                 (RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference, answers collected 2026-09-07); 302 abstentions ("hist302").
  dev300_seed43  900 questions; cohort sampled June 2026; backbone outcome from the cached verified strong-baseline rows
  dev300_seed44  (BGE_M3_Hybrid_Rerank); 280 / 306 abstentions; cascade runs of 2026-09-23.
Classes among initial abstentions (passage identity where titles make it determinable):
  A = every annotated supporting passage is among the selected passages; B = pool holds every supporting passage but at
  least one is not selected; C = pool lacks a supporting passage; unclassified = title ambiguity or unmatched selection
  titles (the development records identify passages by title only). Title-level buckets of the 2026-09-22 diagnostics are
  replicated separately (full / partial / none).
    nice -n 19 python reconstruct_dev_evidence.py -> outputs/*
"""
from __future__ import annotations
import csv, hashlib, json, re, sys, time, platform
from collections import Counter, defaultdict
from pathlib import Path
LER = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER"); RC = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
HERE = Path(__file__).resolve().parent; OUT = HERE.parent / "outputs"; OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(LER))
from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1  # noqa: E402  (development-time scorer)
from anchored_cascade.common import stratified_bootstrap_delta  # noqa: E402
DS = ("hotpotqa", "2wiki", "musique"); INPUTS = []
def sha(p): INPUTS.append(str(p)); h = hashlib.sha256(); f = open(p, "rb"); [h.update(c) for c in iter(lambda: f.read(1 << 20), b"")]; return h.hexdigest()
def jl(p): sha(p); return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
def nf(a): return str(a or "").strip().upper() == "NOT_FOUND"
def clean_title(x): return re.sub(r"\s+", " ", str(x).strip().replace("_", " "))
def tnorm(t): t = str(t).lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()

# ---------------------------------------------------------------- benchmark contexts
def parse_record(ds, r):
    if ds == "musique":
        ps = [{"idx": i, "title": str(p.get("title", "")), "text": str(p.get("paragraph_text", "")), "gold": bool(p.get("is_supporting"))} for i, p in enumerate(r["paragraphs"])]
        qid = str(r["id"]); aliases = [str(x) for x in (r.get("answer_aliases") or [])]
    elif ds == "hotpotqa":
        c = r["context"]; ps = [{"idx": i, "title": str(t), "text": " ".join(s) if isinstance(s, list) else str(s), "gold": False} for i, (t, s) in enumerate(zip(c["title"], c["sentences"]))]
        gt = {clean_title(t) for t in r["supporting_facts"]["title"]}
        for p in ps: p["gold"] = clean_title(p["title"]) in gt
        qid = str(r["id"]); aliases = []
    else:
        c = r["context"]; c = json.loads(c) if isinstance(c, str) else c; sf = r["supporting_facts"]; sf = json.loads(sf) if isinstance(sf, str) else sf
        ps = [{"idx": i, "title": str(t), "text": " ".join(s) if isinstance(s, list) else str(s), "gold": False} for i, (t, s) in enumerate(c)]
        gt = {clean_title(t) for t, _ in sf}
        for p in ps: p["gold"] = clean_title(p["title"]) in gt
        qid = str(r["_id"]); aliases = []
    return qid, {"question": r["question"], "answer": str(r["answer"]), "aliases": aliases, "passages": ps}
def load_ctx(ds, path, keep=None):
    out = {}
    with open(path, encoding="utf-8") as f:
        for l in f:
            if not l.strip(): continue
            r = json.loads(l); qid = str(r.get("id") or r.get("_id"))
            if keep is not None and qid not in keep: continue
            qid, rec = parse_record(ds, r); out[qid] = rec
    sha(path); return out
def cohort_ids(seed):
    s = defaultdict(set)
    for l in open(LER / f"data/cohort_ids/dev300_seed{seed}_cohort.txt"):
        if l.strip(): ds, q = l.rstrip("\n").split("\t"); s[ds].add(q)
    sha(LER / f"data/cohort_ids/dev300_seed{seed}_cohort.txt"); return s

# ---------------------------------------------------------------- classification
def classify(ctx, e0_titles):
    ps = ctx["passages"]; by_exact = defaultdict(list); by_norm = defaultdict(list)
    for p in ps: by_exact[p["title"]].append(p["idx"]); by_norm[tnorm(p["title"])].append(p["idx"])
    e0_res, unmatched = [], []
    for t in e0_titles:
        hit = by_exact.get(t) or by_exact.get(clean_title(t)) or by_norm.get(tnorm(t))
        if hit: e0_res.append((t, hit))
        else: unmatched.append(t)
    e0_norm_titles = {tnorm(t) for t, _ in e0_res}
    gold = [p for p in ps if p["gold"]]; status = []
    for g in gold:
        tn = tnorm(g["title"]); dup = len(by_norm[tn]) > 1
        if tn not in e0_norm_titles: status.append("not_selected")
        elif not dup: status.append("selected")
        else: status.append("undetermined")
    gold_dup = sum(1 for g in gold if len(by_norm[tnorm(g["title"])]) > 1)
    if not gold: cls, why = "unclassified", "no_annotated_support"
    elif unmatched: cls, why = "unclassified", "e0_title_unmatched_in_pool"
    elif "not_selected" in status: cls, why = "B", ""
    elif all(s == "selected" for s in status): cls, why = "A", ""
    else: cls, why = "unclassified", "gold_title_duplicated_in_pool"
    # title-level bucket exactly as the 2026-09-22 diagnostic (cov(): set of doc ids vs set of gold titles; MuSiQue gold deduplicated by title)
    gset = {clean_title(g["title"]) for g in gold}; eset = {clean_title(t) for t in e0_titles}
    hit = len(gset & eset); tl = "nogold" if not gset else ("full" if hit == len(gset) else ("partial" if hit else "none"))
    return {"class": cls, "why": why, "n_pool": len(ps), "n_gold": len(gold), "gold_title_dup": gold_dup, "e0_unmatched": len(unmatched), "e0_n": len(e0_titles),
            "title_level": tl, "n_missing_titles": len(gset - eset), "gold_titles": sorted(gset), "e0_titles": list(e0_titles)}

# ---------------------------------------------------------------- populations
pops = {}
# live300
live_ctx = {ds: load_ctx(ds, LER / f"data/benchmarks/official/{ds}_dev.jsonl") for ds in DS}
live_rows = {(r["dataset"], str(r["example_id"])): r for r in jl(LER / "results/prior_work/live300_conditional_rows.jsonl")}
pops["live300"] = {"ctx": live_ctx, "rows": {k: {"trig": bool(r["triggered"]), "bb": r["backbone_answer"], "e0": list(r["backbone_doc_ids"]), "prior_final": r["final_answer"], "prior_rec": r["recovery_answer"]} for k, r in live_rows.items()}}
# seeds
full_ids = {sd: cohort_ids(sd) for sd in (42, 43, 44)}
keep = {ds: set().union(*[full_ids[sd][ds] for sd in (42, 43, 44)]) for ds in DS}
full_ctx = {ds: load_ctx(ds, RC / f"data/benchmarks/full_validation/{ds}_validation.jsonl", keep[ds]) for ds in DS}
ref = jl(RC / "reports/recover_anchored_cascade_v1/dev300_seed42_conditional_rows_from_reference.jsonl")
tm = jl(LER / "results/trigger_manifest.jsonl"); tm43 = jl(LER / "results/trigger_manifest_seed43_44.jsonl")
inc42 = {(r["dataset"], str(r["example_id"])): list(r["incumbent_doc_ids"]) for r in tm if r["source"] == "historical_controls"}
inc_live = {(r["dataset"], str(r["example_id"])): list(r["incumbent_doc_ids"]) for r in tm if r["source"] == "live_run"}
five = jl(LER / "results/prior_work/five_control_rows.jsonl")
retry_titles = {(r["dataset"], str(r["example_id"])): list(r["selected_titles"]) for r in five if r["control"] == "same_evidence_retry"}
rows42 = {}
for r in ref:
    k = (r["dataset"], str(r["example_id"])); trig = (r["triggered"] is True) or (str(r["triggered"]).lower() == "true")
    # the trigger manifest stores NORMALISED incumbent titles for the historical controls; the five-control collection
    # (same_evidence_retry, 2026-09-10) and the hist302 cascade rows carry the original titles -> use the originals
    rows42[k] = {"trig": trig, "bb": r["backbone_answer"], "e0": retry_titles.get(k, []), "prior_final": r["final_answer"]}
pops["dev300_seed42"] = {"ctx": {ds: {q: full_ctx[ds][q] for q in full_ids[42][ds]} for ds in DS}, "rows": rows42}
for sd in (43, 44):
    rows = {}
    for ds in DS:
        for r in jl(LER / f"results/baselines/seed{sd}/strong_baselines_verified_full300/{ds}_BGE_M3_Hybrid_Rerank_rows.jsonl"):
            rows[(ds, str(r["example_id"]))] = {"trig": nf(r["predicted_answer"]), "bb": r["predicted_answer"], "e0": list(r["selected_doc_ids"]), "prior_final": None}
    pops[f"dev300_seed{sd}"] = {"ctx": {ds: {q: full_ctx[ds][q] for q in full_ids[sd][ds]} for ds in DS}, "rows": rows}
inc4344 = {sd: {(r["dataset"], str(r["example_id"])): list(r["incumbent_doc_ids"]) for r in tm43 if r["source"] == f"dev300_seed{sd}"} for sd in (43, 44)}

# ---------------------------------------------------------------- cascade executions (repeated executions on the same questions)
CASC = {"live94_grounded": "live94_grounded", "live94_stage2only": "live94_stage2only", "live94_noretry": "live94_noretry", "live94_k1": "live94_k1", "live94_nolink": "live94_nolink", "live94_verify": "live94_verify", "live94_legacy": "live94_legacy",
        "hist302_grounded": "hist302_grounded", "hist302_stage2only": "hist302_stage2only", "dev300_seed43_grounded": "dev300_seed43_grounded", "dev300_seed43_stage2only": "dev300_seed43_stage2only", "dev300_seed44_grounded": "dev300_seed44_grounded", "dev300_seed44_stage2only": "dev300_seed44_stage2only"}
casc = {}
for name, d in CASC.items():
    rows = jl(LER / f"results/{d}/cascade_rows.jsonl"); m = json.load(open(LER / f"results/{d}/run_manifest.json")); sha(LER / f"results/{d}/run_manifest.json")
    casc[name] = {"rows": {(r["dataset"], str(r["example_id"])): r for r in rows}, "manifest": {k: m.get(k) for k in ("stages", "reader", "k_add", "link_first", "retry", "verify", "ollama_model", "seed", "manifest")}}

# ---------------------------------------------------------------- validation checks
V = {"checks": []}
def check(name, ok, detail=None): V["checks"].append({"check": name, "pass": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL "), name, "" if detail is None else str(detail)[:200])
check("live300: 300 rows, 100 per dataset", len(live_rows) == 300 and all(sum(1 for k in live_rows if k[0] == ds) == 100 for ds in DS))
check("live300: row ids == official dev file ids", {k[1] for k in live_rows if k[0] == ds} == set(live_ctx[ds]) if True else None, {ds: len(live_ctx[ds]) for ds in DS})
check("live300: 94 triggers; incumbent titles equal trigger manifest (live_run)", sum(r["trig"] for r in pops["live300"]["rows"].values()) == 94 and all(pops["live300"]["rows"][k]["e0"] == v for k, v in inc_live.items()), {"triggers": sum(r["trig"] for r in pops["live300"]["rows"].values()), "manifest_live": len(inc_live)})
check("seed42: 900 reference rows = cohort ids; 302 triggers", set(rows42) == {(ds, q) for ds in DS for q in full_ids[42][ds]} and sum(r["trig"] for r in rows42.values()) == 302, {"triggers": sum(r["trig"] for r in rows42.values())})
check("seed42: trigger manifest (historical_controls) == triggered reference rows; 302 incumbents of size 4", set(inc42) == {k for k, r in rows42.items() if r["trig"]} and all(len(v) == 4 for v in inc42.values()), len(inc42))
retry_ids = {(r["dataset"], str(r["example_id"])): list(r["selected_doc_ids"]) for r in five if r["control"] == "same_evidence_retry"}
check("seed42: manifest incumbent ids == same_evidence_retry selected_doc_ids (normalised ids) for all 302; 4 titles each", all(retry_ids.get(k) == v for k, v in inc42.items()) and all(len(retry_titles[k]) == 4 for k in inc42))
h302 = {(r["dataset"], str(r["example_id"])): list(r["incumbent_doc_ids"]) for r in jl(LER / "results/hist302_grounded/cascade_rows.jsonl")}
# FINDING (not a check): the development cascade rebuilt incumbents from the normalised ids via tnorm() and silently dropped
# ids it could not map back to a pool title (cascade_runner.py line 266). Quantify the loss and reproduce the recorded coverage.
loss = Counter(len(h302[k]) for k in inc42); dropped_gold = 0; tl_rec = Counter()
for k in inc42:
    ctx = pops["dev300_seed42"]["ctx"][k[0]][k[1]]; gset = {clean_title(p["title"]) for p in ctx["passages"] if p["gold"]}
    true_e0 = {clean_title(t) for t in retry_titles[k]}; rec_e0 = {clean_title(t) for t in h302[k]}
    if (gset & true_e0) - rec_e0: dropped_gold += 1
    hit = len(gset & rec_e0); tl_rec["full" if hit == len(gset) else ("partial" if hit else "none")] += 1
V["finding_seed42_incumbent_reconstruction"] = {"triggers_with_reconstructed_incumbents_differing_from_backbone_selection": sum(1 for k in inc42 if h302[k] != retry_titles[k]),
    "reconstructed_incumbent_count_distribution": dict(sorted(loss.items())), "triggers_where_a_selected_gold_title_was_dropped": dropped_gold,
    "title_level_coverage_on_reconstructed_incumbents (full/partial/none)": dict(tl_rec), "recorded_in_hist302_grounded_scores_txt": {"full": 84, "partial": 200, "none": 18},
    "cause": "cascade_runner.py maps manifest ids back to pool titles with tnorm(); the manifest ids were normalised by a different rule (e.g. 'brandenburgbayreuth' vs 'brandenburg bayreuth'), so unmatched ids were dropped"}
print("FINDING seed42 incumbent reconstruction:", V["finding_seed42_incumbent_reconstruction"])
for sd in (43, 44):
    rws = pops[f"dev300_seed{sd}"]["rows"]; trig = {k for k, r in rws.items() if r["trig"]}
    check(f"seed{sd}: 900 BGE rows = cohort ids", set(rws) == {(ds, q) for ds in DS for q in full_ids[sd][ds]}, len(rws))
    check(f"seed{sd}: triggers == trigger manifest; incumbents equal", trig == set(inc4344[sd]) and all(rws[k]["e0"] == v for k, v in inc4344[sd].items()), {"triggers": len(trig), "manifest": len(inc4344[sd]), "incumbent_mismatch": sum(1 for k, v in inc4344[sd].items() if rws[k]["e0"] != v)})
for name, c in casc.items():
    pop = "live300" if name.startswith("live94") else ("dev300_seed42" if name.startswith("hist302") else name[:13])
    rws = pops[pop]["rows"]; trig = {k for k, r in rws.items() if r["trig"]}
    ok_inc = all(list(r["incumbent_doc_ids"]) == rws[k]["e0"] for k, r in c["rows"].items() if k in rws)
    psz = Counter((k[0], r["pool_size"] == len(pops[pop]["ctx"][k[0]][k[1]]["passages"])) for k, r in c["rows"].items() if k in rws)
    if name.startswith("hist302"):
        check(f"{name}: rows == triggers of {pop}; pool_size == context size (incumbents: see finding)", set(c["rows"]) == trig and all(v for (_, v) in psz), {"rows": len(c["rows"]), "incumbents_equal_to_backbone_selection": sum(1 for k, r in c["rows"].items() if list(r["incumbent_doc_ids"]) == rws[k]["e0"])})
    else:
        check(f"{name}: rows == triggers of {pop}; incumbents equal; pool_size == context size", set(c["rows"]) == trig and ok_inc and all(v for (_, v) in psz), {"rows": len(c["rows"]), "pool_size_eq": dict((f"{a}:{b}", n) for (a, b), n in psz.items())})

# ---------------------------------------------------------------- per-question classification
rows_out = []; T2 = {}
member = defaultdict(set)
for pop in pops:
    for k in pops[pop]["rows"]: member[k].add(pop)
for pop, P in pops.items():
    for k, r in sorted(P["rows"].items()):
        ds, q = k; ctx = P["ctx"][ds][q]; rec = {"cohort": pop, "dataset": ds, "example_id": q, "also_in": ";".join(sorted(member[k] - {pop})), "initial_abstention": int(r["trig"]), "backbone_answer_abstained": int(nf(r["bb"])),
               "n_pool": len(ctx["passages"]), "n_gold": sum(p["gold"] for p in ctx["passages"]), "gold_in_pool": sum(p["gold"] for p in ctx["passages"])}
        if r["trig"]:
            c = classify(ctx, r["e0"]); rec.update({"class": c["class"], "unclassified_reason": c["why"], "title_level_bucket_2026_09_22_rule": c["title_level"], "n_missing_gold_titles": c["n_missing_titles"], "gold_titles_duplicated_in_pool": c["gold_title_dup"], "e0_titles_unmatched": c["e0_unmatched"], "e0_titles": " | ".join(c["e0_titles"]), "gold_titles": " | ".join(c["gold_titles"])})
        else: rec.update({"class": "", "unclassified_reason": "", "title_level_bucket_2026_09_22_rule": "", "n_missing_gold_titles": "", "gold_titles_duplicated_in_pool": "", "e0_titles_unmatched": "", "e0_titles": " | ".join(r["e0"]), "gold_titles": ""})
        rows_out.append(rec)
with open(OUT / "per_question_rows.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)
def table(rows, label):
    t = []
    for ds in DS + ("all",):
        sub = [r for r in rows if ds == "all" or r["dataset"] == ds]; ab = [r for r in sub if r["initial_abstention"]]
        n = len(ab); cnt = Counter(r["class"] for r in ab); tl = Counter(r["title_level_bucket_2026_09_22_rule"] for r in ab)
        t.append({"cohort": label, "dataset": ds, "questions": len(sub), "initial_abstentions": n, "abstention_pct_of_questions": round(100 * n / len(sub), 1) if sub else None,
                  "A": cnt["A"], "B": cnt["B"], "C": cnt["C"], "unclassified": cnt["unclassified"], "A_pct": round(100 * cnt["A"] / n, 1) if n else None, "B_pct": round(100 * cnt["B"] / n, 1) if n else None, "C_pct": round(100 * cnt["C"] / n, 1) if n else None, "unclassified_pct": round(100 * cnt["unclassified"] / n, 1) if n else None,
                  "title_full": tl["full"], "title_partial": tl["partial"], "title_none": tl["none"], "unclassified_reasons": dict(Counter(r["unclassified_reason"] for r in ab if r["class"] == "unclassified"))})
    return t
T2 = []
for pop in pops: T2 += table([r for r in rows_out if r["cohort"] == pop], pop)
# pooled over question-executions (repeats counted) and pooled unique: one record per question chosen by the FIXED
# record-selection priority seed42 > live300 > seed43 > seed44. This is a selection rule, not chronological order
# (seeds 43/44 reuse cached June 2026 backbone answers, which predate the seed-42 reference answers of 2026-09-07).
T2 += table(rows_out, "ALL question-executions (repeats counted)")
order = ["dev300_seed42", "live300", "dev300_seed43", "dev300_seed44"]; seen = set(); uniq = []; conflicts = 0
for pop in order:
    for r in rows_out:
        if r["cohort"] != pop: continue
        k = (r["dataset"], r["example_id"])
        if k in seen: continue
        seen.add(k); uniq.append(r)
byk = defaultdict(list)
for r in rows_out: byk[(r["dataset"], r["example_id"])].append(r)
multi = {k: v for k, v in byk.items() if len(v) > 1}; conflicts = sum(1 for v in multi.values() if len({r["initial_abstention"] for r in v}) > 1); cls_conf = sum(1 for v in multi.values() if len({r["class"] for r in v if r["initial_abstention"]}) > 1)
T2 += table(uniq, "UNIQUE questions (fixed record-selection priority seed42 > live300 > seed43 > seed44)")
with open(OUT / "T2_classes_by_cohort_dataset.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(T2[0])); w.writeheader(); w.writerows(T2)
V["unique_questions"] = {"total": len(uniq), "in_more_than_one_cohort": len(multi), "abstention_status_differs_between_executions": conflicts, "class_differs_between_executions": cls_conf}

# ---------------------------------------------------------------- recorded development numbers vs retrospective recomputation
def gold_refs(pop, k): c = pops[pop]["ctx"][k[0]][k[1]]; return [c["answer"]] + c["aliases"]
def score(pred, refs): return (max(exact_match(pred, g) for g in refs), max(token_f1(pred, g) for g in refs)) if not nf(pred) and pred is not None else (0.0, 0.0)
def macro(d): per = {ds: sum(v for k, v in d.items() if k[0] == ds) / max(1, sum(1 for k in d if k[0] == ds)) for ds in DS}; return per, sum(per.values()) / 3
def trig_stats(pop, answers):  # answers: k -> answer string over triggers
    em, f1, cnt = {}, {}, Counter()
    for k, a in answers.items():
        e, f = score(a, gold_refs(pop, k)); em[k], f1[k] = e, f
        if not nf(a) and a is not None: cnt["answered"] += 1; cnt["exact" if e == 1 else ("partial" if f > 0 else "zero_f1")] += 1
    return {"answered": cnt["answered"], "exact": cnt["exact"], "partial": cnt["partial"], "zero_f1": cnt["zero_f1"], "macro_f1": round(macro(f1)[1], 4), "macro_em": round(macro(em)[1], 4), "_f1": f1}
R = {}
trig_live = {k for k, r in pops["live300"]["rows"].items() if r["trig"]}
R["live94"] = {"recorded": {"source": "results/live94_grounded_scores.txt (2026-09-23 scoring); RESULTS_DEV300 §2", "cascade_final": {"answered": 43, "exact": 32, "zero_f1": 2, "macro_f1": 0.4376}, "current_recover": {"answered": 16, "exact": 6, "zero_f1": 5, "macro_f1": 0.1429}, "delta_ci95": [0.1894, 0.4027], "incumbent_full": 30, "incumbent_partial": 64},
               "recomputed": {"cascade_final": trig_stats("live300", {k: casc["live94_grounded"]["rows"][k]["final_answer"] for k in trig_live}), "current_recover": trig_stats("live300", {k: pops["live300"]["rows"][k]["prior_final"] for k in trig_live})}}
for name in ("live94_stage2only", "live94_noretry", "live94_k1", "live94_nolink", "live94_verify", "live94_legacy"): R["live94"]["recomputed"][name] = trig_stats("live300", {k: casc[name]["rows"][k]["final_answer"] for k in trig_live})
b = stratified_bootstrap_delta(R["live94"]["recomputed"]["current_recover"]["_f1"], R["live94"]["recomputed"]["cascade_final"]["_f1"], replicates=20000, seed=20260922); R["live94"]["recomputed"]["delta_cascade_minus_recover"] = {"delta": round(b["delta_right_minus_left"], 4), "ci95": [round(x, 4) for x in b["ci95"]]}
trig42 = {k for k, r in rows42.items() if r["trig"]}
ctrl = {c: {(r["dataset"], str(r["example_id"])): r["answer"] for r in five if r["control"] == c} for c in ("same_evidence_retry", "bge_evidence_learned_context", "larger_bge_pool", "query_rewrite_bge", "current_recover")}
R["hist302"] = {"recorded": {"source": "results/hist302_grounded_scores.txt; RESULTS_DEV300 §2", "cascade_final": {"answered": 106, "exact": 78, "zero_f1": 13, "macro_f1": 0.3895}, "current_recover": {"answered": 59, "exact": 34, "zero_f1": 11, "macro_f1": 0.1891}, "query_rewrite_bge": {"answered": 38, "exact": 21, "macro_f1": 0.1005}, "larger_bge_pool": {"answered": 17, "exact": 9, "macro_f1": 0.0618}, "same_evidence_retry": {"answered": 17, "exact": 9, "macro_f1": 0.0618}, "bge_evidence_learned_context": {"answered": 19, "exact": 8, "macro_f1": 0.0685}, "delta_ci95": [0.1208, 0.2765], "incumbent_full": 84, "incumbent_partial": 200, "incumbent_none_scores_txt": 18, "incumbent_none_diagnostic_20260922": 14},
                "recomputed": {"cascade_final": trig_stats("dev300_seed42", {k: casc["hist302_grounded"]["rows"][k]["final_answer"] for k in trig42}), **{c: trig_stats("dev300_seed42", a) for c, a in ctrl.items()}}}
b = stratified_bootstrap_delta(R["hist302"]["recomputed"]["current_recover"]["_f1"], R["hist302"]["recomputed"]["cascade_final"]["_f1"], replicates=20000, seed=20260922); R["hist302"]["recomputed"]["delta_cascade_minus_recover"] = {"delta": round(b["delta_right_minus_left"], 4), "ci95": [round(x, 4) for x in b["ci95"]]}
# end-to-end (recorded in *_end_to_end.txt)
E2E_REC = {"live300": {"backbone": 0.5326, "cascade": 0.6596, "delta": 0.1270, "ci95": [0.0918, 0.1638], "prior_recover": 0.5641}, "dev300_seed42": {"backbone": 0.5097, "cascade": 0.6071, "delta": 0.0974, "ci95": [0.0790, 0.1164], "prior_recover": 0.5567},
           "dev300_seed43": {"backbone": 0.5099, "cascade": 0.6303, "delta": 0.1204, "ci95": [0.1005, 0.1411]}, "dev300_seed44": {"backbone": 0.4953, "cascade": 0.6138, "delta": 0.1185, "ci95": [0.0987, 0.1386]}}
CASC_FOR = {"live300": "live94_grounded", "dev300_seed42": "hist302_grounded", "dev300_seed43": "dev300_seed43_grounded", "dev300_seed44": "dev300_seed44_grounded"}
R["end_to_end"] = {}
for pop, cname in CASC_FOR.items():
    bb, cc, pr = {}, {}, {}
    for k, r in pops[pop]["rows"].items():
        refs = gold_refs(pop, k); bb[k] = score(r["bb"], refs)[1]
        cc[k] = score(casc[cname]["rows"][k]["final_answer"] if r["trig"] else r["bb"], refs)[1]
        if r.get("prior_final") is not None: pr[k] = score(r["prior_final"] if r["trig"] else r["bb"], refs)[1]
    b = stratified_bootstrap_delta(bb, cc, replicates=20000, seed=20260922)
    R["end_to_end"][pop] = {"recorded": E2E_REC[pop], "recomputed": {"backbone": round(macro(bb)[1], 4), "cascade": round(macro(cc)[1], 4), "delta": round(b["delta_right_minus_left"], 4), "ci95": [round(x, 4) for x in b["ci95"]], **({"prior_recover": round(macro(pr)[1], 4)} if pr else {}),
                                                              "abstentions_backbone": sum(1 for k, r in pops[pop]["rows"].items() if r["trig"]), "abstentions_after_cascade": sum(1 for k, r in pops[pop]["rows"].items() if r["trig"] and nf(casc[cname]["rows"][k]["final_answer"]))}}
# title-link oracle (model-free) as in diagnostics/edit_oracle.py: among triggers whose incumbent misses >=1 gold title, pool docs whose title is mentioned in the incumbent text
def link_oracle(pop, trig):
    n = hit_any = hit_all = 0
    for k in trig:
        ctx = pops[pop]["ctx"][k[0]][k[1]]; e0 = {tnorm(t) for t in pops[pop]["rows"][k]["e0"]}
        gold_missing = {tnorm(p["title"]) for p in ctx["passages"] if p["gold"]} - e0
        if not gold_missing: continue
        n += 1; inc_text = tnorm(" ".join(p["text"] for p in ctx["passages"] if tnorm(p["title"]) in e0))
        linked = {tnorm(p["title"]) for p in ctx["passages"] if tnorm(p["title"]) not in e0 and tnorm(p["title"]) and tnorm(p["title"]) in inc_text}
        hit_any += bool(linked & gold_missing); hit_all += gold_missing <= linked
    return {"partial_coverage_triggers": n, "link_contains_a_missing_gold": hit_any, "link_contains_all_missing_gold": hit_all}
R["title_link_oracle"] = {"recorded": {"source": "diagnostics/edit_oracle.output.txt (2026-09-22)", "live": {"n": 64, "contains_a_missing_gold": 32, "contains_all_missing_gold": 29}, "hist302": {"n": 200, "contains_all_missing_gold": 64}},
                          "recomputed": {"live": link_oracle("live300", trig_live), "hist302": link_oracle("dev300_seed42", trig42)}}
for grp in R.values():
    if "recomputed" in grp:
        for v in grp["recomputed"].values():
            if isinstance(v, dict): v.pop("_f1", None)
json.dump(R, open(OUT / "T6_recorded_vs_recomputed.json", "w"), indent=1)

# ---------------------------------------------------------------- repeated executions inventory
T4 = []
for name, c in casc.items(): T4.append({"execution": name, "population": "live94 (live300 abstentions)" if name.startswith("live94") else ("hist302 (seed-42 abstentions)" if name.startswith("hist302") else name[:13] + " abstentions"), "rows": len(c["rows"]), **{k: str(v) for k, v in c["manifest"].items()}, "source": f"LER/results/{CASC[name]}/cascade_rows.jsonl (= RECOVER/reports/recover_anchored_cascade_v1/)"})
T4.append({"execution": "prior RECOVER conditional run (CURRENT_RECOVER branch)", "population": "live300 (94 triggers)", "rows": 300, "source": "LER/results/prior_work/live300_conditional_rows.jsonl = reports/recover_conditional_false_abstention_final/run_20260911_075449_XRMkMX/conditional_rows.jsonl"})
T4.append({"execution": "five controls + CURRENT_RECOVER (controlled mechanism collection, 2026-09-10)", "population": "hist302", "rows": 1510, "source": "LER/results/prior_work/five_control_rows.jsonl"})
T4.append({"execution": "seed-42 reference backbone (answers collected 2026-09-07)", "population": "dev300_seed42 (900)", "rows": 900, "source": "RECOVER_CONTROLLED_MECHANISM_COMPARISON_V1/reference/scored_decisions.jsonl = LER/results/prior_work/scored_decisions.jsonl"})
T4.append({"execution": "cached verified strong baselines (June 2026 directories)", "population": "dev300_seed43 / seed44 (900 each)", "rows": 1800, "source": "LER/results/baselines/seed4{3,4}/strong_baselines_verified_full300/*_BGE_M3_Hybrid_Rerank_rows.jsonl"})
with open(OUT / "T4_repeated_executions.csv", "w", newline="") as f:
    keys = sorted({k for r in T4 for k in r}); w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(T4)
exec_per_q = Counter()
for name, c in casc.items():
    for k in c["rows"]: exec_per_q[k] += 1
V["cascade_executions_per_trigger_question"] = dict(Counter(exec_per_q.values()))
V["inputs_sha256"] = {p: None for p in INPUTS}
for p in list(V["inputs_sha256"]): V["inputs_sha256"][p] = hashlib.sha256(open(p, "rb").read()).hexdigest()
V["meta"] = {"script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "python": platform.python_version(), "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "all_checks_pass": all(c["pass"] for c in V["checks"])}
json.dump(V, open(OUT / "validation.json", "w"), indent=1)
print(json.dumps([{k: v for k, v in t.items() if k in ("cohort", "dataset", "questions", "initial_abstentions", "A", "B", "C", "unclassified", "A_pct", "B_pct", "title_full", "title_partial", "title_none")} for t in T2], indent=0)[:6000])
print("unique:", V["unique_questions"]); print("all checks pass:", V["meta"]["all_checks_pass"])
