"""Reconcile the 658 LER admissions and 501 benchmark-exact answers of the answer-recovery study (AV2_AV3 cohorts 101-103,
2 Oct 2026) from raw rows, and rebuild the exact evidence block shown to the repair reader for every admission.
CPU only, read-only on every input, no model call. Run with the care env.

Checks, per admission:
  * every input hash equals closure_oct27/outputs/REPRODUCTION_MANIFEST.json (answer_recovery study);
  * every displayed passage rebuilt from the cohort file has the logged pid, title and sha256;
  * the rebuilt block (GroundedReader.format_evidence, clip 1800) occurs verbatim in every LER request prompt for the question;
  * every request prompt hashes to its logged prompt_sha256.
Writes records/recovered_answers.jsonl (key side: contains gold-derived scores) and records/reconciliation.json."""
from __future__ import annotations
import hashlib, json, os, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; W = HERE.parent
ROOT = W.parents[2]; V = ROOT / "reports/ler_tkde_validation_v1"; TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
ALIAS = V / "alias_sensitivity_v1"; RUNS = V / "AV2_AV3"; COHORTS = (101, 102, 103); DS = ("hotpotqa", "2wiki", "musique")
CLIP = 1800
sys.path[:0] = [str(ROOT), str(TV), str(TV.parent), str(ALIAS / "code")]


def sha(p: Path) -> str: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_text(s: str) -> str: return hashlib.sha256(s.encode("utf-8")).hexdigest()
def jl(p: Path) -> list: return [json.loads(l) for l in Path(p).open(encoding="utf-8") if l.strip()]
def cohort_file(seed: int, ds: str) -> Path: return ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{seed}/{ds}_test500_seed{seed}.jsonl"
def is_nf(a) -> bool: return str(a or "").strip().upper() == "NOT_FOUND"


def check_hashes() -> int:
    m = json.load(open(V / "closure_oct27/outputs/REPRODUCTION_MANIFEST.json"))
    st = next(s for s in m["studies"] if s["id"] == "answer_recovery")
    bad = [x["path"] for x in st["inputs"] + st["outputs"] if sha(ROOT / x["path"]) != x["sha256"]]
    assert not bad, bad
    return len(st["inputs"]) + len(st["outputs"])


def main() -> int:
    n_hashed = check_hashes()
    os.environ["ALIAS_REFS"] = str(ALIAS / "mapping/alias_refs.json")
    import alias_patch
    assert alias_patch.install()["installed"]
    from score_v2 import GoldV2
    from v2_common import closed_pool_passages
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from reader import GroundedReader
    fmt = GroundedReader(None, None, max_chars_per_doc=CLIP, max_docs=10 ** 6).format_evidence
    out, tally = [], Counter()
    for seed in COHORTS:
        files = {ds: cohort_file(seed, ds) for ds in DS}
        gold = GoldV2(list(files.items()))
        items = {}
        for ds in DS:
            for e in load_benchmark(ds, str(files[ds]), limit=None, seed=42, shuffle=False):
                items[(ds, str(e.example_id))] = (e, closed_pool_passages(ds, e))
        run = RUNS / f"cohort{seed}"
        req = {r["request_id"]: r for r in jl(run / "requests.jsonl")}
        tally["requests_hash_ok"] += sum(sha_text(r["prompt"]) == r["prompt_sha256"] for r in req.values())
        tally["requests"] += len(req)
        for row in jl(run / "repair.jsonl"):
            tally["triggers"] += 1
            arm = row["arms"]["LER_MATCHED"]; key = (row["dataset"], row["example_id"])
            if is_nf(arm["answer"]): continue
            e, pool = items[key]; pid2p = {p.pid: p for p in pool}
            shown = [pid2p[x["pid"]] for x in arm["evidence"]]
            assert all(p.sha == x["sha"] and p.title == x["title"] for p, x in zip(shown, arm["evidence"])), key
            block = fmt([p.item for p in shown])
            rids = arm["cost"]["request_ids"]; prompts = [req[r]["prompt"] for r in rids]
            assert all(req[r]["role"] == "LER_MATCHED" and list(req[r]["key"]) == list(key) for r in rids), key
            in_prompt = all(f"Evidence:\n{block}\n\nSupport:" in p for p in prompts)
            em_b, f1_b = gold.score(key, arm["answer"], "project"); em_d, f1_d = gold.score(key, arm["answer"], "official")
            cat = "exact" if em_b == 1 else ("partial" if f1_b > 0 else "zero")
            tally["admissions"] += 1; tally[f"overlap_{cat}"] += 1; tally["block_in_every_prompt"] += in_prompt
            tally["clipped_passages"] += sum(len(p.text) > CLIP for p in shown)
            out.append({"cohort": seed, "dataset": key[0], "example_id": key[1], "question": e.question, "answer": arm["answer"],
                        "reason": arm["reason"], "recovered_by_retry": bool(arm["notes"].get("recovered_by_retry")),
                        "answer_type": row["signature"]["answer_type"], "question_family": row["signature"]["question_family"],
                        "benchmark_type": (getattr(e, "metadata", None) or {}).get("type"),
                        "em_B": em_b, "f1_B": f1_b, "em_D": em_d, "f1_D": f1_d, "overlap_B": cat,
                        "references": sorted(gold.refs[key]), "request_ids": rids, "final_request_id": rids[-1],
                        "evidence": [{**x, "chars_shown": min(len(p.text), CLIP) + (3 if len(p.text) > CLIP else 0)} for x, p in zip(arm["evidence"], shown)],
                        "displayed_block": block, "displayed_block_sha256": sha_text(block), "block_in_every_prompt": in_prompt,
                        "e0_pids": row["e0"], "added_pids": arm["added"]})
    W.joinpath("records").mkdir(exist_ok=True)
    with (W / "records/recovered_answers.jsonl").open("w", encoding="utf-8") as f:
        for r in out: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    by = Counter((r["cohort"], r["overlap_B"]) for r in out)
    rep = {"inputs_hash_checked": n_hashed, **tally, "by_cohort": {s: {c: by[(s, c)] for c in ("exact", "partial", "zero")} for s in COHORTS},
           "by_dataset": dict(Counter(r["dataset"] for r in out)), "exact_D": sum(r["em_D"] == 1 for r in out),
           "scorer": "variant B: score_v2.GoldV2 + archived 2Wiki alias patch, scorer 'project'; em_D/f1_D: scorer 'official'"}
    (W / "records/reconciliation.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
