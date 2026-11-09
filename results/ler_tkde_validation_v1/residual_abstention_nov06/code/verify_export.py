#!/usr/bin/env python3
"""Pre-export verification of the residual-abstention analysis (saved records only, CPU only; no model is loaded).

Answers five audit questions (2026-11-09) and writes outputs/VERIFICATION.json; exit status 1 if any check fails.
  V1 input identity: the analysed files are the recorded executions behind 1,462 triggers / 658 / 804
  V2 stage rules: explicit, exhaustive, exclusive; budget infeasibility relative to E0; clip cases are real clips
  V3 the 389 missed passages: unit, timing (after repair), population, de-duplication
  V4 denominators of 387 / 384 / 116
  V5 reconciliation with the recorded reasons (744 model_abstained, 60 rejected_ungrounded); no cross-run record
     is missing, null or empty, so none can be counted as an abstention
Reads records/triggers_1462.jsonl (from analyze_residual.py) and re-derives every rule from the raw records.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/verify_export.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("analyze_residual", HERE / "analyze_residual.py")
ar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ar)
R, ROOT, OUT, COH, K, DS, COHORTS = ar.R, ar.ROOT, ar.OUT, ar.COH, ar.K, ar.DS, ar.COHORTS
CLIP = 1800
rows = [json.loads(l) for l in open(OUT / "records/triggers_1462.jsonl", encoding="utf-8")]
RK = {(r["cohort"], r["dataset"], r["example_id"]): r for r in rows}
U = [r for r in rows if not r["answered"]]
checks, facts = [], {}


def add(group, name, got, want):
    checks.append({"group": group, "check": name, "pass": got == want, "got": got, "want": want})


def text(p):
    return Path(p).read_text(encoding="utf-8", errors="replace")


def answer_kind(d):
    if d is None:
        return "record_missing"
    if "answer" not in d:
        return "answer_key_missing"
    v = d["answer"]
    if v is None:
        return "null"
    if not str(v).strip():
        return "empty"
    return "NOT_FOUND" if ar.nf(v) else "answer"


def invisible_texts(gold, k, ev, reqs, docs):
    """For every gold supporting text not visible in the logged prompts: where it is (rule for 'clip')."""
    prompt = ar.rnorm(" ".join(q["prompt"] for q in reqs))
    out = []
    for _, s in gold.sents[k]:
        rs = ar.rnorm(s)
        if not rs or rs in prompt:
            continue
        full = [p for p in ev if rs in ar.rnorm(docs[p][1])]
        disp = [p for p in ev if rs in ar.rnorm(docs[p][1][:CLIP])]
        out.append("beyond_clip" if full and not disp else ("in_display_not_in_prompt" if disp else "not_in_selected_passage"))
    return out


# ============================================================== V1 input identity
avail = json.load(open(R / "review_closure_v1/availability_manifest.json", encoding="utf-8"))
arun = {x["run"]: x for x in avail["runs"]}
alias_orig = [text(R / "alias_sensitivity_v1/originals_before.sha256"), text(R / "alias_sensitivity_v1/originals_after.sha256")]
fp_rec = text(R / "review_closure_v1/four_policy/analysis/raw_record_hashes.json")
cr_rec = [text(R / "common_reader_v1_alias_scoring/frozen_before.sha256"), text(R / "common_reader_v1_alias_scoring/frozen_after.sha256")]
classab_rec = text(R / "classAB_v2_oct26/INPUT_HASHES.sha256")
identity = []


def ident(path, role, recorded_in):
    h = ar.sha_file(path)
    identity.append({"path": str(Path(path).relative_to(ROOT)), "role": role, "sha256": h,
                     "bytes": Path(path).stat().st_size, "recorded_hash_matches": recorded_in})
    return h


for c in COHORTS:
    run = R / f"AV2_AV3/cohort{c}"
    man = json.load(open(run / "run_manifest.json", encoding="utf-8"))
    add("V1", f"cohort {c}: status.txt says COMPLETE", "STATUS=COMPLETE" in text(run / "status.txt"), True)
    add("V1", f"cohort {c}: model digest is the expected Gemma digest", man["model_digest"] == man["config"]["expected_digest"], True)
    for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl"):
        rec = arun[f"AV2_AV3/cohort{c}"]["raw_files"][f]["sha256"]
        where = ["review_closure_v1/availability_manifest.json (generated 2026-10-08)"]
        h = ar.sha_file(run / f)
        if f == "repair.jsonl":
            ok_alias = all(h in t for t in alias_orig)
            add("V1", f"cohort {c}: repair.jsonl hash listed in variant-B rescoring originals_before/after", ok_alias, True)
            where.append("alias_sensitivity_v1/originals_{before,after}.sha256" if ok_alias else "NOT in alias originals")
        add("V1", f"cohort {c}: {f} hash equals availability_manifest record", h == rec, True)
        ident(run / f, f"AV2_AV3 cohort {c} recovery-study execution ({f})", where if h == rec else ["MISMATCH"])
    for ds in DS:
        p = COH / f"seed{c}/{ds}_test500_seed{c}.jsonl"
        h = ar.sha_file(p)
        add("V1", f"cohort {c}: {ds} question file hash equals run_manifest input", h == man["inputs"][ds], True)
        ident(p, f"cohort {c} {ds} questions and gold annotations", [f"AV2_AV3/cohort{c}/run_manifest.json inputs"] if h == man["inputs"][ds] else ["MISMATCH"])
    rp = R / f"review_closure_v1/four_policy/cohort{c}/repair.jsonl"
    h = ar.sha_file(rp)
    add("V1", f"cohort {c}: four-policy repair.jsonl hash in raw_record_hashes.json", h in fp_rec, True)
    ident(rp, f"four-policy execution cohort {c} (overlay only)", ["review_closure_v1/four_policy/analysis/raw_record_hashes.json"] if h in fp_rec else ["NOT FOUND"])
    for e in (1, 2, 3):
        cp = R / f"common_reader_v1/c{c}_e{e}/rows.jsonl"
        h = ar.sha_file(cp)
        ok = all(h in t for t in cr_rec)
        add("V1", f"cohort {c} execution {e}: CR-v1 rows.jsonl hash in frozen_before/after", ok, True)
        ident(cp, f"CR-v1 cohort {c} execution {e} (overlay only)", ["common_reader_v1_alias_scoring/frozen_{before,after}.sha256"] if ok else ["NOT FOUND"])
    # counts versus the frozen per-cohort score file written by score_v2.py at run time
    sc = json.load(open(run / "scores/scores.json", encoding="utf-8"))
    mine = [r for r in rows if r["cohort"] == c]
    add("V1", f"cohort {c}: triggers equal scores.json", len(mine), sc["triggers"])
    add("V1", f"cohort {c}: LER_MATCHED reasons equal scores.json", dict(sorted(Counter(r["reason"] for r in mine).items())),
        dict(sorted(sc["trigger_conditional"]["LER_MATCHED"]["reasons"].items())))
    add("V1", f"cohort {c}: POOL_MATCHED admitted equals scores.json", sum(r["pool_answered"] for r in mine),
        sc["trigger_conditional"]["POOL_MATCHED"]["admitted"])
alias = ar.ALIAS
h = ar.sha_file(alias)
add("V1", "alias_refs.json hash recorded in classAB_v2_oct26/INPUT_HASHES.sha256", h in classab_rec, True)
ident(alias, "variant-B 2Wiki alias references", ["classAB_v2_oct26/INPUT_HASHES.sha256"] if h in classab_rec else ["NOT FOUND"])
man101 = json.load(open(R / "AV2_AV3/cohort101/run_manifest.json", encoding="utf-8"))
code = {"RECOVER_ANCHORED_CASCADE_V1/reader.py": man101["code"]["RECOVER_ANCHORED_CASCADE_V1/reader.py"],
        "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/v2_common.py": man101["code"]["RECOVER_ANCHORED_CASCADE_V1/tkde_validation/v2_common.py"]}
for rel, want in code.items():
    h = ar.sha_file(ROOT / rel)
    add("V1", f"{rel} hash equals the AV2_AV3 run_manifest code hash", h, want)
    ident(ROOT / rel, "code used by the run and imported by the analysis (_norm, question_options)" if "reader" in rel else
          "code used by the run (ler_query, linked, ler_select); documentation only", ["AV2_AV3 run_manifest code"] if h == want else ["MISMATCH"])
sv = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py"
h = ar.sha_file(sv)
add("V1", "score_v2.py hash recorded in classAB_v2_oct26/INPUT_HASHES.sha256", h in classab_rec, True)
ident(sv, "gold groups, L3 visibility, scoring (imported)", ["classAB_v2_oct26/INPUT_HASHES.sha256"] if h in classab_rec else ["NOT FOUND"])
for rel, role in (("cessa_phase1/evaluation/benchmark_loader.py", "passage-text reconstruction (imported); verified by output: every rebuilt passage matches its recorded pool hash"),
                  ("cessa_phase1/evaluation/metrics_answer.py", "project EM/F1 (imported via score_v2); verified by output: 501 exact reproduced")):
    ident(ROOT / rel, role, ["no run-time hash record; verified by output (see role)"])
prior = json.load(open(OUT / "outputs/SUMMARY.json", encoding="utf-8"))
add("V1", "SUMMARY.json input hashes equal the files analysed now",
    all(ar.sha_file(ROOT / p) == s for p, s in prior["inputs"].items()), True)
add("V1", "SUMMARY.json was written by the current analyze_residual.py", prior["script_sha256"], ar.sha_file(HERE / "analyze_residual.py"))
add("V1", "analyze_residual.py reproduction checks all pass", all(x["pass"] for x in prior["checks"]), True)

# ============================================================== V2-V5 per-trigger re-derivation from raw records
STAGE_OF = {}
v2 = Counter(); clip_texts = Counter(); pool_invis = Counter(); v3 = Counter(); cross = Counter(); v5_raw = Counter()
group_rank, case_rank, multi_member, any_member_linked = Counter(), Counter(), 0, 0
for c in COHORTS:
    gold, meta, docs, files = ar.gold_for(c)
    run = R / f"AV2_AV3/cohort{c}"
    B = {(b["dataset"], b["example_id"]): b for b in ar.jl(run / "backbone.jsonl")}
    RP = {(r["dataset"], r["example_id"]): r for r in ar.jl(run / "repair.jsonl")}
    Q = {q["request_id"]: q for q in ar.jl(run / "requests.jsonl")}
    FP = {(r["dataset"], r["example_id"]): r for r in ar.jl(R / f"review_closure_v1/four_policy/cohort{c}/repair.jsonl")}
    CR = {e: {(r["dataset"], r["example_id"]): r for r in ar.jl(R / f"common_reader_v1/c{c}_e{e}/rows.jsonl")} for e in (1, 2, 3)}
    for k, rp in RP.items():
        b, a, pm = B[k], rp["arms"]["LER_MATCHED"], rp["arms"]["POOL_MATCHED"]
        row = RK[(c,) + k]
        e0, pool = list(b["e0"]), [p["pid"] for p in b["pool"]]
        ev, added = [x["pid"] for x in a["evidence"]], list(a["added"])
        groups = gold.groups[k]
        v2["E0 has 4 passages"] += len(e0) == 4
        v2["E0 equals repair-row e0"] += e0 == list(rp["e0"])
        v2["repair evidence = E0 + added, in order"] += ev == e0 + added
        v2["added drawn from pool minus E0"] += set(added) <= set(pool) - set(e0)
        v2["added size = min(k, |pool| - |E0|)"] += len(added) == min(K, len(pool) - len(e0))
        v2["no passage in two gold groups"] += sum(len(g) for g in groups) == len(set().union(*groups)) if groups else 1
        v2["added = first k of the logged LER ranking"] += added == [x["pid"] for x in a["ranking"][:K]]
        v2["LER ranking = pool minus E0"] += sorted(x["pid"] for x in a["ranking"]) == sorted(set(pool) - set(e0))
        m0 = sum(1 for g in groups if not (g & set(e0)))                  # gold groups absent from E0
        unc = [g for g in groups if not (g & set(ev))]                     # gold groups absent after repair
        reqs = [Q[i] for i in a["cost"]["request_ids"]]
        vis = ar.l3(gold, k, reqs)
        answered = not ar.nf(a["answer"])
        # explicit rule (independent of analyze_residual.py)
        if answered:
            st = None
        elif not vis:
            st = "support_clipped" if not unc else ("support_absent_budget" if m0 > K else "support_absent_selection")
        elif a["reason"] == "model_abstained":
            st = "reader_abstained"
        else:
            final = reqs[1] if a["notes"].get("recovered_by_retry") else reqs[0]
            st = "reader_malformed_output" if ar.attempt_kind(final.get("raw")) in ("no_answer_line", "empty") else "reader_answer_rejected"
        STAGE_OF[(c,) + k] = st
        v2["stage equals analyze_residual stage"] += st == row["stage"]
        v2["m0 equals recorded missing_from_E0"] += m0 == row["missing_from_E0"]
        if not answered:
            v2["unanswered: m0 > k and support complete after repair (order conflict)"] += (m0 > K and not unc)
            v2["unanswered: visible but a gold group absent after repair"] += (vis and bool(unc))
            v2["unanswered: Class A and not visible but not clip"] += (row["class"] == "A" and not vis and st != "support_clipped")
            if st == "support_clipped":
                for t in invisible_texts(gold, k, ev, reqs, docs):
                    clip_texts[t] += 1
            if st in ("support_absent_budget", "support_absent_selection"):
                v2[f"{st}: m0 range ok"] += (m0 > K) if st == "support_absent_budget" else (1 <= m0 <= K)
            if st == "support_absent_selection":
                ranking = a["ranking"]
                order = [x["pid"] for x in ranking]
                link = {x["pid"]: bool(x["linked"]) for x in ranking}
                v3["cases"] += 1
                v3["groups absent from E0 (before repair)"] += m0
                v3["of which supplied by the two additions"] += m0 - len(unc)
                v3["groups still absent after repair"] += len(unc)
                v3[f"cases with {len(unc)} group(s) absent after repair"] += 1
                ranks = []
                for g in unc:
                    mem = [p for p in g if p in order]
                    multi_member += len(g) > 1
                    any_member_linked += any(link[p] for p in mem)
                    rk_ = min(order.index(p) + 1 for p in mem)
                    ranks.append(rk_)
                    group_rank["3" if rk_ == 3 else ("4-6" if rk_ <= 6 else ">=7") if rk_ >= 3 else "<=2 (impossible)"] += 1
                case_rank["3" if min(ranks) == 3 else ("4-6" if min(ranks) <= 6 else ">=7")] += 1
            if st in ("support_absent_budget", "support_absent_selection") and not ar.l3(gold, k, [Q[i] for i in pm["cost"]["request_ids"]]):
                pev = [x["pid"] for x in pm["evidence"]]
                for t in invisible_texts(gold, k, pev, [Q[i] for i in pm["cost"]["request_ids"]], docs):
                    pool_invis[t] += 1
            # V5: recorded reason versus final attempt
            kinds = row["attempt_kinds"]
            fin = kinds.split("|")[1] if a["notes"].get("recovered_by_retry") else kinds.split("|")[-1 if a["reason"] == "model_abstained" else 0]
            v5_raw[(a["reason"], "visible" if vis else "not_visible", fin)] += 1
            v5_raw[("stage x reason", st, a["reason"], fin)] += 1
            if a["reason"] == "rejected_ungrounded" and fin == "no_answer_line":
                raw = (reqs[1] if a["notes"].get("recovered_by_retry") else reqs[0]).get("raw")
                v5_raw[("rejected no-answer-line output is exactly 'Support:'", str(raw).strip() == "Support:")] += 1
        # cross-run coverage on all 1,462 triggers (a missing record must never be read as an abstention)
        slots = {"POOL_MATCHED": pm}
        for arm in ar.FP_ARMS:
            slots[f"four_policy/{arm}"] = FP[k]["arms"].get(arm) if k in FP else None
        for e in (1, 2, 3):
            crow = CR[e].get(k)
            for u in ("TOP4", "TOP6", "TOP8"):
                slots[f"CR-v1 e{e}/{u}"] = None if crow is None else crow["steps"].get(u)
            slots[f"CR-v1 e{e}/LER"] = None if crow is None else crow["LER"]
            if crow:
                for u in ("TOP4", "TOP6", "TOP8", "LER_REPAIR"):
                    s = crow["steps"].get(u)
                    cross["CR-v1 step error flags"] += bool(s and (s.get("cost") or {}).get("any_error"))
        for name, d in slots.items():
            kk = answer_kind(d)
            cross[f"{'unanswered' if not answered else 'answered'}::{kk}"] += 1
        cross["slots per trigger"] = len(slots)
N, NU = len(rows), len(U)
for name in ("E0 has 4 passages", "E0 equals repair-row e0", "repair evidence = E0 + added, in order", "added drawn from pool minus E0",
             "added size = min(k, |pool| - |E0|)", "no passage in two gold groups",
             "added = first k of the logged LER ranking", "LER ranking = pool minus E0", "stage equals analyze_residual stage", "m0 equals recorded missing_from_E0"):
    add("V2", f"{name} (all triggers)", v2[name], N)
for name in ("unanswered: m0 > k and support complete after repair (order conflict)", "unanswered: visible but a gold group absent after repair",
             "unanswered: Class A and not visible but not clip"):
    add("V2", name, v2[name], 0)
add("V2", "budget cases all have m0 > k", v2["support_absent_budget: m0 range ok"], 58)
add("V2", "selection cases all have 1 <= m0 <= k", v2["support_absent_selection: m0 range ok"], 329)
add("V2", "stage counts (budget, selection, clip, abstained, rejected, malformed)",
    [sum(v == s for v in STAGE_OF.values()) for s in ar.STAGES], [58, 329, 17, 372, 10, 18])
add("V2", "every invisible gold text in the 17 clip cases lies in a selected passage, beyond its first 1,800 characters",
    dict(clip_texts), {"beyond_clip": sum(clip_texts.values())})
facts["V2_clip_invisible_texts"] = dict(clip_texts)

add("V3", "selection-miss cases", v3["cases"], 329)
add("V3", "missed passages = gold groups still absent after repair", v3["groups still absent after repair"], 389)
add("V3", "group-level rank distribution (3 / 4-6 / >=7)", [group_rank["3"], group_rank["4-6"], group_rank[">=7"]], [68, 126, 195])
facts["V3"] = {"groups_absent_from_E0_before_repair": v3["groups absent from E0 (before repair)"],
               "supplied_by_the_two_additions": v3["of which supplied by the two additions"],
               "still_absent_after_repair": v3["groups still absent after repair"],
               "cases_by_groups_absent_after_repair": {k_.split()[2]: v for k_, v in v3.items() if k_.startswith("cases with")},
               "missed_groups_with_more_than_one_member_passage": multi_member,
               "missed_groups_with_any_member_linked": any_member_linked,
               "missed_group_best_LER_rank": dict(group_rank), "case_best_missed_LER_rank": dict(case_rank)}

s387 = [r for r in U if r["stage"] in ("support_absent_budget", "support_absent_selection")]
add("V4", "387 = budget + selection cases", len(s387), 387)
add("V4", "384 of 387 have complete visible support in the POOL_MATCHED prompts", sum(r["pool_visible"] for r in s387), 384)
add("V4", "116 of 387 receive an admitted POOL_MATCHED answer", sum(r["pool_answered"] for r in s387), 116)
facts["V4"] = {"n": len(s387), "pool_visible": sum(r["pool_visible"] for r in s387),
               "pool_answered": sum(r["pool_answered"] for r in s387),
               "pool_answered_and_visible": sum(r["pool_answered"] and r["pool_visible"] for r in s387),
               "pool_answered_exact": sum(r["pool_answered"] and r["pool_em"] == 1 for r in s387),
               "by_stage": {s: {"n": sum(r["stage"] == s for r in s387), "pool_visible": sum(r["pool_visible"] for r in s387 if r["stage"] == s),
                                "pool_answered": sum(r["pool_answered"] for r in s387 if r["stage"] == s),
                                "pool_exact": sum(r["pool_answered"] and r["pool_em"] == 1 for r in s387 if r["stage"] == s)}
                            for s in ("support_absent_selection", "support_absent_budget")},
               "pool_not_visible_reasons": dict(pool_invis)}

add("V5", "recorded reasons of the 804", dict(sorted(Counter(r["reason"] for r in U).items())), {"model_abstained": 744, "rejected_ungrounded": 60})
add("V5", "model_abstained <=> NOT_FOUND on both attempts", sum(r["reason"] == "model_abstained" and r["attempt_kinds"] == "not_found|not_found" for r in U), 744)
add("V5", "reader_abstained = visible model_abstained", sum(r["stage"] == "reader_abstained" for r in U), sum(r["visible"] and r["reason"] == "model_abstained" for r in U))
add("V5", "reader_answer_rejected + reader_malformed_output = visible rejected_ungrounded",
    sum(r["stage"] in ("reader_answer_rejected", "reader_malformed_output") for r in U), sum(r["visible"] and r["reason"] == "rejected_ungrounded" for r in U))
add("V5", "all 49 no-answer-line rejections are the bare output 'Support:'", v5_raw[("rejected no-answer-line output is exactly 'Support:'", True)], 49)
add("V5", "no missing / null / empty cross-run answer field (17 slots x 1,462 triggers)",
    sum(n for k_, n in cross.items() if "::" in k_ and k_.split("::")[1] not in ("NOT_FOUND", "answer")), 0)
add("V5", "no CR-v1 step error flag", cross["CR-v1 step error flags"], 0)
facts["V5_reason_x_visibility_x_final_attempt"] = {f"{a}|{b}|{c_}": n for (a, b, c_), n in
                                                   ((key, n) for key, n in v5_raw.items() if len(key) == 3)}
facts["V5_stage_x_reason_x_final_attempt"] = {f"{s}|{rsn}|{fin}": n for (tag, s, rsn, fin), n in
                                              ((key, n) for key, n in v5_raw.items() if len(key) == 4)}
facts["V5_cross_run_slots"] = {k_: n for k_, n in cross.items()}
facts["identity"] = identity

fails = [x for x in checks if not x["pass"]]
(OUT / "outputs/VERIFICATION.json").write_text(json.dumps({"checks": checks, "facts": facts,
                                                           "verify_script_sha256": ar.sha_file(Path(__file__))}, indent=1, ensure_ascii=False))
print(f"verification {len(checks) - len(fails)}/{len(checks)} pass")
for x in fails:
    print("FAIL", x)
sys.exit(1 if fails else 0)
