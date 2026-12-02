#!/usr/bin/env python3
"""P1b evaluation (CPU): LER-A (learned adaptive budget 1..6) vs LER fixed k = 1..6, local repair and always-on.
Plan: p1b/P1B_PLAN.md (frozen sha 55d1182b). Writes p1b/RESULTS.md, results.json, oof.jsonl.
Exactness note: the adaptive path does not depend on tau (tau only decides where to stop), so each question's full
6-step path is computed once per fitted model and every tau is read from it.
"""
from __future__ import annotations
import hashlib, json, math, random, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
from pa_core import Q, fixed_k                                              # noqa: E402
from pa_learned import Logit, LER_ONLY, training_rows, adaptive, fixed_learned, clue_list   # noqa: E402

P1B = ROOT / "reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1b"
TAUS = tuple(round(0.02 * i, 2) for i in range(1, 50)); KMAX = 6; KMIN = 1
SEED_CV, SEED_BOOT, REP = 20261127, 20261002, 20000
DSS = ("hotpotqa", "2wiki", "musique")


class Item:
    def __init__(self, r):
        self.r = r; self.key = (r["dataset"], r["example_id"]); self.ds = r["dataset"]
        self.q = Q(r["question"], {p["pid"]: {"title": p["title"], "text": p["text"], "pool_index": p["pool_index"]} for p in r["pool"]},
                   list(r["e0"]), list(r["hops"]), r["q0"])
        self.groups = [set(g) for g in r["gold_groups"]]; e0 = set(r["e0"])
        self.missing = [g for g in self.groups if not (g & e0)]
        ex, ce0, cc = r["extract"], r["ce0"], r["ce_clue"]
        self.extract = lambda h, pid: tuple(ex[str(h)][pid]) if pid in ex.get(str(h), {}) else None
        self.ce = lambda k, pid: ce0[pid] if k == "q0" else cc[k][pid]

    def full(self, added): ev = set(self.r["e0"]) | set(added); return all(g & ev for g in self.groups)


def cut(path, tau):
    """path = [(pid, p_top_t, stopped_by_pool)] for t = 0..; stop at the first t >= KMIN with p < tau."""
    added = []
    for t, (pid, p) in enumerate(path):
        if t >= KMIN and p < tau: return added, t          # stop check at step t read clues from E0 + t added
        added.append(pid)
    return added, max(0, len(added) - 1)


def full_path(it, model, use_clues):
    added, trace, _ = adaptive(it.q, it.extract, it.ce, model, tau=-1.0, k_min=KMIN, k_max=KMAX, use_clues=use_clues)
    return [(pid, p) for pid, p in trace]


def pick_tau(items, paths, target):
    rows = []
    for tau in TAUS:
        res = [cut(paths[it.key], tau)[0] for it in items]
        rows.append((tau, sum(it.full(a) for it, a in zip(items, res)), sum(map(len, res)) / len(items)))
    ok = [r for r in rows if r[1] >= target]
    return (min(ok, key=lambda r: (r[2], -r[0])) if ok else max(rows, key=lambda r: (r[1], -r[2])))[0]


def boot(items, vecs, fn):
    """Paired stratified bootstrap: vecs = dict name -> per-question array; fn(means dict) -> statistic."""
    rng = np.random.default_rng(SEED_BOOT); strata = defaultdict(list)
    for i, it in enumerate(items): strata[it.ds].append(i)
    V = {k: np.asarray(v, float) for k, v in vecs.items()}; S = {k: np.zeros(REP) for k in V}
    for idx in strata.values():
        idx = np.asarray(idx); draw = idx[rng.integers(0, len(idx), size=(REP, len(idx)))]
        for k in V: S[k] += V[k][draw].sum(1)
    n = len(items); stat = np.sort(fn({k: S[k] / n for k in S}))
    obs = float(fn({k: np.array([V[k].mean()]) for k in V})[0])
    return obs, [float(stat[max(0, int(0.025 * (REP - 1)))]), float(stat[min(REP - 1, int(0.975 * (REP - 1)))])]


def interp(line, x):
    """Piecewise-linear fixed-k line, line[k-1] = support at k; x may be an array."""
    x = np.clip(np.asarray(x, float), 1.0, float(KMAX)); i = np.minimum(np.floor(x).astype(int), KMAX - 1)
    L = np.asarray(line, float)                       # (KMAX,) or (KMAX, R): one support value per k and replicate
    if L.ndim == 1: lo, hi = L[i - 1], L[i]
    else: c = np.arange(L.shape[1]); lo, hi = L[i - 1, c], L[i, c]
    return lo + (x - i) * (hi - lo)


def evaluate(name, items, rows_by_key):
    N = len(items)
    eq = sum(fixed_k(it.q, KMAX, it.extract, it.ce, None) == [x["pid"] for x in it.r["ler_ranking"][:KMAX]] for it in items)
    assert eq == N, f"{name}: LER equivalence failed on {N - eq}"
    folds = {}
    for ds in DSS:
        ks = sorted(it.key for it in items if it.ds == ds); random.Random(SEED_CV).shuffle(ks)
        for i, k in enumerate(ks): folds[k] = i % 5
    sel = defaultdict(dict); tau_used = defaultdict(dict); paths_oof = {"full": {}, "ler_only": {}}; fits = {}
    for it in items:
        for k in range(1, KMAX + 1): sel[f"LER k={k}"][it.key] = fixed_k(it.q, k, it.extract, it.ce, None)
    for f in range(5):
        train = [it for it in items if folds[it.key] != f]; test = [it for it in items if folds[it.key] == f]
        tgt = {k: sum(it.full(sel[f"LER k={k}"][it.key]) for it in train) for k in (4, 6)}
        for mname, idx, uc in (("full", tuple(range(7)), True), ("ler_only", LER_ONLY, False)):
            X, y = [], []
            for it in train:
                a, b = training_rows(it.q, it.extract, it.ce, [sorted(g) for g in it.groups], use_clues=uc); X += a; y += b
            model = Logit(idx).fit(X, y)
            ptr = {it.key: full_path(it, model, uc) for it in train}
            t4, t6 = pick_tau(train, ptr, tgt[4]), pick_tau(train, ptr, tgt[6])
            tau_used[mname][f] = {"OP4": t4, "OP6": t6}
            fits.setdefault(f, {})[mname] = {"weights": [round(float(w), 4) for w in model.w], "kept": model.keep.tolist(), "n_rows": len(y), "pos_rate": float(np.mean(y))}
            for it in test:
                pth = full_path(it, model, uc); paths_oof[mname][it.key] = pth
                for op, tau in (("OP4", t4), ("OP6", t6)):
                    sel[f"LER-A {mname} {op}"][it.key] = cut(pth, tau)[0]
                if mname == "full": sel["Fixed-2 learned"][it.key] = fixed_learned(it.q, 2, it.extract, it.ce, model)
    # metrics
    tpp = np.mean([rows_by_key[it.key]["time_s"]["extract_per_prompt"] for it in items])
    tce = np.mean([rows_by_key[it.key]["time_s"]["clue_ce_per_pair"] for it in items if rows_by_key[it.key]["n_clue_queries"]])
    comp = [it for it in items if not it.missing]; inc = [it for it in items if it.missing]
    res = {}
    for arm, m in sel.items():
        k = [len(m[it.key]) for it in items]; uses_flan = "ler_only" not in arm and not arm.startswith("LER k=")
        prompts, pairs = [], []
        for it in items:
            nc = len(it.q.pool) - len(it.q.e0)
            if not uses_flan: prompts.append(0); pairs.append(nc); continue
            if arm == "Fixed-2 learned": T = 0
            else:
                op = arm.split()[-1]; T = cut(paths_oof["full"][it.key], tau_used["full"][folds[it.key]][op])[1]
            ev = list(it.q.e0) + list(m[it.key])[:T]
            prompts.append(len(it.q.hops) * len(ev)); pairs.append(nc * (1 + len(clue_list(it.q, ev, it.extract))))
        res[arm] = {"full_support": float(np.mean([it.full(m[it.key]) for it in items])),
                    "full_support_incomplete_e0": float(np.mean([it.full(m[it.key]) for it in inc])) if inc else None,
                    "recall_missing_groups": sum(sum(bool(g & set(m[it.key])) for g in it.missing) for it in inc) / max(1, sum(len(it.missing) for it in inc)),
                    "precision_added": sum(sum(any(a in g for g in it.groups) for a in m[it.key]) for it in items) / max(1, sum(k)),
                    "avg_k": float(np.mean(k)), "avg_k_complete_e0": float(np.mean([len(m[it.key]) for it in comp])) if comp else None,
                    "avg_k_incomplete_e0": float(np.mean([len(m[it.key]) for it in inc])) if inc else None,
                    "k_dist": dict(sorted(Counter(k).items())),
                    "by_dataset": {ds: float(np.mean([it.full(m[it.key]) for it in items if it.ds == ds])) for ds in DSS},
                    "flan_prompts_per_q": float(np.mean(prompts)), "ce_pairs_per_q": float(np.mean(pairs)),
                    "est_inline_s": float(np.mean(prompts) * tpp + np.mean(pairs) * tce)}
    line = [res[f"LER k={k}"]["full_support"] for k in range(1, KMAX + 1)]
    fv = lambda arm: [float(it.full(sel[arm][it.key])) for it in items]
    kv = lambda arm: [float(len(sel[arm][it.key])) for it in items]
    base = {f"L{k}": fv(f"LER k={k}") for k in range(1, KMAX + 1)}
    con = {}
    for arm in ("LER-A full OP4", "LER-A full OP6", "LER-A ler_only OP4", "LER-A ler_only OP6"):
        vec = {**base, "s": fv(arm), "k": kv(arm)}
        con[f"{arm}: support minus fixed-k line"] = boot(items, vec, lambda M: M["s"] - interp([M[f"L{k}"] for k in range(1, KMAX + 1)], M["k"]))
    for op in ("OP4", "OP6"):
        vec = {"a": fv(f"LER-A full {op}"), "b": fv(f"LER-A ler_only {op}"), "ka": kv(f"LER-A full {op}"), "kb": kv(f"LER-A ler_only {op}")}
        con[f"{op}: support full - ler_only"] = boot(items, vec, lambda M: M["a"] - M["b"])
        con[f"{op}: avg k full - ler_only"] = boot(items, vec, lambda M: M["ka"] - M["kb"])
    con["Fixed-2 learned - LER k=2"] = boot(items, {"a": fv("Fixed-2 learned"), "b": base["L2"]}, lambda M: M["a"] - M["b"])
    frontier = {}
    for mname in ("full", "ler_only"):
        frontier[mname] = [(tau, float(np.mean([it.full(cut(paths_oof[mname][it.key], tau)[0]) for it in items])),
                            float(np.mean([len(cut(paths_oof[mname][it.key], tau)[0]) for it in items]))) for tau in TAUS]
    r4, r6 = res["LER-A full OP4"], res["LER-A full OP6"]
    g3 = {}
    for op in ("OP4", "OP6"):
        d, ci = con[f"{op}: support full - ler_only"]; dk, cik = con[f"{op}: avg k full - ler_only"]
        g3[op] = bool(ci[0] > 0 or (ci[0] <= 0 <= ci[1] and cik[1] < 0))
    gate = {"G1 OP4 >= LER k4 - 0.010 with avg k <= 3.0": bool(r4["full_support"] >= line[3] - 0.010 and r4["avg_k"] <= 3.0),
            "G1 OP6 >= LER k6 - 0.010 with avg k <= 4.5": bool(r6["full_support"] >= line[5] - 0.010 and r6["avg_k"] <= 4.5),
            "G2 above fixed-k line (OP4 or OP6, CI > 0)": bool(con["LER-A full OP4: support minus fixed-k line"][1][0] > 0 or con["LER-A full OP6: support minus fixed-k line"][1][0] > 0),
            "G3 FLAN needed (OP4 or OP6)": bool(g3["OP4"] or g3["OP6"])}
    gate["PASS (G1 both and G2)"] = bool(gate["G1 OP4 >= LER k4 - 0.010 with avg k <= 3.0"] and gate["G1 OP6 >= LER k6 - 0.010 with avg k <= 4.5"] and gate["G2 above fixed-k line (OP4 or OP6, CI > 0)"])
    return {"n": N, "n_incomplete_e0": len(inc), "equivalence_LER_top6": f"{eq}/{N}", "arms": res,
            "contrasts": {k: {"delta": v[0], "ci95": v[1]} for k, v in con.items()}, "frontier": frontier,
            "tau_used": tau_used, "fits": fits, "gate": gate,
            "time_per_flan_prompt_s": float(tpp), "time_per_ce_pair_s": float(tce)}, folds, sel


def main() -> int:
    feat = Path(sys.argv[1]) if len(sys.argv) > 1 else P1B / "features.jsonl"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else P1B; out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in feat.open()]; rows = [r for r in rows if not r["su_overlap"]]
    by = {(r["dataset"], r["example_id"]): r for r in rows}; items = [Item(r) for r in rows]
    R = {}; L = []
    for name, pop in (("local_repair", [it for it in items if it.r["is_trigger"]]), ("always_on", items)):
        R[name], folds, sel = evaluate(name, pop, by)
        with (out / f"oof_{name}.jsonl").open("w") as h:
            for it in pop: h.write(json.dumps({"key": it.key, "fold": folds[it.key], "incomplete_e0": bool(it.missing), **{a: sel[a][it.key] for a in sel}}) + "\n")
        r = R[name]; L += [f"## {name} ({r['n']} dev questions; {r['n_incomplete_e0']} with gold missing from E0; LER equivalence {r['equivalence_LER_top6']})", "",
                          "| Arm | Full support | Support (E0 incomplete) | Recall missing | Precision added | Avg k | Avg k E0 complete / incomplete | k distribution | HotpotQA / 2Wiki / MuSiQue | FLAN prompts/q | CE pairs/q | Est. s |",
                          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm in [f"LER k={k}" for k in range(1, KMAX + 1)] + ["Fixed-2 learned", "LER-A full OP4", "LER-A full OP6", "LER-A ler_only OP4", "LER-A ler_only OP6"]:
            a = r["arms"][arm]; bd = a["by_dataset"]; f2 = lambda x: "-" if x is None else f"{x:.2f}"
            L.append(f"| {arm} | {a['full_support']:.4f} | {a['full_support_incomplete_e0'] if a['full_support_incomplete_e0'] is None else round(a['full_support_incomplete_e0'], 4)} | {a['recall_missing_groups']:.4f} | {a['precision_added']:.4f} | {a['avg_k']:.2f} | {f2(a['avg_k_complete_e0'])} / {f2(a['avg_k_incomplete_e0'])} | {a['k_dist']} | {bd['hotpotqa']:.3f} / {bd['2wiki']:.3f} / {bd['musique']:.3f} | {a['flan_prompts_per_q']:.1f} | {a['ce_pairs_per_q']:.1f} | {a['est_inline_s']:.2f} |")
        L += ["", "| Contrast | Δ | 95% CI |", "|---|---|---|"] + [f"| {k} | {v['delta']:+.4f} | [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}] |" for k, v in r["contrasts"].items()]
        L += ["", "Gate: " + "; ".join(f"{k}: **{v}**" for k, v in r["gate"].items()), "",
              "tau per fold: " + json.dumps(r["tau_used"]), ""]
    meta = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "pa_learned_sha256": hashlib.sha256((HERE / "pa_learned.py").read_bytes()).hexdigest(),
            "pa_core_sha256": hashlib.sha256((HERE / "pa_core.py").read_bytes()).hexdigest(),
            "features_sha256": hashlib.sha256(feat.read_bytes()).hexdigest(),
            "plan_sha256": hashlib.sha256((P1B / "P1B_PLAN.md").read_bytes()).hexdigest()}
    (out / "results.json").write_text(json.dumps({**R, "meta": meta}, indent=1, default=str))
    (out / "RESULTS.md").write_text("# P1b results: LER-A offline dev test (out of fold)\n\n" + "\n".join(L) + "\n"); print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
