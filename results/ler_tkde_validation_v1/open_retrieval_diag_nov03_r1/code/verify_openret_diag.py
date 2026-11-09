"""CPU-only verification of the open-retrieval diagnostic (open_retrieval_diag_nov03), revision r1.

No retrieval, no encoder, no cross-encoder, no reader, no GPU. Everything below is computed from saved records:
  AV4/P20 and AV4/P50   backbone.jsonl, repair.jsonl, requests.jsonl, corpus_<ds>.jsonl, pid_map_<ds>.json,
                        run_manifest.json, status.txt, scores/scores.json
  seed-101 cohorts      reports/recover_untouched_test_v1/cohorts/seed101/<ds>_test500_seed101.jsonl
  diagnostic output     open_retrieval_diag_nov03/outputs/conditioned_retrieval.json (aggregate counts only)
  closed-pool records   AV2_AV3/cohort10{1,2,3}/scores/evidence_transitions.csv, AV6/post_queue/visibility_by_outcome.json
The diagnostic itself saved no per-question records for its expanded conditions; nothing here reconstructs its
cross-encoder selections. The only recomputation is arithmetic on saved retrieval scores (fusion), validated first
against the recorded pools.
Run:  CUDA_VISIBLE_DEVICES= /home/jovyan/anaconda3/envs/care/bin/python -I code/verify_openret_diag.py
Writes records/ and outputs/ next to code/."""
from __future__ import annotations
import ast, csv, hashlib, inspect, itertools, json, sys
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace as NS

HERE = Path(__file__).resolve().parent; RV = HERE.parent; V = RV.parent; ROOT = V.parents[1]
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"; AV4 = V / "AV4"; DIAG = V / "open_retrieval_diag_nov03"
sys.path[:0] = [str(ROOT), str(TV), str(TV.parent)]
DS, BUDGETS, RS, K, M, CLIP, ALPHA = ("hotpotqa", "2wiki", "musique"), (20, 50), (10, 20), 2, 4, 1800, 0.5
CONDS = [f"{s}+{r}" for r in RS for s in ("cond", "qonly")]
MATCHING_RULE = ("score_v2.GoldV2 groups mapped to corpus ids by AV4 pid_map: MuSiQue, one group per paragraph with "
                 "is_supporting=true; HotpotQA/2Wiki, one group per supporting-fact title holding every question-local "
                 "paragraph with that title. Local ids <ds>:<qid>:<i> map to cpid = <ds>:c:sha256(title NUL text)[:16]. "
                 "A group is matched when any of its cpids is in the evidence set; complete = every group matched.")


def sha(p) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jl(p) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def cohort(ds): return ROOT / f"reports/recover_untouched_test_v1/cohorts/seed101/{ds}_test500_seed101.jsonl"
def complete(groups, ids) -> bool: return all(g & ids for g in groups)


def min_additions(missing: list[set]) -> int:
    """Smallest number of passages that match every missing group (exact; groups are small)."""
    if not missing: return 0
    uni = sorted(set().union(*missing))
    for s in range(1, len(missing) + 1):
        if any(all(g & set(c) for g in missing) for c in itertools.combinations(uni, s)): return s
    return len(missing)


def taint_check(src: str) -> dict:
    """Name-level, flow-insensitive taint analysis of the diagnostic's main(): names derived from gold must not
    reach any retrieval or selection call. Conservative (over-approximates the tainted set)."""
    tree = ast.parse(src); main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    names = lambda n: {x.id for x in ast.walk(n) if isinstance(x, ast.Name)} if n is not None else set()

    def tnames(t):   # names BOUND by a target: x[i] = v and x.a = v bind (modify) x only, not the index i
        if isinstance(t, ast.Name): return {t.id}
        if isinstance(t, (ast.Tuple, ast.List)): return set().union(*[tnames(e) for e in t.elts])
        if isinstance(t, ast.Starred): return tnames(t.value)
        if isinstance(t, (ast.Subscript, ast.Attribute)): return tnames(t.value)
        return set()
    flows = []
    for n in ast.walk(main):
        if isinstance(n, ast.Assign): flows.append((set().union(*[tnames(t) for t in n.targets]), names(n.value)))
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign)): flows.append((tnames(n.target), names(n.value)))
        elif isinstance(n, (ast.For, ast.comprehension)): flows.append((tnames(n.target), names(n.iter)))
    tainted = {"gold", "GoldV2"}; changed = True
    while changed:
        changed = False
        for tg, val in flows:
            if val & tainted and not tg <= tainted: tainted |= tg; changed = True
    sinks = {"retrieve", "ler_select", "ler_query", "fuse", "search", "build_corpus", "load_benchmark", "Passage", "BM25Retriever",
             "HFDenseRetriever", "ManualCrossEncoderReranker"}
    hits = []
    for n in ast.walk(main):
        if isinstance(n, ast.Call):
            fn = n.func.id if isinstance(n.func, ast.Name) else (n.func.attr if isinstance(n.func, ast.Attribute) else "")
            if fn in sinks:
                used = set().union(*[names(a) for a in n.args], *[names(k.value) for k in n.keywords]) if (n.args or n.keywords) else set()
                if used & tainted: hits.append({"call": fn, "line": n.lineno, "tainted_args": sorted(used & tainted)})
    return {"tainted_names": sorted(tainted), "sink_calls_with_tainted_args": hits}


def main() -> int:
    from opendomain_v2_runner import fuse
    import opendomain_v2_runner as odr, v2_common as v2c
    from v2_common import is_nf, linked, rnorm, visible_text
    from score_v2 import GoldV2
    checks = {}
    def check(name, ok, **detail): checks[name] = {"pass": bool(ok), **detail}

    # ------------------------------------------------------------------ inputs
    gold = GoldV2([(ds, cohort(ds)) for ds in DS])
    corpus, pmap = {}, {}
    for ds in DS:
        check(f"corpus_identical_P20_P50_{ds}", sha(AV4 / f"P20/corpus_{ds}.jsonl") == sha(AV4 / f"P50/corpus_{ds}.jsonl"))
        check(f"pid_map_identical_P20_P50_{ds}", sha(AV4 / f"P20/pid_map_{ds}.json") == sha(AV4 / f"P50/pid_map_{ds}.json"))
        corpus[ds] = {r["cpid"]: r for r in jl(AV4 / f"P20/corpus_{ds}.jsonl")}
        pmap[ds] = json.loads((AV4 / f"P20/pid_map_{ds}.json").read_text())
    B, R, Q, MAN = {}, {}, {}, {}
    for P in BUDGETS:
        run = AV4 / f"P{P}"
        B[P] = {(r["dataset"], r["example_id"]): r for r in jl(run / "backbone.jsonl")}
        R[P] = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
        Q[P] = {r["request_id"]: r for r in jl(run / "requests.jsonl") if r.get("role") == "LER_MATCHED"}
        MAN[P] = json.loads((run / "run_manifest.json").read_text()); st = (run / "status.txt").read_text()
        check(f"P{P}_run_complete_and_gold_unused", "STATUS=COMPLETE" in st and "GOLD_USED=NONE" in st and MAN[P]["gold_use"] == "none")
        for rel, h in MAN[P]["code"].items():
            check(f"P{P}_code_hash_unchanged:{rel}", sha(ROOT / rel) == h)
        for ds, h in MAN[P]["inputs"].items(): check(f"P{P}_cohort_hash:{ds}", sha(cohort(ds)) == h)
    diag = json.loads((DIAG / "outputs/conditioned_retrieval.json").read_text()); cells = diag["cells"]

    def cgroups(key):
        ds, qid = key; m = pmap[ds][qid]
        return [{m[int(p.rsplit(":", 1)[1])] for p in grp} for grp in gold.groups[key]], [sorted(grp) for grp in gold.groups[key]]

    # ------------------------------------------------------------------ original selection: per-question records + replay of the rule
    fails = {P: Counter() for P in BUDGETS}; rows = []; recomputed = defaultdict(Counter); multi_group_pids = 0
    for P in BUDGETS:
        f = fails[P]
        for key, b in B[P].items():
            ds, qid = key
            fz = fuse([tuple(x) for x in b["sparse"]], [tuple(x) for x in b["dense"]], P, ALPHA)
            f["fusion_recomputed_from_saved_scores"] += [tuple(x) for x in fz] != [(x["cpid"], x["fused"], x["sn"], x["dn"]) for x in b["fused"]]
            pool_ids = [p["pid"] for p in b["pool"]]
            f["pool_equals_fused_order"] += pool_ids != [x["cpid"] for x in b["fused"]] or [p["pool_index"] for p in b["pool"]] != list(range(len(pool_ids)))
            f["pool_size_equals_P"] += len(pool_ids) != P
            rk = b["ranking"]; f["backbone_ce_covers_pool"] += sorted(x["pid"] for x in rk) != sorted(pool_ids)
            pidx = {c: i for i, c in enumerate(pool_ids)}
            f["backbone_ce_order_rule"] += [x["pid"] for x in rk] != [x["pid"] for x in sorted(rk, key=lambda x: (-x["score"], pidx[x["pid"]]))]
            f["e0_is_top4_backbone_ce"] += b["e0"] != [x["pid"] for x in rk[:M]]
            f["trigger_is_backbone_abstention"] += b["trigger"] != is_nf(b["answer"])
            if not b["trigger"]:
                f["repair_row_for_non_trigger"] += key in R[P]; continue
            f["trigger_without_repair_row"] += key not in R[P]
            if key not in R[P]: continue
            arm = R[P][key]["arms"]["LER_MATCHED"]; e0 = b["e0"]; e0s, pools = set(e0), set(pool_ids)
            gs, local = cgroups(key)
            if not gs: f["trigger_without_gold_groups"] += 1
            cnt = Counter(c for g in gs for c in g); multi_group_pids += sum(1 for v in cnt.values() if v > 1)
            cls = "nogold" if not gs else ("A" if complete(gs, e0s) else ("B" if complete(gs, pools) else "C"))
            # selection rule replayed from the saved conditioned cross-encoder scores (no re-scoring)
            f["repair_e0_equals_backbone_e0"] += R[P][key]["e0"] != e0
            cand = [c for c in pool_ids if c not in e0s]; lr = arm["ranking"]
            f["ler_candidates_equal_pool_minus_e0"] += sorted(x["pid"] for x in lr) != sorted(cand)
            P_ = lambda c: NS(pid=c, title=corpus[ds][c]["title"], text=corpus[ds][c]["text"])
            f["linked_flag_recomputed"] += any(linked([P_(c) for c in e0], P_(x["pid"])) != x["linked"] for x in lr)
            order = sorted(lr, key=lambda x: (0 if x["linked"] else 1, -x["score"], pidx[x["pid"]]))
            f["ler_ranking_order_rule"] += [x["pid"] for x in order] != [x["pid"] for x in lr]
            added = arm["added"]; f["added_equals_top2_by_rule"] += added != [x["pid"] for x in order[:K]]
            ev = [x["pid"] for x in arm["evidence"]]; f["evidence_equals_e0_plus_added"] += ev != e0 + added
            f["added_within_pool_outside_e0"] += not set(added) <= pools - e0s
            f["repair_retrieval_calls_zero"] += arm["cost"]["retrieval_calls"] != 0
            f["ce_pairs_equal_P_minus_4"] += arm["ce_pairs"] != P - M
            # outcome and visibility
            final = e0s | set(added); missing = [g for g in gs if not g & e0s]
            ans = arm["answer"]; answered = not is_nf(ans); em, f1 = gold.score(key, ans)
            reqs = [Q[P][i] for i in arm["cost"]["request_ids"] if i in Q[P]]
            f["request_logs_found"] += len(reqs) != len(arm["cost"]["request_ids"])
            prompt = rnorm(" ".join(q["prompt"] for q in reqs)); sents = gold.sents[key]
            text_visible = bool(sents) and all(rnorm(s) and rnorm(s) in prompt for _, s in sents)
            members = sorted(set().union(*gs)) if gs else []
            gvis = rnorm(visible_text([P_(c) for c in members], CLIP, None))
            display_feasible = bool(sents) and all(rnorm(s) and rnorm(s) in gvis for _, s in sents)
            clip_risk = any(len(corpus[ds][c]["text"]) > CLIP for c in members)
            multi_member = any(len(g) > 1 for g in gs)
            rows.append({
                "dataset": ds, "question_id": qid, "P": P, "R": 0, "strategy": "original_LER", "evidence_class": cls,
                "gold_groups_local": local, "gold_groups_cpid": [sorted(g) for g in gs], "matching_rule": "see MATCHING_RULE in metadata",
                "retrieval_sparse_topP": b["sparse"], "retrieval_dense_topP": b["dense"],
                "pool_ids": pool_ids, "pool_fused": [[x["cpid"], x["fused"], x["sn"], x["dn"]] for x in b["fused"]],
                "backbone_ce_ranking": [[x["pid"], x["score"]] for x in rk], "e0_ids": e0,
                "ler_query_ce_ranking": [[x["pid"], x["score"], x["linked"]] for x in lr],
                "retrieved_before_dedup": None, "retrieved_after_dedup": None, "novel_candidates_added": 0,
                "added_ids": added, "augmented_ids": e0 + added,
                "e0_complete": complete(gs, e0s), "pool_complete": complete(gs, pools), "expanded_pool_complete": None,
                "final_complete": complete(gs, final), "groups_missing_from_e0": len(missing),
                "min_additions_needed": min_additions(missing), "budget_feasible_k2": min_additions(missing) <= K,
                "ler_answer": ans, "answered": answered, "em_project": em, "f1_project": f1,
                "support_text_visible_in_prompt": text_visible, "support_display_feasible": display_feasible,
                "gold_passage_longer_than_clip": clip_risk, "gold_group_with_several_passages": multi_member})
            for cell in (f"P{P}|{cls}|{ds}", f"P{P}|{cls}|all", f"P{P}|all|all"):
                c = recomputed[cell]; c["n"] += 1; c["pool"] += complete(gs, final); c["answered"] += answered; c["exact"] += em == 1
                c["infeasible_k2"] += min_additions(missing) > K; c["text_visible"] += text_visible
                c["visible_exact"] += text_visible and em == 1; c["visible_answered"] += text_visible and answered
                c["implication_risk"] += clip_risk or multi_member or not display_feasible
                c["display_infeasible"] += not display_feasible
                c["final_complete_not_visible"] += complete(gs, final) and not text_visible
                c["visible_not_final_complete"] += text_visible and not complete(gs, final)
                c["proxy_violation"] += complete(gs, final) and display_feasible and not multi_member and not text_visible
        for name, v in f.items(): check(f"P{P}_{name}", v == 0, failures=v)
        check(f"P{P}_trigger_count", sum(b["trigger"] for b in B[P].values()) == len(R[P]), triggers=len(R[P]))
    check("no_passage_matches_two_groups_of_one_question", multi_group_pids == 0, count=multi_group_pids)

    # recomputed cells versus the diagnostic's saved cells (n and original-selection completion)
    mism = [c for c in cells if (recomputed[c]["n"], recomputed[c]["pool"]) != (cells[c]["n"], cells[c]["pool"])]
    check("diag_cells_n_and_original_completion_recomputed", not mism, mismatches=mism, cells=len(cells))
    sc = {P: json.loads((AV4 / f"P{P}/scores/scores.json").read_text()) for P in BUDGETS}
    for P in BUDGETS:
        ob = {c: {k: recomputed[f"P{P}|{c}|all"][k] for k in ("n", "answered", "exact")} for c in "ABC"}
        check(f"P{P}_outcome_by_class_matches_scores_json", ob == sc[P]["outcome_by_class"], recomputed=ob)
    check("diag_replay_count_recorded", diag["checks"] == {"recorded_added_reproduced": 1418, "triggers": 1418},
          recorded=diag["checks"], note="GPU re-scoring match as logged by the diagnostic; not re-runnable on CPU")
    check("triggers_total_1418", len(R[20]) + len(R[50]) == 1418, P20=len(R[20]), P50=len(R[50]))

    # internal consistency of the diagnostic's aggregate cells
    bad = []
    for P in BUDGETS:
        for fld in cells[f"P{P}|all|all"]:
            if sum(cells[f"P{P}|{c}|all"][fld] for c in "ABC") != cells[f"P{P}|all|all"][fld]: bad.append((P, "classes", fld))
            for c in "ABC":
                if sum(cells.get(f"P{P}|{c}|{d}", {}).get(fld, 0) for d in DS) != cells[f"P{P}|{c}|all"][fld]: bad.append((P, c, fld))
            for c in "ABC":
                for d in DS + ("all",):
                    x = cells.get(f"P{P}|{c}|{d}")
                    if x and fld in CONDS and x[fld] > x[f"{fld}_reach"]: bad.append((P, c, d, fld, "complete>reach"))
    check("diag_cells_internally_consistent", not bad, problems=bad)

    # ------------------------------------------------------------------ P20/P50 populations and retrieval determinism
    t20 = {k for k, b in B[20].items() if b["trigger"]}; t50 = {k for k, b in B[50].items() if b["trigger"]}
    both = t20 & t50
    cls_of = {(r["P"], r["dataset"], r["question_id"]): r["evidence_class"] for r in rows}
    e0_same = sum(B[20][k]["e0"] == B[50][k]["e0"] for k in both)
    pop = {"P20_triggers": len(t20), "P50_triggers": len(t50), "trigger_rows_total": len(t20) + len(t50),
           "distinct_questions": len(t20 | t50), "triggered_at_both": len(both), "only_P20": len(t20 - t50), "only_P50": len(t50 - t20),
           "both_same_e0": e0_same, "both_class_transition": dict(sorted(Counter(f"{cls_of[(20, *k)]}->{cls_of[(50, *k)]}" for k in both).items()))}
    det = Counter(); qrec = []; maxdiff = {"sparse": 0.0, "dense": 0.0}
    for key, b20 in B[20].items():
        b50 = B[50][key]
        for side in ("sparse", "dense"):
            a, z = b20[side], b50[side][:20]
            det[f"{side}_top20_ids_equal_across_runs"] += [c for c, _ in a] == [c for c, _ in z]
            if [c for c, _ in a] == [c for c, _ in z]: maxdiff[side] = max(maxdiff[side], max(abs(x[1] - y[1]) for x, y in zip(a, z)))
        f20 = fuse([tuple(x) for x in b50["sparse"][:20]], [tuple(x) for x in b50["dense"][:20]], 20, ALPHA)
        det["pool20_from_P50_lists_equals_recorded_P20_pool"] += [c for c, *_ in f20] == [p["pid"] for p in b20["pool"]]
        p50 = [p["pid"] for p in b50["pool"]]; p20 = [p["pid"] for p in b20["pool"]]
        det["P50_pool_first20_equals_P20_pool_in_order"] += p50[:20] == p20
        det["P50_pool_first20_same_set_as_P20_pool"] += set(p50[:20]) == set(p20)
        det["P20_pool_subset_of_P50_pool"] += set(p20) <= set(p50)
        det["questions"] += 1
    check("retrieval_lists_identical_across_P20_P50_executions",
          det["sparse_top20_ids_equal_across_runs"] == det["dense_top20_ids_equal_across_runs"] == det["questions"], **dict(det), max_abs_score_diff=maxdiff)
    check("fusion_from_saved_P50_lists_reproduces_every_P20_pool", det["pool20_from_P50_lists_equals_recorded_P20_pool"] == det["questions"])

    # ------------------------------------------------------------------ question-only control at P = 20 (fusion of saved top-50 lists)
    qagg = defaultdict(Counter)
    rowmap = {(r["P"], r["dataset"], r["question_id"]): r for r in rows}
    for key in sorted(t20):
        b20, b50, r0 = B[20][key], B[50][key], rowmap[(20, *key)]
        gs = [set(g) for g in r0["gold_groups_cpid"]]; pool = r0["pool_ids"]; e0s = set(r0["e0_ids"])
        base = {c: (f_["fused"], f_["sn"], f_["dn"]) for f_ in b20["fused"] for c in [f_["cpid"]]}
        for Rr in RS:
            n = 20 + Rr
            qo = fuse([tuple(x) for x in b50["sparse"][:n]], [tuple(x) for x in b50["dense"][:n]], n, ALPHA)
            ids = [c for c, *_ in qo]; novel = [c for c in ids if c not in set(pool)]; dropped = [c for c in pool if c not in set(ids)]
            shared = [c for c in pool if c in set(ids)]
            new_scores = {c: (fu, s, d) for c, fu, s, d in qo}
            rec = {"dataset": key[0], "question_id": key[1], "P": 20, "R": Rr, "strategy": "question_only_pool_P_plus_R",
                   "evidence_class_original": r0["evidence_class"], "source": "fusion recomputed from saved P50 sparse/dense top-50 lists",
                   "candidate_ids": ids, "candidate_fused": [[c, fu, s, d] for c, fu, s, d in qo],
                   "novel_vs_original_pool": novel, "n_novel": len(novel), "original_pool_members_dropped": dropped,
                   "n_dropped": len(dropped), "e0_members_in_candidates": sum(c in set(ids) for c in e0s),
                   "first20_equal_original_pool_order": ids[:20] == pool, "first20_same_set_as_original_pool": set(ids[:20]) == set(pool),
                   "max_abs_fused_change_on_shared": max((abs(new_scores[c][0] - base[c][0]) for c in shared), default=0.0),
                   "ce_candidates_after_e0_exclusion": len([c for c in ids if c not in e0s]),
                   "expanded_pool_complete": complete(gs, set(ids)), "final_selection": None, "final_complete": None}
            qrec.append(rec)
            for cell in (f"P20|{r0['evidence_class']}|{key[0]}", f"P20|{r0['evidence_class']}|all", "P20|all|all"):
                c = qagg[(cell, Rr)]; c["n"] += 1; c["reach"] += rec["expanded_pool_complete"]; c["n_novel_eq_R"] += len(novel) == Rr
                c["n_novel_gt_R"] += len(novel) > Rr; c["dropped_any"] += bool(dropped); c["first20_order_equal"] += rec["first20_equal_original_pool_order"]
                c["first20_set_equal"] += rec["first20_same_set_as_original_pool"]; c["novel_sum"] += len(novel)
                c["reach_and_infeasible"] += rec["expanded_pool_complete"] and not r0["budget_feasible_k2"]
                c["reach_and_feasible"] += rec["expanded_pool_complete"] and r0["budget_feasible_k2"]
    qm = [(cell, Rr) for (cell, Rr), c in qagg.items() if c["reach"] != cells[cell][f"qonly+{Rr}_reach"]]
    check("question_only_P20_reach_recomputed_matches_diag", not qm, mismatches=qm)

    # ------------------------------------------------------------------ transitions and budget decomposition (original class kept)
    trans, decomp = [], []
    for P in BUDGETS:
        for cl in "ABC":
            for d in DS + ("all",):
                cell = f"P{P}|{cl}|{d}"
                if cell not in cells: continue
                x = cells[cell]; n, orig = x["n"], x["pool"]; inf = recomputed[cell]["infeasible_k2"]
                for cd in CONDS:
                    new, reach = x[cd], x[f"{cd}_reach"]
                    if cl in "AC":   # A: E0 already complete and kept; C: the original pool cannot complete (orig = 0)
                        t = {"gained": new - orig, "lost": 0, "unchanged_complete": orig, "unchanged_incomplete": n - new,
                             "exact": (orig == n == new) if cl == "A" else orig == 0}
                    else:
                        lo, hi = max(0, orig - new), min(orig, n - new)
                        t = {"gained": [lo - (orig - new), hi - (orig - new)], "lost": [lo, hi],
                             "unchanged_complete": [orig - hi, orig - lo], "unchanged_incomplete": [n - orig - (hi - (orig - new)), n - orig - (lo - (orig - new))], "exact": False}
                    trans.append({"P": P, "class": cl, "dataset": d, "condition": cd, "n": n, "original_complete": orig, "expanded_complete": new,
                                  "net": new - orig, **t})
                    if cl == "A": continue
                    feas = n - inf; bc = reach - new
                    row = {"P": P, "class": cl, "dataset": d, "condition": cd, "n": n, "infeasible_k2": inf,
                           "a_support_absent_from_candidates": n - reach, "b_plus_c": bc}
                    q = qagg.get((cell, int(cd.split("+")[1]))) if (P == 20 and cd.startswith("qonly")) else None
                    if q:
                        row.update({"b_needs_more_than_2": q["reach_and_infeasible"], "c_selector_miss": q["reach_and_feasible"] - new, "exact": True})
                    else:
                        row.update({"b_needs_more_than_2": [max(0, reach - feas) if reach > feas else 0, min(inf, bc)],
                                    "c_selector_miss": [bc - min(inf, bc), bc - (max(0, reach - feas))], "exact": False})
                    decomp.append(row)
    # visibility bound for the expanded conditions (no prompts exist): passage completion implies the support text is
    # displayable unless the question is display-infeasible (support beyond the clip); no group has several passages
    vis_bounds = []
    for P in BUDGETS:
        for cl in ("A", "B", "C", "all"):
            for d in DS + ("all",):
                cell = f"P{P}|{cl}|{d}"
                if cell not in cells: continue
                inf = recomputed[cell]["display_infeasible"]
                for cd in ["pool"] + CONDS:
                    comp = cells[cell][cd]
                    vis_bounds.append({"P": P, "class": cl, "dataset": d, "condition": "original_LER" if cd == "pool" else cd,
                                       "passage_complete": comp, "display_infeasible_in_cell": inf,
                                       "support_text_visible_bounds": [max(0, comp - inf), comp],
                                       "measured": cd == "pool", "measured_visible": recomputed[cell]["text_visible"] if cd == "pool" else None})
    for P in BUDGETS:
        a = recomputed[f"P{P}|all|all"]
        check(f"P{P}_visibility_proxy_validated_on_original_selection",
              a["proxy_violation"] == 0 and a["visible_not_final_complete"] == 0 and a["final_complete_not_visible"] == 0,
              final_complete=a["pool"], text_visible=a["text_visible"], display_infeasible=a["display_infeasible"])
    check("no_gold_group_with_several_passages_among_triggers", not any(r["gold_group_with_several_passages"] for r in rows),
          count=sum(r["gold_group_with_several_passages"] for r in rows))
    check("transitions_class_A_all_unchanged_complete", all(t["exact"] for t in trans if t["class"] == "A"))
    check("transitions_class_C_original_zero", all(t["original_complete"] == 0 for t in trans if t["class"] == "C"))
    check("qonly_P20_selector_miss_nonnegative", all(r["c_selector_miss"] >= 0 for r in decomp if r["exact"]))

    # ------------------------------------------------------------------ gold isolation (static)
    tc = taint_check((DIAG / "code/diag_conditioned_retrieval.py").read_text())
    check("diag_gold_never_reaches_retrieval_or_selection_calls", not tc["sink_calls_with_tainted_args"], **tc)
    neg = taint_check("def main():\n    gold = GoldV2(x)\n    groups = [g for g in gold.groups[k]]\n    q2 = q + str(groups)\n"
                      "    new = retrieve(q2, 10)\n    s = ler_select(r, q, e0, new, 2)\n")
    check("NEGATIVE_taint_check_flags_injected_gold_flow", len(neg["sink_calls_with_tainted_args"]) == 2, flagged=neg["sink_calls_with_tainted_args"])
    srcs = {"fuse": inspect.getsource(odr.fuse), "ler_select": inspect.getsource(v2c.ler_select), "ler_query": inspect.getsource(v2c.ler_query),
            "linked": inspect.getsource(v2c.linked), "build_corpus": inspect.getsource(odr.build_corpus)}
    words = ("gold", "support", "is_supporting", "GoldV2", "score_v2", "answer")
    check("selection_and_retrieval_functions_read_no_gold_fields", not any(w in s for s in srcs.values() for w in words),
          hits={k: [w for w in words if w in s] for k, s in srcs.items() if any(w in s for w in words)})
    runner_src = (TV / "opendomain_v2_runner.py").read_text()
    check("open_domain_runner_does_not_import_scorer", "score_v2" not in runner_src and "GoldV2" not in runner_src)

    # ------------------------------------------------------------------ closed-pool comparison and the "about half" trace
    closed = {}
    for s in (101, 102, 103):
        rr = list(csv.DictReader((V / f"AV2_AV3/cohort{s}/scores/evidence_transitions.csv").open()))
        c = Counter()
        for r in rr:
            c[f"class_{r['class']}"] += 1; ans = r["LER_MATCHED_answered"] == "1"; ex = float(r["LER_MATCHED_em"]) == 1; vis = r["LER_MATCHED_support_rendered"] == "1"
            c[f"class_{r['class']}_answered"] += ans; c[f"class_{r['class']}_exact"] += ex
            c["visible"] += vis; c["visible_exact"] += vis and ex; c["visible_answered"] += vis and ans
            c[f"class_{r['class']}_visible"] += vis; c[f"class_{r['class']}_visible_exact"] += vis and ex
            c[f"class_{r['class']}_cov_after_full"] += r["LER_MATCHED_cov_after"] == "full"
            c[f"class_{r['class']}_cov_after_full_exact"] += r["LER_MATCHED_cov_after"] == "full" and ex
        closed[s] = dict(c); closed[s]["triggers"] = len(rr)
    pooled = Counter(); [pooled.update(v) for v in closed.values()]; closed["pooled"] = dict(pooled)
    vbo = json.loads((V / "AV6/post_queue/visibility_by_outcome.json").read_text())["pooled"]["LER_MATCHED"]
    check("about_half_trace_recomputed", pooled["visible_exact"] == vbo["visible|exact"] == 486 and pooled["visible"] == 1031,
          visible_exact=pooled["visible_exact"], visible=pooled["visible"])
    check("closed_pool_class_B_515_of_1056", pooled["class_B"] == 1056 and pooled["class_B_answered"] == 515)

    # every number printed in the original RESULTS.md, transcribed, against the records
    stated = {("P20|all|all", "n"): 711, ("P20|C|all", "n"): 568, ("P50|all|all", "n"): 707, ("P50|C|all", "n"): 478,
              ("P20|B|all", "n"): 83, ("P50|B|all", "n"): 161, ("P20|C|2wiki", "n"): 263, ("P50|C|2wiki", "n"): 235,
              ("P20|C|hotpotqa", "n"): 57, ("P50|C|hotpotqa", "n"): 36, ("P20|C|musique", "n"): 248, ("P50|C|musique", "n"): 207,
              ("P20|C|musique", "cond+10_reach"): 50, ("P20|C|musique", "cond+10"): 26}
    for P, vals in ((20, {"all": (110, 251, 139, 272, 153), "C": (0, 145, 32, 168, 46), "B": (50, 46, 47, 44, 47)}),
                    (50, {"all": (160, 283, 179, 298, 189), "C": (0, 131, 20, 148, 32), "B": (92, 84, 91, 82, 89)})):
        for cl, v in vals.items():
            for fld, x in zip(("pool", "cond+10", "qonly+10", "cond+20", "qonly+20"), v): stated[(f"P{P}|{cl}|all", fld)] = x
    for P, d_, a, b in ((20, "2wiki", 97, 12), (50, "2wiki", 96, 10), (20, "hotpotqa", 22, 11), (50, "hotpotqa", 18, 5),
                        (20, "musique", 26, 9), (50, "musique", 17, 5)):
        stated[(f"P{P}|C|{d_}", "cond+10")] = a; stated[(f"P{P}|C|{d_}", "qonly+10")] = b
    bad = {f"{c}:{f}": [v, cells[c][f]] for (c, f), v in stated.items() if cells[c][f] != v}
    so = {(20, "C", "answered"): 14, (20, "C", "exact"): 1, (20, "B", "answered"): 42, (50, "C", "answered"): 13, (50, "C", "exact"): 1, (50, "B", "answered"): 78}
    bad.update({f"P{P}|{c}:{f}": [v, recomputed[f"P{P}|{c}|all"][f]] for (P, c, f), v in so.items() if recomputed[f"P{P}|{c}|all"][f] != v})
    cs = json.loads((AV4 / "P20/corpus_stats.json").read_text())
    if (min(v["corpus_size"] for v in cs.values()), max(v["corpus_size"] for v in cs.values())) != (3341, 6897): bad["corpus_range"] = True
    check("original_RESULTS_md_numbers_match_records", not bad, stated_values=len(stated) + len(so) + 1, mismatches=bad)

    # ------------------------------------------------------------------ write
    meta = {"matching_rule": MATCHING_RULE, "clip_chars": CLIP, "k": K, "m": M, "alpha": ALPHA,
            "visibility_definitions": {
                "support_text_visible_in_prompt": "score_v2 rule: every gold supporting text (HotpotQA/2Wiki sentence; MuSiQue paragraph) "
                                                  "appears, after rnorm, in the logged LER_MATCHED prompts (requests.jsonl)",
                "support_display_feasible": "every gold supporting text appears in rnorm(visible_text(all gold passages, clip 1800)); "
                                            "False means no selection can display the support with this clip",
                "final_complete": "passage level: every gold group has a cpid in E0 + added (what the diagnostic measured)"}}
    (RV / "records").mkdir(exist_ok=True); (RV / "outputs").mkdir(exist_ok=True)
    (RV / "records/original_selection.json").write_text(json.dumps({"meta": meta, "rows": rows}))
    keys = list(rows[0].keys())
    with (RV / "records/original_selection.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=keys); w.writeheader()
        for r in rows: w.writerow({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()})
    (RV / "records/question_only_P20_fusion_check.json").write_text(json.dumps({"meta": {
        "what": "Question-only candidate pools of size 30 and 40 at P = 20, recomputed with the runner's fuse() from the saved "
                "P = 50 sparse and dense top-50 lists. Validated: the same computation at size 20 reproduces every recorded P = 20 pool. "
                "No cross-encoder scores exist for these pools, so final selections are not reconstructed (final_* = null).",
        "not_available": "P = 50 question-only pools (sizes 60 and 70) exceed the saved list depth; all conditioned pools need new retrieval."},
        "rows": qrec}))
    unavailable = {"per_question_records_for_expanded_conditions": "NOT SAVED by the diagnostic (it wrote aggregate counts only).",
                   "conditions": [{"P": P, "R": r, "strategy": s, "per_question_available": False,
                                   "aggregate_cells_available": True,
                                   "partial_recomputation": ("candidate pool and support reach (fusion of saved P50 lists)" if (P == 20 and s == "qonly") else None)}
                                  for P in BUDGETS for r in RS for s in ("cond", "qonly")],
                   "missing_fields": ["retrieved IDs before/after deduplication", "novel candidates added (per question)",
                                      "conditioned cross-encoder scores over expanded candidates", "final selected additions",
                                      "augmented passage IDs", "expanded-pool and final-selection completeness per question"],
                   "how_to_obtain": "re-run the diagnostic with per-question logging (BM25 + BGE-M3 retrieval and the cross-encoder; GPU). Not done: outside this request."}
    (RV / "records/EXPANDED_CONDITIONS_UNAVAILABLE.json").write_text(json.dumps(unavailable, indent=1))
    out = {"checks": checks, "n_checks": len(checks), "n_pass": sum(c["pass"] for c in checks.values()),
           "populations": pop, "recomputed_cells_original_selection": {k: dict(v) for k, v in sorted(recomputed.items())},
           "question_only_P20_fusion": {f"{cell}|R{Rr}": dict(c) for (cell, Rr), c in sorted(qagg.items())},
           "transitions": trans, "budget_decomposition": decomp, "visibility_bounds": vis_bounds, "closed_pool": closed}
    (RV / "outputs/VERIFICATION.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({"n_checks": out["n_checks"], "n_pass": out["n_pass"],
                      "failed": [k for k, c in checks.items() if not c["pass"]]}, indent=1))
    return 0 if out["n_pass"] == out["n_checks"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
