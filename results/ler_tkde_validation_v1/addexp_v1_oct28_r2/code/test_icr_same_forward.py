"""Engineering test: inside ONE eager forward, the wrapper's query-row probabilities (_record) against the stock eager
attention weights of the same layer, to separate row-computation error from SDPA-vs-eager forward drift.
Writes work/icr_tests/same_forward.json. Inputs: demonstration records only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import icr_adapter as A  # noqa: E402

CAMPAIGN = Path(__file__).resolve().parents[1]
MODEL = str(Path(__file__).resolve().parents[4] / "models" / "hf" / "gemma-4-E4B-it@ee0ef602")
DIFFS: list = []


def icr_eager_check(module, query, key, value, attention_mask, **kwargs):
    from transformers.models.gemma4.modeling_gemma4 import eager_attention_forward
    out, w = eager_attention_forward(module, query, key, value, attention_mask, **kwargs)
    A._record(query, key, attention_mask, kwargs)
    ref = w[0][:, A.STATE.q_idx, :].float().mean(1)
    DIFFS.append(((A.STATE.rows[-1] - ref).abs().max().item(), (A.STATE.rows[-1] - ref).abs().sum().item() / ref.sum().item(),
                  kwargs.get("sliding_window")))
    return out, w


def main() -> None:
    from transformers import AttentionInterface
    from transformers.masking_utils import AttentionMaskInterface, eager_mask
    AttentionInterface.register("icr_eager_check", icr_eager_check)
    AttentionMaskInterface.register("icr_eager_check", eager_mask)
    recs = json.loads((CAMPAIGN / "work" / "iterretgen_demos" / "demo_records.json").read_text())["datasets"]
    model, tok = A.load(MODEL)
    r = recs["musique"][0]
    docs = [A.display(p["metadata"].get("title") or p["source_doc_id"], p["text"]) for p in r["passages"][:6]]
    text, spans, q0 = A.build(r["paper_question"], docs, A.GEMMA4)
    ids, dsp, qsp = A.token_spans(tok, text, spans, q0, A.GEMMA4)
    x = torch.tensor([ids], device=model.device)
    out = {"n_tokens": len(ids)}
    with torch.no_grad():
        logits = {}
        for impl in ["sdpa", "eager", "icr_eager_check", A.ICR_ATTN]:
            model.set_attn_implementation(impl)
            A.STATE.active = impl in ("icr_eager_check", A.ICR_ATTN); A.STATE.rows = []
            A.STATE.q_idx = torch.arange(qsp[0], qsp[1], device=model.device)
            logits[impl] = model(input_ids=x, use_cache=False, logits_to_keep=1).logits[0, -1].float()
            A.STATE.active = False
    out["same_forward_max_abs"] = max(d[0] for d in DIFFS)
    out["same_forward_rel_l1_max"] = max(d[1] for d in DIFFS)
    out["layers_checked"] = len(DIFFS)
    out["logit_maxdiff_sdpa_vs_eager"] = float((logits["sdpa"] - logits["eager"]).abs().max())
    out["logit_maxdiff_sdpa_vs_icr"] = float((logits["sdpa"] - logits[A.ICR_ATTN]).abs().max())
    out["logit_maxdiff_eager_vs_eagercheck"] = float((logits["eager"] - logits["icr_eager_check"]).abs().max())
    out["argmax_equal_sdpa_eager"] = int(logits["sdpa"].argmax()) == int(logits["eager"].argmax())
    p = CAMPAIGN / "work" / "icr_tests" / "same_forward.json"; p.write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
