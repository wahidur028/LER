"""Dataset statistics for the nine frozen cohort files of the primary evaluation (3 cohorts x 3 datasets). CPU only;
no inference; the running experiments are not touched.

Per question: query tokens (question alone); full-pool tokens (sum over every candidate of title + "\\n" + stored
passage text, before any clipping; no instructions, no question); support count (distinct annotated supporting
passages under the evidence audit's mapping, GoldV2.groups: one group per annotated title, or per supporting
paragraph on MuSiQue; a group may map to several same-title pool passages, reported separately).

Tokenizer: the primary reader's own vocabulary and merges, read from the GGUF blob that serves gemma4:latest
(architecture gemma4; 262,144 pieces; 514,906 BPE merges; the GGUF "scores" field holds token indices, so the
vocabulary is a byte-fallback BPE, not a Unigram model). Built with the HF tokenizers library as BPE with the
SentencePiece-style whitespace normalizer (" " -> "\\u2581"), no pre-tokenizer, byte fallback. Validation: on 400
recorded reader requests, the server's own prompt_eval_count exceeds this tokenizer's count of the prompt body by a
constant 16 tokens on every request (the fixed chat-template wrapper), i.e. the body tokenization is exact.
Special tokens disabled, no truncation. Means and sample SD (ddof=1) over the 1,500 questions per dataset.

    TOKENIZERS_PARALLELISM=false python tkde_validation/review_closure_v1/dataset_statistics.py
"""
from __future__ import annotations
import json, os, statistics, sys, time
from collections import Counter
from pathlib import Path
from rc_common import DATASETS, OUT, ROOT, V, gold, sha, write_csv, write_json

PYLIB = Path("/tmp/claude-1000/-home-jovyan-wahidur-vol-RECOVER-ASTAR/b17ee75b-29e1-46ad-b2e3-93f86c0ec50e/scratchpad/pylib")
GGUF = Path("/home/jovyan/.ollama/models/blobs/sha256-4c27e0f5b5adf02ac956c7322bd2ee7636fe3f45a8512c9aba5385242cb6e09a")
OLLAMA_DIGEST = "c6eb396dbd5992bbe3f5cdb947e8bbc0ee413d7c17e2beaae69f5d569cf982eb"
SEEDS = (101, 102, 103)


def load_tokenizer() -> tuple:
    sys.path.insert(0, str(PYLIB))
    from gguf import GGUFReader
    from tokenizers import Tokenizer, models, normalizers, decoders
    r = GGUFReader(str(GGUF))
    def lst(k):
        f = r.fields[k]
        return [bytes(f.parts[i]).decode(errors="replace") if str(f.parts[i].dtype) == "uint8" else f.parts[i].tolist()[0] for i in f.data]
    meta = {}
    for k, f in r.fields.items():
        if (k.startswith("general.") or k.startswith("tokenizer.ggml.")) and len(f.data) == 1:
            p = f.parts[f.data[0]]
            try: meta[k] = bytes(p).decode() if str(p.dtype) == "uint8" else p.tolist()
            except Exception: meta[k] = "?"
    tokens, merges, scores = lst("tokenizer.ggml.tokens"), lst("tokenizer.ggml.merges"), lst("tokenizer.ggml.scores")
    vocab = {t: i for i, t in enumerate(tokens)}
    pairs = [tuple(m.split(" ", 1)) for m in merges]
    assert all(a in vocab and b in vocab and a + b in vocab for a, b in pairs), "merge outside the vocabulary"
    tk = Tokenizer(models.BPE(vocab=vocab, merges=pairs, unk_token="<unk>", byte_fallback=True, fuse_unk=True))
    tk.normalizer = normalizers.Replace(" ", "▁"); tk.pre_tokenizer = None
    tk.decoder = decoders.Sequence([decoders.Replace("▁", " "), decoders.ByteFallback(), decoders.Fuse()])
    enc = lambda s: tk.encode(s, add_special_tokens=False).ids
    Q = [json.loads(l) for i, l in zip(range(400), open(V / "AV2_AV3/cohort101/requests.jsonl"))]
    offsets = Counter(q["prompt_eval_count"] - len(enc(q["prompt"])) for q in Q)
    ident = {"ollama_model": "gemma4:latest", "ollama_manifest_digest": OLLAMA_DIGEST, "gguf_blob": str(GGUF),
             "gguf_blob_sha256_from_name": GGUF.name.split("-")[1], "gguf_metadata": meta,
             "n_tokens": len(tokens), "n_merges": len(merges), "scores_field": "token indices (score[i] == i), not log-probabilities",
             "construction": "HF tokenizers BPE(vocab, merges, byte_fallback) + Replace(' ', '\\u2581') normalizer, no pre-tokenizer",
             "library_versions": {"tokenizers": __import__("tokenizers").__version__, "gguf": "0.19.0 (isolated scratch install)"},
             "special_tokens": "disabled (add_special_tokens=False; no post-processor, so no BOS)", "truncation": "none",
             "validation_against_server": {"requests": len(Q), "source": "AV2_AV3/cohort101/requests.jsonl (first 400)",
                                           "prompt_eval_count_minus_body_tokens": dict(offsets),
                                           "reading": "a single constant offset on every request = the fixed chat-template wrapper; body tokenization exact"
                                           if len(offsets) == 1 else "NOT a single constant: tokenization not validated"},
             "probe_encodings": {s: {"tokens": tk.encode(s, add_special_tokens=False).tokens, "n": len(enc(s))}
                                 for s in ("Hello world", "Which canal was built between 1836 and 1847?")}}
    return enc, ident


def main():
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    out = OUT / "dataset_statistics"; t0 = time.time()
    enc, ident = load_tokenizer(); n = lambda s: len(enc(s))
    problems = [] if len(ident["validation_against_server"]["prompt_eval_count_minus_body_tokens"]) == 1 else ["tokenizer validation failed"]
    sys.path.insert(0, str(ROOT))
    from cessa_phase1.evaluation.benchmark_loader import load_benchmark
    from v2_common import closed_pool_passages
    files = {(ds, s): ROOT / f"reports/recover_untouched_test_v1/cohorts/seed{s}/{ds}_test500_seed{s}.jsonl" for s in SEEDS for ds in DATASETS}
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing: problems.append(f"missing inputs: {missing}")
    hashes = {f"{ds}/seed{s}": sha(p) for (ds, s), p in files.items() if p.exists()}
    rows, verify, ids = [], {}, {ds: {} for ds in DATASETS}
    for s in SEEDS:
        g = gold({ds: files[(ds, s)] for ds in DATASETS})
        for ds in DATASETS:
            ex = load_benchmark(ds, files[(ds, s)], limit=None, seed=42, shuffle=False)
            ids[ds][s] = {str(e.example_id) for e in ex}
            if len(ex) != 500 or len(ids[ds][s]) != 500: problems.append(f"{ds} seed{s}: {len(ex)} rows, {len(ids[ds][s])} unique ids (expected 500)")
            for e in ex:
                k = (ds, str(e.example_id)); pool = closed_pool_passages(ds, e); groups = g.groups.get(k, [])
                rows.append({"dataset": ds, "cohort_seed": s, "example_id": k[1], "query_tokens": n(str(e.question)),
                             "full_pool_tokens": sum(n(f"{p.title}\n{p.text}") for p in pool), "pool_passages": len(pool),
                             "support_count": len(groups), "support_pool_passages": sum(len(x) for x in groups),
                             "support_groups_ambiguous": sum(1 for x in groups if len(x) > 1)})
    for ds in DATASETS:
        a, b, c = (ids[ds][s] for s in SEEDS)
        verify[ds] = {"per_cohort": {s: len(ids[ds][s]) for s in SEEDS}, "overlap_101_102": len(a & b), "overlap_101_103": len(a & c),
                      "overlap_102_103": len(b & c), "union": len(a | b | c)}
        if len(a | b | c) != 1500 or (a & b) or (a & c) or (b & c): problems.append(f"{ds}: overlap or wrong union")
    summ = []
    for ds in DATASETS:
        sub = [r for r in rows if r["dataset"] == ds]; rec = {"dataset": ds, "questions": len(sub)}
        for f in ("query_tokens", "full_pool_tokens", "support_count", "pool_passages", "support_pool_passages"):
            v = [r[f] for r in sub]; rec[f"{f}_mean"] = statistics.fmean(v); rec[f"{f}_sd_ddof1"] = statistics.stdev(v)
        summ.append(rec)
    write_csv(out / "per_question_statistics.csv", rows); write_csv(out / "dataset_summary.csv", summ)
    write_json(out / "metadata.json", {"definition": __doc__, "status": "PASS" if not problems else "CHECK", "problems": problems,
                                       "tokenizer": ident, "source_files_sha256": hashes, "verification": verify,
                                       "records": len(rows), "elapsed_s": round(time.time() - t0, 1)})
    print(json.dumps({"status": "PASS" if not problems else "CHECK", "problems": problems, "records": len(rows),
                      "validation": ident["validation_against_server"]["prompt_eval_count_minus_body_tokens"], "probe": ident["probe_encodings"],
                      "summary": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in summ]}, indent=1))


if __name__ == "__main__":
    main()
