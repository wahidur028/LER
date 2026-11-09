"""Cross-check, source side: the unmodified ICR implementation (OSU-NLP-Group/In-Context-Reranking @ 76d7dd8) with
its documented Mistral-7B-Instruct-v0.2 backbone, eager path (use_fa2=False), masked_NA_calibration, QA prompt, full
window, run in the isolated source-pinned environment (envs/icr_src_env). Inputs: demonstration records only.
Writes work/icr_tests/source_cases.json, consumed by icr_crosscheck.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CAMPAIGN / "work" / "icr_source_76d7dd8")); sys.path.insert(0, str(Path(__file__).resolve().parent))
from src.in_context_reranker import InContextReranker  # noqa: E402
import icr_adapter as A  # noqa: E402  (display rule only)

MISTRAL = str(Path(__file__).resolve().parents[4] / "models" / "hf" / "mistralai" / "Mistral-7B-Instruct-v0.2")
CASES = [("musique", 0, 6), ("musique", 1, 3), ("hotpotqa", 1, 6), ("2wiki", 2, 6), ("musique", 2, 16)]


def cases() -> list[dict]:
    recs = json.loads((CAMPAIGN / "work" / "iterretgen_demos" / "demo_records.json").read_text())["datasets"]
    out = []
    for ds, i, n in CASES:
        r = recs[ds][i]
        out.append({"dataset": ds, "demo_index": i, "query": r["paper_question"],
                    "docs": [A.display(p["metadata"].get("title") or p["source_doc_id"], p["text"]) for p in r["passages"][:n]]})
    return out


def main() -> None:
    import torch
    icr = InContextReranker(MISTRAL, prompt_template="instruct", scoring_strategy="masked_NA_calibration", use_fa2=False,
                            retrieval_type="QA", sliding_window_size=-1, sliding_window_stride=10, reverse_doc_order=False)
    out = []
    for c in cases():
        icr.sliding_window_size = -1          # rerank() overwrites it with the first call's doc count; keep one full window
        (ids, scores), _ = icr.rerank(c["query"], list(c["docs"]), return_per_doc_results=False, order="desc")
        per_doc = [None] * len(c["docs"])
        for k, s in zip(ids, scores):
            per_doc[k] = float(s)
        prompt, spans, qs, qe = icr._prepare_input_for_document_retrieval(c["query"], c["docs"], query_position="last")
        out.append({**c, "source_order": list(ids), "source_scores": per_doc, "source_prompt": prompt,
                    "source_doc_spans": [list(s) for s in spans], "source_query_span": [qs, qe + 1]})
        print(c["dataset"], c["demo_index"], len(c["docs"]), ids)
    p = CAMPAIGN / "work" / "icr_tests" / "source_cases.json"; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"model": MISTRAL, "torch": torch.__version__, "cases": out}, indent=1))


if __name__ == "__main__":
    main()
