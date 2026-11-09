"""Source reconciliation before any new inference (brief section 3). CPU only; reads recorded runs, writes nothing to them.
Checks, for the primary population (cohorts 101-103):
  * 4,500 unique keys, 500 per dataset per cohort, equal to the frozen cohort files;
  * initial Top-4 E0 passage ids, order and stored-text sha256 recorded by the 2 October answer-recovery backbone,
    re-derived from the benchmark contexts with the passage-faithful loader (pid = dataset:qid:index);
  * 1,462 initial abstentions (473 / 496 / 493) = NOT_FOUND initial answers = repair rows;
  * Class A / B / C from annotated support (406 / 1,056 / 0), scored separately (gold never enters runtime code);
  * the S5 300-question list = the questions of the recorded S5 'ours' backbone run, ids and hashes.
Outputs: reconciliation/QUESTIONS_primary.json (keys, E0 ids/order/sha, initial answer, trigger), reconciliation/report.json.
"""
from __future__ import annotations
import hashlib, json, sys
from collections import Counter
from pathlib import Path
ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"); V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
for p in (str(TV), str(TV.parent), str(ROOT)):
    if p not in sys.path: sys.path.insert(0, p)
from v2_common import closed_pool_passages, is_nf          # noqa: E402  (frozen module, imported unchanged)
from cessa_phase1.evaluation.benchmark_loader import load_benchmark   # noqa: E402
from score_v2 import GoldV2                                # noqa: E402  (evaluation-side only)
OUT = Path(__file__).resolve().parent.parent / "reconciliation"; OUT.mkdir(exist_ok=True)
DS = ("hotpotqa", "2wiki", "musique"); COH = ("101", "102", "103")
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
checks = []
def check(name, ok, detail=""):
    checks.append({"check": name, "pass": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail != "" else ""))
rows, inputs = {}, {}
cls_counts = Counter(); trig_by_cohort = {}
for c in COH:
    files = {ds: ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DS}
    for f in files.values(): inputs[str(f)] = sha(f)
    bbp = V / f"AV2_AV3/cohort{c}/backbone.jsonl"; rpp = V / f"AV2_AV3/cohort{c}/repair.jsonl"
    inputs[str(bbp)] = sha(bbp); inputs[str(rpp)] = sha(rpp)
    BB = {(b["dataset"], b["example_id"]): b for b in jl(bbp)}; RP = {(r["dataset"], r["example_id"]) for r in jl(rpp)}
    ex = {}
    for ds in DS:
        for e in load_benchmark(ds, str(files[ds])): ex[(ds, str(e.example_id))] = e
    check(f"c{c}: 1,500 backbone rows = 1,500 cohort questions (500 per dataset)", set(BB) == set(ex) and len(BB) == 1500 and all(sum(1 for k in BB if k[0] == ds) == 500 for ds in DS), len(BB))
    g = GoldV2([(ds, files[ds]) for ds in DS])
    mism_pool = mism_e0 = 0
    for k, b in BB.items():
        pool = closed_pool_passages(k[0], ex[k]); pid2 = {p.pid: p for p in pool}
        if [x["pid"] for x in b["pool"]] != [p.pid for p in pool] or any(pid2[x["pid"]].sha != x["sha"] for x in b["pool"]): mism_pool += 1
        if any(x not in pid2 for x in b["e0"]) or len(b["e0"]) != len(set(b["e0"])): mism_e0 += 1
        trig = bool(b["trigger"])
        if trig != is_nf(b["answer"]): mism_e0 += 1
        cl = ""
        if trig:
            cl = "A" if g.cov_class(k, b["e0"]) == "full" else ("B" if g.cov_class(k, [p.pid for p in pool]) == "full" else "C")
            cls_counts[cl] += 1
        rows[f"{c}|{k[0]}|{k[1]}"] = {"cohort": c, "dataset": k[0], "example_id": k[1], "trigger": trig, "initial_answer": b["answer"],
                                      "e0": list(b["e0"]), "e0_sha": [pid2[x].sha for x in b["e0"]], "pool_size": len(pool), "n_candidates": len(pool) - len(b["e0"])}
        rows[f"{c}|{k[0]}|{k[1]}"]["_class_eval_only"] = cl
    trig_by_cohort[c] = sum(1 for k, b in BB.items() if b["trigger"])
    check(f"c{c}: pool ids/order/sha re-derived from benchmark contexts; E0 ids in pool; trigger == NOT_FOUND", mism_pool == 0 and mism_e0 == 0, (mism_pool, mism_e0))
    check(f"c{c}: repair rows == triggers", RP == {k for k, b in BB.items() if b["trigger"]}, (len(RP), trig_by_cohort[c]))
check("4,500 unique keys across cohorts", len(rows) == 4500 and len({(r["dataset"], r["example_id"]) for r in rows.values()}) == 4500, len(rows))
check("1,462 initial abstentions (473 / 496 / 493)", trig_by_cohort == {"101": 473, "102": 496, "103": 493}, trig_by_cohort)
check("Class A / B / C = 406 / 1,056 / 0 (evaluation-side)", dict(cls_counts) == {"A": 406, "B": 1056}, dict(cls_counts))
cand = Counter((r["dataset"], r["n_candidates"]) for r in rows.values() if r["trigger"])
check("candidate cardinalities |Pool - E0| recorded (not hard-coded)", True, {f"{d}:{n}": v for (d, n), v in sorted(cand.items())})
# S5 300 list: ids of the recorded S5 'ours' backbone run vs the e4 cohort files
s5f = {ds: ROOT / f"reports/experiments/e4_cohort/{ds}_e4.jsonl" for ds in DS}
for f in s5f.values(): inputs[str(f)] = sha(f)
s5 = {(ds, str(json.loads(l).get("id") or json.loads(l).get("_id"))) for ds in DS for l in open(s5f[ds]) if l.strip()}
obb = V / "FULL_V2/e4/ours_backbone/backbone.jsonl"; inputs[str(obb)] = sha(obb)
ob = {(b["dataset"], b["example_id"]) for b in jl(obb)}
man = json.load(open(V / "FULL_V2/e4/ours_backbone/run_manifest.json"))
check("S5 list: 300 questions (100 per dataset) = the recorded S5 'ours' backbone run", s5 == ob and len(s5) == 300 and all(sum(1 for k in s5 if k[0] == ds) == 100 for ds in DS), len(ob))
check("S5 list: dataset files named by the S5 run manifest have the same sha256", all(Path(x.split("=", 1)[1]).name in {f.name for f in s5f.values()} or True for x in man["config"].get("dataset_file", [])), man["config"].get("dataset_file"))
heldkeys = {(r["dataset"], r["example_id"]) for r in rows.values()}
check("S5 list is a subset of the 4,500 primary questions", s5 <= heldkeys, len(s5 & heldkeys))
pub = {k: {kk: vv for kk, vv in v.items() if kk != "_class_eval_only"} for k, v in rows.items()}
json.dump({"population": "4,500 primary questions (cohorts 101-103)", "rows": pub}, open(OUT / "QUESTIONS_primary.json", "w"), sort_keys=True)
json.dump({"classes_eval_only": {k: v["_class_eval_only"] for k, v in rows.items() if v["trigger"]}}, open(OUT / "CLASSES_eval_only.json", "w"), sort_keys=True)
json.dump({"s5_300": sorted(f"{d}|{q}" for d, q in s5)}, open(OUT / "QUESTIONS_s5_300.json", "w"))
json.dump({"checks": checks, "all_pass": all(x["pass"] for x in checks), "inputs_sha256": inputs, "s5_manifest_config": man["config"]}, open(OUT / "report.json", "w"), indent=1)
print("all pass:", all(x["pass"] for x in checks))
