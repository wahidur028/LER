"""Shared helpers for the Oct-27 closure recomputations (CPU only; reads archived records; never writes into them).

Root resolution (4d of the closure brief): --root CLI flag, else LER_PROJECT_ROOT, else the server default.
The root must contain the archived study records (reports/ler_tkde_validation_v1/...) and the scorer
(RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py or anchored_cascade/tkde_validation/score_v2.py).
Every script lists the inputs it needs and exits with code 2 naming the missing ones instead of guessing.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, random, statistics, sys, time, platform
from pathlib import Path

DEFAULT_ROOT = "/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER"
DS = ("hotpotqa", "2wiki", "musique")
SEED, REPS = 20261002, 20000
HERE = Path(__file__).resolve().parent
OUT = Path(os.environ.get("CLOSURE_OUT", HERE.parent / "outputs")); OUT.mkdir(parents=True, exist_ok=True)


def args(extra=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("LER_PROJECT_ROOT", DEFAULT_ROOT), help="project root holding reports/ and the scorer")
    ap.add_argument("--reps", type=int, default=REPS)
    if extra: extra(ap)
    a = ap.parse_args(); a.root = Path(a.root).resolve(); return a


def setup(root: Path):
    """Return (V, GoldV2, nf) after putting the scorer on sys.path. V = reports/ler_tkde_validation_v1."""
    cands = [root / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation", root / "anchored_cascade/tkde_validation"]
    tv = next((c for c in cands if (c / "score_v2.py").exists()), None)
    if tv is None: sys.exit(f"MISSING INPUT: score_v2.py not found under {[str(c) for c in cands]}")
    for p in (str(tv), str(tv.parent), str(root)):
        if p not in sys.path: sys.path.insert(0, p)
    from score_v2 import GoldV2, nf  # noqa
    V = root / "reports/ler_tkde_validation_v1"
    return V, GoldV2, nf, tv / "score_v2.py"


def require(paths):
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        print("MISSING INPUT(S):\n  " + "\n  ".join(missing)); sys.exit(2)


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
def mean(x): return statistics.fmean(x)


def cohort_files(root, c): return {ds: root / f"reports/recover_untouched_test_v1/cohorts/seed{c}/{ds}_test500_seed{c}.jsonl" for ds in DS}
def e4_files(root): return {ds: root / f"reports/exp_e1_efficiency/cohort/{ds}_e1.jsonl" for ds in DS}


def gold(V, GoldV2, files, aliases=True):
    """Project scorer; variant B extends every 2Wiki reference list with the official aliases/demonyms (alias_refs.json)."""
    g = GoldV2([(ds, files[ds]) for ds in DS])
    if aliases:
        extra = {str(k): [str(x) for x in v] for k, v in json.load(open(V / "alias_sensitivity_v1/mapping/alias_refs.json")).items()}
        for (ds, qid), refs in g.refs.items():
            if ds == "2wiki":
                for a in extra.get(qid, []):
                    if a not in refs: refs.append(a)
    return g


def boot(left, right, seed=SEED, reps=REPS):
    """Campaign replica of common.stratified_bootstrap_delta (right minus left): question keys sorted; one stratum per
    dataset in the order the sorted keys introduce them (2wiki, hotpotqa, musique); equal stratum weights; within-stratum
    resampling with replacement via random.Random(seed).randrange; index quantiles int(a*(n-1)) / int((1-a)*(n-1))."""
    common = sorted(set(left) & set(right)); by = {}
    for k in common: by.setdefault(k[0], []).append((float(left[k]), float(right[k])))
    obs = mean(mean(r - l for l, r in v) for v in by.values())
    rng = random.Random(seed); s = []
    for _ in range(reps): s.append(mean(mean(r - l for l, r in [v[rng.randrange(len(v))] for _ in v]) for v in by.values()))
    s.sort(); n = len(s)
    q = lambda a: [s[max(0, int(a * (n - 1)))], s[min(n - 1, int((1 - a) * (n - 1)))]]
    return {"delta": obs, "ci95": q(0.025), "n": len(common), "strata_order": list(by), "strata_n": [len(v) for v in by.values()]}


def macro(d):
    per = {ds: mean(v for k, v in d.items() if k[0] == ds) for ds in DS if any(k[0] == ds for k in d)}
    return per, mean(per.values())


def meta(script, inputs):
    return {"script": str(script), "script_sha256": sha(script), "python": platform.python_version(),
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "inputs_sha256": {str(p): sha(p) for p in inputs}}


def write_json(p, obj): Path(p).write_text(json.dumps(obj, indent=1, ensure_ascii=False)); print("wrote", p)


def write_csv(p, rows):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("wrote", p, len(rows), "rows")


def cmp(printed, value, dec):
    """Display comparison at the manuscript's precision."""
    return {"printed": printed, "recomputed": value, "display": (f"{value:.{dec}f}" if isinstance(value, float) else str(value)),
            "match": (f"{value:.{dec}f}".lstrip("+") == str(printed).replace("+", "").replace(",", "").replace("$", "") if isinstance(value, float)
                      else str(value) == str(printed).replace(",", ""))}
