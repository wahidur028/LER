"""Analyses on finished LER-v2.0 runs (no inference). Writes reports/ler_tkde_validation_v1/AV6/post_queue/*.json.

  visibility      AV2/AV3 cohorts: support visibility (L3) x final outcome, per arm, pooled and per dataset.
                  L3 definition (score_v2.py): every gold supporting text appears, after normalization, in the
                  rendered prompt(s) of the arm. HotpotQA / 2WikiMultihopQA: each supporting-fact SENTENCE;
                  MuSiQue: each supporting PARAGRAPH in full (so a paragraph longer than the 1,800-character display
                  clip fails L3 even when its passage is present).
  question_types  AV2/AV3 cohorts: questions, abstentions, answers and token F1 by benchmark question type
                  (HotpotQA bridge/comparison; 2Wiki type field; MuSiQue hop count from the id prefix).
  per_dataset     AV2/AV3 cohorts: LER minus whole-pool end-to-end F1 per dataset, paired bootstrap within dataset.
  four_arm        FULL_V2/ablations_c101: the five ranking-signal contrasts on trigger-level F1 (paired stratified
                  bootstrap, 20,000 replicates, seed 20261002).
  rerun_variability  EXPLORATORY, no gold: the same LER k=2 configuration executed twice (AV2 cohort run vs the
                  within-execution LER_k2 reference of a FULL_V2 run on the same cohort): identical added passages,
                  identical first reader prompts (sha256), identical raw outputs, differing final answers; and,
                  for contrast, the AV2 duplicate-prompt probes re-sent within one execution.

    python tkde_validation/post_queue_analysis.py --root . --part visibility question_types per_dataset four_arm rerun_variability
"""
from __future__ import annotations
import argparse, csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
DATASETS = ("hotpotqa", "2wiki", "musique")
COHORTS = (101, 102, 103)


def g2(d, *path):
    for p in path:
        if not isinstance(d, dict) or p not in d: return None
        d = d[p]
    return d


def cohort_files(root, s):
    d = root / f"reports/recover_untouched_test_v1/cohorts/seed{s}"
    return [(ds, d / f"{ds}_test500_seed{s}.jsonl") for ds in DATASETS]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--part", nargs="+", default=["visibility", "question_types", "per_dataset", "four_arm", "rerun_variability"])
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
    from common import stratified_bootstrap_delta as boot
    from score_v2 import GoldV2, jl, nf, macro
    V = root / "reports/ler_tkde_validation_v1"; OUT = V / "AV6/post_queue"; OUT.mkdir(parents=True, exist_ok=True)

    if "visibility" in a.part:
        res = {"definition": __doc__.split("visibility", 1)[1].split("question_types")[0].strip()}
        pooled = {arm: Counter() for arm in ("LER_MATCHED", "POOL_MATCHED")}
        by_ds = {arm: defaultdict(Counter) for arm in pooled}
        for s in COHORTS:
            for r in csv.DictReader((V / f"AV2_AV3/cohort{s}/scores/evidence_transitions.csv").open()):
                for arm in pooled:
                    vis = "visible" if r[f"{arm}_support_rendered"] == "1" else "not_visible"
                    out = "unanswered" if r[f"{arm}_answered"] == "0" else ("exact" if float(r[f"{arm}_em"]) == 1 else "answered_not_exact")
                    pooled[arm][f"{vis}|{out}"] += 1; by_ds[arm][r["dataset"]][f"{vis}|{out}"] += 1
                    pooled[arm][f"class_{r['class']}|{vis}|{out}"] += 1
        res["pooled"] = {k: dict(v) for k, v in pooled.items()}
        res["by_dataset"] = {k: {d: dict(c) for d, c in v.items()} for k, v in by_ds.items()}
        (OUT / "visibility_by_outcome.json").write_text(json.dumps(res, indent=1)); print("visibility done")

    if "question_types" in a.part:
        rows = defaultdict(lambda: Counter()); f1s = defaultdict(lambda: defaultdict(list))
        for s in COHORTS:
            files = cohort_files(root, s); gold = GoldV2(files)
            qtype = {}
            for ds, f in files:
                for line in f.open():
                    r = json.loads(line); qid = str(r.get("_id") or r.get("id"))
                    qtype[(ds, qid)] = r.get("type") if ds != "musique" else qid.split("__")[0]
            B = {(b["dataset"], b["example_id"]): b for b in jl(V / f"AV2_AV3/cohort{s}/backbone.jsonl")}
            R = {(r["dataset"], r["example_id"]): r for r in jl(V / f"AV2_AV3/cohort{s}/repair.jsonl")}
            for k, b in B.items():
                t = f"{k[0]}|{qtype[k]}"; c = rows[t]; c["questions"] += 1
                pol = {"BACKBONE": b["answer"]}
                if b["trigger"]:
                    c["abstentions"] += 1
                    for arm, nm in (("LER_MATCHED", "LER"), ("POOL_MATCHED", "POOL")):
                        x = R[k]["arms"][arm]["answer"]; pol[nm] = x
                        if not nf(x):
                            c[f"{nm}_answered"] += 1; c[f"{nm}_exact"] += int(gold.score(k, x)[0] == 1)
                else:
                    pol["LER"] = pol["POOL"] = b["answer"]
                for nm, x in pol.items(): f1s[t][nm].append(gold.score(k, x)[1])
        res = {t: {**dict(c), **{f"mean_f1_{nm}": sum(v) / len(v) for nm, v in f1s[t].items()}} for t, c in sorted(rows.items())}
        (OUT / "question_types.json").write_text(json.dumps(res, indent=1)); print("question types done")

    if "per_dataset" in a.part:
        res = {}
        for s in COHORTS:
            gold = GoldV2(cohort_files(root, s))
            B = {(b["dataset"], b["example_id"]): b for b in jl(V / f"AV2_AV3/cohort{s}/backbone.jsonl")}
            R = {(r["dataset"], r["example_id"]): r for r in jl(V / f"AV2_AV3/cohort{s}/repair.jsonl")}
            f = {nm: {} for nm in ("LER", "POOL")}
            for k, b in B.items():
                for nm, arm in (("LER", "LER_MATCHED"), ("POOL", "POOL_MATCHED")):
                    x = R[k]["arms"][arm]["answer"] if k in R else b["answer"]; f[nm][k] = gold.score(k, x)[1]
            for ds in DATASETS:
                l = {k: v for k, v in f["POOL"].items() if k[0] == ds}; r = {k: v for k, v in f["LER"].items() if k[0] == ds}
                bt = boot(l, r, replicates=20000, seed=20261002)
                res[f"{s}|{ds}"] = {"LER_minus_POOL": bt["delta_right_minus_left"], "ci95": bt["ci95"], "n": bt["n"]}
        (OUT / "ler_minus_pool_per_dataset.json").write_text(json.dumps(res, indent=1)); print("per-dataset done")

    if "four_arm" in a.part:
        run = V / "FULL_V2/ablations_c101"
        if not (run / "repair.jsonl").exists():
            print("four_arm skipped: ablation run not present")
        else:
            gold = GoldV2(cohort_files(root, 101)); rows = jl(run / "repair.jsonl")
            F = {arm: {(r["dataset"], r["example_id"]): gold.score((r["dataset"], r["example_id"]), r["arms"][arm]["answer"])[1] for r in rows}
                 for arm in ("Q_NOLINK", "Q_LINK", "COND_NOLINK", "LER_k2")}
            res = {"trigger_macro_f1": {arm: macro(v)[1] for arm, v in F.items()}, "n_triggers": len(rows)}
            for name, (x, y) in {"link alone (Q_LINK - Q_NOLINK)": ("Q_NOLINK", "Q_LINK"),
                                 "conditioning alone (COND_NOLINK - Q_NOLINK)": ("Q_NOLINK", "COND_NOLINK"),
                                 "conditioning given link (LER_k2 - Q_LINK)": ("Q_LINK", "LER_k2"),
                                 "link given conditioning (LER_k2 - COND_NOLINK)": ("COND_NOLINK", "LER_k2"),
                                 "both (LER_k2 - Q_NOLINK)": ("Q_NOLINK", "LER_k2")}.items():
                bt = boot(F[x], F[y], replicates=20000, seed=20261002)
                res[name] = {"delta": bt["delta_right_minus_left"], "ci95": bt["ci95"], "n": bt["n"]}
            (OUT / "four_arm_contrasts_v2.json").write_text(json.dumps(res, indent=1)); print("four-arm done")

    if "rerun_variability" in a.part:
        res = {"label": "EXPLORATORY (no gold): serving variation of the same configuration", "across_executions": {}, "within_execution_probes": {}}
        for s, run in ((102, "ksweep_c102"), (101, "ablations_c101")):
            A_dir, K_dir = V / f"AV2_AV3/cohort{s}", V / f"FULL_V2/{run}"
            if not (K_dir / "repair.jsonl").exists() or not (V / f"FULL_V2/{run}.done").exists():
                res["across_executions"][f"cohort{s}"] = "not available: FULL_V2 run not finished"; continue
            A = {(r["dataset"], r["example_id"]): r["arms"]["LER_MATCHED"] for r in jl(A_dir / "repair.jsonl")}
            K = {(r["dataset"], r["example_id"]): r["arms"]["LER_k2"] for r in jl(K_dir / "repair.jsonl")}
            first = lambda path, role: {k: q for q in reversed(jl(path)) if q.get("role") == role for k in [tuple(q["key"])]}
            QA, QK = first(A_dir / "requests.jsonl", "LER_MATCHED"), first(K_dir / "requests.jsonl", "LER_k2")
            common = sorted(set(A) & set(K)); diff = [k for k in common if A[k]["answer"] != K[k]["answer"]]
            same_prompt = [k for k in common if k in QA and k in QK and QA[k]["prompt_sha256"] == QK[k]["prompt_sha256"]]
            sa = json.loads((A_dir / "scores/scores.json").read_text()); sk = V / f"FULL_V2/{run}/scores_arms.json"
            res["across_executions"][f"cohort{s}"] = {
                "first_execution": f"AV2_AV3/cohort{s} LER_MATCHED", "second_execution": f"FULL_V2/{run} LER_k2", "triggers": len(common),
                "identical_added_passages": sum(1 for k in common if A[k]["added"] == K[k]["added"]),
                "identical_first_prompt_sha256": len(same_prompt),
                "identical_first_raw_output_given_identical_prompt": sum(1 for k in same_prompt if QA[k]["raw"] == QK[k]["raw"]),
                "final_answer_differs": len(diff),
                "answered_then_abstained": sum(1 for k in diff if not nf(A[k]["answer"]) and nf(K[k]["answer"])),
                "abstained_then_answered": sum(1 for k in diff if nf(A[k]["answer"]) and not nf(K[k]["answer"])),
                "both_answered_differently": sum(1 for k in diff if not nf(A[k]["answer"]) and not nf(K[k]["answer"])),
                "e2e_macro_f1_first": g2(sa, "end_to_end", "LER/project", "macro_f1"),
                "e2e_macro_f1_second": g2(json.loads(sk.read_text()), "arms", "LER_k2", "end_to_end", "project", "macro_f1") if sk.exists() else None}
        for s in COHORTS:
            rows = jl(V / f"AV2_AV3/cohort{s}/requests.jsonl"); seen, same, n = {}, 0, 0
            for q in rows:                  # a probe re-sends an earlier prompt in the same execution; compare with that original
                if q.get("role") == "duplicate_probe":
                    o = seen.get(q["prompt_sha256"])
                    if o is not None: n += 1; same += int(o["raw"] == q["raw"])
                else: seen[q["prompt_sha256"]] = q
            dp = json.loads((V / f"AV2_AV3/cohort{s}/scores/scores.json").read_text()).get("determinism_probe")
            res["within_execution_probes"][f"cohort{s}"] = {"probe_requests": n, "identical_raw_output": same, "probe_questions_same_final_answer": dp}
        (OUT / "rerun_variability.json").write_text(json.dumps(res, indent=1)); print("rerun variability done")


if __name__ == "__main__":
    main()
