"""AV2 / AV3 scorer for LER-v2 runs. The ONLY place gold is read (role: scoring + labelled diagnostics).

Policies scored end to end on all questions of a cohort (non-triggers keep the backbone answer):
  BACKBONE    corrected backbone alone
  LER         backbone, triggers answered by LER_MATCHED
  POOL        backbone, triggers answered by POOL_MATCHED
Primary contrasts (protocol_frozen.json): LER - BACKBONE (AV2), LER - POOL (AV3); macro F1, equal dataset
weight, paired stratified bootstrap within dataset, 20,000 replicates, seed 20261002.

Evidence is measured at PASSAGE level: a gold requirement is a group of pids (normally one; >1 only when a
HotpotQA/2Wiki supporting title is carried by several passages of the same pool, any of which satisfies it).
Visibility ladder per trigger and arm:
  L1 support in pool   L2 support selected   L3 supporting text present in the RENDERED request (logged prompt)
  L4 request within the served window and finished with done_reason=stop
Selection-level mechanism (no new inference): which of four ranking rules would have appended a missing gold
passage -- question-only / conditioned x no-link / link -- using the logged backbone CE ranking (question-only)
and the logged LER ranking (conditioned, with link flags).

    python tkde_validation/score_v2.py --root . --run reports/ler_tkde_validation_v1/AV2_AV3/cohort101 --cohort-seed 101
"""
from __future__ import annotations
import argparse, csv, json, re, string, sys
from collections import Counter, defaultdict
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique")
ARMS = ("LER_MATCHED", "POOL_MATCHED")


def rnorm(t):
    t = str(t or "").lower().strip(); t = re.sub(r"\b(a|an|the)\b", " ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()
def tnorm(t):
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()
def nf(v): return str(v or "").strip().upper() == "NOT_FOUND"
def jl(p): return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]


def off_norm(s):
    s = str(s).lower(); s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s); return " ".join(s.split())
def off_f1(p, g, ds):
    p, g = off_norm(p), off_norm(g)
    if ds in ("hotpotqa", "2wiki") and ((p in ("yes", "no", "noanswer") or g in ("yes", "no", "noanswer")) and p != g): return 0.0
    c = Counter(p.split()) & Counter(g.split()); n = sum(c.values())
    if n == 0: return 0.0
    pr, rc = n / len(p.split()), n / len(g.split()); return 2 * pr * rc / (pr + rc)


class GoldV2:
    """Answers, aliases, passage-level gold groups and supporting-sentence texts, indexed by (ds, qid)."""
    def __init__(self, files):
        self.refs, self.groups, self.sents, self.amb = {}, {}, {}, Counter()
        for ds, f in files:
            for line in Path(f).open(encoding="utf-8"):
                if not line.strip(): continue
                r = json.loads(line); qid = str(r.get("_id") or r.get("id")); k = (ds, qid)
                self.refs[k] = [str(r["answer"])] + [str(x) for x in (r.get("answer_aliases") or [])]
                groups, sents = [], []
                if ds == "musique":
                    for i, p in enumerate(r["paragraphs"]):
                        if p.get("is_supporting"):
                            groups.append({f"{ds}:{qid}:{i}"}); sents.append(("para", p["paragraph_text"]))
                else:
                    ctx = r["context"]; ctx = json.loads(ctx) if isinstance(ctx, str) else ctx
                    if isinstance(ctx, dict): titles, sentl = ctx["title"], ctx["sentences"]
                    else: titles, sentl = [c[0] for c in ctx], [c[1] for c in ctx]
                    sf = r["supporting_facts"]; sf = json.loads(sf) if isinstance(sf, str) else sf
                    pairs = list(zip(sf["title"], sf["sent_id"])) if isinstance(sf, dict) else [(x[0], x[1]) for x in sf]
                    seen_t = {}
                    for t, sid in pairs:
                        idx = [i for i, ti in enumerate(titles) if ti == t]
                        if t not in seen_t:
                            seen_t[t] = {f"{ds}:{qid}:{i}" for i in idx}
                            if len(idx) > 1: self.amb[ds] += 1
                        for i in idx:
                            if sid < len(sentl[i]): sents.append(("sent", sentl[i][sid]))
                    groups = [g for g in seen_t.values() if g]
                self.groups[k], self.sents[k] = groups, sents

    def score(self, k, pred, scorer="project"):
        if pred is None or nf(pred): return 0.0, 0.0
        if scorer == "project":
            from cessa_phase1.evaluation.metrics_answer import exact_match, token_f1
            return max(exact_match(pred, g) for g in self.refs[k]), max(token_f1(pred, g) for g in self.refs[k])
        return max(float(off_norm(pred) == off_norm(g)) for g in self.refs[k]), max(off_f1(pred, g, k[0]) for g in self.refs[k])

    def covered(self, k, pids) -> tuple[int, int]:
        s = set(pids); g = self.groups[k]
        return sum(1 for grp in g if grp & s), len(g)

    def cov_class(self, k, pids) -> str:
        c, n = self.covered(k, pids)
        return "nogold" if n == 0 else ("full" if c == n else ("partial" if c else "none"))


def macro(d):
    by = defaultdict(list)
    for k, v in d.items(): by[k[0]].append(v)
    per = {ds: sum(v) / len(v) for ds, v in by.items()}
    return per, (sum(per.values()) / len(per) if per else 0.0)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True); ap.add_argument("--cohort-seed", type=int, required=True)
    ap.add_argument("--out", type=Path, default=None); ap.add_argument("--allow-partial", action="store_true")
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root)); sys.path.insert(0, str(root / "RECOVER_ANCHORED_CASCADE_V1"))
    from common import stratified_bootstrap_delta as boot
    run = a.run if a.run.is_absolute() else root / a.run
    out = a.out or run / "scores"; out.mkdir(parents=True, exist_ok=True)
    U = root / "reports/recover_untouched_test_v1"
    gold = GoldV2([(ds, U / f"cohorts/seed{a.cohort_seed}/{ds}_test500_seed{a.cohort_seed}.jsonl") for ds in DATASETS])
    B = {(r["dataset"], r["example_id"]): r for r in jl(run / "backbone.jsonl")}
    R = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")} if (run / "repair.jsonl").exists() else {}
    Q = {r["request_id"]: r for r in jl(run / "requests.jsonl")}
    status = (run / "status.txt").read_text() if (run / "status.txt").exists() else ""
    complete = "STATUS=COMPLETE" in status
    if not complete and not a.allow_partial:
        print("run not complete; use --allow-partial for a mechanics check"); return 3
    trig = {k for k, b in B.items() if b["trigger"]}
    res = {"run": str(run), "complete": complete, "questions": len(B), "triggers": len(trig), "repair_rows": len(R)}

    # ---------------- invariants
    inv = {"repair_rows_only_for_triggers": set(R) <= trig, "all_triggers_repaired": trig <= set(R) if complete else None,
           "e0_preserved_both_arms": True, "appended_within_pool": True, "repair_retrieval_calls": 0,
           "no_duplicate_passages": True}
    for k, r in R.items():
        pool = {p["pid"] for p in B[k]["pool"]}; e0 = B[k]["e0"]
        for arm in ARMS:
            ev = [p["pid"] for p in r["arms"][arm]["evidence"]]
            if ev[: len(e0)] != e0: inv["e0_preserved_both_arms"] = False
            if not set(ev) <= pool: inv["appended_within_pool"] = False
            if len(set(ev)) != len(ev): inv["no_duplicate_passages"] = False
            inv["repair_retrieval_calls"] += r["arms"][arm]["cost"]["retrieval_calls"]
    res["invariants"] = inv

    # ---------------- end-to-end policies
    def answers(policy):
        out_ = {}
        for k, b in B.items():
            a_ = b["answer"]
            if policy != "BACKBONE" and k in R:
                a_ = R[k]["arms"]["LER_MATCHED" if policy == "LER" else "POOL_MATCHED"]["answer"]
            out_[k] = a_
        return out_
    ans = {p: answers(p) for p in ("BACKBONE", "LER", "POOL")}
    sc = {}
    for p, A in ans.items():
        for scorer in ("project", "official"):
            em, f1 = {}, {}
            for k, a_ in A.items(): em[k], f1[k] = gold.score(k, a_, scorer)
            sc[(p, scorer)] = (em, f1)
    e2e = {}
    for (p, scorer), (em, f1) in sc.items():
        pf, mf = macro(f1); pe, me = macro(em)
        e2e[f"{p}/{scorer}"] = {"macro_f1": mf, "macro_em": me, "per_dataset_f1": pf, "per_dataset_em": pe,
                                "abstentions": sum(1 for a_ in ans[p].values() if nf(a_))}
    res["end_to_end"] = e2e
    contrasts = {}
    for name, (x, y) in {"LER_minus_BACKBONE": ("BACKBONE", "LER"), "LER_minus_POOL": ("POOL", "LER"),
                         "POOL_minus_BACKBONE": ("BACKBONE", "POOL")}.items():
        for scorer in ("project", "official"):
            for metric, idx in (("f1", 1), ("em", 0)):
                bt = boot(sc[(x, scorer)][idx], sc[(y, scorer)][idx], replicates=20000, seed=20261002)
                contrasts[f"{name}/{scorer}/{metric}"] = {"delta": bt["delta_right_minus_left"], "ci95": bt["ci95"], "n": bt["n"]}
    res["contrasts"] = contrasts

    # ---------------- trigger-conditional
    tc = {}
    for arm in ARMS:
        f1s, ems, cats = {}, {}, Counter(); strict_adm = 0; f1_strict = {}
        for k in R:
            arec = R[k]["arms"][arm]; a_ = arec["answer"]
            em, f1 = gold.score(k, a_); f1s[k], ems[k] = f1, em
            st = arec["strict"]["strict_admit"] if not nf(a_) else False
            f1_strict[k] = f1 if st else 0.0
            if not nf(a_):
                cats["exact" if em == 1 else ("partial" if f1 > 0 else "zero")] += 1
                strict_adm += int(st)
        adm = sum(cats.values())
        tc[arm] = {"admitted": adm, "exact": cats["exact"], "partial": cats["partial"], "zero_f1": cats["zero"],
                   "error_rate_of_admitted": cats["zero"] / adm if adm else None,
                   "trigger_macro_f1": macro(f1s)[1], "trigger_macro_em": macro(ems)[1],
                   "P2_retrospective_admitted": strict_adm, "P2_retrospective_trigger_macro_f1": macro(f1_strict)[1],
                   "quote_found_false_among_admitted": sum(1 for k in R if not nf(R[k]["arms"][arm]["answer"]) and not R[k]["arms"][arm]["quote_found"]),
                   "reasons": dict(Counter(R[k]["arms"][arm]["reason"] for k in R))}
    res["trigger_conditional"] = tc

    # ---------------- trigger provenance (raw refusal vs post-processing)
    prov = Counter()
    for k in trig:
        reqs = [Q[i] for i in B[k]["cost"]["request_ids"] if i in Q]
        if not reqs: prov["no_model_call"] += 1
        elif "not_found" in str(reqs[-1].get("raw", "")).lower().replace(" ", "_"): prov["raw_refusal"] += 1
        else: prov["postprocess_rejection"] += 1
    res["trigger_provenance"] = dict(prov)

    # ---------------- passage-level taxonomy, psi_k, ladder, transitions, mechanism
    tax, ladder, trans, mech = Counter(), defaultdict(Counter), [], defaultdict(Counter)
    psi_k = Counter(); bydsclass = defaultdict(Counter)
    for k in R:
        b = B[k]; pool = [p["pid"] for p in b["pool"]]; e0 = b["e0"]; g = gold.groups[k]
        c0 = gold.cov_class(k, e0); cp = gold.cov_class(k, pool)
        cls = "nogold" if c0 == "nogold" else ("A" if c0 == "full" else ("B" if cp == "full" else "C"))
        tax[cls] += 1; bydsclass[k[0]][cls] += 1
        missing = [grp for grp in g if not (grp & set(e0))]
        if cp == "full" and len(missing) <= 2: psi_k["k2"] += 1
        if cp == "full" and len(missing) <= 1: psi_k["k1"] += 1
        row = {"dataset": k[0], "example_id": k[1], "class": cls, "gold_groups": len(g), "missing_from_E0": len(missing)}
        for arm in ARMS:
            arec = R[k]["arms"][arm]; ev = [p["pid"] for p in arec["evidence"]]
            c1 = gold.cov_class(k, ev)
            reqs = [Q[i] for i in arec["cost"]["request_ids"] if i in Q]
            prompt = rnorm(" ".join(q["prompt"] for q in reqs))
            sents = gold.sents[k]
            vis = sum(1 for kind, s in sents if rnorm(s) and rnorm(s) in prompt)
            L2 = c1 == "full"; L3 = bool(sents) and vis == len(sents)
            L4 = bool(reqs) and all(q.get("done_reason") == "stop" and not q.get("context_overflow_risk") for q in reqs)
            ladder[arm]["L1_support_in_pool"] += int(cp == "full")
            ladder[arm]["L2_support_selected"] += int(L2)
            ladder[arm]["L3_support_rendered"] += int(L2 and L3)
            ladder[arm]["L4_request_fits"] += int(L4)
            em, f1 = gold.score(k, arec["answer"])
            row.update({f"{arm}_cov_after": c1, f"{arm}_support_rendered": int(L3), f"{arm}_answered": int(not nf(arec["answer"])),
                        f"{arm}_em": em, f"{arm}_f1": round(f1, 4), f"{arm}_prompt_tokens": arec["cost"]["prompt_tokens"]})
        # mechanism: four selection rules over the discarded candidates
        if missing and cp == "full":
            ler = R[k]["arms"]["LER_MATCHED"]["ranking"]
            cand_bb = [x["pid"] for x in b["ranking"] if x["pid"] not in set(e0)]
            link_set = {x["pid"] for x in ler if x["linked"]}
            rules = {"question_only/no_link": cand_bb[:2],
                     "question_only/link": ([p for p in cand_bb if p in link_set] + [p for p in cand_bb if p not in link_set])[:2],
                     "conditioned/no_link": [x["pid"] for x in sorted(ler, key=lambda x: (-x["score"], x["pid"]))][:2],
                     "conditioned/link (LER)": [x["pid"] for x in ler][:2]}
            for rn, sel in rules.items():
                got = sum(1 for grp in missing if grp & set(sel))
                mech[rn]["triggers"] += 1; mech[rn]["any_missing_gold_added"] += int(got > 0)
                mech[rn]["all_missing_gold_added"] += int(got == len(missing))
        trans.append(row)
    res["taxonomy_passage_level"] = dict(tax); res["taxonomy_by_dataset"] = {d: dict(c) for d, c in bydsclass.items()}
    res["psi"] = {"psi_full": (tax["A"] + tax["B"]) / max(1, len(R)), "psi_k2": psi_k["k2"] / max(1, len(R)),
                  "psi_k1": psi_k["k1"] / max(1, len(R))}
    res["ladder"] = {arm: dict(c) for arm, c in ladder.items()}
    res["mechanism_selection_level"] = {k: dict(v) for k, v in mech.items()}
    res["gold_title_ambiguity_groups"] = dict(gold.amb)
    out_cls = defaultdict(Counter)
    for row in trans:
        for arm in ARMS:
            out_cls[(arm, row["class"])]["n"] += 1; out_cls[(arm, row["class"])]["answered"] += row[f"{arm}_answered"]
            out_cls[(arm, row["class"])]["exact"] += int(row[f"{arm}_em"] == 1)
    res["outcome_by_class"] = {f"{arm}|{c}": dict(v) for (arm, c), v in sorted(out_cls.items())}

    # ---------------- costs
    def bbcost(k): return B[k]["cost"]
    cost = {"BACKBONE": Counter(), "LER_MATCHED": Counter(), "POOL_MATCHED": Counter()}
    for k in B:
        c = bbcost(k)
        for f in ("prompt_tokens", "completion_tokens", "generation_calls", "ce_pairs"):
            cost["BACKBONE"][f] += c.get(f, 0)
        cost["BACKBONE"]["summed_request_latency_s"] += c.get("summed_request_latency_s", 0.0) + c.get("ce_s", 0.0)
    for k in R:
        for arm in ARMS:
            c = R[k]["arms"][arm]["cost"]
            for f in ("prompt_tokens", "completion_tokens", "generation_calls"): cost[arm][f] += c.get(f, 0)
            cost[arm]["ce_pairs"] += R[k]["arms"][arm].get("ce_pairs", 0)
            cost[arm]["summed_request_latency_s"] += c.get("summed_request_latency_s", 0.0) + R[k]["arms"][arm].get("ce_s", 0.0)
            cost[arm]["arm_wall_s"] += R[k]["arms"][arm]["arm_wall_s"]
    exact = {p: sum(1 for k in B if sc[(p, "project")][0][k] == 1) for p in ("BACKBONE", "LER", "POOL")}
    pol = {}
    for p, arm in (("BACKBONE", None), ("LER", "LER_MATCHED"), ("POOL", "POOL_MATCHED")):
        tot = Counter(cost["BACKBONE"])
        if arm: tot.update(cost[arm])
        tok = tot["prompt_tokens"] + tot["completion_tokens"]
        pol[p] = {**{k_: round(v, 3) if isinstance(v, float) else v for k_, v in tot.items()}, "total_tokens": tok, "exact_correct": exact[p]}
    for p in ("LER", "POOL"):
        dt, de = pol[p]["total_tokens"] - pol["BACKBONE"]["total_tokens"], exact[p] - exact["BACKBONE"]
        pol[p]["marginal_tokens_per_extra_exact_vs_backbone"] = round(dt / de, 1) if de > 0 else None
    res["costs"] = {"per_arm_on_triggers": {k: dict(v) for k, v in cost.items()}, "per_policy_total": pol}
    probes = [r["duplicate_probe"]["same_answer"] for r in R.values() if "duplicate_probe" in r]
    res["determinism_probe"] = {"n": len(probes), "same_answer": sum(probes)}
    res["request_health"] = {"requests": len(Q), "done_reasons": dict(Counter(q.get("done_reason") for q in Q.values())),
                             "errors": sum(1 for q in Q.values() if "error" in q),
                             "overflow_risk": sum(1 for q in Q.values() if q.get("context_overflow_risk")),
                             "max_prompt_tokens": max((q.get("prompt_eval_count") or 0) for q in Q.values()) if Q else 0}

    (out / "scores.json").write_text(json.dumps(res, indent=1, default=str))
    with (out / "evidence_transitions.csv").open("w", newline="", encoding="utf-8") as h:
        if trans:
            w = csv.DictWriter(h, fieldnames=list(trans[0])); w.writeheader(); [w.writerow(r) for r in trans]
    print(json.dumps({k: res[k] for k in ("questions", "triggers", "repair_rows", "complete", "invariants", "request_health")}, indent=1))
    print("written", out / "scores.json")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
