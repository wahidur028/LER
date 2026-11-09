"""Engineering test: the ICR attention wrapper against the stock eager attention reference (output_attentions) on
Gemma 4 E4B, with an input longer than the 512-token sliding window. Inputs are Iter-RetGen demonstration records
(source training/dev splits), never evaluation questions. Writes work/icr_tests/eager_equivalence.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icr_adapter as A  # noqa: E402

CAMPAIGN = Path(__file__).resolve().parents[1]
MODEL = str(Path(__file__).resolve().parents[4] / "models" / "hf" / "gemma-4-E4B-it@ee0ef602")


def main() -> None:
    recs = json.loads((CAMPAIGN / "work" / "iterretgen_demos" / "demo_records.json").read_text())["datasets"]
    model, tok = A.load(MODEL)
    out = {"model": MODEL, "class": type(model).__name__, "cases": []}
    for ds, i, n_docs in [("musique", 0, 6), ("musique", 1, 3), ("hotpotqa", 1, 6)]:
        r = recs[ds][i]
        docs = [A.display(p["metadata"].get("title") or p["source_doc_id"], p["text"]) for p in r["passages"][:n_docs]]
        q = r["paper_question"]
        A.STATE.mask_checks = 0
        res = A.rank(model, tok, q, docs, A.GEMMA4)
        text, spans, q0 = A.build(q, docs, A.GEMMA4)
        ids, dsp, qsp = A.token_spans(tok, text, spans, q0, A.GEMMA4)
        assert ids[0] == tok.bos_token_id and ids.count(tok.bos_token_id) == 1
        vq, _ = A._token_scores(model, ids, qsp)
        rows_custom = None
        # eager reference on the same ids
        A.STATE.active = True; A.STATE.rows = []; A.STATE.q_idx = torch.arange(qsp[0], qsp[1], device=model.device)
        model(input_ids=torch.tensor([ids], device=model.device), use_cache=False, logits_to_keep=1)
        A.STATE.active = False; rows_custom = torch.stack(A.STATE.rows, 0); A.STATE.rows = []
        model.set_attn_implementation("eager")
        with torch.no_grad():
            o = model(input_ids=torch.tensor([ids], device=model.device), use_cache=False, output_attentions=True,
                      logits_to_keep=1)
        model.set_attn_implementation(A.ICR_ATTN)
        rows_eager = torch.stack([a[0][:, qsp[0]:qsp[1], :].float().mean(1) for a in o.attentions], 0)
        d = (rows_custom - rows_eager).abs()
        rel = float(d.sum() / rows_eager.abs().sum())
        dscore_c = [float(rows_custom.sum(0).sum(0)[a:b].sum()) for a, b in dsp]
        dscore_e = [float(rows_eager.sum(0).sum(0)[a:b].sum()) for a, b in dsp]
        case = {"dataset": ds, "demo_index": i, "n_docs": n_docs, "n_tokens": len(ids), "query_tokens": qsp[1] - qsp[0],
                "layers": int(rows_custom.shape[0]), "mask_checks_in_rank": A.STATE.mask_checks,
                "row_sums_custom_minmax": [float(rows_custom.sum(-1).min()), float(rows_custom.sum(-1).max())],
                "max_abs_diff": float(d.max()), "rel_l1_diff": rel,
                "uncalibrated_doc_attn_custom": dscore_c, "uncalibrated_doc_attn_eager": dscore_e,
                "same_uncalibrated_order": sorted(range(n_docs), key=lambda k: -dscore_c[k]) ==
                                           sorted(range(n_docs), key=lambda k: -dscore_e[k]),
                "icr_scores": res["scores"], "icr_order": res["order"], "icr_seconds": res["seconds"]}
        out["cases"].append(case)
        print(ds, i, len(ids), "maxdiff %.2e rel %.2e" % (case["max_abs_diff"], rel), case["same_uncalibrated_order"],
              res["order"], "%.2fs" % res["seconds"], "maskchecks", A.STATE.mask_checks)
    out["peak_gpu_gb"] = torch.cuda.max_memory_allocated() / 1e9
    p = CAMPAIGN / "work" / "icr_tests" / "eager_equivalence.json"; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print("class", out["class"], "peak GB %.1f" % out["peak_gpu_gb"])


if __name__ == "__main__":
    main()
