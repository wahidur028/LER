"""Build the blinded human-annotation package and its separate sampling/provenance key. CPU only; no model call.

Population: the 658 LER admissions of the answer-recovery study (records/recovered_answers.jsonl, from reconcile_recovery.py).
Unit: one recovered answer for one question. Design (plans/sample_size_plan.json): all 96 partial-overlap and all 61
zero-overlap answers, plus 143 of the 501 benchmark-exact answers. The exact stratum is allocated to datasets in proportion
(largest remainder) and drawn by systematic sampling with a random start after sorting by runtime answer type, so each exact
answer in dataset d has inclusion probability n_d / N_d. Seed 20261105.
Calibration: 24 practice items (8 exact, 8 partial, 8 zero) from LER_k2 admissions of the separate four-policy execution,
restricted to questions not in the main sample. Their evidence is rebuilt and checked against every request prompt.
Writes annotation/ (for annotators) and annotation_key/ (never given to annotators)."""
from __future__ import annotations
import csv, hashlib, json, os, random, re, shutil, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; W = HERE.parent; ROOT = W.parents[2]; V = ROOT / "reports/ler_tkde_validation_v1"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"; ALIAS = V / "alias_sensitivity_v1"
FOUR = V / "review_closure_v1/four_policy"; JUDGE = V / "FULL_V2/judge/c101/judgements.jsonl"
SEED, N_EXACT, N_CAL = 20261105, 143, 8
PKG, KEY = W / "annotation", W / "annotation_key"
GROUNDING = "fully_supported|partially_supported|unsupported|uncertain"; CORRECTNESS = "correct|incorrect|uncertain"
SHEET_COLS = ["item_id", "grounding", "grounding_note", "correctness", "correctness_note", "minutes"]
sys.path[:0] = [str(ROOT), str(TV), str(TV.parent), str(ALIAS / "code")]


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_text(s: str) -> str: return hashlib.sha256(s.encode("utf-8")).hexdigest()
def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def is_nf(a) -> bool: return str(a or "").strip().upper() == "NOT_FOUND"
def cohort_file(seed: int, ds: str) -> Path: return ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{seed}/{ds}_test500_seed{seed}.jsonl"


def draw_exact(exact: list) -> list:
    by = {}
    for r in exact: by.setdefault(r["dataset"], []).append(r)
    quota = {d: N_EXACT * len(v) / len(exact) for d, v in by.items()}; n = {d: int(q) for d, q in quota.items()}
    for d in sorted(quota, key=lambda d: (-(quota[d] - n[d]), d))[: N_EXACT - sum(n.values())]: n[d] += 1
    rng, out = random.Random(SEED), []
    for d in sorted(by):
        units = sorted(by[d], key=lambda r: (r["answer_type"], sha_text(f"{r['cohort']}|{r['example_id']}")))
        step = len(units) / n[d]; start = rng.uniform(0, step)
        picks = sorted({int(start + j * step) for j in range(n[d])}); assert len(picks) == n[d]
        for k in picks: out.append({**units[k], "inclusion_prob": n[d] / len(units), "stratum": f"exact|{d}", "stratum_N": len(units), "stratum_n": n[d]})
    return out


def calibration(main_keys: set) -> list:
    os.environ["ALIAS_REFS"] = str(ALIAS / "mapping/alias_refs.json")
    import alias_patch; assert alias_patch.install()["installed"]
    from score_v2 import GoldV2
    from v2_common import closed_pool_passages
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from reader import GroundedReader
    fmt = GroundedReader(None, None, max_chars_per_doc=1800, max_docs=10 ** 6).format_evidence
    cands = []
    for seed in (101, 102, 103):
        files = {ds: cohort_file(seed, ds) for ds in ("hotpotqa", "2wiki", "musique")}; gold = GoldV2(list(files.items()))
        items = {(ds, str(e.example_id)): (e, closed_pool_passages(ds, e)) for ds in files for e in load_benchmark(ds, str(files[ds]), limit=None, seed=42, shuffle=False)}
        req = {r["request_id"]: r for r in jl(FOUR / f"cohort{seed}/requests.jsonl")}
        for row in jl(FOUR / f"cohort{seed}/repair.jsonl"):
            arm = row["arms"]["LER_k2"]; key = (row["dataset"], row["example_id"])
            if is_nf(arm["answer"]) or key in main_keys: continue
            e, pool = items[key]; pid2p = {p.pid: p for p in pool}; shown = [pid2p[x["pid"]] for x in arm["evidence"]]
            assert all(p.sha == x["sha"] for p, x in zip(shown, arm["evidence"])), key
            block = fmt([p.item for p in shown]); rids = arm["cost"]["request_ids"]
            assert all(sha_text(req[r]["prompt"]) == req[r]["prompt_sha256"] and f"Evidence:\n{block}\n\nSupport:" in req[r]["prompt"] for r in rids), key
            em, f1 = gold.score(key, arm["answer"], "project")
            cands.append({"cohort": seed, "dataset": key[0], "example_id": key[1], "question": e.question, "answer": arm["answer"],
                          "overlap_B": "exact" if em == 1 else ("partial" if f1 > 0 else "zero"), "em_B": em, "f1_B": f1,
                          "references": list(gold.refs[key]), "displayed_block": block, "displayed_block_sha256": sha_text(block), "request_ids": rids})
    rng, out = random.Random(SEED + 7), []
    for cat in ("exact", "partial", "zero"):
        pool = sorted((c for c in cands if c["overlap_B"] == cat), key=lambda c: (c["dataset"], c["cohort"], c["example_id"])); rng.shuffle(pool)
        by = {}
        for c in pool: by.setdefault(c["dataset"], []).append(c)
        picked = []
        while len(picked) < N_CAL and any(by.values()):                 # round-robin over datasets
            for d in sorted(by):
                if by[d] and len(picked) < N_CAL: picked.append(by[d].pop())
        out += picked
    return out, Counter(c["overlap_B"] for c in cands)


def item_text(iid: str, r: dict) -> str:
    return f"Item {iid}\n\nQuestion:\n{r['question']}\n\nAnswer to judge:\n{r['answer']}\n\nPassages shown to the system (exactly as displayed):\n\n{r['displayed_block']}\n"


def ref_text(iid: str, refs: list) -> str:
    alts = [x for x in refs[1:] if x != refs[0]]
    return f"Item {iid}\n\nReference answer:\n{refs[0]}\n" + (f"\nAlso accepted:\n" + "\n".join(f"- {x}" for x in alts) + "\n" if alts else "")


def sheet(path: Path, ids: list):
    with path.open("w", newline="") as f:
        w = csv.writer(f); w.writerow(SHEET_COLS); w.writerows([[i, "", "", "", "", ""] for i in ids])


def main() -> int:
    rec = jl(W / "records/recovered_answers.jsonl"); assert len(rec) == 658
    census = [{**r, "inclusion_prob": 1.0, "stratum": r["overlap_B"], "stratum_N": sum(x["overlap_B"] == r["overlap_B"] for x in rec),
               "stratum_n": sum(x["overlap_B"] == r["overlap_B"] for x in rec)} for r in rec if r["overlap_B"] != "exact"]
    sample = census + draw_exact([r for r in rec if r["overlap_B"] == "exact"]); assert len(sample) == 300
    random.Random(SEED + 1).shuffle(sample)
    judge = {j["source_request_id"]: j for j in jl(JUDGE)}
    for d in (PKG, KEY):
        if d.exists(): shutil.rmtree(d)
    for d in ("items", "references", "sheets", "calibration/items", "calibration/references", "adjudication"): (PKG / d).mkdir(parents=True)
    KEY.mkdir()
    keyrows = []
    for k, r in enumerate(sample, 1):
        iid = f"HV{k:03d}"; refs = list(r["references"])
        (PKG / "items" / f"{iid}.txt").write_text(item_text(iid, r), encoding="utf-8")
        (PKG / "references" / f"{iid}.txt").write_text(ref_text(iid, refs), encoding="utf-8")
        j = next((judge[x] for x in r["request_ids"] if x in judge), None)
        keyrows.append({"item_id": iid, "cohort": r["cohort"], "dataset": r["dataset"], "example_id": r["example_id"], "stratum": r["stratum"],
                        "overlap_B": r["overlap_B"], "stratum_N": r["stratum_N"], "stratum_n": r["stratum_n"], "inclusion_prob": round(r["inclusion_prob"], 6),
                        "weight": round(1 / r["inclusion_prob"], 6), "em_B": r["em_B"], "f1_B": r["f1_B"], "em_D": r["em_D"], "f1_D": r["f1_D"],
                        "answer_type_runtime": r["answer_type"], "question_family_runtime": r["question_family"], "benchmark_type": r["benchmark_type"] or "",
                        "recovered_by_retry": int(r["recovered_by_retry"]), "clipped_passages": sum(e["clipped"] for e in r["evidence"]),
                        "request_ids": " ".join(r["request_ids"]), "final_request_id": r["final_request_id"], "displayed_block_sha256": r["displayed_block_sha256"],
                        "judge_correct": j["judge_correct"] if j else "", "judge_supported": j["judge_supported"] if j else "",
                        "judge_source": "FULL_V2/judge/c101 (Qwen3-30B-A3B, no gold)" if j else ""})
    ids = [x["item_id"] for x in keyrows]
    for a in (1, 2):
        order = ids[:]; random.Random(SEED + 10 + a).shuffle(order); sheet(PKG / "sheets" / f"ANNOTATOR_{a}.csv", order)
    with (PKG / "adjudication/ADJUDICATION_TEMPLATE.csv").open("w", newline="") as f:
        csv.writer(f).writerow(["item_id", "final_grounding", "grounding_rationale", "final_correctness", "correctness_rationale", "adjudicator"])
    cal, cand_counts = calibration({(r["dataset"], r["example_id"]) for r in sample})
    calrows = []
    for k, r in enumerate(cal, 1):
        iid = f"CAL{k:02d}"
        (PKG / "calibration/items" / f"{iid}.txt").write_text(item_text(iid, r), encoding="utf-8")
        (PKG / "calibration/references" / f"{iid}.txt").write_text(ref_text(iid, r["references"]), encoding="utf-8")
        calrows.append({"item_id": iid, "cohort": r["cohort"], "dataset": r["dataset"], "example_id": r["example_id"], "overlap_B": r["overlap_B"],
                        "em_B": r["em_B"], "f1_B": r["f1_B"], "source": "review_closure_v1/four_policy LER_k2 (calibration only)",
                        "request_ids": " ".join(r["request_ids"]), "displayed_block_sha256": r["displayed_block_sha256"]})
    cal_ids = [x["item_id"] for x in calrows]
    for a in (1, 2): sheet(PKG / "calibration" / f"CALIBRATION_SHEET_ANNOTATOR_{a}.csv", cal_ids)
    if (W / "HUMAN_ANNOTATION_GUIDE.md").exists(): shutil.copy(W / "HUMAN_ANNOTATION_GUIDE.md", PKG / "HUMAN_ANNOTATION_GUIDE.md")
    for name, rows in (("SAMPLING_KEY.csv", keyrows), ("CALIBRATION_KEY.csv", calrows)):
        with (KEY / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summ = {"population": 658, "sample": len(keyrows), "by_stratum": dict(Counter(x["stratum"] for x in keyrows)),
            "by_dataset": dict(Counter(x["dataset"] for x in keyrows)), "by_answer_type": dict(Counter(x["answer_type_runtime"] for x in keyrows)),
            "with_judge_labels": sum(bool(x["judge_correct"]) for x in keyrows), "calibration": dict(Counter(x["overlap_B"] for x in calrows)),
            "calibration_candidates_outside_sample": dict(cand_counts), "seed": SEED, "label_values": {"grounding": GROUNDING, "correctness": CORRECTNESS}}
    (KEY / "KEY_SUMMARY.json").write_text(json.dumps(summ, indent=1))
    # blinding check: nothing the annotators receive names a method, a score, a judge, a cohort or a benchmark in our own text
    banned = re.compile(r"\b(LER|LER_k2|Append|POOL_MATCHED|Q_NOLINK|em_B|f1_B|judge|cohort|hotpotqa|2wiki|musique|exact|overlap)\b", re.I)
    own = [p for p in PKG.rglob("*") if p.is_file() and p.suffix in (".txt", ".csv")]
    leaks = []
    for p in own:
        t = p.read_text(encoding="utf-8")
        if p.parent.name == "items": t = t.split("Passages shown to the system")[0]     # passages and questions are benchmark text
        if p.parent.name == "items" or p.parent.name == "references": t = re.sub(r"(?s)Question:\n.*?\n\nAnswer to judge:\n.*?\n\n", "", t)
        if banned.search(t): leaks.append(str(p.relative_to(PKG)))
    assert not leaks, leaks[:5]
    for d, name in ((PKG, "PACKAGE_FILES.sha256"), (KEY, "KEY_FILES.sha256")):
        fs = sorted(p for p in d.rglob("*") if p.is_file() and p.name != name)
        (d / name).write_text("".join(f"{sha(p)}  {p.relative_to(d)}\n" for p in fs))
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
