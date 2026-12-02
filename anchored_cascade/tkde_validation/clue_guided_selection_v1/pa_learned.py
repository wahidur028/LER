"""LER-A: adaptive evidence budget with a learned probability (P1b spec, p1b/P1B_PLAN.md section 1).

p(d) = sigmoid(theta . phi(d)), phi from LER's query score and FLAN clue-query scores (no hand filters); LER's order key
(linked to current evidence first, then -p, pool index); add the first passage, then keep adding while p(top) >= tau,
up to k_max. Pure logic: models are reached through extract(hop, pid) and ce(query_key, pid), as in pa_core.
"""
from __future__ import annotations
import math
import numpy as np
from pa_core import Q, canon, norm, tnorm, sig, NULLS

FEATURES = ("ce_q0", "clue_mean", "clue_max", "clue_mean_novel", "linked", "log_n_clues", "step")
LER_ONLY = (0, 4, 6)


def model_null(c: str) -> bool:
    n = norm(c); return n in NULLS or n.startswith("unanswerable")


def novelty(c: str, question: str) -> float:
    t = set(norm(c).split()); qt = set(norm(question).split())
    return 1.0 - len(t & qt) / len(t) if t else 0.0


def clue_list(q: Q, evidence: list, extract) -> list:
    """Every non-null clue read from the evidence: (canonical text, confidence, novelty); dedup by normalized text."""
    best = {}
    for h in range(len(q.hops)):
        for pid in evidence:
            r = extract(h, pid)
            if not r: continue
            c, conf = r
            if model_null(c) or not canon(c): continue
            n = norm(c)
            if n not in best or (conf, canon(c)) > (best[n][1], best[n][0]): best[n] = (canon(c), conf)
    return [(c, conf, novelty(c, q.question)) for c, conf in sorted(best.values())]


def features(q: Q, cands: list, evidence: list, clues: list, ce, step: int) -> dict:
    inc = tnorm(" ".join(q.pool[e]["text"] for e in evidence))
    tot = sum(c[1] for c in clues); totn = sum(c[1] * c[2] for c in clues); out = {}
    for d in cands:
        s = [(conf, nov, sig(ce(c, d))) for c, conf, nov in clues]
        t = tnorm(q.pool[d]["title"])
        out[d] = [ce("q0", d),
                  sum(cf * x for cf, _, x in s) / (1 + tot),
                  max((cf * x for cf, _, x in s), default=0.0),
                  sum(cf * nv * x for cf, nv, x in s) / (1 + totn),
                  1.0 if (t and t in inc) else 0.0,
                  math.log1p(len(clues)),
                  float(step)]
    return out


class Logit:
    """L2 logistic regression on standardized features (sklearn C=1 objective), Newton steps; constant features get weight 0."""
    def __init__(self, idx=tuple(range(len(FEATURES))), C: float = 1.0):
        self.idx, self.C = tuple(idx), C

    def fit(self, X, y):
        X = np.asarray(X, float)[:, self.idx]; y = np.asarray(y, float)
        self.mu = X.mean(0); sd = X.std(0); self.keep = sd > 1e-12; self.sd = np.where(self.keep, sd, 1.0)
        Z = np.hstack([((X - self.mu) / self.sd) * self.keep, np.ones((len(X), 1))]); w = np.zeros(Z.shape[1])
        reg = np.r_[np.full(Z.shape[1] - 1, 1.0 / self.C), 0.0]
        for _ in range(100):
            p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + reg * w
            H = (Z * (p * (1 - p))[:, None]).T @ Z + np.diag(reg + 1e-9); step = np.linalg.solve(H, g); w -= step
            if np.abs(step).max() < 1e-10: break
        self.w = w; return self

    def prob(self, f) -> float:
        x = (np.asarray(f, float)[list(self.idx)] - self.mu) / self.sd * self.keep
        return float(sig(float(x @ self.w[:-1] + self.w[-1])))


def order(q: Q, cands: list, p: dict, evidence: list) -> list:
    inc = tnorm(" ".join(q.pool[e]["text"] for e in evidence))
    lk = {d: bool(tnorm(q.pool[d]["title"])) and tnorm(q.pool[d]["title"]) in inc for d in cands}
    return sorted(cands, key=lambda d: (0 if lk[d] else 1, -p[d], q.order_index[d]))


def training_rows(q: Q, extract, ce, gold_groups: list, use_clues: bool = True):
    """First-step candidates relative to E0; label = in a gold group not covered by E0."""
    ev = list(q.e0); cands = [d for d in q.pool if d not in set(ev)]
    if not cands: return [], []
    F = features(q, cands, ev, clue_list(q, ev, extract) if use_clues else [], ce, 0)
    miss = set().union(*[set(g) for g in gold_groups if not (set(g) & set(ev))]) if gold_groups else set()
    return [F[d] for d in cands], [1.0 if d in miss else 0.0 for d in cands]


def fixed_learned(q: Q, k: int, extract, ce, model: Logit, use_clues: bool = True) -> list:
    ev = list(q.e0); cands = [d for d in q.pool if d not in set(ev)]
    F = features(q, cands, ev, clue_list(q, ev, extract) if use_clues else [], ce, 0)
    p = {d: model.prob(F[d]) for d in cands}
    return order(q, cands, p, ev)[:k]


def adaptive(q: Q, extract, ce, model: Logit, tau: float, k_min: int = 1, k_max: int = 6, use_clues: bool = True):
    ev, added, trace, stop = list(q.e0), [], [], "k_max"
    while len(added) < k_max:
        cands = [d for d in q.pool if d not in set(ev)]
        if not cands: stop = "pool_exhausted"; break
        F = features(q, cands, ev, clue_list(q, ev, extract) if use_clues else [], ce, len(added))
        p = {d: model.prob(F[d]) for d in cands}
        top = order(q, cands, p, ev)[0]
        if len(added) >= k_min and p[top] < tau: stop = "low_p"; break
        added.append(top); ev.append(top); trace.append((top, p[top]))
    return added, trace, stop
