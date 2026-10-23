"""Compare regenerated outputs with archived files (reproduction gate for variants A and C).

    python compare.py --refs existing --out ../outputs/reproduction_check.json

For each step of run_scoring.py: byte comparison; where bytes differ, a structured diff (JSON: every differing path
with old/new values and the largest absolute numeric difference; CSV: differing cells; text: differing line count).
"""
from __future__ import annotations
import argparse, csv, json, sys
from pathlib import Path

CODE = Path(__file__).resolve().parent; sys.path.insert(0, str(CODE))
from run_scoring import A, steps   # noqa: E402


def jdiff(a, b, path="", out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b: out.append({"path": f"{path}.{k}", "old": a.get(k, "<absent>"), "new": b.get(k, "<absent>")})
            else: jdiff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): out.append({"path": path, "old": f"<list {len(a)}>", "new": f"<list {len(b)}>"})
        for i, (x, y) in enumerate(zip(a, b)): jdiff(x, y, f"{path}[{i}]", out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if a != b: out.append({"path": path, "old": a, "new": b, "abs": abs(a - b)})
    elif a != b: out.append({"path": path, "old": a, "new": b})
    return out


def compare_file(old: Path, new: Path) -> dict:
    if not new.exists(): return {"file": old.name, "status": "MISSING_NEW"}
    if old.read_bytes() == new.read_bytes(): return {"file": old.name, "status": "IDENTICAL"}
    r = {"file": old.name, "status": "DIFFERS"}
    if old.suffix == ".json":
        d = jdiff(json.loads(old.read_text()), json.loads(new.read_text()))
        r.update(n_diffs=len(d), max_abs_numeric=max([x.get("abs", 0) for x in d] or [0]), diffs=d[:40])
    elif old.suffix == ".csv":
        a, b = list(csv.reader(open(old, encoding="utf-8"))), list(csv.reader(open(new, encoding="utf-8")))
        cells = [(i, j, x, y) for i, (ra, rb) in enumerate(zip(a, b)) for j, (x, y) in enumerate(zip(ra, rb)) if x != y]
        r.update(rows_old=len(a), rows_new=len(b), differing_cells=len(cells), examples=cells[:20])
    else:
        a, b = old.read_text(errors="replace").splitlines(), new.read_text(errors="replace").splitlines()
        r.update(differing_lines=sum(1 for x, y in zip(a, b) if x != y) + abs(len(a) - len(b)))
    return r


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--refs", default="existing"); ap.add_argument("--out", type=Path, required=True); a = ap.parse_args()
    out = A / "outputs" / a.refs; res = []
    ran = {json.loads(l)["id"]: json.loads(l) for l in open(out / "run_log.jsonl")}
    for st in steps(out):
        if st["id"] not in ran: res.append({"id": st["id"], "status": "NOT_RUN"}); continue
        files = []
        if "archived" in st:
            new_dir = Path(st["argv"][st["argv"].index("--out") + 1])
            for name, old in st["archived"].items():
                files.append(compare_file(old, new_dir if new_dir.suffix == ".json" else new_dir / name))
        if "archived_dir" in st:
            od, nd = st["archived_dir"]
            names = st.get("only") or sorted(p.name for p in nd.iterdir() if p.is_file() and (od / p.name).exists())
            for name in names: files.append(compare_file(od / name, nd / name))
        res.append({"id": st["id"], "rc": ran[st["id"]]["rc"], "files": files,
                    "all_identical": all(f["status"] == "IDENTICAL" for f in files) and ran[st["id"]]["rc"] == 0})
    summary = {"steps": len(res), "steps_all_identical": sum(1 for r in res if r.get("all_identical")),
               "steps_with_differences": [r["id"] for r in res if not r.get("all_identical")]}
    a.out.write_text(json.dumps({"summary": summary, "steps": res}, indent=1, default=str)); print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
