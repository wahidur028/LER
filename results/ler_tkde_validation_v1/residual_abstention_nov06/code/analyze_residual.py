#!/usr/bin/env python3
"""Residual-abstention analysis: why LER leaves 804 of 1,462 initial abstentions unanswered.

Population: the manuscript's recovery study, AV2_AV3 cohorts 101-103, LER_MATCHED arm (Gemma 4 E4B reader).
Saved records only, CPU only; no model is loaded and nothing is re-run. Gold annotations are read only here,
after the fact, for diagnosis. Scoring uses the adopted variant-B references (2Wiki official aliases added).

Each unanswered question gets ONE primary failure stage, in pipeline order:
  support_absent_budget     Class B; annotated support not visible; >k gold groups missing from E0 (k = 2)
  support_absent_selection  Class B; support not visible; <=k groups missing, but the two additions miss one
  support_clipped           every gold passage is in the repair context but some supporting text lies beyond
                            the 1,800-character display clip
  reader_abstained          all supporting text visible; the reader wrote NOT_FOUND on both attempts
  reader_answer_rejected    all supporting text visible; a well-formed answer failed the P1 lexical check
  reader_malformed_output   all supporting text visible; the admitted attempt had no "Answer:" line
"Visible" is score_v2's L3 rule (every gold supporting text appears, normalized, in the logged prompts), so
the stages reconcile with the supplement's 400 visible / 404 not-visible split.
Overlays (not stages): P1 reachability of the gold answer, question type, quoted-support heuristic, and
counterfactual outcomes from existing executions (whole-pool arm, four-policy arms, CR-v1 executions).

    /home/jovyan/anaconda3/envs/care/bin/python -I code/analyze_residual.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
TK = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
for p in (ROOT, TK.parent, TK):
    sys.path.insert(0, str(p))
from score_v2 import GoldV2, nf, rnorm, tnorm                            # noqa: E402
from reader import _norm, question_options                              # noqa: E402
from cessa_phase1.evaluation.benchmark_loader import load_benchmark      # noqa: E402

R = ROOT / "reports/ler_tkde_validation_v1"
OUT = R / "residual_abstention_nov06"
COH = ROOT / "reports/recover_untouched_test_v1/cohorts"
ALIAS = R / "alias_sensitivity_v1/mapping/alias_refs.json"
COHORTS = ("101", "102", "103")
DS = ("hotpotqa", "2wiki", "musique")
K = 2
STAGES = ("support_absent_budget", "support_absent_selection", "support_clipped",
          "reader_abstained", "reader_answer_rejected", "reader_malformed_output")
FP_ARMS = ("LER_k2", "Q_NOLINK", "Q_TOP8_CONDITIONAL", "LINK_ONLY")


def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


EXTRA = {str(k): [str(x) for x in v] for k, v in json.load(open(ALIAS, encoding="utf-8")).items()}


def gold_for(c):
    files = [(ds, COH / f"seed{c}/{ds}_test500_seed{c}.jsonl") for ds in DS]
    g = GoldV2(files)
    for (ds, qid), refs in g.refs.items():                     # variant B (alias_patch.py semantics)
        if ds == "2wiki" and qid in EXTRA:
            for a in EXTRA[qid]:
                if a not in refs:
                    refs.append(a)
    meta = {}
    for ds, f in files:
        for r in jl(f):
            qid = str(r.get("_id") or r.get("id"))
            if ds == "hotpotqa":
                qt = f"{r.get('type')}"
            elif ds == "2wiki":
                qt = f"{r.get('type')}"
            else:
                qt = f"{qid.split('__')[0][:4]}"                  # 2hop / 3hop / 4hop
            meta[(ds, qid)] = {"question": r["question"], "qtype": qt, "answer": str(r["answer"])}
    docs = {}
    for ds, f in files:
        for e in load_benchmark(ds, str(f), limit=None, seed=42, shuffle=False):
            for i, d in enumerate(e.context_docs):
                docs[f"{ds}:{e.example_id}:{i}"] = (str(d.source_doc_id), str(d.text))
    return g, meta, docs, files


ANS_RE = re.compile(r"Answer\s*:\s*(.+)", re.I | re.S)


def attempt_kind(raw):
    raw = str(raw or "")
    if not raw.strip():
        return "empty"
    m = ANS_RE.search(raw)
    if not m:
        return "no_answer_line"
    first = m.group(1).strip().splitlines()[0].strip() if m.group(1).strip() else ""
    return "not_found" if first.upper().strip(" .*`'\"").startswith("NOT_FOUND") else "answer"


SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def located(quote, gold_texts, thr=0.7):
    """Exploratory heuristic: a gold text item is 'quoted' if any of its sentences (>=4 tokens) has token recall
    >= thr in the reader's support quote. Returns (n_items, n_quoted)."""
    qt = set(_norm(quote).split())
    if not qt:
        return len(gold_texts), 0
    n = 0
    for _, t in gold_texts:
        ok = False
        for s in SENT_SPLIT.split(str(t)):
            st = set(_norm(s).split())
            if len(st) >= 4 and len(st & qt) / len(st) >= thr:
                ok = True; break
        n += ok
    return len(gold_texts), n


def l3(gold, k, reqs):
    prompt = rnorm(" ".join(q["prompt"] for q in reqs))
    sents = gold.sents[k]
    vis = sum(1 for _, s in sents if rnorm(s) and rnorm(s) in prompt)
    return bool(sents) and vis == len(sents)


def completion_depth(gold, k, e0, order):
    """Smallest d such that E0 + the first d passages of `order` cover every gold group (None if never)."""
    have = set(e0)
    groups = gold.groups[k]
    if all(g & have for g in groups):
        return 0
    for d, pid in enumerate(order, start=1):
        have.add(pid)
        if all(g & have for g in groups):
            return d
    return None


def main() -> int:
    checks, rows = [], []
    for c in COHORTS:
        gold, meta, docs, files = gold_for(c)
        run = R / f"AV2_AV3/cohort{c}"
        B = {(b["dataset"], b["example_id"]): b for b in jl(run / "backbone.jsonl")}
        RP = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
        Q = {q["request_id"]: q for q in jl(run / "requests.jsonl")}
        ET = {(r["dataset"], r["example_id"]): r for r in csv.DictReader(open(run / "scores/evidence_transitions.csv"))}
        FP = {(r["dataset"], r["example_id"]): r for r in jl(R / f"review_closure_v1/four_policy/cohort{c}/repair.jsonl")}
        CR = {e: {(r["dataset"], r["example_id"]): r for r in jl(R / f"common_reader_v1/c{c}_e{e}/rows.jsonl")} for e in (1, 2, 3)}
        trig = {k for k, b in B.items() if b["trigger"]}
        checks.append({"check": f"cohort {c}: repair rows == backbone triggers", "pass": set(RP) == trig, "detail": len(trig)})
        checks.append({"check": f"cohort {c}: four-policy triggers == AV2_AV3 triggers", "pass": set(FP) == trig, "detail": len(FP)})
        badsha = sum(1 for b in B.values() for p in b["pool"]
                     if hashlib.sha256(docs[p["pid"]][1].encode("utf-8")).hexdigest() != p["sha"])
        checks.append({"check": f"cohort {c}: rebuilt passage texts match recorded pool hashes", "pass": badsha == 0, "detail": badsha})
        for k in sorted(RP):
            b, r = B[k], RP[k]
            a, pm = r["arms"]["LER_MATCHED"], r["arms"]["POOL_MATCHED"]
            groups = gold.groups[k]
            e0, pool = b["e0"], [p["pid"] for p in b["pool"]]
            pidx = {pid: i for i, pid in enumerate(pool)}
            c0, cp = gold.cov_class(k, e0), gold.cov_class(k, pool)
            cls = "nogold" if c0 == "nogold" else ("A" if c0 == "full" else ("B" if cp == "full" else "C"))
            missing = [g for g in groups if not (g & set(e0))]
            ev = [x["pid"] for x in a["evidence"]]
            covered_after = gold.cov_class(k, ev) == "full"
            reqs = [Q[i] for i in a["cost"]["request_ids"]]
            visible = l3(gold, k, reqs)
            answered = not nf(a["answer"])
            em, f1 = gold.score(k, a["answer"])
            kinds = [attempt_kind(q.get("raw")) for q in reqs]
            # ranking detail
            ranking = a["ranking"]
            ler_order = [x["pid"] for x in ranking]
            link = {x["pid"]: bool(x["linked"]) for x in ranking}
            score = {x["pid"]: float(x["score"]) for x in ranking}
            cond_nolink = [x["pid"] for x in sorted(ranking, key=lambda x: (-float(x["score"]), pidx[x["pid"]]))]
            qonly = [x["pid"] for x in b["ranking"] if x["pid"] not in set(e0)]
            gold_pids = set().union(*groups) if groups else set()
            depth = {name: completion_depth(gold, k, e0, order) for name, order in
                     (("ler", ler_order), ("conditioned_nolink", cond_nolink), ("question_only", qonly))}
            uncovered = [g for g in missing if not (g & set(ev))]
            miss_detail = []
            for g in uncovered:
                pos = min((ler_order.index(p) + 1 for p in g if p in ler_order), default=None)
                best = ler_order[pos - 1] if pos else None
                miss_detail.append({"ler_rank": pos, "linked": link.get(best) if best else None,
                                    "cond_score": score.get(best) if best else None,
                                    "qonly_rank": min((qonly.index(p) + 1 for p in g if p in qonly), default=None),
                                    "linked_nongold_ranked_above": sum(1 for p in ler_order[: (pos or 1) - 1] if link[p] and p not in gold_pids)})
            added = a["added"]
            added_kind = ["gold" if p in gold_pids else ("nongold_linked" if link.get(p) else "nongold_unlinked") for p in added]
            # stage
            stage, sel_sub = None, None
            if not answered:
                if not visible:
                    if covered_after:
                        stage = "support_clipped"
                    elif len(missing) > K:
                        stage = "support_absent_budget"
                    else:
                        stage = "support_absent_selection"
                        if "gold" in added_kind and not any(x.startswith("nongold") for x in added_kind):
                            sel_sub = "slots_used_by_other_gold"
                        elif all(m["linked"] is False for m in miss_detail) and "nongold_linked" in added_kind:
                            sel_sub = "unlinked_gold_displaced_by_linked_passage"
                        elif all(m["linked"] is False for m in miss_detail):
                            sel_sub = "unlinked_gold_outscored_by_unlinked_passage"
                        else:
                            sel_sub = "linked_gold_outranked"
                else:
                    if a["reason"] == "model_abstained":
                        stage = "reader_abstained"
                    else:
                        att = 1 if a["notes"].get("recovered_by_retry") else 0
                        stage = "reader_malformed_output" if kinds[att] in ("no_answer_line", "empty") else "reader_answer_rejected"
            rej = a.get("rejected_answer") or ""
            rem, rf1 = gold.score(k, rej) if (rej and stage == "reader_answer_rejected") else (None, None)
            # P1 reachability of the gold answer in the repaired evidence
            ev_text = _norm(" ".join(f"{docs[p][0]} {docs[p][1]}" for p in ev))
            opts = question_options(meta[k]["question"])
            refs = gold.refs[k]
            reach = any((_norm(x) in {"yes", "no"}) or (bool(_norm(x)) and _norm(x) in ev_text)
                        or any(_norm(x) == _norm(o) for o in opts) for x in refs)
            pool_text = _norm(" ".join(f"{docs[p][0]} {docs[p][1]}" for p in pool))
            reach_pool = any((_norm(x) in {"yes", "no"}) or (bool(_norm(x)) and _norm(x) in pool_text)
                             or any(_norm(x) == _norm(o) for o in opts) for x in refs)
            prompt_n = _norm(" ".join(q["prompt"] for q in reqs))
            gold_in_prompt = any((_norm(x) in {"yes", "no"}) or (bool(_norm(x)) and _norm(x) in prompt_n)
                                 or any(_norm(x) == _norm(o) for o in opts) for x in refs)
            # exploratory: is every gold passage's title named in the question or in another gold passage?
            if len(groups) >= 2:
                qn = tnorm(meta[k]["question"])
                def named(g, others):
                    oth = " ".join(tnorm(docs[p][1]) for o in others for p in o)
                    return any(tnorm(docs[p][0]) and (tnorm(docs[p][0]) in qn or tnorm(docs[p][0]) in oth) for p in g)
                chain_explicit = all(named(g, [o for o in groups if o is not g]) for g in groups)
            else:
                chain_explicit = None
            n_items, n_loc = located(a.get("quote") or "", gold.sents[k])
            # counterfactuals from existing executions
            pm_ans = not nf(pm["answer"]); pm_em, _ = gold.score(k, pm["answer"])
            pm_vis = l3(gold, k, [Q[i] for i in pm["cost"]["request_ids"]])
            fp = {arm: (not nf(FP[k]["arms"][arm]["answer"]), gold.score(k, FP[k]["arms"][arm]["answer"])[0]) for arm in FP_ARMS}
            cr = {}
            for e in (1, 2, 3):
                row = CR[e][k]
                cr[e] = {"TOP4": row["steps"]["TOP4"]["answer"], "TOP6": row["steps"]["TOP6"]["answer"],
                         "TOP8": row["steps"]["TOP8"]["answer"], "LER": row["LER"]["answer"]}
            et = ET[k]
            rows.append({
                "cohort": c, "dataset": k[0], "example_id": k[1], "qtype": meta[k]["qtype"],
                "answer_type": (b.get("signature") or {}).get("answer_type"), "question": meta[k]["question"],
                "gold_answer": meta[k]["answer"], "n_refs": len(refs),
                "class": cls, "gold_groups": len(groups), "missing_from_E0": len(missing),
                "covered_after": covered_after, "visible": visible, "answered": answered, "em": em, "f1": round(f1, 4),
                "stage": stage, "selection_subtype": sel_sub, "reason": a["reason"],
                "recovered_by_retry": bool(a["notes"].get("recovered_by_retry")), "attempt_kinds": "|".join(kinds),
                "n_attempts": len(reqs), "done_reasons": "|".join(str(q.get("done_reason")) for q in reqs),
                "overflow_risk": any(q.get("context_overflow_risk") for q in reqs),
                "prompt_tokens": sum(q.get("prompt_eval_count") or 0 for q in reqs),
                "output_tokens": sum(q.get("eval_count") or 0 for q in reqs),
                "rejected_answer": rej, "rejected_em": rem, "rejected_f1": None if rf1 is None else round(rf1, 4),
                "gold_reachable_P1_evidence": reach, "gold_reachable_P1_pool": reach_pool,
                "gold_in_rendered_prompt": gold_in_prompt, "chain_explicit": chain_explicit,
                "quote_items": n_items, "quote_items_located": n_loc,
                "added_kind": "|".join(added_kind), "uncovered_missing": len(uncovered), "miss_detail": miss_detail,
                "depth_ler": depth["ler"], "depth_conditioned_nolink": depth["conditioned_nolink"], "depth_question_only": depth["question_only"],
                "pool_answered": pm_ans, "pool_em": pm_em, "pool_visible": pm_vis,
                **{f"fp_{arm}_answered": v[0] for arm, v in fp.items()}, **{f"fp_{arm}_em": v[1] for arm, v in fp.items()},
                **{f"cr_e{e}_{u}_answered": not nf(v) for e, d in cr.items() for u, v in d.items()},
                **{f"cr_e{e}_{u}_em": gold.score(k, v)[0] for e, d in cr.items() for u, v in d.items()},
                "et_class": et["class"], "et_visible": et["LER_MATCHED_support_rendered"] == "1",
                "et_cov_after": et["LER_MATCHED_cov_after"],
            })
    # ------------------------------------------------------------------ reconciliation
    U = [r for r in rows if not r["answered"]]
    A_ = lambda cls: [r for r in rows if r["class"] == cls]
    def add(name, got, want):
        checks.append({"check": name, "pass": got == want, "detail": {"got": got, "want": want}})
    add("triggers", len(rows), 1462)
    add("answered", sum(r["answered"] for r in rows), 658)
    add("unanswered", len(U), 804)
    add("benchmark-exact answers (variant B)", sum(r["answered"] and r["em"] == 1 for r in rows), 501)
    add("class A / B / other", (len(A_("A")), len(A_("B")), len(rows) - len(A_("A")) - len(A_("B"))), (406, 1056, 0))
    add("answered A / B", (sum(r["answered"] for r in A_("A")), sum(r["answered"] for r in A_("B"))), (143, 515))
    add("exact A / B", (sum(r["answered"] and r["em"] == 1 for r in A_("A")), sum(r["answered"] and r["em"] == 1 for r in A_("B"))), (86, 415))
    add("Class-B support completed by LER", sum(r["covered_after"] for r in A_("B")), 646)
    add("unanswered visible / not visible", (sum(r["visible"] for r in U), sum(not r["visible"] for r in U)), (400, 404))
    add("unanswered visible A / B", (sum(r["visible"] for r in U if r["class"] == "A"), sum(r["visible"] for r in U if r["class"] == "B")), (252, 148))
    add("class equals score_v2 evidence_transitions", sum(r["class"] != r["et_class"] for r in rows), 0)
    add("L3 visibility equals score_v2 evidence_transitions", sum(r["visible"] != r["et_visible"] for r in rows), 0)
    add("every unanswered question has exactly one stage", sum(r["stage"] in STAGES for r in U), len(U))
    add("whole-pool unanswered (supplement table)", sum(not r["pool_answered"] for r in rows), 715)
    # ------------------------------------------------------------------ outputs
    (OUT / "records").mkdir(parents=True, exist_ok=True); (OUT / "outputs").mkdir(parents=True, exist_ok=True)
    with open(OUT / "records/triggers_1462.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    flat = [{k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows]
    with open(OUT / "records/triggers_1462.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0])); w.writeheader(); w.writerows(flat)
    summ = summarize(rows, U)
    summ["checks"] = checks
    summ["inputs"] = {str(p.relative_to(ROOT)): sha_file(p) for p in sorted(
        [R / f"AV2_AV3/cohort{c}/{f}" for c in COHORTS for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl")]
        + [R / f"review_closure_v1/four_policy/cohort{c}/repair.jsonl" for c in COHORTS]
        + [R / f"common_reader_v1/c{c}_e{e}/rows.jsonl" for c in COHORTS for e in (1, 2, 3)]
        + [COH / f"seed{c}/{ds}_test500_seed{c}.jsonl" for c in COHORTS for ds in DS] + [ALIAS])}
    summ["script_sha256"] = sha_file(Path(__file__))
    (OUT / "outputs/SUMMARY.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
    fails = [x for x in checks if not x["pass"]]
    print(f"checks {len(checks) - len(fails)}/{len(checks)} pass")
    for x in fails:
        print("FAIL", x)
    return 1 if fails else 0


def pct(n, d):
    return round(100.0 * n / d, 1) if d else None


def summarize(rows, U):
    S = {}
    S["stage_overall"] = {s: sum(r["stage"] == s for r in U) for s in STAGES}
    for key in ("class", "dataset", "cohort"):
        S[f"stage_by_{key}"] = {v: {s: sum(r["stage"] == s for r in U if r[key] == v) for s in STAGES} | {"n": sum(r[key] == v for r in U)}
                                for v in sorted({r[key] for r in U})}
    S["stage_by_dataset_class"] = {f"{d}/{c}": {s: sum(r["stage"] == s for r in U if r["dataset"] == d and r["class"] == c) for s in STAGES}
                                   | {"n": sum(r["dataset"] == d and r["class"] == c for r in U)}
                                   for d in DS for c in ("A", "B")}
    S["triggers_by_dataset_class"] = {f"{d}/{c}": {"triggers": sum(r["dataset"] == d and r["class"] == c for r in rows),
                                                   "answered": sum(r["dataset"] == d and r["class"] == c and r["answered"] for r in rows)}
                                      for d in DS for c in ("A", "B")}
    sel = [r for r in U if r["stage"] == "support_absent_selection"]
    S["selection_subtypes"] = dict(Counter(r["selection_subtype"] for r in sel))
    md = [m for r in sel for m in r["miss_detail"]]
    S["selection_missed_gold_ler_rank"] = dict(sorted(Counter(m["ler_rank"] for m in md).items(), key=lambda x: (x[0] is None, x[0])))
    S["selection_missed_gold_linked"] = dict(Counter(str(m["linked"]) for m in md))
    S["selection_missing_from_E0"] = dict(Counter(r["missing_from_E0"] for r in sel))
    def depth_tab(rs, col):
        return dict(sorted(Counter("never" if r[col] is None else (str(r[col]) if r[col] <= 6 else ">6") for r in rs).items()))
    S["completion_depth_ler_unanswered_B_not_visible"] = depth_tab([r for r in U if r["class"] == "B" and not r["visible"]], "depth_ler")
    S["completion_depth_ler_by_stage"] = {s: depth_tab([r for r in U if r["stage"] == s], "depth_ler")
                                          for s in ("support_absent_budget", "support_absent_selection")}
    S["alt_rule_would_complete_at_k2"] = {s: {"question_only": sum(r["depth_question_only"] is not None and r["depth_question_only"] <= 2 for r in U if r["stage"] == s),
                                              "conditioned_nolink": sum(r["depth_conditioned_nolink"] is not None and r["depth_conditioned_nolink"] <= 2 for r in U if r["stage"] == s),
                                              "n": sum(r["stage"] == s for r in U)}
                                          for s in ("support_absent_budget", "support_absent_selection")}
    S["budget_missing_from_E0"] = dict(Counter(r["missing_from_E0"] for r in U if r["stage"] == "support_absent_budget"))
    rej = [r for r in U if r["stage"] == "reader_answer_rejected"]
    S["rejected_answers"] = {"n": len(rej), "exact": sum(r["rejected_em"] == 1 for r in rej),
                             "partial_f1_ge_0.5": sum((r["rejected_f1"] or 0) >= 0.5 and r["rejected_em"] != 1 for r in rej),
                             "f1_zero": sum((r["rejected_f1"] or 0) == 0 for r in rej)}
    S["attempt_kinds_unanswered"] = dict(Counter(r["attempt_kinds"] for r in U))
    S["done_reasons_unanswered"] = dict(Counter(r["done_reasons"] for r in U))
    S["overflow_risk_unanswered"] = sum(r["overflow_risk"] for r in U)
    S["p1_reachability"] = {s: {"n": sum(r["stage"] == s for r in U),
                                "gold_absent_from_evidence": sum(r["stage"] == s and not r["gold_reachable_P1_evidence"] for r in U),
                                "gold_absent_from_pool": sum(r["stage"] == s and not r["gold_reachable_P1_pool"] for r in U)} for s in STAGES}
    S["p1_reachability_answered"] = {"n": sum(r["answered"] for r in rows),
                                     "gold_absent_from_evidence": sum(r["answered"] and not r["gold_reachable_P1_evidence"] for r in rows)}
    def loc(r):
        if r["quote_items"] == 0: return "no_gold_text"
        if r["quote_items_located"] == r["quote_items"]: return "all_quoted"
        return "some_quoted" if r["quote_items_located"] else "none_quoted"
    S["quote_location_heuristic"] = {s: dict(Counter(loc(r) for r in U if r["stage"] == s)) for s in STAGES}
    qt = defaultdict(lambda: Counter())
    for r in rows:
        key = f"{r['dataset']}/{r['qtype']}"
        qt[key]["triggers"] += 1; qt[key]["unanswered"] += int(not r["answered"])
        if not r["answered"]:
            qt[key][r["stage"]] += 1
    S["by_question_type"] = {k: dict(v) for k, v in sorted(qt.items())}
    # counterfactual outcomes of the same 804 under existing executions
    cf = {}
    for s in STAGES + ("all",):
        rs = U if s == "all" else [r for r in U if r["stage"] == s]
        d = {"n": len(rs),
             "whole_pool_answered": sum(r["pool_answered"] for r in rs), "whole_pool_exact": sum(r["pool_answered"] and r["pool_em"] == 1 for r in rs),
             "fp_LER_k2_rerun_answered": sum(r["fp_LER_k2_answered"] for r in rs),
             "fp_any_arm_answered": sum(any(r[f"fp_{a}_answered"] for a in FP_ARMS) for r in rs),
             "fp_any_arm_exact": sum(any(r[f"fp_{a}_answered"] and r[f"fp_{a}_em"] == 1 for a in FP_ARMS) for r in rs),
             "cr_TOP8_answered_any_execution": sum(any(r[f"cr_e{e}_TOP8_answered"] for e in (1, 2, 3)) for r in rs),
             "cr_LER_answered_any_execution": sum(any(r[f"cr_e{e}_LER_answered"] for e in (1, 2, 3)) for r in rs),
             "cr_any_unit_answered_any_execution": sum(any(r[f"cr_e{e}_{u}_answered"] for e in (1, 2, 3) for u in ("TOP4", "TOP6", "TOP8", "LER")) for r in rs),
             "cr_any_unit_exact_any_execution": sum(any(r[f"cr_e{e}_{u}_answered"] and r[f"cr_e{e}_{u}_em"] == 1 for e in (1, 2, 3) for u in ("TOP4", "TOP6", "TOP8", "LER")) for r in rs)}
        d["never_answered_by_any_existing_execution"] = sum(
            not r["pool_answered"] and not any(r[f"fp_{a}_answered"] for a in FP_ARMS)
            and not any(r[f"cr_e{e}_{u}_answered"] for e in (1, 2, 3) for u in ("TOP4", "TOP6", "TOP8", "LER")) for r in rs)
        cf[s] = d
    S["counterfactual_existing_executions"] = cf
    S["unanswered_reader_outcome_when_support_not_visible"] = dict(Counter(r["reason"] for r in U if not r["visible"]))
    # visible-support triggers only: answered versus reader-stage unanswered (descriptive association)
    vis = {}
    for d in DS + ("all",):
        grp = {"answered": [r for r in rows if r["visible"] and r["answered"] and d in (r["dataset"], "all")],
               "unanswered": [r for r in rows if r["visible"] and not r["answered"] and d in (r["dataset"], "all")]}
        vis[d] = {}
        for g, rs in grp.items():
            ce = [r["chain_explicit"] for r in rs if r["chain_explicit"] is not None]
            vis[d][g] = {"n": len(rs), "gold_in_rendered_prompt": sum(r["gold_in_rendered_prompt"] for r in rs),
                         "multi_group": len(ce), "chain_explicit": sum(ce),
                         "mean_gold_groups": round(sum(r["gold_groups"] for r in rs) / len(rs), 3) if rs else None,
                         "mean_prompt_tokens_per_attempt": round(sum(r["prompt_tokens"] / r["n_attempts"] for r in rs) / len(rs), 1) if rs else None,
                         "class_A": sum(r["class"] == "A" for r in rs)}
    S["visible_support_answered_vs_unanswered"] = vis
    S["whole_pool_visible_for_evidence_stage"] = {s: {"n": sum(r["stage"] == s for r in U), "pool_visible": sum(r["stage"] == s and r["pool_visible"] for r in U),
                                                      "pool_visible_and_unanswered": sum(r["stage"] == s and r["pool_visible"] and not r["pool_answered"] for r in U)}
                                                  for s in ("support_absent_budget", "support_absent_selection", "support_clipped")}
    S["malformed_attempts"] = {"unanswered_with_any_no_answer_line_attempt": sum(any(x in ("no_answer_line", "empty") for x in r["attempt_kinds"].split("|")) for r in U),
                               "of_which_retry": sum(r["attempt_kinds"].split("|")[-1] in ("no_answer_line", "empty") and r["n_attempts"] == 2 for r in U)}
    S["four_policy_LER_k2_rerun_answered_of_804"] = sum(r["fp_LER_k2_answered"] for r in U)
    S["four_policy_LER_k2_rerun_unanswered_of_658"] = sum(r["answered"] and not r["fp_LER_k2_answered"] for r in rows)
    return S


if __name__ == "__main__":
    sys.exit(main())
