"""Record the identifiers the original diagnostic depended on: interpreter, package versions, model directories
(file hashes and symlink targets; weights are hashed, not copied), code modules, corpus/index inputs and the run
command. CPU only; reads files, loads no model. Writes ../outputs/ENVIRONMENT.json."""
from __future__ import annotations
import hashlib, json, os, platform, subprocess, sys
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent; RV = HERE.parent; V = RV.parent; ROOT = V.parents[1]
AV4 = V / "AV4"; DIAG = V / "open_retrieval_diag_nov03"


def sha(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""): h.update(b)
    return h.hexdigest()


def model_dir(rel: str) -> dict:
    d = ROOT / rel; out = {}
    for f in sorted(d.iterdir()):
        if f.is_dir(): continue
        out[f.name] = {"sha256": sha(f), "bytes": f.stat().st_size, "symlink_to": os.readlink(f) if f.is_symlink() else None}
    return out


def main() -> int:
    man = json.loads((AV4 / "P20/run_manifest.json").read_text())["config"]
    pk = {}
    for name in ("torch", "transformers", "numpy", "tokenizers", "safetensors", "sentence-transformers", "rank-bm25", "scipy"):
        try: pk[name] = metadata.version(name)
        except metadata.PackageNotFoundError: pk[name] = None
    code = ["RECOVER_ANCHORED_CASCADE_V1/tkde_validation/opendomain_v2_runner.py", "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/v2_common.py",
            "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/score_v2.py", "RECOVER_ANCHORED_CASCADE_V1/reader.py",
            "cessa_phase1/retrieval/bm25_retriever.py", "cessa_phase1/retrieval/hf_dense_retriever.py",
            "cessa_phase1/evaluation/direct_and_rerank_baselines.py", "cessa_phase1/evaluation/benchmark_loader.py",
            "cessa_phase1/schemas.py", "cessa_phase1/config.py"]
    try: gpu = subprocess.run(["nvidia-smi", "--query-gpu=index,name,driver_version", "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
    except Exception as e: gpu = [f"unavailable: {e}"]
    env = {
        "interpreter": {"path": sys.executable, "version": sys.version, "platform": platform.platform()},
        "packages": pk,
        "original_run": {
            "command": "cd RECOVER/reports/ler_tkde_validation_v1/open_retrieval_diag_nov03 && "
                       "/home/jovyan/anaconda3/envs/care/bin/python code/diag_conditioned_retrieval.py > diag.log 2>&1",
            "started_utc": "2026-11-03T09:36:51Z (session transcript timestamp of the launch command)",
            "output_written_mtime": "2026-11-03 11:32 (local file mtime of outputs/conditioned_retrieval.json and diag.log)",
            "cuda_device": "default device (CUDA_VISIBLE_DEVICES not set); the GPU index used is not recorded",
            "server_gpus_now": gpu,
            "script_sha256": sha(DIAG / "code/diag_conditioned_retrieval.py")},
        "configuration": {"pool_sizes_P": [20, 50], "expansion_R": [10, 20], "k": 2, "m_E0": 4, "snippet_chars_ler_query": 220,
                          "reranker_batch_size": 16, "fusion": "fuse(): alpha 0.5, min-max over the union of sparse top-n and dense top-n, sort (-fused, cpid), cut to n",
                          "conditioned_n": "n = P + R, keep the first R candidates not in the original pool",
                          "question_only_n": "n = P + R (a fresh question-only pool replacing the original pool)",
                          "bm25": json.loads((AV4 / "P20/run_manifest.json").read_text())["bm25"],
                          "dense": {"model": man["dense_model"], "max_length": 512, "normalize_embeddings": True, "batch_size": 64},
                          "reranker": {"model": man["reranker_model"]}},
        "models": {man["dense_model"]: model_dir(man["dense_model"]), man["reranker_model"]: model_dir(man["reranker_model"])},
        "code_sha256": {c: sha(ROOT / c) for c in code},
        "index_inputs": {"corpus": {ds: sha(AV4 / f"P20/corpus_{ds}.jsonl") for ds in ("hotpotqa", "2wiki", "musique")},
                         "pid_map": {ds: sha(AV4 / f"P20/pid_map_{ds}.json") for ds in ("hotpotqa", "2wiki", "musique")},
                         "note": "indexes are built in memory at run time from these corpus files; no index files are saved"},
    }
    (RV / "outputs").mkdir(exist_ok=True); (RV / "outputs/ENVIRONMENT.json").write_text(json.dumps(env, indent=1))
    print(json.dumps(pk)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
