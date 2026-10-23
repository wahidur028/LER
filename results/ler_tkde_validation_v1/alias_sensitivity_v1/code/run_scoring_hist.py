"""Post hoc 2Wiki alias sensitivity, historical scorers (E8): av0_rescore.py (79 historical headline values),
av6_historical_rescore.py (historical four-arm contrasts and cost tables), hist_vs_revised.py (cohorts 101-103).

    python run_scoring_hist.py --refs existing
    python run_scoring_hist.py --refs aliases --alias-refs ../mapping/alias_refs.json

Same rules as run_scoring.py: archived scripts unchanged, fresh subprocess, nice 19, one BLAS thread, outputs redirected
(--out, or a shadow root for av0_rescore whose output folder is fixed). With --refs aliases, alias_patch.install()
extends score_v2.GoldV2 (used by hist_vs_revised) and install_av0() below applies the identical extension to
av0_rescore.Gold (used by av0_rescore and av6_historical_rescore). Every question file these scripts read lies inside
the 1,500 mapped frozen 2Wiki questions (checked: frozen cohorts, the E1 and E4 subsets).
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, time
from pathlib import Path

CODE = Path(__file__).resolve().parent; sys.path.insert(0, str(CODE))
from run_scoring import A, PY, ROOT, TV, V, shadow   # noqa: E402

PATCH_AV0 = r'''
def install_av0():
    import os, json, threading, av0_rescore
    path = os.environ.get("ALIAS_REFS")
    if not path: return {"installed": False}
    extra = {str(k): [str(x) for x in v] for k, v in json.load(open(path, encoding="utf-8")).items()}
    log_path, step = os.environ.get("CHANGE_LOG"), os.environ.get("STEP", "")
    lock, seen = threading.Lock(), set()
    G = av0_rescore.Gold; oi, osc = G.__init__, G.score
    def __init__(self, files):
        oi(self, files); self._orig_refs = {}
        for (ds, qid), refs in self.refs.items():
            if ds == "2wiki" and qid in extra:
                self._orig_refs[(ds, qid)] = list(refs)
                for a in extra[qid]:
                    if a not in refs: refs.append(a)
    def score(self, k, pred, scorer):
        new = osc(self, k, pred, scorer)
        if log_path and k in getattr(self, "_orig_refs", {}):
            saved = self.refs[k]; self.refs[k] = self._orig_refs[k]
            try: old = osc(self, k, pred, scorer)
            finally: self.refs[k] = saved
            if old != new:
                key = (step, k, str(pred), scorer)
                with lock:
                    if key not in seen:
                        seen.add(key)
                        with open(log_path, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"step": step, "dataset": k[0], "example_id": k[1], "prediction": str(pred), "scorer": scorer,
                                                "old_em": old[0], "old_f1": old[1], "new_em": new[0], "new_f1": new[1]}) + "\n")
        return new
    G.__init__, G.score = __init__, score
    return {"installed": True, "extra_keys": len(extra)}
'''


def steps(out: Path) -> list[dict]:
    S = []
    for c in ("101", "102", "103"):
        S.append({"id": f"E8_hist_vs_revised_c{c}", "script": TV / "hist_vs_revised.py",
                  "argv": ["--root", str(ROOT), "--cohort-seed", c, "--out", str(out / f"E8/hist_vs_revised_cohort{c}.json")],
                  "archived": {f"hist_vs_revised_cohort{c}.json": V / f"AV6/hist_vs_revised_cohort{c}.json"}})
    S.append({"id": "E8_av6_historical", "script": TV / "av6_historical_rescore.py", "argv": ["--root", str(ROOT), "--out", str(out / "E8/av6")],
              "archived_dir": (V / "AV6", out / "E8/av6"),
              "only": ["four_arm_contrasts_historical.json", "cost_clean_reference_rescored.json", "cost_table_rescored_all_arms.json", "swap_inflation_bound.json"]})
    sr = out / "E8/root"
    S.append({"id": "E8_av0", "script": TV / "av0_rescore.py", "argv": ["--root", str(sr)], "shadow_root": sr, "module": "av0_rescore",
              "archived_dir": (V / "AV0", sr / "reports/ler_tkde_validation_v1/AV0"), "only": ["av0_rescore.json"]})
    return S


def build_root(sr: Path) -> None:
    sr.mkdir(parents=True, exist_ok=True)
    for name in ("cessa_phase1", "RECOVER_ANCHORED_CASCADE_V1", "data", "models"):
        if (ROOT / name).exists() and not (sr / name).exists(): (sr / name).symlink_to(ROOT / name)
    rep = sr / "reports"; rep.mkdir(exist_ok=True)
    for e in sorted((ROOT / "reports").iterdir()):
        if e.name != "ler_tkde_validation_v1" and not (rep / e.name).exists(): (rep / e.name).symlink_to(e)
    shadow(V, rep / "ler_tkde_validation_v1", {"AV0"})


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--refs", choices=["existing", "aliases"], required=True); ap.add_argument("--alias-refs", type=Path)
    a = ap.parse_args()
    out = A / "outputs" / a.refs; out.mkdir(parents=True, exist_ok=True); log = out / "run_log_hist.jsonl"
    env0 = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    if a.refs == "aliases":
        assert a.alias_refs and a.alias_refs.exists(); env0.update(ALIAS_REFS=str(a.alias_refs.resolve()), CHANGE_LOG=str(out / "changed_scores_hist.jsonl"))
    (CODE / "alias_patch_av0.py").write_text('"""av0_rescore.Gold alias extension (same logic as alias_patch.py)."""\n' + PATCH_AV0)
    for st in steps(out):
        if "shadow_root" in st: build_root(st["shadow_root"])
        for k in ("--out",):
            if k in st["argv"]:
                p = Path(st["argv"][st["argv"].index(k) + 1]); (p.parent if p.suffix else p).mkdir(parents=True, exist_ok=True)
        code = (f"import sys, runpy; sys.path[:0] = [{str(CODE)!r}, {str(TV)!r}, {str(TV.parent)!r}, {str(ROOT)!r}]; "
                f"import alias_patch, alias_patch_av0; print('PATCH', alias_patch.install(), alias_patch_av0.install_av0(), flush=True); "
                f"sys.argv = {[str(st['script'])] + st['argv']!r}; " + (f"import {st['module']} as _m; _m.main()" if st.get("module") else f"runpy.run_path({str(st['script'])!r}, run_name='__main__')"))
        t0 = time.time()
        p = subprocess.run(["nice", "-n", "19", PY, "-c", code], cwd=str(ROOT), env={**env0, "STEP": st["id"]}, capture_output=True, text=True)
        (out / "logs").mkdir(exist_ok=True); (out / "logs" / f"{st['id']}.log").write_text(p.stdout + p.stderr)
        rec = {"id": st["id"], "rc": p.returncode, "seconds": round(time.time() - t0, 1), "refs": a.refs}
        with log.open("a") as f: f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
