#!/usr/bin/env python3
"""P1 evaluation (CPU): out-of-fold PA-LER arms vs LER on cached dev features, bootstrap, gate G1.
Plan: reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1/P1_PLAN.md (frozen). Writes RESULTS.md, results.json, oof.jsonl.
"""
from __future__ import annotations
import hashlib, json, math, random, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
from pa_core import Q, Params, fixed_k, adaptive, gather_clues, pa_scores, logit, sig   # noqa: E402

P1 = ROOT / "reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1"
FLOORS = (0.5, 0.7, 0.8, 0.9, 0.95); PI0S = (0.25, 0.5, 1.0, 2.0, 4.0)
TAUS = tuple(round(0.05 * i, 2) for i in range(1, 20)); VARIANTS = [(r, km) for r in ("R1", "R2") for km in (1, 2)]
SEED_CV, SEED_BOOT, REP = 20261127, 20261002, 20000


class Item:
    def __init__(self, r):
        self.r = r; self.key = (r["dataset"], r["example_id"]); self.ds = r["dataset"]
        self.q = Q(r["question"], {p["pid"]: {"title": p["title"], "text": p["text"], "pool_index": p["pool_index"]} for p in r["pool"]},
                   list(r["e0"]), list(r["hops"]), r["q0"])
        self.groups = [set(g) for g in r["gold_groups"]]
        e0 = set(r["e0"]); self.missing = [g for g in self.groups if not (g & e0)]
        ex = r["extract"]; self.extract = lambda h, pid: tuple(ex[str(h)][pid]) if pid in ex.get(str(h), {}) else None
        ce0, cc, cf = r["ce0"], r["ce_clue"], r["ce_full"]
        self.ce = lambda k, pid: ce0[pid] if k == "q0" else cc[k][pid]
        self.ce_full = lambda k, pid: cf[pid] if k == "q0" else cc[k][pid]

    def full(self, added):
        ev = set(self.r["e0"]) | set(added); return all(g & ev for g in self.groups)

    def rec(self, added):
        return (sum(bool(g & set(added)) for g in self.missing), len(self.missing))

    def prec(self, added):
        gp = set().union(*self.groups) if self.groups else set(); return (sum(a in gp for a in added), len(added))


class Counting:
    """Wraps extract/ce to count the unique model calls an online run would make."""
    def __init__(self, it): self.it, self.ex, self.cep = it, set(), set()
    def extract(self, h, pid): self.ex.add((h, pid)); return self.it.extract(h, pid)
    def ce(self, k, pid): self.cep.add((k, pid)); return self.it.ce(k, pid)


def run_fixed(it, k, p):
    return fixed_k(it.q, k, it.extract, it.ce, p)


def fit_platt(items, p):
    xs, ys = [], []
    for it in items:
        cands = [d for d in it.q.pool if d not in set(it.q.e0)]
        if not cands: continue
        s = pa_scores(cands, gather_clues(it.q, it.q.e0, it.extract, p.floor, p.max_clues), it.ce, p.pi0)
        mp = set().union(*it.missing) if it.missing else set()
        for d in cands: xs.append(logit(s[d])); ys.append(1.0 if d in mp else 0.0)
    x, y = np.array(xs), np.array(ys); w = np.zeros(2); X = np.stack([x, np.ones_like(x)], 1)
    for _ in range(50):                                     # Newton-Raphson, tiny ridge for stability
        pr = 1 / (1 + np.exp(-X @ w)); g = X.T @ (pr - y) + 1e-6 * w
        H = (X * (pr * (1 - pr))[:, None]).T @ X + 1e-6 * np.eye(2); step = np.linalg.solve(H, g); w -= step
        if np.abs(step).max() < 1e-9: break
    return float(w[0]), float(w[1])


def fit_fold(train, fs_ler4_train):
    best = None
    for fl in FLOORS:
        for pi0 in PI0S:
            p = Params(floor=fl, pi0=pi0); fs = sum(it.full(run_fixed(it, 2, p)) for it in train)
            cand = (fs, pi0, fl)
            if best is None or cand > best: best = cand
    _, pi0, fl = best; a, b = fit_platt(train, Params(floor=fl, pi0=pi0))
    taus = {}
    for rule, km in VARIANTS:
        rows = []
        for tau in TAUS:
            p = Params(floor=fl, pi0=pi0, a=a, b=b, tau=tau, k_min=km, rule=rule)
            res = [adaptive(it.q, it.extract, it.ce, p)[0] for it in train]
            rows.append((tau, sum(it.full(x) for it, x in zip(train, res)), sum(map(len, res)) / len(train)))
        ok = [r for r in rows if r[1] >= fs_ler4_train]
        taus[(rule, km)] = (min(ok, key=lambda r: (r[2], -r[0])) if ok else max(rows, key=lambda r: (r[1], -r[2])))[0]
    return {"floor": fl, "pi0": pi0, "a": a, "b": b, "taus": taus}


def boot(items, a_vals, b_vals):
    """Paired stratified (dataset) bootstrap of the pooled difference mean(a - b); numpy stream, seed 20261002."""
    rng = np.random.default_rng(SEED_BOOT); d = np.array(a_vals, float) - np.array(b_vals, float)
    strata = defaultdict(list)
    for i, it in enumerate(items): strata[it.ds].append(i)
    tot = np.zeros(REP)
    for idx in strata.values():
        idx = np.array(idx); tot += d[idx][rng.integers(0, len(idx), size=(REP, len(idx)))].sum(1)
    s = np.sort(tot / len(items)); n = REP
    return float(d.mean()), [float(s[max(0, int(0.025 * (n - 1)))]), float(s[min(n - 1, int(0.975 * (n - 1)))])]


def main() -> int:
    global P1
    feat = Path(sys.argv[1]) if len(sys.argv) > 1 else P1 / "features.jsonl"
    if len(sys.argv) > 2: P1 = Path(sys.argv[2]); P1.mkdir(parents=True, exist_ok=True)   # test output dir
    rows = [json.loads(l) for l in feat.open()]
    items = [Item(r) for r in rows if not r["su_overlap"]]; N = len(items)
    # equivalence: plain LER through pa_core == the cached v2 ler_select ranking (top 4), every trigger
    eq = sum(run_fixed(it, 4, None) == [x["pid"] for x in it.r["ler_ranking"][:4]] for it in items)
    assert eq == N, f"LER equivalence failed on {N - eq} triggers"
    folds = {}
    for ds in sorted({it.ds for it in items}):
        ks = sorted(it.key for it in items if it.ds == ds); random.Random(SEED_CV).shuffle(ks)
        for i, k in enumerate(ks): folds[k] = i % 5
    sel = defaultdict(dict); fits = {}; cost = defaultdict(lambda: [0, 0, 0]); stops = defaultdict(Counter)
    for it in items:
        for k in (1, 2, 3, 4): sel[f"LER k={k}"][it.key] = run_fixed(it, k, None)
        sel["LER-fullE0 k=2"][it.key] = fixed_k(it.q, 2, it.extract, it.ce_full, None)
    for f in range(5):
        train = [it for it in items if folds[it.key] != f]; test = [it for it in items if folds[it.key] == f]
        fs4 = sum(it.full(sel["LER k=4"][it.key]) for it in train)
        fp = fit_fold(train, fs4); fits[f] = {**fp, "taus": {f"{r} kmin={k}": t for (r, k), t in fp["taus"].items()}}
        for it in test:
            p = Params(floor=fp["floor"], pi0=fp["pi0"])
            for k in (1, 2, 3, 4):
                c = Counting(it); sel[f"PA k={k}"][it.key] = fixed_k(it.q, k, c.extract, c.ce, p)
                cost[f"PA k={k}"][0] += len(c.ex); cost[f"PA k={k}"][1] += len(c.cep); cost[f"PA k={k}"][2] += 1
            for rule, km in VARIANTS:
                name = f"PA-adaptive {rule} kmin={km}"
                pa = Params(floor=fp["floor"], pi0=fp["pi0"], a=fp["a"], b=fp["b"], tau=fp["taus"][(rule, km)], k_min=km, rule=rule)
                c = Counting(it); added, _, stop = adaptive(it.q, c.extract, c.ce, pa)
                sel[name][it.key] = added; stops[name][stop] += 1
                cost[name][0] += len(c.ex); cost[name][1] += len(c.cep); cost[name][2] += 1
    for k in (1, 2, 3, 4):
        for it in items: cost[f"LER k={k}"][1] += len(it.q.pool) - len(it.q.e0); cost[f"LER k={k}"][2] += 1
    tpp = np.mean([r["time_s"]["extract_per_prompt"] for r in rows]); tce = np.mean([r["time_s"]["clue_ce_per_pair"] for r in rows if r["n_clue_queries"]])
    miss_items = [it for it in items if it.missing]
    res = {}
    for name, m in sel.items():
        fsv = [it.full(m[it.key]) for it in items]; rc = [it.rec(m[it.key]) for it in miss_items]; pr = [it.prec(m[it.key]) for it in items]
        ex_n, ce_n, n = cost[name]
        res[name] = {"full_support": sum(fsv) / N, "full_support_missing_subset": sum(it.full(m[it.key]) for it in miss_items) / max(1, len(miss_items)),
                     "recall_missing_groups": sum(a for a, _ in rc) / max(1, sum(b for _, b in rc)),
                     "precision_added": sum(a for a, _ in pr) / max(1, sum(b for _, b in pr)),
                     "avg_k": sum(len(m[it.key]) for it in items) / N, "k_dist": dict(sorted(Counter(len(m[it.key]) for it in items).items())),
                     "by_dataset": {ds: sum(it.full(m[it.key]) for it in items if it.ds == ds) / max(1, sum(it.ds == ds for it in items)) for ds in ("hotpotqa", "2wiki", "musique")},
                     "extract_prompts_per_q": ex_n / max(1, n), "ce_pairs_per_q": ce_n / max(1, n),
                     "est_inline_s": ex_n / max(1, n) * tpp + ce_n / max(1, n) * tce,
                     "stops": dict(stops.get(name, {}))}
    vec = lambda name: [it.full(sel[name][it.key]) for it in items]
    con = {"PA k=2 - LER k=2": boot(items, vec("PA k=2"), vec("LER k=2")),
           "PA k=2 - LER-fullE0 k=2": boot(items, vec("PA k=2"), vec("LER-fullE0 k=2")),
           "LER-fullE0 k=2 - LER k=2": boot(items, vec("LER-fullE0 k=2"), vec("LER k=2"))}
    for rule, km in VARIANTS:
        nm = f"PA-adaptive {rule} kmin={km}"; con[f"{nm} - LER k=4"] = boot(items, vec(nm), vec("LER k=4"))
    line = [res[f"LER k={k}"]["full_support"] for k in (1, 2, 3, 4)]
    def interp(x):
        x = min(max(x, 1.0), 4.0); i = min(int(math.floor(x)), 3); return line[i - 1] + (x - i) * (line[i] - line[i - 1])
    margins = {nm: res[nm]["full_support"] - interp(res[nm]["avg_k"]) for nm in res if nm.startswith("PA-adaptive")}
    best_ad = max(margins, key=margins.get)
    d2, ci2 = con["PA k=2 - LER k=2"]
    gate = {"G1.1 PA k=2 - LER k=2 >= +0.030 and CI excludes 0": bool(d2 >= 0.030 and ci2[0] > 0),
            f"G1.2 best adaptive ({best_ad}) above LER fixed-k line": bool(margins[best_ad] > 0),
            "G1.3 PA k=2 - LER-fullE0 k=2 > 0": bool(con["PA k=2 - LER-fullE0 k=2"][0] > 0)}
    gate["PASS"] = all(gate.values())
    out = {"n": N, "n_missing_subset": len(miss_items), "equivalence_LER_top4": f"{eq}/{N}", "fits": {str(k): {**v, "taus": v["taus"]} for k, v in fits.items()},
           "arms": res, "contrasts_full_support": {k: {"delta": v[0], "ci95": v[1]} for k, v in con.items()},
           "adaptive_margin_vs_LER_line": margins, "gate": gate, "time_per_extract_prompt_s": float(tpp), "time_per_ce_pair_s": float(tce),
           "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "pa_core_sha256": hashlib.sha256((HERE / "pa_core.py").read_bytes()).hexdigest(),
           "features_sha256": hashlib.sha256(feat.read_bytes()).hexdigest()}
    (P1 / "results.json").write_text(json.dumps(out, indent=1, default=str))
    with (P1 / "oof.jsonl").open("w") as h:
        for it in items: h.write(json.dumps({"key": it.key, "fold": folds[it.key], "missing": len(it.missing), **{nm: sel[nm][it.key] for nm in sel}}) + "\n")
    order = [f"LER k={k}" for k in (1, 2, 3, 4)] + ["LER-fullE0 k=2"] + [f"PA k={k}" for k in (1, 2, 3, 4)] + [f"PA-adaptive {r} kmin={k}" for r, k in VARIANTS]
    L = [f"# P1 results: PA-LER offline dev gate ({N} dev triggers; {len(miss_items)} with gold missing from E0)", "",
         f"LER equivalence through pa_core: {eq}/{N}. Out-of-fold (5-fold CV). Plan sha 807b77c8.", "",
         "| Arm | Full support (all) | Full support (E0 missing gold) | Recall of missing groups | Precision of added | Avg k | k distribution | HotpotQA / 2Wiki / MuSiQue | Clue prompts / q | CE pairs / q | Est. inline s |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for nm in order:
        r = res[nm]; bd = r["by_dataset"]
        L.append(f"| {nm} | {r['full_support']:.4f} | {r['full_support_missing_subset']:.4f} | {r['recall_missing_groups']:.4f} | {r['precision_added']:.4f} | {r['avg_k']:.2f} | {r['k_dist']} | "
                 f"{bd['hotpotqa']:.3f} / {bd['2wiki']:.3f} / {bd['musique']:.3f} | {r['extract_prompts_per_q']:.1f} | {r['ce_pairs_per_q']:.1f} | {r['est_inline_s']:.2f} |")
    L += ["", "| Contrast (full support, all triggers) | Δ | 95% CI |", "|---|---|---|"]
    L += [f"| {k} | {v[0]:+.4f} | [{v[1][0]:+.4f}, {v[1][1]:+.4f}] |" for k, v in con.items()]
    L += ["", "Adaptive margin over the LER fixed-k line at its average k: " + ", ".join(f"{k} {v:+.4f}" for k, v in margins.items()), "",
          "Fitted per fold: " + "; ".join(f"f{k}: floor {v['floor']}, pi0 {v['pi0']}, Platt a {v['a']:.3f} b {v['b']:.3f}, tau {v['taus']}" for k, v in fits.items()), "",
          "Stop reasons: " + "; ".join(f"{nm}: {res[nm]['stops']}" for nm in order if res[nm]['stops']), "",
          "## Gate G1", ""] + [f"- {k}: **{v}**" for k, v in gate.items()]
    (P1 / "RESULTS.md").write_text("\n".join(L) + "\n"); print("\n".join(L)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
