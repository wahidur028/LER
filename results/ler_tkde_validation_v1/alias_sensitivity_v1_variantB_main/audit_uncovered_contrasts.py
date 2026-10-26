"""Contrasts in the alias-sensitivity outputs that alias_sensitivity_v1/code/summarize.py did not compare (CPU only).

summarize.py collected JSON contrasts only from dicts with a "delta" key and CSV contrasts only from files with a
"delta" or "difference" column. This scan finds every interval stored otherwise, compares A (existing references)
with B (aliases) for each, and lists sign and zero-exclusion changes. It corrects the r2 count "15 of 791".

    python audit_uncovered_contrasts.py   -> uncovered_contrasts_audit.csv, uncovered_contrasts_summary.json
"""
from __future__ import annotations
import csv, json, os
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
O = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER/reports/ler_tkde_validation_v1/alias_sensitivity_v1/outputs")


def status(lo, hi): return "positive" if lo > 0 else "negative" if hi < 0 else "includes 0"
def isci(v): return isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v)


def scan() -> dict:
    """Files under aliases/ holding intervals that summarize.py could not see."""
    found = {}
    def walk(o, f):
        if isinstance(o, dict):
            if any(k.lower().startswith("ci") and isci(v) for k, v in o.items()) and "delta" not in o: found[f] = "json"
            for v in o.values(): walk(v, f)
        elif isinstance(o, list):
            for v in o: walk(v, f)
    for root, _, files in os.walk(O / "aliases"):
        if "logs" in root: continue
        for fn in files:
            p = Path(root) / fn
            if p.is_symlink(): continue
            rel = str(p.relative_to(O / "aliases"))
            if fn.endswith(".json"): walk(json.loads(p.read_text()), rel)
            elif fn.endswith(".csv"):
                hdr = next(csv.reader(open(p)), [])
                if any("ci" in h.lower() and h.endswith("_lo") for h in hdr) and not any(h in ("delta", "difference") for h in hdr): found[rel] = "csv"
    return found


def rows_json(rel: str) -> list[dict]:
    A, B = json.loads((O / "existing" / rel).read_text()), json.loads((O / "aliases" / rel).read_text())
    out = []
    def walk(a, b, path):
        if isinstance(a, dict):
            est = [k for k, v in a.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and k != "n"]
            for k, v in a.items():
                if k.lower().startswith("ci") and isci(v):
                    d0 = a[est[0]] if est else None; d1 = b[est[0]] if est else None
                    out.append({"source": rel, "contrast": path, "estimate_key": est[0] if est else "", "interval": k, "delta_A": d0, "ci_A": f"[{v[0]:+.4f}, {v[1]:+.4f}]",
                                "status_A": status(*v), "delta_B": d1, "ci_B": f"[{b[k][0]:+.4f}, {b[k][1]:+.4f}]", "status_B": status(*b[k])})
            for k in a:
                if isinstance(a[k], dict): walk(a[k], b[k], f"{path}/{k}")
    walk(A, B, "")
    return out


def rows_csv(rel: str) -> list[dict]:
    a, b = pd.read_csv(O / "existing" / rel), pd.read_csv(O / "aliases" / rel)
    out = []
    pairs = [(c, c.replace("_lo", "_hi")) for c in a.columns if "ci" in c and c.endswith("_lo") and c.replace("_lo", "_hi") in a.columns]
    keys = [c for c in ("execution", "cohort", "block", "dataset", "population", "contrast", "metric") if c in a.columns]
    assert len(a) == len(b) and (a[keys].astype(str).values == b[keys].astype(str).values).all(), rel
    for i in range(len(a)):
        for lo, hi in pairs:
            m = lo.split("_")[0]; est = f"delta_{m}" if f"delta_{m}" in a.columns else ""
            out.append({"source": rel, "contrast": " | ".join(f"{k}={a.at[i, k]}" for k in keys), "estimate_key": est, "interval": lo[:-3],
                        "delta_A": a.at[i, est] if est else None, "ci_A": f"[{a.at[i, lo]:+.4f}, {a.at[i, hi]:+.4f}]", "status_A": status(a.at[i, lo], a.at[i, hi]),
                        "delta_B": b.at[i, est] if est else None, "ci_B": f"[{b.at[i, lo]:+.4f}, {b.at[i, hi]:+.4f}]", "status_B": status(b.at[i, lo], b.at[i, hi])})
    return out


def main() -> int:
    files = scan(); rows = []
    for rel, kind in sorted(files.items()):
        rows += rows_json(rel) if kind == "json" else rows_csv(rel)
    for r in rows:
        r["status_changed"] = r["status_A"] != r["status_B"]
        r["sign_changed"] = None if r["delta_A"] is None else (r["delta_A"] > 0) != (r["delta_B"] > 0)
    with open(HERE / "uncovered_contrasts_audit.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    ch = [r for r in rows if r["status_changed"] or r["sign_changed"]]
    summ = {"files": files, "contrasts": len(rows), "by_file": {f: sum(r["source"] == f for r in rows) for f in files},
            "status_changes": sum(r["status_changed"] for r in rows), "sign_changes": sum(bool(r["sign_changed"]) for r in rows), "changed": ch}
    (HERE / "uncovered_contrasts_summary.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps({k: summ[k] for k in ("contrasts", "by_file", "status_changes", "sign_changes")}, indent=1))
    for r in ch: print(r["source"], r["contrast"], r["interval"], r["ci_A"], "->", r["ci_B"], r["delta_A"], "->", r["delta_B"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
