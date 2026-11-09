"""Freeze the Iter-RetGen demonstration knowledge: for each paper demonstration, rank its own source context with the
shared cross-encoder using the demonstration question (the method's iteration-1 query) and keep the top 5, rendered
as reader evidence. Writes PROMPTS/iterretgen/demo_knowledge.json and one rendered prefix per dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

CAMPAIGN = Path(__file__).resolve().parents[1]
RECOVER = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RECOVER)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from cessa_phase1.schemas import EvidenceItem  # noqa: E402
import iterretgen_lib as L  # noqa: E402

ASCII = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--reranker-model", default="models/hf/bge-reranker-v2-m3-complete")
    p.add_argument("--device", default="cuda")
    a = p.parse_args()
    from cessa_phase1.evaluation.direct_and_rerank_baselines import ManualCrossEncoderReranker
    reranker = ManualCrossEncoderReranker(model_name=str(RECOVER / a.reranker_model), device=a.device, batch_size=32)
    src_path = CAMPAIGN / "work" / "iterretgen_demos" / "demo_records.json"
    src = json.loads(src_path.read_text())
    out = {"source": src["source"], "demo_records_sha256": hashlib.sha256(src_path.read_bytes()).hexdigest(),
           "reranker_model": a.reranker_model, "top_k": L.TOP_K, "datasets": {}}
    for ds, recs in src["datasets"].items():
        rows = []
        for r in recs:
            assert r["found"], (ds, r["demo_index"])
            q = r["paper_question"].translate(ASCII)
            docs = [EvidenceItem(**x) for x in r["passages"]]
            scores = [float(s) for s in reranker.score(q, docs)]
            order = sorted(range(len(docs)), key=lambda i: (-scores[i], i))[: L.TOP_K]
            rows.append({"demo_index": r["demo_index"], "source_id": r["source_id"], "source_file": r["source_file"],
                         "question": q, "rationale": r["paper_rationale"].translate(ASCII),
                         "answer": r["paper_answer"].translate(ASCII), "top5_pool_index": order,
                         "top5_scores": [scores[i] for i in order], "top5_titles": [docs[i].source_doc_id for i in order],
                         "knowledge": L.format_evidence([docs[i] for i in order])})
        out["datasets"][ds] = rows
    L.DEMO_FILE.parent.mkdir(parents=True, exist_ok=True)
    L.DEMO_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for ds in out["datasets"]:
        pre = L.demo_prefix(out, ds)
        assert "{Knowledge}" not in pre
        (L.DEMO_FILE.parent / f"{ds}_demo_prefix.txt").write_text(pre)
        print(ds, len(pre), "chars;", [r["top5_titles"][:2] for r in out["datasets"][ds]])


if __name__ == "__main__":
    main()
