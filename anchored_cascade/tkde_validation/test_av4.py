"""AV4 fusion and corpus-identity tests (CPU). Writes reports/ler_tkde_validation_v1/AV4/AV4_FUSION_TESTS.json."""
from __future__ import annotations
import json, sys, traceback
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
R = []
def t(fn):
    try: fn(); R.append({"test": fn.__name__, "status": "PASS", "doc": fn.__doc__.strip()})
    except Exception as e: R.append({"test": fn.__name__, "status": "FAIL", "doc": fn.__doc__.strip(), "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-600:]})

def main():
    root = Path(sys.argv[sys.argv.index("--root") + 1]).resolve(); sys.path.insert(0, str(root))
    from opendomain_v2_runner import fuse, build_corpus, cpid_of
    class D:
        def __init__(s, t, x): s.source_doc_id, s.text, s.metadata = t, x, {"title": t}
    class X:
        def __init__(s, q, d): s.example_id, s.context_docs = q, d

    def fusion_before_truncation_admits_dense_only():
        """A passage found only by the dense retriever enters the pool when its fused score earns it -- the defect was truncating the sparse list first."""
        sp = [(f"s{i}", 10.0 - i) for i in range(5)]; de = [("d0", 0.99)] + [(f"s{i}", 0.5 - 0.01 * i) for i in range(4)]
        pool = [c for c, *_ in fuse(sp, de, 5)]
        assert "d0" in pool, pool
    def NEGATIVE_sparse_first_truncation_drops_dense_only():
        """The historical rule (sparse then dense, dedup, cut to P) never admits a dense-only passage when BM25 fills P."""
        sp = [(f"s{i}", 10.0 - i) for i in range(5)]; de = [("d0", 0.99)]
        merged = []; [merged.append(c) for c, _ in sp + de if c not in merged]
        assert "d0" not in merged[:5]
    def fusion_matches_documented_formula():
        """fused = 0.5 * minmax(dense) + 0.5 * minmax(sparse) over the union, absent = 0 -- the run_direct_baseline 'hybrid' rule."""
        sp = [("a", 4.0), ("b", 2.0)]; de = [("b", 0.8), ("c", 0.4)]
        f = {c: x for c, x, *_ in fuse(sp, de, 3)}
        # union a,b,c; sparse [4,2,0] -> [1,.5,0]; dense [0,.8,.4] -> [0,1,.5]
        assert abs(f["a"] - 0.5) < 1e-9 and abs(f["b"] - 0.75) < 1e-9 and abs(f["c"] - 0.25) < 1e-9, f
    def deterministic_tie_break():
        """Equal fused scores are ordered by corpus id."""
        sp = [("z", 1.0), ("y", 1.0)]; de = []
        assert [c for c, *_ in fuse(sp, de, 2)] == ["y", "z"]
    def corpus_keeps_distinct_same_title_passages():
        """Two questions carrying different text under one title yield two corpus passages; identical (title, text) merge."""
        ex = [X("q1", [D("Paris", "capital of France"), D("Eiffel", "tower")]), X("q2", [D("Paris", "city in Texas"), D("Eiffel", "tower")])]
        corpus, pm, st = build_corpus("toy", ex)
        assert st["corpus_size"] == 3 and st["merged_exact_duplicates"] == 1 and st["titles_with_multiple_distinct_passages"] == 1
        assert pm["q1"][0] != pm["q2"][0] and pm["q1"][1] == pm["q2"][1]
    def gold_mapping_is_exact():
        """Every question-local passage maps to the corpus passage with its own text."""
        ex = [X("q1", [D("Paris", "capital of France")]), X("q2", [D("Paris", "city in Texas")])]
        corpus, pm, _ = build_corpus("toy", ex); by = {p.pid: p for p in corpus}
        assert by[pm["q2"][0]].text == "city in Texas" and pm["q2"][0] == cpid_of("toy", "Paris", "city in Texas")
    def NEGATIVE_historical_dense_model_has_no_tokenizer():
        """The historical BGE-M3 directory has no tokenizer files: the loader falls back to 5 tokens, every word is <unk>."""
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(str(root / "models/hf/bge-m3-safetensors-complete"))
        ids = tok("Penobscot Marine Museum")["input_ids"][1:-1]
        assert tok.vocab_size < 10 and ids and set(ids) == {tok.unk_token_id}

    def dense_model_tokenizer_is_real():
        """The directory the runner uses has the official BGE-M3 tokenizer (250,002 entries) and splits words into subwords."""
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(str(root / "models/hf/bge-m3-safetensors-tokfix"))
        ids = tok("Penobscot Marine Museum")["input_ids"][1:-1]
        assert tok.vocab_size == 250002 and tok.unk_token_id not in ids and len(set(ids)) == len(ids)

    for f in (fusion_before_truncation_admits_dense_only, NEGATIVE_sparse_first_truncation_drops_dense_only,
              fusion_matches_documented_formula, deterministic_tie_break, corpus_keeps_distinct_same_title_passages, gold_mapping_is_exact,
              NEGATIVE_historical_dense_model_has_no_tokenizer, dense_model_tokenizer_is_real):
        t(f)
    n = sum(r["status"] == "PASS" for r in R)
    for r in R: print(r["status"], r["test"], r.get("error", ""))
    out = root / "reports/ler_tkde_validation_v1/AV4/AV4_FUSION_TESTS.json"; out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"passed": n, "total": len(R), "results": R}, indent=1)); print(f"{n}/{len(R)} passed")
    return 0 if n == len(R) else 1

if __name__ == "__main__":
    raise SystemExit(main())
