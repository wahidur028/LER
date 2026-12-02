#!/usr/bin/env python3
"""Standalone recheck of the AV4 retrieval provenance package (2026-11-30). Python 3.9+, standard library only
(PyYAML is optional, for one check). It uses only the files inside the package: no server, no model, no retrieval run.

  python3 code/recheck_from_package.py --root <package folder> [--sample N]

Checks:
  R1  code_snapshot files have the SHA-256 that both run manifests recorded (so the snapshot is the executed code)
  R2  the P20 and P50 manifests differ only in config.pool_size, fingerprint and started
  R3  initial abstentions 711 / 707 (status, scores, and the trigger flags of the exported rows)
  R4  the exported corpus has the corpus hashes that the server check recorded for P20 and P50
  R5  EvidenceItem (executed schemas.py) has no title / title_clean attribute
  R6  RuntimeConfig (executed config.py) has no bm25_k1 / bm25_b (needs PyYAML; skipped without it)
  R7  BM25, executed class, recomputed over the exported corpus: equal to the saved BM25 list with BODY TEXT ONLY,
      and not equal with title + body (all rows, or --sample N rows for each pool size)
  R8  fusion, executed fuse() and _normalize() source text: equal to the saved fused list and the saved pool (all rows)
  R9  dense lists: P entries, sorted descending, scores inside [-1, 1]
  R10 the recorded model facts agree: tokenizer hashes = manifest; model.safetensors SHA-256 = the Hugging Face cache
      blob of snapshot 9a0624b8...; tokenizer.json and sentencepiece.bpe.model = snapshot 5617a9f6... (refs/main)
"""
from __future__ import annotations
import argparse, ast, hashlib, json, sys, time, types
from pathlib import Path

DATASETS = ("hotpotqa", "2wiki", "musique"); PS = ("P20", "P50")
W, MAIN = "9a0624b896d81da7492a910ffa53731274b6cf3d", "5617a9f61b028005a4858fdac845db406aefb181"


def sha(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()
def jl(p: Path): return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]


def flat(d, p=""):
    o = {}
    for k, v in d.items():
        if isinstance(v, dict): o.update(flat(v, p + k + "."))
        else: o[p + k] = v
    return o


def func_source(path: Path, name: str) -> str:
    src = path.read_text(encoding="utf-8"); tree = ast.parse(src)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return "\n".join(src.splitlines()[node.lineno - 1: node.end_lineno])


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--sample", type=int, default=0); a = ap.parse_args()
    R = Path(a.root); ev, cs, ex = R / "evidence", R / "code_snapshot", R / "export"; t0 = time.time(); checks = []
    def check(cid, name, ok, detail=None):
        checks.append({"id": cid, "check": name, "pass": ok, **({"detail": detail} if detail is not None else {})})
        print(("PASS " if ok else "SKIP " if ok is None else "FAIL ") + cid + " " + name, flush=True)
    M = {P: json.loads((ev / f"AV4_{P}_run_manifest.json").read_text()) for P in PS}
    snap = {f: sha(cs / f) for f in M["P20"]["code"]}
    check("R1", "code_snapshot = executed code (7 files, both manifests)", all(M[P]["code"] == snap for P in PS), {f: h[:16] for f, h in snap.items()})
    fa, fb = flat(M["P20"]), flat(M["P50"]); diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
    check("R2", "manifests differ only in pool_size, fingerprint, started", diff == ["config.pool_size", "fingerprint", "started"], {k: [fa.get(k), fb.get(k)] for k in diff})
    rows = {P: jl(ex / f"retrieval_lists_{P}.jsonl") for P in PS}
    st = {P: dict(l.split("=", 1) for l in (ev / f"AV4_{P}_status.txt").read_text().splitlines() if "=" in l) for P in PS}
    scs = {P: json.loads((ev / f"AV4_{P}_scores.json").read_text())["triggers"] for P in PS}
    tr = {P: sum(1 for r in rows[P] if r["trigger"]) for P in PS}
    check("R3", "initial abstentions 711 / 707", tr == {"P20": 711, "P50": 707} and scs == tr and {P: int(st[P]["TRIGGERS"]) for P in PS} == tr
          and all(len(rows[P]) == 1500 for P in PS), {"rows": tr, "scores": scs})
    ver = json.loads((R / "outputs/verification.json").read_text()); c5 = next(c for c in ver["checks"] if c["id"] == "C5")["detail"]["files"]
    check("R4", "exported corpus = the P20/P50 corpus (hash prefixes recorded by the server check)",
          all(sha(ex / f"corpus_{ds}.jsonl")[:16] == c5[f"corpus_{ds}.jsonl"] for ds in DATASETS))
    sys.path.insert(0, str(cs))
    from cessa_phase1.schemas import EvidenceItem
    from cessa_phase1.retrieval.bm25_retriever import BM25Retriever
    e = EvidenceItem(evidence_id="x", text="t", source_doc_id="x", metadata={"title": "T"})
    check("R5", "EvidenceItem has no title / title_clean attribute", not hasattr(e, "title") and not hasattr(e, "title_clean"))
    try:
        import yaml  # noqa: F401
        from cessa_phase1.config import RuntimeConfig
        rc = RuntimeConfig(); check("R6", "RuntimeConfig has no bm25_k1 / bm25_b (runner defaults 1.5 / 0.75 apply)", not hasattr(rc, "bm25_k1") and not hasattr(rc, "bm25_b"))
    except ImportError:
        check("R6", "RuntimeConfig check skipped (PyYAML not installed)", None)
    corpus = {ds: jl(ex / f"corpus_{ds}.jsonl") for ds in DATASETS}
    body = {ds: BM25Retriever([EvidenceItem(evidence_id=c["cpid"], text=c["text"], source_doc_id=c["cpid"], metadata={"title": c["title"]}) for c in corpus[ds]], k1=1.5, b=0.75) for ds in DATASETS}
    both = {ds: BM25Retriever([{"source_doc_id": c["cpid"], "title": c["title"], "text": c["text"]} for c in corpus[ds]], k1=1.5, b=0.75) for ds in DATASETS}
    same = lambda x, y: len(x) == len(y) and all(p[0] == q[0] and abs(p[1] - q[1]) <= 1e-9 * max(1, abs(q[1])) for p, q in zip(x, y))
    bm = {}
    for P in PS:
        sel = rows[P][: a.sample] if a.sample else rows[P]; nb = nt = 0
        for r in sel:
            rec = [(c, float(s)) for c, s in r["sparse"]]; q, n, ds = r["question"], r["pool_size_P"], r["dataset"]
            nb += same([(h.source_doc_id, float(h.score_sparse)) for h in body[ds].search(q, top_k=n)], rec)
            nt += same([(h.source_doc_id, float(h.score_sparse)) for h in both[ds].search(q, top_k=n)], rec)
        bm[P] = {"rows": len(sel), "equal_body_only": nb, "equal_title_plus_body": nt}
    check("R7", "BM25 indexed body text only (saved list = body-only recomputation on every checked row)",
          all(bm[P]["equal_body_only"] == bm[P]["rows"] and bm[P]["equal_title_plus_body"] < bm[P]["rows"] for P in PS), bm)
    stub = types.ModuleType("cessa_phase1.evaluation.direct_and_rerank_baselines")
    exec(func_source(cs / "cessa_phase1/evaluation/direct_and_rerank_baselines.py", "_normalize"), stub.__dict__)
    sys.modules.setdefault("cessa_phase1.evaluation", types.ModuleType("cessa_phase1.evaluation")); sys.modules[stub.__name__] = stub
    ns = {}; exec(func_source(cs / "RECOVER_ANCHORED_CASCADE_V1/tkde_validation/opendomain_v2_runner.py", "fuse"), ns); fuse = ns["fuse"]
    fz = {P: sum(1 for r in rows[P] if [x[0] for x in fuse(r["sparse"], r["dense"], r["pool_size_P"], 0.5)] == [x["cpid"] for x in r["fused"]] == r["pool"]) for P in PS}
    check("R8", "fusion: fuse(saved BM25, saved dense, P, 0.5) = saved fused list = saved pool (all rows)", fz == {"P20": 1500, "P50": 1500}, fz)
    okd = all(len(r["dense"]) == int(P[1:]) and all(-1 <= s <= 1 for _, s in r["dense"]) and all(x[1] >= y[1] for x, y in zip(r["dense"], r["dense"][1:])) for P in PS for r in rows[P])
    check("R9", "dense lists: P entries, sorted descending, inside [-1, 1]", okd)
    mf = json.loads((ev / "MODEL_AND_CACHE_FACTS.json").read_text()); tok = {k: v["sha256"] for k, v in mf["tokfix"].items() if "sha256" in v}
    snaps = mf["hf_cache"]["snapshots_symlink_to_blob"]
    check("R10", "recorded model facts agree with the manifests and the Hugging Face cache snapshots",
          all(M[P]["dense_tokenizer"]["files"] == tok for P in PS) and mf["complete"]["model.safetensors"]["sha256"] == snaps[W]["model.safetensors"]
          and snaps[MAIN]["tokenizer.json"] == tok["tokenizer.json"] and snaps[MAIN]["sentencepiece.bpe.model"] == tok["sentencepiece.bpe.model"]
          and mf["hf_cache"]["refs_main"] == MAIN and mf["tokfix"]["model.safetensors"]["symlink"] == "../bge-m3-safetensors-complete/model.safetensors")
    done = [c for c in checks if c["pass"] is not None]
    rep = {"all_pass": all(c["pass"] for c in done), "n_checks": len(done), "n_failed": sum(not c["pass"] for c in done),
           "n_skipped": sum(c["pass"] is None for c in checks), "sample": a.sample, "runtime_s": round(time.time() - t0, 1), "checks": checks}
    print(json.dumps({k: rep[k] for k in ("all_pass", "n_checks", "n_failed", "n_skipped", "sample", "runtime_s")}))
    (Path.cwd() / "recheck_report.json").write_text(json.dumps(rep, indent=1, default=str))
    return 0 if rep["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
