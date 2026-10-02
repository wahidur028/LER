"""AV5: build the blinded human-audit package from FINAL LER-v2 matched-arm outputs.

Eligible questions: triggers where at least one arm (LER_MATCHED, POOL_MATCHED) admitted an answer.
Stratum per question = (dataset, category), category by priority:
  one_arm_only   exactly one arm admitted
  has_zero       some admitted output has zero token overlap with gold
  has_partial    some admitted output has partial overlap
  all_exact      every admitted output is an exact match
Sampling: census if eligible <= target; otherwise proportional allocation with a per-stratum floor,
uniform within stratum, fixed seed; the selection probability of every stratum is recorded so estimates
can be weighted. EVERY admitted output of a sampled question becomes an item (both arms when both admit).
Items show the EXACT evidence block of the request whose answer was used (extracted from the logged
prompt: what the model saw, clipped as rendered), never a title lookup. Items are shuffled and carry no
arm or gold information; the key is written separately.

    python tkde_validation/av5_build_package.py --root . --run reports/ler_tkde_validation_v1/AV2_AV3/cohort101 --cohort-seed 101
"""
from __future__ import annotations
import argparse, csv, hashlib, json, random, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
ARMS = ("LER_MATCHED", "POOL_MATCHED")


def evidence_block(prompt: str) -> str:
    """The rendered evidence exactly as sent: text between 'Evidence:\\n' and the trailing 'Support:' cue."""
    i = prompt.rfind("\nEvidence:\n")
    j = prompt.rfind("\n\nSupport:")
    if i < 0 or j < 0 or j <= i: raise ValueError("evidence block not found in logged prompt")
    return prompt[i + len("\nEvidence:\n"): j]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True); ap.add_argument("--cohort-seed", type=int, required=True)
    ap.add_argument("--target", type=int, default=150); ap.add_argument("--floor", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20261002)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(); root = a.root.resolve(); sys.path.insert(0, str(root))
    from score_v2 import GoldV2, jl, nf
    run = a.run if a.run.is_absolute() else root / a.run
    if "STATUS=COMPLETE" not in (run / "status.txt").read_text():
        raise SystemExit("run not complete: AV5 must be built on finalized predictions")
    out = a.out or (root / "reports/ler_tkde_validation_v1/annotation"); out.mkdir(parents=True, exist_ok=True)
    U = root / "reports/recover_untouched_test_v1"
    gold = GoldV2([(ds, U / f"cohorts/seed{a.cohort_seed}/{ds}_test500_seed{a.cohort_seed}.jsonl") for ds in ("hotpotqa", "2wiki", "musique")])
    R = {(r["dataset"], r["example_id"]): r for r in jl(run / "repair.jsonl")}
    Q = {r["request_id"]: r for r in jl(run / "requests.jsonl")}
    B = {(r["dataset"], r["example_id"]): r for r in jl(run / "backbone.jsonl")}

    elig, cat_of, outs = [], {}, {}
    for k, r in R.items():
        adm = []
        for arm in ARMS:
            x = r["arms"][arm]
            if nf(x["answer"]): continue
            em, f1 = gold.score(k, x["answer"])
            ov = "exact" if em == 1 else ("partial" if f1 > 0 else "zero")
            # the request whose answer was used: the retry if it recovered, else the first
            reqs = [Q[i] for i in x["cost"]["request_ids"] if i in Q]
            used = reqs[-1] if x.get("notes", {}).get("recovered_by_retry") else reqs[0]
            adm.append({"arm": arm, "answer": x["answer"], "overlap": ov, "em": em, "f1": f1,
                        "evidence": evidence_block(used["prompt"]), "request_id": used["request_id"],
                        "prompt_sha256": used["prompt_sha256"], "quote": x.get("quote", "")})
        if not adm: continue
        cats = {o["overlap"] for o in adm}
        cat = ("one_arm_only" if len(adm) == 1 else "has_zero" if "zero" in cats else "has_partial" if "partial" in cats else "all_exact")
        elig.append(k); cat_of[k] = (k[0], cat); outs[k] = adm

    strata = defaultdict(list)
    for k in sorted(elig): strata[cat_of[k]].append(k)
    rng = random.Random(a.seed)
    N = len(elig)
    if N <= a.target:
        alloc = {s: len(v) for s, v in strata.items()}; design = "census"
    else:
        alloc = {s: min(len(v), max(a.floor, round(a.target * len(v) / N))) for s, v in strata.items()}
        design = "stratified, proportional with floor"
    sampled = []
    for s, v in sorted(strata.items()):
        pick = sorted(rng.sample(v, alloc[s])) if alloc[s] < len(v) else list(v)
        sampled += [(k, s) for k in pick]
    probs = {f"{s[0]}|{s[1]}": {"N": len(strata[s]), "n": alloc[s], "pi": alloc[s] / len(strata[s])} for s in strata}

    items = []
    for k, s in sampled:
        for o in outs[k]:
            items.append({"k": k, "s": s, **o})
    rng.shuffle(items)
    sheet, key = [], []
    for n, it in enumerate(items, start=1):
        iid = f"H{n:04d}"
        q = B[it["k"]]["question"]
        sheet.append({"item_id": iid, "question": q, "proposed_answer": it["answer"], "evidence": it["evidence"],
                      "evidence_sha256": hashlib.sha256(it["evidence"].encode()).hexdigest()})
        key.append({"item_id": iid, "dataset": it["k"][0], "example_id": it["k"][1], "arm": it["arm"],
                    "stratum": f"{it['s'][0]}|{it['s'][1]}", "pi": probs[f"{it['s'][0]}|{it['s'][1]}"]["pi"],
                    "benchmark_overlap": it["overlap"], "benchmark_em": it["em"], "benchmark_f1": round(it["f1"], 4),
                    "request_id": it["request_id"], "prompt_sha256": it["prompt_sha256"]})
    (out / "items_v2.json").write_text(json.dumps({"version": "AV5-v2", "n_items": len(sheet), "items": sheet}, ensure_ascii=False, indent=1))
    with (out / "key_v2.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, fieldnames=list(key[0])); w.writeheader(); [w.writerow(r) for r in key]
    manifest = {"run": str(run), "design": design, "target_questions": a.target, "floor": a.floor, "seed": a.seed,
                "eligible_questions": N, "sampled_questions": len(sampled), "items": len(sheet),
                "items_by_arm": dict(Counter(r["arm"] for r in key)), "items_by_overlap": dict(Counter(r["benchmark_overlap"] for r in key)),
                "strata": probs, "evidence_source": "verbatim evidence block of the logged request whose answer was used",
                "deduplication": "none needed: the two arms never share the displayed evidence (LER shows 6 passages, POOL the whole pool)"}
    (out / "AV5_SAMPLING_MANIFEST.json").write_text(json.dumps(manifest, indent=1))
    # input validation: every quote that the run found in its evidence must be findable in the displayed block
    import re
    def n_(t):
        t = str(t or "").lower().strip(); t = re.sub(r"\b(a|an|the)\b", " ", t); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()
    bad = []
    for it, sh in zip(items, sheet):
        x = R[it["k"]]["arms"][it["arm"]]
        if x.get("quote_found") and n_(it["quote"]) and n_(it["quote"])[:60] not in n_(sh["evidence"]):
            # the reader's quote check joins unclipped passages with spaces and accepts a 60-character prefix,
            # so a quote can pass by running across two adjacent passages; classify instead of assuming a cause
            sents = [n_(z) for z in re.split(r"(?<=[.!?])\s+", it["quote"]) if n_(z)]
            shown = all(z in n_(sh["evidence"]) for z in sents)
            bad.append({"item_id": sh["item_id"],
                        "reason": "spans_passages_all_text_displayed" if shown else "quote_text_not_displayed"})
    (out / "AV5_INPUT_VALIDATION.json").write_text(json.dumps({
        "items": len(sheet), "evidence_from_logged_prompt": True,
        "items_whose_recorded_quote_is_not_in_displayed_evidence": bad,
        "note": ("Annotators never see the quote. The reader's quote_found check runs on unclipped passages joined "
                 "by spaces with a 60-character prefix rule, so a quote can pass by running across two adjacent "
                 "passages. 'spans_passages_all_text_displayed': every quote sentence is in the displayed block; "
                 "'quote_text_not_displayed': some quote sentence is not (beyond the 1,800-character clip, or not verbatim).")}, indent=1))
    print(json.dumps(manifest, indent=1)); print("quote/display mismatches:", len(bad))


if __name__ == "__main__":
    main()
