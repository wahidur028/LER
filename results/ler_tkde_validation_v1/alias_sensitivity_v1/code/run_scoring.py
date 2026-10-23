"""Post hoc 2Wiki alias sensitivity: rerun the archived scoring code paths into separate outputs (CPU only).

    python run_scoring.py --refs existing            # variants A and C: must reproduce the archived files
    python run_scoring.py --refs aliases --alias-refs mapping/alias_refs.json   # variants B and D

Every step runs the ARCHIVED script unchanged, in a fresh subprocess (nice 19, one BLAS thread), with outputs
redirected: by the script's own --out option (score_v2, score_full_v2, score_av4), by FOUR_POLICY_DIR, or by a shadow
directory for scripts with fixed output paths. Shadow directories copy small files and symlink only large read-only
input files and input directories, so a write can never reach an original. With --refs aliases, alias_patch extends
the 2Wiki reference lists of score_v2.GoldV2 and logs every changed (EM, F1) pair.
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"; RC = TV / "review_closure_v1"
V = ROOT / "reports/ler_tkde_validation_v1"; A = V / "alias_sensitivity_v1"; CODE = A / "code"
PY = "/home/jovyan/anaconda3/envs/care/bin/python"
COH = lambda s: [f"--dataset-file", f"hotpotqa=reports/recover_untouched_test_v1/cohorts/seed{s}/hotpotqa_test500_seed{s}.jsonl",
                 f"--dataset-file", f"2wiki=reports/recover_untouched_test_v1/cohorts/seed{s}/2wiki_test500_seed{s}.jsonl",
                 f"--dataset-file", f"musique=reports/recover_untouched_test_v1/cohorts/seed{s}/musique_test500_seed{s}.jsonl"]
E1F = ["--dataset-file", "hotpotqa=reports/exp_e1_efficiency/cohort/hotpotqa_e1.jsonl", "--dataset-file", "2wiki=reports/exp_e1_efficiency/cohort/2wiki_e1.jsonl",
       "--dataset-file", "musique=reports/exp_e1_efficiency/cohort/musique_e1.jsonl"]
E4F = ["--dataset-file", "hotpotqa=reports/experiments/e4_cohort/hotpotqa_e4.jsonl", "--dataset-file", "2wiki=reports/experiments/e4_cohort/2wiki_e4.jsonl",
       "--dataset-file", "musique=reports/experiments/e4_cohort/musique_e4.jsonl"]
F = "reports/ler_tkde_validation_v1/FULL_V2"
CONTEXT = ["top2_shipped", "top4_shipped", "top6_shipped", "top8_shipped", "top10_shipped", "all_shipped", "top4_ctx4096", "top4_ctx131072",
           "all_cap25", "all_cap25_nofilter", "all_cap25_spans200", "all_cap25_simpleprompt", "all_unconstrained", "all_cap25_gold_first",
           "all_cap25_gold_last", "all_cap25_random", "top10_cap25", "top4_unconstrained", "top8_unconstrained", "top16_unconstrained"]
SMALL = 5 * 2 ** 20


def shadow(src: Path, dst: Path, real: set[str], rel: str = "") -> None:
    """dst mirrors src: directories in `real` (or on the way to one) are real, other directories are symlinks;
    files are copied when small, symlinked when large (large files are read-only inputs)."""
    dst.mkdir(parents=True, exist_ok=True)
    for e in sorted(src.iterdir()):
        r = f"{rel}{e.name}"; t = dst / e.name
        if t.exists() or t.is_symlink(): continue
        if e.is_dir() and not e.is_symlink():
            if r in real or any(x.startswith(r + "/") for x in real): shadow(e, t, real, r + "/")
            else: t.symlink_to(e)
        elif e.is_file():
            if e.stat().st_size <= SMALL: shutil.copy2(e, t)
            else: t.symlink_to(e)
        else: t.symlink_to(e.resolve() if e.exists() else e)
    for x in real:                      # real directories that do not exist in the source (fresh outputs)
        if not x.startswith(rel): continue
        sub = x[len(rel):].split("/")[0]
        if sub and not (dst / sub).exists(): (dst / sub).mkdir(parents=True, exist_ok=True)


def steps(out: Path) -> list[dict]:
    S = []
    for c in ("101", "102", "103"):                                                    # E1 main answer recovery
        S.append({"id": f"E1_c{c}", "script": TV / "score_v2.py", "argv": ["--root", str(ROOT), "--run", str(V / f"AV2_AV3/cohort{c}"),
                  "--cohort-seed", c, "--out", str(out / f"E1/cohort{c}")], "module": "score_v2",
                  "archived": {"scores.json": V / f"AV2_AV3/cohort{c}/scores/scores.json",
                               "evidence_transitions.csv": V / f"AV2_AV3/cohort{c}/scores/evidence_transitions.csv"}})
    sc = TV / "score_full_v2.py"                                                       # E5 FULL_V2
    def full(id_, outfile, args):
        S.append({"id": id_, "script": sc, "argv": ["--root", str(ROOT)] + args + ["--out", str(out / "E5" / outfile)],
                  "archived": {Path(outfile).name: ROOT / F / outfile}})
    full("E5_ksweep_c102", "ksweep_c102/scores_arms.json", ["--kind", "arms", "--run", f"{F}/ksweep_c102", "--backbone-run", "reports/ler_tkde_validation_v1/AV2_AV3/cohort102"] + COH("102"))
    full("E5_e4_ours_backbone", "e4/ours_backbone/scores_uniform.json", ["--kind", "uniform", "--run", f"{F}/e4/ours_backbone"] + E4F)
    full("E5_e4_ours_ler", "e4/ours_ler/scores_arms.json", ["--kind", "arms", "--run", f"{F}/e4/ours_ler", "--backbone-run", f"{F}/e4/ours_backbone"] + E4F)
    full("E5_e4_baselines", "e4/ircot/scores_e4.json", ["--kind", "e4", "--run", f"{F}/e4/ircot", "--run", f"{F}/e4/adaptive_rag", "--run", f"{F}/e4/search_o1",
                                                          "--run", f"{F}/e4/thor", "--ours-arms", f"{F}/e4/ours_ler", "--ours-backbone", f"{F}/e4/ours_backbone"] + E4F)
    full("E5_judge_c101", "judge/c101/scores_judge.json", ["--kind", "judge", "--run", f"{F}/judge/c101"] + COH("101"))
    full("E5_ablations_c101", "ablations_c101/scores_arms.json", ["--kind", "arms", "--run", f"{F}/ablations_c101", "--backbone-run", "reports/ler_tkde_validation_v1/AV2_AV3/cohort101"] + COH("101"))
    for c in CONTEXT:
        full(f"E5_ctx_{c}", f"context/{c}/scores_uniform.json", ["--kind", "uniform", "--run", f"{F}/context/{c}"] + E1F)
    for B in ("top4_shipped", "top4_unconstrained"):
        for arm in ("LER_k2", "LER_k4"):
            full(f"E5_ler_on_{B}_{arm}", f"context/ler_on_{B}/scores_compose_{arm}.json",
                 ["--kind", "compose", "--run", f"{F}/context/ler_on_{B}", "--arm", arm, "--backbone-run", f"{F}/context/{B}", "--reference-run", f"{F}/context/top4_unconstrained"] + E1F)
    full("E5_qwen_compose", "qwen_c103/ler/scores_compose_LER_k2.json", ["--kind", "compose", "--run", f"{F}/qwen_c103/ler", "--arm", "LER_k2", "--backbone-run", f"{F}/qwen_c103/backbone"] + COH("103"))
    full("E5_qwen_arms", "qwen_c103/ler/scores_arms.json", ["--kind", "arms", "--run", f"{F}/qwen_c103/ler", "--backbone-run", f"{F}/qwen_c103/backbone"] + COH("103"))
    for P in ("20", "50"):                                                              # E6 open retrieval
        S.append({"id": f"E6_P{P}", "script": TV / "score_av4.py", "argv": ["--root", str(ROOT), "--run", str(V / f"AV4/P{P}"), "--cohort-seed", "101",
                  "--out", str(out / f"E6/P{P}")], "archived": {"scores.json": V / f"AV4/P{P}/scores/scores.json"}})
    fp = out / "E2/four_policy"                                                         # E2 four-policy
    S.append({"id": "E2_four_policy", "script": RC / "analyze_four_policy.py", "argv": [], "env": {"FOUR_POLICY_DIR": str(fp)},
              "shadow": (V / "review_closure_v1/four_policy", fp, {"analysis"}), "clear": [fp / "analysis"],
              "archived_dir": (V / "review_closure_v1/four_policy/analysis", fp / "analysis")})
    rs = out / "E7/review_closure_v1"                                                   # E7 review closure (rc_common.OUT shadow)
    real = {"confirm", "conditional_top8_analysis", "context_policies", "mechanism", "closure_report"}
    for sid, script, sub in [("E7_confirmation", "analyze_confirmation.py", "confirm"), ("E7_conditional_top8", "analyze_conditional_top8.py", "conditional_top8_analysis"),
                             ("E7_context_policies", "analyze_context_policies.py", "context_policies"), ("E7_factorial", "analyze_factorial.py", "mechanism"),
                             ("E7_tie_check", "tie_check.py", ""), ("E7_closure_report", "closure_report.py", "closure_report")]:
        S.append({"id": sid, "script": RC / script, "argv": [], "rc_out": rs, "shadow": (V / "review_closure_v1", rs, real),
                  "archived_dir": (V / f"review_closure_v1/{sub}" if sub else V / "review_closure_v1", rs / sub if sub else rs),
                  "only": None if sub else ["tie_impact.json"]})
    sr = out / "E3a/root"                                                               # E3a question types (shadow root)
    S.append({"id": "E3a_post_queue", "script": TV / "post_queue_analysis.py",
              "argv": ["--root", str(sr), "--part", "visibility", "question_types", "per_dataset", "four_arm"], "shadow_root": sr,
              "archived_dir": (V / "AV6/post_queue", sr / "reports/ler_tkde_validation_v1/AV6/post_queue"),
              "only": ["visibility_by_outcome.json", "question_types.json", "ler_minus_pool_per_dataset.json", "four_arm_contrasts_v2.json"]})
    return S


def build_shadow_root(sr: Path) -> None:
    sr.mkdir(parents=True, exist_ok=True)
    for name in ("cessa_phase1", "RECOVER_ANCHORED_CASCADE_V1", "data", "models"):
        if (ROOT / name).exists() and not (sr / name).exists(): (sr / name).symlink_to(ROOT / name)
    rep = sr / "reports"; rep.mkdir(exist_ok=True)
    for name in ("recover_untouched_test_v1", "exp_e1_efficiency", "experiments"):
        if not (rep / name).exists(): (rep / name).symlink_to(ROOT / "reports" / name)
    shadow(V, rep / "ler_tkde_validation_v1", {"AV6/post_queue"})


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--refs", choices=["existing", "aliases"], required=True)
    ap.add_argument("--alias-refs", type=Path); ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.refs == "aliases": assert a.alias_refs and a.alias_refs.exists(), "--alias-refs required"
    out = A / "outputs" / a.refs; out.mkdir(parents=True, exist_ok=True)
    log = out / "run_log.jsonl"
    env0 = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    if a.refs == "aliases": env0.update(ALIAS_REFS=str(a.alias_refs.resolve()), CHANGE_LOG=str(out / "changed_scores.jsonl"))
    only = {x for x in a.only.split(",") if x}
    for st in steps(out):
        if only and not any(st["id"].startswith(o) for o in only): continue
        if "shadow" in st:
            src, dst, real = st["shadow"]; shadow(src, dst, real)
        if "shadow_root" in st: build_shadow_root(st["shadow_root"])
        for d in st.get("clear", []):
            if d.exists() and not d.is_symlink(): shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
        for v in st.get("archived", {}):
            pass
        argv = [str(st["script"])] + st["argv"]
        if "argv" in st and st["script"].name in ("score_full_v2.py",):
            Path(st["argv"][st["argv"].index("--out") + 1]).parent.mkdir(parents=True, exist_ok=True)
        pre = ""
        if "rc_out" in st: pre = f"import rc_common; rc_common.OUT = Path({str(st['rc_out'])!r}); "
        # module mode: scripts that DEFINE the patched class (score_v2.py) are imported and their main() called,
        # so the patched class object is the one main() uses (runpy would define a fresh, unpatched copy).
        run = (f"import {st['module']} as _m; raise SystemExit(_m.main())" if st.get("module")
               else f"runpy.run_path({str(st['script'])!r}, run_name='__main__')")
        code = (f"import sys, runpy; from pathlib import Path; sys.path[:0] = [{str(CODE)!r}, {str(RC)!r}, {str(TV)!r}, {str(TV.parent)!r}, {str(ROOT)!r}]; "
                f"import alias_patch; info = alias_patch.install(); print('ALIAS_PATCH', info, flush=True); {pre}"
                f"sys.argv = {argv!r}; {run}")
        env = {**env0, "STEP": st["id"], **st.get("env", {})}
        t0 = time.time()
        p = subprocess.run(["nice", "-n", "19", PY, "-c", code], cwd=str(ROOT), env=env, capture_output=True, text=True)
        (out / "logs").mkdir(exist_ok=True); (out / "logs" / f"{st['id']}.log").write_text(p.stdout + p.stderr)
        rec = {"id": st["id"], "rc": p.returncode, "seconds": round(time.time() - t0, 1), "refs": a.refs}
        with log.open("a") as f: f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
