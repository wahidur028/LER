#!/usr/bin/env python3
"""AV4 retrieval provenance (2026-11-30): verify, from saved records only, how the cohort-101 open-retrieval candidate
pools (P = 20 and P = 50) were built, and build the handover package contents.

No retrieval model and no reader are run. The only computation is a CPU recomputation of BM25 (the executed class, on the
saved corpus) and of the fusion function (on the saved score lists), to compare with the saved scores and pools.

    cd RECOVER && /home/jovyan/anaconda3/envs/care/bin/python -I \
        reports/ler_tkde_validation_v1/av4_retrieval_provenance_nov30/code/verify_av4_retrieval.py

Writes into the study folder (av4_retrieval_provenance_nov30/):
  outputs/verification.json   every check, pass/fail and details
  outputs/EXCERPTS.md         verbatim code excerpts with line numbers (generated from the files)
  evidence/                   copies of the run records, model-folder facts, Hugging Face cache facts, library facts
  code_snapshot/              copies of the executed code (paths kept), for the standalone recheck
  export/                     corpus (one copy) and the saved retrieval lists of P20 and P50
"""
from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/RECOVER")
V = ROOT / "reports/ler_tkde_validation_v1"; AV4 = V / "AV4"; S = V / "av4_retrieval_provenance_nov30"
TV = ROOT / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation"
TOKFIX = ROOT / "models/hf/bge-m3-safetensors-tokfix"; COMPLETE = ROOT / "models/hf/bge-m3-safetensors-complete"
HF = Path("/home/jovyan/.cache/huggingface/hub/models--BAAI--bge-m3")
SITE = Path("/home/jovyan/anaconda3/envs/care/lib/python3.10/site-packages")
DATASETS = ("hotpotqa", "2wiki", "musique"); PS = ("P20", "P50")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(TV))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def mtime(p: Path) -> str:
    return datetime.fromtimestamp(os.lstat(p).st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def jl(p: Path): return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def flat(d, p=""):
    o = {}
    for k, v in d.items():
        if isinstance(v, dict): o.update(flat(v, p + k + "."))
        else: o[p + k] = v
    return o


def main() -> int:
    t0 = time.time(); checks = []
    def check(cid, name, ok, detail=None):
        checks.append({"id": cid, "check": name, "pass": bool(ok), **({"detail": detail} if detail is not None else {})})
        print(("PASS " if ok else "FAIL ") + cid + " " + name, flush=True)
    for d in ("outputs", "evidence", "code_snapshot", "export"): (S / d).mkdir(parents=True, exist_ok=True)
    M = {P: json.loads((AV4 / P / "run_manifest.json").read_text()) for P in PS}
    started = {P: M[P]["started"] for P in PS}

    # C1 counts
    st = {P: dict(l.split("=", 1) for l in (AV4 / P / "status.txt").read_text().splitlines() if "=" in l) for P in PS}
    sc = {P: json.loads((AV4 / P / "scores/scores.json").read_text()) for P in PS}
    BB = {P: jl(AV4 / P / "backbone.jsonl") for P in PS}
    trig = {P: sum(1 for r in BB[P] if r.get("trigger")) for P in PS}
    check("C1", "initial abstentions: P20 711, P50 707 (status.txt TRIGGERS, scores.json triggers, backbone trigger flags); 1,500 questions",
          st["P20"]["TRIGGERS"] == "711" and st["P50"]["TRIGGERS"] == "707" and sc["P20"]["triggers"] == 711 and sc["P50"]["triggers"] == 707
          and trig == {"P20": 711, "P50": 707} and all(st[P]["QUESTIONS"] == "1500" and len(BB[P]) == 1500 and st[P]["STATUS"] == "COMPLETE" for P in PS),
          {"status": {P: {k: st[P][k] for k in ("STATUS", "QUESTIONS", "TRIGGERS", "FINISHED")} for P in PS}, "backbone_trigger_flags": trig})
    # C2 code identity
    cur = {f: sha(ROOT / f) for f in M["P20"]["code"]}
    check("C2", "all 7 code files hashed in both manifests are byte-identical today (so the current code is the executed code)",
          all(M[P]["code"] == cur for P in PS), {f: {"manifest": M["P20"]["code"][f][:16], "now": h[:16]} for f, h in cur.items()})
    # C3 manifest difference
    fa, fb = flat(M["P20"]), flat(M["P50"])
    diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
    check("C3", "P20 and P50 manifests differ only in config.pool_size, fingerprint and started", diff == ["config.pool_size", "fingerprint", "started"],
          {k: [fa.get(k), fb.get(k)] for k in diff})
    # C4 one attempt each, no refusal
    drv = (AV4 / "logs/driver.log").read_text()
    bad = {P: sum((AV4 / f"logs/{P}.log").read_text().count(x) for x in ("REFUSING", "Traceback")) for P in PS}
    check("C4", "driver.log: one attempt for each pool size, rc=0; no REFUSING or Traceback in the run logs (no resume from saved pools)",
          drv.count("P=20 attempt") == 2 and "P=20 attempt 1 rc=0" in drv and drv.count("P=50 attempt") == 2 and "P=50 attempt 1 rc=0" in drv and not any(bad.values()),
          {"driver_log": drv.strip().splitlines(), "refusing_or_traceback": bad})
    # C5 corpus identity
    cid_ = {P: {f.name: sha(f) for f in sorted((AV4 / P).iterdir()) if f.name.startswith(("corpus_", "pid_map_"))} for P in PS}
    cman = json.loads((AV4 / "AV4_CORPUS_MANIFEST.json").read_text())
    cst = {P: json.loads((AV4 / P / "corpus_stats.json").read_text()) for P in PS}
    check("C5", "corpus files, passage maps and corpus stats are byte-identical in P20 and P50 and agree with AV4_CORPUS_MANIFEST.json",
          cid_["P20"] == cid_["P50"] and len(cid_["P20"]) == 7 and cst["P20"] == cst["P50"]
          and all(cst["P20"][ds]["corpus_size"] == cman["datasets"][ds]["corpus_size"] for ds in DATASETS),
          {"files": {k: v[:16] for k, v in cid_["P20"].items()}, "corpus_size": {ds: cst["P20"][ds]["corpus_size"] for ds in DATASETS}})
    # C6 / C7 BM25 parameters and the title attribute
    from cessa_phase1.config import RuntimeConfig
    from cessa_phase1.schemas import EvidenceItem
    rc = RuntimeConfig()
    check("C6", "RuntimeConfig has no bm25_k1 / bm25_b, so the runner's getattr defaults (1.5, 0.75) apply; the manifests record the same values",
          not hasattr(rc, "bm25_k1") and not hasattr(rc, "bm25_b") and all(M[P]["bm25"] == {"k1": 1.5, "b": 0.75} for P in PS), {P: M[P]["bm25"] for P in PS})
    ei = EvidenceItem(evidence_id="x", text="t", source_doc_id="x", metadata={"title": "T"})
    check("C7", "EvidenceItem has no 'title' or 'title_clean' attribute, so _get_any(doc, ['title','title_clean']) returns '' in both retrievers",
          not hasattr(ei, "title") and not hasattr(ei, "title_clean"), {"fields": list(EvidenceItem.__dataclass_fields__)})
    # C8 BM25 recomputation on every saved row, body only vs title + body
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    from opendomain_v2_runner import fuse
    corpus = {ds: jl(AV4 / "P20" / f"corpus_{ds}.jsonl") for ds in DATASETS}
    body = {ds: BM25Retriever([EvidenceItem(evidence_id=c["cpid"], text=c["text"], source_doc_id=c["cpid"], metadata={"title": c["title"]}) for c in corpus[ds]], k1=1.5, b=0.75) for ds in DATASETS}
    both = {ds: BM25Retriever([{"source_doc_id": c["cpid"], "title": c["title"], "text": c["text"]} for c in corpus[ds]], k1=1.5, b=0.75) for ds in DATASETS}
    same = lambda a, b: len(a) == len(b) and all(x[0] == y[0] and abs(x[1] - y[1]) <= 1e-9 * max(1, abs(y[1])) for x, y in zip(a, b))
    bm = {}
    for P in PS:
        nb = nt = 0
        for r in BB[P]:
            ds, n = r["dataset"], r["pool_size_P"]
            rec = [(c, float(s)) for c, s in r["sparse"]]
            nb += same([(h.source_doc_id, float(h.score_sparse)) for h in body[ds].search(r["question"], top_k=n)], rec)
            nt += same([(h.source_doc_id, float(h.score_sparse)) for h in both[ds].search(r["question"], top_k=n)], rec)
        bm[P] = {"rows": len(BB[P]), "equal_body_only": nb, "equal_title_plus_body": nt}
        print(P, bm[P], flush=True)
    check("C8", "BM25 indexed BODY TEXT ONLY: on every saved row, the saved BM25 list (ids and scores) equals a recomputation over body text, and not over title + body",
          all(bm[P]["equal_body_only"] == 1500 for P in PS) and all(bm[P]["equal_title_plus_body"] < 1500 for P in PS), bm)
    # C9 fusion
    fz = {P: sum(1 for r in BB[P] if [x[0] for x in fuse(r["sparse"], r["dense"], r["pool_size_P"], 0.5)] == [x["cpid"] for x in r["fused"]] == [p["pid"] for p in r["pool"]]) for P in PS}
    check("C9", "fusion: on every saved row, fuse(saved BM25 list, saved dense list, P, alpha=0.5) gives the saved fused list and the saved pool", fz == {"P20": 1500, "P50": 1500}, fz)
    # C10 dense score lists
    dl = {P: {"len": sorted({len(r["dense"]) for r in BB[P]}), "sparse_len": sorted({len(r["sparse"]) for r in BB[P]}), "pool_len": sorted({len(r["pool"]) for r in BB[P]}),
              "min": min(s for r in BB[P] for _, s in r["dense"]), "max": max(s for r in BB[P] for _, s in r["dense"]),
              "sorted_desc": all(all(a[1] >= b[1] for a, b in zip(r["dense"], r["dense"][1:])) for r in BB[P])} for P in PS}
    check("C10", "dense lists: P entries for each question, scores sorted descending and inside [-1, 1] (cosine of L2-normalised vectors)",
          all(dl[P]["len"] == [int(P[1:])] and -1 <= dl[P]["min"] and dl[P]["max"] <= 1 and dl[P]["sorted_desc"] for P in PS), dl)
    # C11 tokenizer
    tokf = {f.name: sha(f) for f in sorted(TOKFIX.iterdir()) if f.name.startswith(("tokenizer", "sentencepiece", "special_tokens"))}
    check("C11", "dense tokenizer files in models/hf/bge-m3-safetensors-tokfix equal the manifest hashes in both runs; vocabulary 250,002",
          all(M[P]["dense_tokenizer"]["files"] == tokf and M[P]["dense_tokenizer"]["vocab_size"] == 250002 for P in PS), {k: v[:16] for k, v in tokf.items()})
    # C12 weights and Hugging Face cache
    wsha = sha(COMPLETE / "model.safetensors")
    snaps = {s.name: {f.name: os.readlink(f).split("/")[-1] for f in sorted(s.iterdir()) if f.is_symlink()} for s in sorted((HF / "snapshots").iterdir())}
    links = {f.name: os.readlink(f) for f in sorted(TOKFIX.iterdir()) if f.is_symlink()}
    cmp_ = {"config.json": (COMPLETE / "config.json").read_bytes() == (HF / "blobs" / snaps["5617a9f61b028005a4858fdac845db406aefb181"]["config.json"]).read_bytes(),
            "tokenizer_config.json": (TOKFIX / "tokenizer_config.json").read_bytes() == (HF / "blobs" / snaps["5617a9f61b028005a4858fdac845db406aefb181"]["tokenizer_config.json"]).read_bytes()}
    check("C12", "weights: tokfix/model.safetensors -> bge-m3-safetensors-complete; its SHA-256 is the BAAI/bge-m3 cache blob of snapshot 9a0624b8...; "
          "config.json, tokenizer_config.json, tokenizer.json and sentencepiece.bpe.model match snapshot 5617a9f6... (refs/main)",
          links.get("model.safetensors") == "../bge-m3-safetensors-complete/model.safetensors" and snaps["9a0624b896d81da7492a910ffa53731274b6cf3d"].get("model.safetensors") == wsha
          and snaps["5617a9f61b028005a4858fdac845db406aefb181"].get("tokenizer.json") == tokf["tokenizer.json"]
          and snaps["5617a9f61b028005a4858fdac845db406aefb181"].get("sentencepiece.bpe.model") == tokf["sentencepiece.bpe.model"] and all(cmp_.values())
          and (HF / "refs/main").read_text().strip() == "5617a9f61b028005a4858fdac845db406aefb181",
          {"model_safetensors_sha256": wsha, "tokfix_symlinks": links, "byte_equal": cmp_, "refs_main": (HF / "refs/main").read_text().strip(), "snapshots": snaps})
    # C13 file dates before the run
    dates = {"model.safetensors": mtime(COMPLETE / "model.safetensors"), "complete/config.json": mtime(COMPLETE / "config.json"),
             "tokfix folder files (latest)": max(mtime(f) for f in TOKFIX.iterdir()), "cessa_phase1/schemas.py": mtime(ROOT / "cessa_phase1/schemas.py"),
             "cessa_phase1/config.py": mtime(ROOT / "cessa_phase1/config.py")}
    run0 = datetime.strptime(started["P20"], "%Y-%m-%dT%H:%M:%S%z").strftime("%Y-%m-%dT%H:%M:%SZ")
    check("C13", "file dates: weights, config, tokfix files, schemas.py and config.py are older than the P20 start (date evidence only; not a recorded hash)",
          all(v < run0 for v in dates.values()), {"P20_started": run0, **dates})
    # C14 library facts (informational)
    def dist(name):
        d = sorted(SITE.glob(f"{name}-*.dist-info"))
        return {"dist_info": d[0].name, "installed": mtime(d[0])} if d else None
    import torch, transformers, tokenizers, numpy
    lib = {"now": {"torch": torch.__version__, "transformers": transformers.__version__, "tokenizers": tokenizers.__version__, "numpy": numpy.__version__},
           "dist_info": {n: dist(n) for n in ("transformers", "tokenizers", "numpy", "safetensors")},
           "recorded_by_run": {k: M["P20"].get(k) for k in ("python", "platform")}, "note": "The run did not record library versions."}
    checks.append({"id": "C14", "check": "library versions (informational; not recorded by the run)", "pass": None, "detail": lib})

    # ---------------------------------------------------------------- package contents
    ev = S / "evidence"
    for P in PS:
        for f in ("run_manifest.json", "status.txt", "corpus_stats.json"): (ev / f"AV4_{P}_{f}").write_bytes((AV4 / P / f).read_bytes())
        (ev / f"AV4_{P}_scores.json").write_bytes((AV4 / P / "scores/scores.json").read_bytes())
    for f in ("AV4_CORPUS_MANIFEST.json", "AV4_FUSION_TESTS.json", "logs/driver.log", "logs/smoke.log"):
        (ev / ("AV4_" + f.replace("logs/", "logs_"))).write_bytes((AV4 / f).read_bytes())
    (ev / "AV4_invalid_missing_tokenizer_README.md").write_bytes((V / "AV4_invalid_missing_tokenizer/README.md").read_bytes())
    for f in ("config.json", "modules.json", "sentence_bert_config.json", "config_sentence_transformers.json", "DOWNLOAD_NOTE.txt"):
        (ev / f"bge-m3-safetensors-complete_{f}").write_bytes((COMPLETE / f).read_bytes())
    for f in ("tokenizer_config.json", "special_tokens_map.json"): (ev / f"bge-m3-safetensors-tokfix_{f}").write_bytes((TOKFIX / f).read_bytes())
    model_facts = {"tokfix": {f.name: ({"symlink": os.readlink(f)} if f.is_symlink() else {"sha256": sha(f), "bytes": f.stat().st_size}) | {"mtime": mtime(f)} for f in sorted(TOKFIX.iterdir())},
                   "complete": {f.name: {"bytes": f.stat().st_size, "mtime": mtime(f), **({"sha256": wsha} if f.name == "model.safetensors" else {})} for f in sorted(COMPLETE.iterdir())},
                   "complete_has_1_Pooling_folder": (COMPLETE / "1_Pooling").exists(),
                   "hf_cache": {"refs_main": (HF / "refs/main").read_text().strip(), "snapshots_symlink_to_blob": snaps,
                                "blobs": {b.name: {"bytes": b.stat().st_size, "mtime": mtime(b)} for b in sorted((HF / "blobs").iterdir())}}}
    (ev / "MODEL_AND_CACHE_FACTS.json").write_text(json.dumps(model_facts, indent=1))
    (ev / "LIBRARY_FACTS.json").write_text(json.dumps(lib, indent=1))
    cs = S / "code_snapshot"
    for rel in list(M["P20"]["code"]) + ["cessa_phase1/__init__.py", "cessa_phase1/schemas.py", "cessa_phase1/config.py", "cessa_phase1/retrieval/__init__.py",
                                         "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/run_av4.sh"]:
        (cs / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT / rel, cs / rel)
    ex = S / "export"
    for ds in DATASETS: shutil.copy2(AV4 / "P20" / f"corpus_{ds}.jsonl", ex / f"corpus_{ds}.jsonl")
    for P in PS:
        with (ex / f"retrieval_lists_{P}.jsonl").open("w", encoding="utf-8") as h:
            for r in BB[P]:
                h.write(json.dumps({k: r[k] for k in ("dataset", "example_id", "question", "pool_size_P", "sparse", "dense", "fused", "trigger")}
                                   | {"pool": [p["pid"] for p in r["pool"]]}, ensure_ascii=False) + "\n")
    # verbatim excerpts
    EXC = [("RECOVER_ANCHORED_CASCADE_V1/tkde_validation/opendomain_v2_runner.py", [(1, 13), (27, 31), (57, 67), (79, 81), (101, 107), (119, 124), (139, 153), (157, 163)]),
           ("cessa_phase1/retrieval/bm25_retriever.py", [(12, 16), (47, 60), (70, 92), (97, 99), (104, 118), (120, 133)]),
           ("cessa_phase1/retrieval/hf_dense_retriever.py", [(9, 11), (39, 45), (73, 88), (96, 109), (117, 148), (150, 164)]),
           ("cessa_phase1/schemas.py", [(27, 37)]), ("cessa_phase1/evaluation/direct_and_rerank_baselines.py", [(25, 31)]),
           ("RECOVER_ANCHORED_CASCADE_V1/tkde_validation/run_av4.sh", [(1, 40)])]
    o = ["# Verbatim code excerpts (generated by verify_av4_retrieval.py from the files on disk; line numbers are the file's own)", ""]
    for rel, rngs in EXC:
        L = (ROOT / rel).read_text(encoding="utf-8").splitlines()
        o += [f"## `{rel}` (SHA-256 `{sha(ROOT / rel)}`)", ""]
        for a, b in rngs:
            b = min(b, len(L)); o += [f"Lines {a}–{b}:", "```python" if rel.endswith(".py") else "```bash"] + [f"{i:4d}  {L[i - 1]}" for i in range(a, b + 1)] + ["```", ""]
    (S / "outputs/EXCERPTS.md").write_text("\n".join(o))
    rep = {"all_pass": all(c["pass"] for c in checks if c["pass"] is not None), "n_checks": sum(c["pass"] is not None for c in checks),
           "n_failed": sum(c["pass"] is False for c in checks), "runtime_s": round(time.time() - t0, 1), "script_sha256": sha(Path(__file__)), "checks": checks}
    (S / "outputs/verification.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: rep[k] for k in ("all_pass", "n_checks", "n_failed", "runtime_s")}))
    return 0 if rep["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
