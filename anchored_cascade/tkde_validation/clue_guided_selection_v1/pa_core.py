"""PA-LER core: probabilistic clue augmentation + adaptive selection on top of the unchanged LER ranking.

Pure logic, no model calls. Models are reached through two callables, so the same code runs offline (cached features)
and online (live models):
  extract(hop_index, pid) -> (clue_text, confidence) | None    clue for one hop read from one passage
  ce(query_key, pid)      -> float                           cross-encoder logit; query_key "q0" or a canonical clue
Spec: reports/ler_tkde_validation_v1/clue_guided_selection_v1/p1/P1_PLAN.md (section 1).
"""
from __future__ import annotations
import math, re
from dataclasses import dataclass, field

NULLS = {"", "unanswerable", "unknown", "none", "no answer", "not mentioned", "not given", "n a"}


def norm(s) -> str:
    return " ".join(re.sub(r"[^0-9a-z]+", " ", str(s).lower()).split())


def tnorm(t) -> str:                       # copied verbatim from v2_common.tnorm (title-link feature)
    t = str(t or "").lower(); t = re.sub(r"[^a-z0-9\s]", " ", t); return re.sub(r"\s+", " ", t).strip()


def canon(c) -> str:
    """Canonical clue text used in the query (keeps case and accents; trims whitespace and edge punctuation)."""
    return " ".join(str(c).split()).strip(" .,;:")


def sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x)) if x >= 0 else math.exp(x) / (1.0 + math.exp(x))


def logit(p: float, eps: float = 1e-6) -> float:
    p = min(max(p, eps), 1 - eps); return math.log(p / (1 - p))


def clue_query(q0: str, clue: str) -> str:
    return f"{q0}\nClue: {canon(clue)}"


def usable(clue: str | None, question: str) -> bool:
    """Not null and not a copy of the question's own words."""
    if clue is None: return False
    n = norm(clue)
    if n in NULLS or n.startswith("unanswerable") or len(n) < 2: return False
    return f" {n} " not in f" {norm(question)} "


@dataclass
class Q:
    """One trigger: question, pool (pid -> title/text/pool_index), E0 pids (reader order) and hops."""
    question: str
    pool: dict            # pid -> {"title", "text", "pool_index"}
    e0: list
    hops: list
    q0: str = ""
    order_index: dict = field(default_factory=dict)

    def __post_init__(self):
        self.order_index = {pid: v["pool_index"] for pid, v in self.pool.items()}


@dataclass
class Params:
    floor: float = 0.8
    pi0: float = 1.0
    max_clues: int = 6
    a: float = 1.0          # Platt slope on logit S
    b: float = 0.0          # Platt intercept
    tau: float = 0.5
    k_min: int = 2
    k_max: int = 4
    rule: str = "R1"        # R1: stop on low p; R2: also stop when every hop has a confident clue


def linked(q: Q, evidence: list, pid: str) -> bool:
    inc = tnorm(" ".join(q.pool[e]["text"] for e in evidence)); t = tnorm(q.pool[pid]["title"])
    return bool(t) and t in inc


def gather_clues(q: Q, evidence: list, extract, floor: float, max_clues: int) -> list:
    """Usable clues read from the evidence, conf >= floor, dedup by normalized text (max conf), top max_clues."""
    best = {}
    for h in range(len(q.hops)):
        for pid in evidence:
            r = extract(h, pid)
            if not r: continue
            c, conf = r
            if not usable(c, q.question) or conf < floor: continue
            n = norm(c)
            if n not in best or (conf, canon(c)) > (best[n][1], canon(best[n][0])): best[n] = (canon(c), conf, h)
    return sorted(best.values(), key=lambda x: (-x[1], x[0]))[:max_clues]


def pa_scores(cands: list, clues: list, ce, pi0: float) -> dict:
    """S(d) = P(no clue)·σ(CE(q0,d)) + Σ_j P(c_j)·σ(CE(q0+c_j,d)), P ∝ (pi0, conf_1, ...)."""
    Z = pi0 + sum(c[1] for c in clues); w0 = pi0 / Z
    return {d: w0 * sig(ce("q0", d)) + sum(conf / Z * sig(ce(c, d)) for c, conf, _ in clues) for d in cands}


def ler_order(q: Q, cands: list, scores: dict, link_evidence: list) -> list:
    """The unchanged LER ordering key: (linked first, -score, pool index). Link test = v2_common.linked."""
    inc = tnorm(" ".join(q.pool[e]["text"] for e in link_evidence))
    lk = {d: bool(tnorm(q.pool[d]["title"])) and tnorm(q.pool[d]["title"]) in inc for d in cands}
    return sorted(cands, key=lambda d: (0 if lk[d] else 1, -scores[d], q.order_index[d]))


def platt(s: float, p: Params) -> float:
    return sig(p.a * logit(s) + p.b)


def fixed_k(q: Q, k: int, extract, ce, p: Params | None) -> list:
    """One-shot selection. p=None -> plain LER (score σ(CE(q0,d)), order identical to ler_select)."""
    cands = [d for d in q.pool if d not in set(q.e0)]
    clues = [] if p is None else gather_clues(q, q.e0, extract, p.floor, p.max_clues)
    s = pa_scores(cands, clues, ce, 1.0 if p is None else p.pi0)
    return ler_order(q, cands, s, q.e0)[:k]


def hops_resolved(q: Q, evidence: list, extract, floor: float) -> bool:
    for h in range(len(q.hops)):
        ok = False
        for pid in evidence:
            r = extract(h, pid)
            if r and usable(r[0], q.question) and r[1] >= floor: ok = True; break
        if not ok: return False
    return True


def adaptive(q: Q, extract, ce, p: Params) -> tuple[list, list, str]:
    """Add one passage at a time; clues and links are re-read from the growing evidence. Returns (added, trace, stop)."""
    evidence, added, trace, stop = list(q.e0), [], [], "k_max"
    while len(added) < p.k_max:
        cands = [d for d in q.pool if d not in set(evidence)]
        if not cands: stop = "pool_exhausted"; break
        clues = gather_clues(q, evidence, extract, p.floor, p.max_clues)
        s = pa_scores(cands, clues, ce, p.pi0)
        top = ler_order(q, cands, s, evidence)[0]; pt = platt(s[top], p)
        if len(added) >= p.k_min:
            if pt < p.tau: stop = "low_p"; break
            if p.rule == "R2" and hops_resolved(q, evidence, extract, p.floor): stop = "chain_complete"; break
        added.append(top); evidence.append(top)
        trace.append({"pid": top, "p": round(pt, 4), "S": round(s[top], 4), "n_clues": len(clues)})
    return added, trace, stop
