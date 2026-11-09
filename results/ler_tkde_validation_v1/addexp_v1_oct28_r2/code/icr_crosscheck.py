"""Cross-check, adapter side: icr_adapter on the same Mistral-7B-Instruct-v0.2 checkpoint, dtype (fp16) and inputs as
icr_source_run.py, in the project environment (transformers 5.7). Compares prompt text, token spans, scores and
rankings with the unmodified source. Writes work/icr_tests/crosscheck.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icr_adapter as A  # noqa: E402

CAMPAIGN = Path(__file__).resolve().parents[1]


def spearman(a: list[float], b: list[float]) -> float:
    ra = torch.tensor(a).argsort().argsort().float(); rb = torch.tensor(b).argsort().argsort().float()
    return float(torch.corrcoef(torch.stack([ra, rb]))[0, 1])


def main() -> None:
    src = json.loads((CAMPAIGN / "work" / "icr_tests" / "source_cases.json").read_text())
    model, tok = A.load(src["model"], dtype=torch.float16)
    rows = []
    for c in src["cases"]:
        text, spans, q0 = A.build(c["query"], c["docs"], A.MISTRAL_SRC)
        ids, dsp, qsp = A.token_spans(tok, text, spans, q0, A.MISTRAL_SRC)
        res = A.rank(model, tok, c["query"], c["docs"], A.MISTRAL_SRC)
        s, t = c["source_scores"], res["scores"]
        rel = max(abs(x - y) for x, y in zip(s, t)) / max(abs(x) for x in s)
        row = {"dataset": c["dataset"], "demo_index": c["demo_index"], "n_docs": len(c["docs"]), "n_tokens": len(ids),
               "prompt_equal": text == c["source_prompt"], "doc_spans_equal": [list(x) for x in dsp] == c["source_doc_spans"],
               "query_span_equal": list(qsp) == c["source_query_span"], "source_order": c["source_order"],
               "adapter_order": res["order"], "order_equal": res["order"] == c["source_order"],
               "top2_equal": res["order"][:2] == c["source_order"][:2], "spearman": spearman(s, t),
               "max_rel_score_diff": rel, "source_scores": s, "adapter_scores": t}
        rows.append(row)
        print(c["dataset"], c["demo_index"], len(c["docs"]), "prompt", row["prompt_equal"], "spans", row["doc_spans_equal"],
              row["query_span_equal"], "order", row["order_equal"], "top2", row["top2_equal"],
              "rho %.3f relmax %.3f" % (row["spearman"], rel))
    p = CAMPAIGN / "work" / "icr_tests" / "crosscheck.json"
    p.write_text(json.dumps({"model": src["model"], "dtype": "float16", "source_torch": src["torch"],
                             "adapter_torch": torch.__version__, "cases": rows}, indent=1))


if __name__ == "__main__":
    main()
