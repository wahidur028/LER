"""AV5: score returned HUMAN labels (never model labels). Agreement before adjudication, adjudication
outcomes, and design-weighted estimates per arm.

Inputs: key_v2.csv (item -> arm, stratum, selection probability pi, benchmark overlap), two annotator files
(CSV with item_id, correctness, support[, notes]; or the web page's JSON export), optional adjudication CSV
(item_id, correctness_final, support_final, basis).
Scales  correctness: correct | partial | incorrect | cannot_determine
        support:     full | partial | absent | cannot_determine
Estimates weight each item by 1/pi of its stratum (ratio estimator), with a stratified item bootstrap
(2,000 replicates) for intervals; unweighted figures are reported beside them. Support, correctness and
benchmark overlap are kept as separate measurements.

    python tkde_validation/av5_score_human.py --key annotation/key_v2.csv --a labels_A.csv --b labels_B.csv [--adjudicated adj.csv]
"""
from __future__ import annotations
import argparse, csv, json, random
from collections import Counter, defaultdict
from pathlib import Path

C = ("correct", "partial", "incorrect", "cannot_determine")
S = ("full", "partial", "absent", "cannot_determine")


def load_labels(p: Path) -> dict:
    if p.suffix == ".json":
        d = json.loads(p.read_text()); rows = d.get("verdicts", d)
        return {r["item_id"]: {"correctness": r.get("correct") or r.get("correctness"), "support": r.get("supported") or r.get("support")} for r in rows}
    return {r["item_id"]: {"correctness": r["correctness"].strip(), "support": r["support"].strip()} for r in csv.DictReader(p.open())}


def kappa(x, y, cats):
    n = len(x)
    if n == 0: return None
    po = sum(a == b for a, b in zip(x, y)) / n
    pe = sum((x.count(c) / n) * (y.count(c) / n) for c in cats)
    return None if pe == 1 else (po - pe) / (1 - pe)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--a", type=Path, required=True); ap.add_argument("--b", type=Path, required=True)
    ap.add_argument("--adjudicated", type=Path, default=None); ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    key = {r["item_id"]: r for r in csv.DictReader(a.key.open())}
    A, B = load_labels(a.a), load_labels(a.b)
    both = sorted(set(A) & set(B) & set(key))
    for lab in list(A.values()) + list(B.values()):
        assert lab["correctness"] in C and lab["support"] in S, f"invalid label {lab}"
    res = {"items_in_key": len(key), "labelled_by_both": len(both), "missing": len(set(key) - set(both))}
    for dim, cats in (("correctness", C), ("support", S)):
        x = [A[i][dim] for i in both]; y = [B[i][dim] for i in both]
        res[f"{dim}_agreement"] = sum(p == q for p, q in zip(x, y)) / max(1, len(both))
        res[f"{dim}_kappa"] = kappa(x, y, cats)
        bx = [v == cats[0] for v in x]; by = [v == cats[0] for v in y]
        res[f"{dim}_kappa_binary_{cats[0]}"] = kappa(bx, by, (True, False))
        res[f"{dim}_confusion"] = dict(Counter(f"{p}|{q}" for p, q in zip(x, y)))
    final = {}
    adj = {r["item_id"]: r for r in csv.DictReader(a.adjudicated.open())} if a.adjudicated else {}
    for i in both:
        if A[i] == B[i]: final[i] = {**A[i], "adjudicated": False}
        elif i in adj: final[i] = {"correctness": adj[i]["correctness_final"], "support": adj[i]["support_final"], "adjudicated": True, "basis": adj[i].get("basis", "")}
    res["agreed"] = sum(1 for v in final.values() if not v["adjudicated"])
    res["adjudicated"] = sum(1 for v in final.values() if v["adjudicated"])
    res["unresolved"] = len(both) - len(final)
    est = {}
    rng = random.Random(20261002)
    for arm in sorted({key[i]["arm"] for i in final}):
        ids = [i for i in final if key[i]["arm"] == arm]
        by_s = defaultdict(list)
        for i in ids: by_s[key[i]["stratum"]].append(i)
        def wmean(items, pred):
            w = [1.0 / float(key[i]["pi"]) for i in items]
            return sum(wi for wi, i in zip(w, items) if pred(final[i])) / sum(w) if items else None
        rows = {}
        for name, pred in {"correct": lambda f: f["correctness"] == "correct",
                           "correct_or_partial": lambda f: f["correctness"] in ("correct", "partial"),
                           "incorrect": lambda f: f["correctness"] == "incorrect",
                           "support_full": lambda f: f["support"] == "full",
                           "support_absent": lambda f: f["support"] == "absent"}.items():
            pt = wmean(ids, pred); boots = []
            for _ in range(2000):
                smp = [x for s, v in by_s.items() for x in (rng.choice(v) for _ in v)]
                boots.append(wmean(smp, pred))
            boots.sort()
            rows[name] = {"weighted": pt, "ci95": [boots[49], boots[1949]],
                          "unweighted": sum(1 for i in ids if pred(final[i])) / len(ids)}
        rows["n_items"] = len(ids)
        rows["by_benchmark_overlap"] = {ov: dict(Counter(final[i]["correctness"] for i in ids if key[i]["benchmark_overlap"] == ov))
                                        for ov in ("exact", "partial", "zero")}
        est[arm] = rows
    res["estimates_by_arm"] = est
    out = a.out or a.key.parent / "AV5_HUMAN_SCORES.json"
    out.write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
