#!/usr/bin/env python3
"""Copy-only export of the 900-question study and the 300-question reconciliation for the GPT agent.

Writes LER/GPT_Feedback/LER_ADAPTED_BASELINES_900_2026-11-13.zip (+ .sha256). Never modifies a source; refuses to
overwrite. MANIFEST.tsv maps every exported file to its source path and SHA-256; OMITTED.tsv lists raw records kept on
the server with SHA-256 and size. After zipping, the ZIP is extracted to a fresh directory, every file is re-hashed, and
recompute/recompute_from_export.py is run there with the base python3.

    /home/jovyan/anaconda3/envs/care/bin/python -I code/build_export.py <empty scratch dir>
"""
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
R = ROOT / "reports/ler_tkde_validation_v1"
X = R / "adapted_baselines_900_v1"
B = R / "baseline_consolidation_nov10"
A = R / "addexp_v1_oct28"
GF = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/LER/GPT_Feedback")
NAME = "LER_ADAPTED_BASELINES_900_2026-11-13"
DEST = GF / f"{NAME}.zip"
DS = ("hotpotqa", "2wiki", "musique")
METH = ("ircot", "arag", "search_o1", "iterretgen", "thor")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def plan():
    P = [("HANDOVER.md", GF / "LER_900_ADAPTED_BASELINES_HANDOVER.md")]
    for f in ("PROTOCOL.md", "PROTOCOL_FREEZE.sha256", "VERIFICATION.md"):
        P.append((f"study_900/{f}", X / f))
    for sub in ("manifest", "inputs", "code", "outputs"):
        for p in sorted((X / sub).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                P.append((f"study_900/{p.relative_to(X)}", p))
    for p in sorted((X / "logs").iterdir()):
        if p.is_file() and p.name != "ollama_serve.log":
            P.append((f"study_900/logs/{p.name}", p))
    for c in ("101", "103"):
        for m in METH:
            d = X / f"runs/c{c}/{m}"
            for f in ("iterretgen.jsonl" if m == "iterretgen" else "baseline_rows.jsonl", "run_manifest.json", "status.txt"):
                P.append((f"study_900/runs/c{c}/{m}/{f}", d / f))
    for f in ("RECORD.md", "HANDOVER.md", "PROTOCOL_ADDENDUM.md", "run_icr.sh", "code/consolidate.py",
              "outputs/RESULTS.json", "outputs/TABLE.md", "outputs/per_question.csv"):
        P.append((f"study_300/{f}", B / f))
    for p in sorted((B / "logs").iterdir()):
        P.append((f"study_300/logs/{p.name}", p))
    for e in (1, 2, 3):
        for f in ("repair.jsonl", "run_manifest.json", "status.txt"):
            P.append((f"study_300/runs/icr_q/exec{e}/{f}", B / f"runs/icr_q/exec{e}/{f}"))
    for ds in DS:
        P.append((f"references/e4_cohort/{ds}_e4.jsonl", ROOT / f"reports/experiments/e4_cohort/{ds}_e4.jsonl"))
    P.append(("references/alias_refs.json", R / "alias_sensitivity_v1/mapping/alias_refs.json"))
    P += [("deps/score_v2.py", ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py"),
          ("deps/metrics_answer.py", ROOT / "cessa_phase1/evaluation/metrics_answer.py"),
          ("deps/score_addexp.py", A / "code/score_addexp.py"),
          ("recompute/recompute_from_export.py", X / "code/recompute_from_export.py")]
    return P


def omitted():
    O = [(X / f"runs/c{c}/{m}/requests.jsonl", "new run request log (prompts, raw outputs, token counters)") for c in ("101", "103") for m in METH]
    O += [(p, "smoke run (excluded from analysis)") for p in sorted((X / "_smoke").rglob("*")) if p.is_file()]
    O.append((X / "logs/ollama_serve.log", "Ollama server log after the 2026-11-12 restart"))
    for c in ("101", "102", "103"):
        O += [(R / f"AV2_AV3/cohort{c}/{f}", "canonical LER records (reused)") for f in ("backbone.jsonl", "repair.jsonl", "requests.jsonl")]
        O += [(A / f"runs/study12/exec1/cohort{c}/{f}", "canonical ICR-Q records (reused)") for f in ("repair.jsonl", "requests.jsonl")]
    for m in ("ircot", "adaptive_rag", "search_o1", "thor"):
        O += [(R / f"FULL_V2/e4/{m}/{f}", "cohort-102 baseline records (reused)") for f in ("baseline_rows.jsonl", "requests.jsonl")]
    O += [(A / f"runs/study3/exec1/iterretgen/{f}", "cohort-102 Iter-RetGen records (reused)") for f in ("iterretgen.jsonl", "requests.jsonl")]
    for e in (1, 2, 3):
        O += [(A / f"runs/study3/exec{e}/{f}", "fresh LER (sensitivity S1 / 300-question reference)") for f in ("ler_backbone/backbone.jsonl", "ler_repair/repair.jsonl")]
        O.append((B / f"runs/icr_q/exec{e}/requests.jsonl", "ICR-Q rerun request log (sensitivity S1)"))
    return O


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: build_export.py <empty scratch dir>")
    scratch = Path(sys.argv[1])
    if DEST.exists():
        sys.exit(f"refusing to overwrite {DEST}")
    if scratch.exists():
        sys.exit(f"scratch exists: {scratch}")
    P = plan()
    names = [n for n, _ in P]
    assert len(names) == len(set(names)), "duplicate export path"
    man = ["export_path\tsource_path\tsha256\tbytes"] + [f"{n}\t{s}\t{sha(s)}\t{s.stat().st_size}" for n, s in P]
    om = ["source_path\treason\tsha256\tbytes"] + [f"{p}\t{why}\t{sha(p)}\t{p.stat().st_size}" for p, why in omitted()]
    with zipfile.ZipFile(DEST, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n, s in P:
            z.write(s, f"{NAME}/{n}")
        z.writestr(f"{NAME}/MANIFEST.tsv", "\n".join(man) + "\n")
        z.writestr(f"{NAME}/OMITTED.tsv", "\n".join(om) + "\n")
    (GF / f"{NAME}.zip.sha256").write_text(f"{sha(DEST)}  {DEST.name}\n")
    # verify: extract, re-hash, run the standalone recomputation with the base python3
    scratch.mkdir(parents=True)
    with zipfile.ZipFile(DEST) as z:
        z.extractall(scratch)
    root = scratch / NAME
    bad = [l.split("\t")[0] for l in man[1:] if sha(root / l.split("\t")[0]) != l.split("\t")[2]]
    assert not bad, bad
    r = subprocess.run(["python3", "-I", "-B", "recompute/recompute_from_export.py"], cwd=root, capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip()[-500:])
    assert r.returncode == 0, "recomputation failed"
    print(f"{DEST}\nsha256 {sha(DEST)}\n{len(P)} files + MANIFEST.tsv + OMITTED.tsv ({len(om) - 1} omitted entries); all re-hashed OK")


if __name__ == "__main__":
    main()
