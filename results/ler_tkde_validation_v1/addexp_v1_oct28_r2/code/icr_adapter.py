"""In-Context Re-ranking (Chen et al., ICR; OSU-NLP-Group/In-Context-Reranking @ 76d7dd8, MIT), default method
`masked_NA_calibration`, re-implemented for transformers 5.7 so that it runs on the project's Gemma 4 E4B checkpoint.

Faithful to the source (src/in_context_reranker.py):
  * 'instruct' template, retrieval_type 'QA' (the multi-hop setting in experiments.py): prefix + ' Here are some
    paragraphs:', then separator + '[i] ' + doc for every candidate in the given order (reverse_doc_order=False,
    one full window), then separator + 'Please answer the following question based on the information in the
    paragraphs above.' + separator + 'Query:' + ' ' + query + suffix;
  * query span = every token from the late instruction to the end of the suffix; doc span = the tokens of '[i] doc';
  * per layer: post-RoPE attention probabilities of the query rows over all keys (the model's own scaling and
    causal/sliding mask), mean over query rows; then sum over layers and over heads;
  * calibration forward with query 'N/A' over the same prefix; per doc: c = s_q - s_na per token, keep tokens with
    c > mean(c) - 2 * std(c) (unbiased), score = sum of the kept c.
Adaptations (ledger): attention rows are computed inside an SDPA wrapper instead of FlashAttention-2 + query cache;
two full forwards (the source's eager path) instead of a shared prefix cache; ties broken by input order (the source
uses an unstable torch.sort); doc spans from tokenizer offsets, asserted to align with piece boundaries.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import torch

ICR_ATTN = "icr_sdpa"
INSTR_EARLY = " Here are some paragraphs:"
INSTR_LATE = "Please answer the following question based on the information in the paragraphs above."
CALIB_QUERY = "N/A"


@dataclass
class _State:
    active: bool = False
    q_idx: torch.Tensor | None = None
    rows: list = field(default_factory=list)
    mask_checks: int = 0


STATE = _State()


def _repeat_kv(x: torch.Tensor, n: int) -> torch.Tensor:
    return x if n == 1 else x.repeat_interleave(n, dim=1)


def icr_sdpa(module, query, key, value, attention_mask, **kwargs):
    """Stock SDPA output; additionally records the query rows' attention probabilities of this layer."""
    from transformers.integrations.sdpa_attention import sdpa_attention_forward
    out = sdpa_attention_forward(module, query, key, value, attention_mask, **kwargs)
    if STATE.active:
        _record(query, key, attention_mask, kwargs)
    return out


def _record(query, key, attention_mask, kwargs) -> None:
    if True:
        qi = STATE.q_idx
        scaling = kwargs.get("scaling")
        scaling = query.shape[-1] ** -0.5 if scaling is None else scaling
        k = _repeat_kv(key, query.shape[1] // key.shape[1]).float()
        logits = torch.matmul(query[:, :, qi, :].float(), k.transpose(-1, -2)) * scaling        # [1, H, nq, Lk]
        softcap = kwargs.get("softcap")
        if softcap:
            logits = softcap * torch.tanh(logits / softcap)
        lk = k.shape[2]
        pk = torch.arange(lk, device=qi.device)[None, :]
        allowed = pk <= qi[:, None]
        sw = kwargs.get("sliding_window")
        if sw:
            allowed &= pk > qi[:, None] - sw                     # = masking_utils.sliding_window_overlay
        if isinstance(attention_mask, torch.Tensor):            # the model's own mask must agree on these rows
            m = attention_mask[0, 0][qi][:, -lk:]
            m = m if m.dtype == torch.bool else m > torch.finfo(m.dtype).min / 2
            assert torch.equal(m, allowed), "ICR mask mismatch"
            STATE.mask_checks += 1
        p = torch.softmax(logits.masked_fill(~allowed, float("-inf")), dim=-1)
        STATE.rows.append(p.mean(2)[0])                          # [H, Lk]: mean over query tokens


def register() -> None:
    from transformers import AttentionInterface
    from transformers.masking_utils import AttentionMaskInterface, sdpa_mask
    AttentionInterface.register(ICR_ATTN, icr_sdpa)
    AttentionMaskInterface.register(ICR_ATTN, sdpa_mask)


@dataclass
class Template:
    prefix: str                 # chat opener up to the user content (with BOS when the tokenizer adds none)
    suffix: str                 # end of user turn + model turn opener
    separator: str = "\n\n"
    add_special_tokens: bool = False
    query_end_trim: int = 0     # tokens dropped from the end of the query span


GEMMA4 = Template(prefix="<bos><|turn>user\n", suffix="<turn|>\n<|turn>model\n")
# Source's Mistral settings, including its span arithmetic: additional_prompt_offset = 1 is also subtracted from the
# ' {query}[/INST]' piece, which tokenizes without the extra '▁', so the source's query span stops one token early.
MISTRAL_SRC = Template(prefix="[INST]", suffix="[/INST]", add_special_tokens=True, query_end_trim=1)


def build(query: str, docs: list[str], tpl: Template) -> tuple[str, list[tuple[int, int]], int]:
    """Prompt text, doc character spans, character start of the query span."""
    s = tpl.prefix + INSTR_EARLY
    spans = []
    for i, d in enumerate(docs):
        s += tpl.separator
        a = len(s); s += f"[{i + 1}] {d}"; spans.append((a, len(s)))
    s += tpl.separator
    q0 = len(s)
    s += INSTR_LATE + tpl.separator + "Query:" + f" {query.strip()}" + tpl.suffix
    return s, spans, q0


def token_spans(tok, text: str, spans, q0: int, tpl: Template):
    enc = tok(text, add_special_tokens=tpl.add_special_tokens, return_offsets_mapping=True)
    ids, off = enc["input_ids"], enc["offset_mapping"]
    real = [(i, a, b) for i, (a, b) in enumerate(off) if b > a]

    def rng(c0, c1):
        idx = [i for i, a, b in real if a >= c0 and b <= c1]
        assert idx and idx == list(range(idx[0], idx[-1] + 1)), "non-contiguous span"
        assert not any(a < c0 < b or a < c1 < b for _, a, b in real), "token straddles a boundary"
        return idx[0], idx[-1] + 1

    dspans = [rng(a, b) for a, b in spans]
    qs = rng(q0, len(text))
    return ids, dspans, (qs[0], len(ids) - tpl.query_end_trim)  # the query span runs to the last token


@torch.no_grad()
def _token_scores(model, ids: list[int], q_span) -> torch.Tensor:
    dev = next(model.parameters()).device
    STATE.active, STATE.rows = True, []
    STATE.q_idx = torch.arange(q_span[0], q_span[1], device=dev)
    try:
        model(input_ids=torch.tensor([ids], device=dev), use_cache=False, logits_to_keep=1)
    finally:
        STATE.active = False
    rows = torch.stack(STATE.rows, 0)                          # [layers, H, L]
    n_layers = rows.shape[0]; STATE.rows = []
    return rows.sum(0).sum(0), n_layers                         # sum over layers, then heads


def rank(model, tok, query: str, docs: list[str], tpl: Template) -> dict:
    """Scores for docs in the given order; ranking by (-score, input index)."""
    if not docs:
        return {"order": [], "scores": [], "n_tokens": 0}
    t0 = time.perf_counter()
    tq, sq, q0q = build(query, docs, tpl)
    tn, sn, q0n = build(CALIB_QUERY, docs, tpl)
    ids_q, dsp_q, qsp_q = token_spans(tok, tq, sq, q0q, tpl)
    ids_n, dsp_n, qsp_n = token_spans(tok, tn, sn, q0n, tpl)
    assert dsp_q == dsp_n and ids_q[: qsp_q[0]] == ids_n[: qsp_n[0]], "calibration prefix differs"
    vq, nl = _token_scores(model, ids_q, qsp_q)
    vn, _ = _token_scores(model, ids_n, qsp_n)
    scores = []
    for a, b in dsp_q:
        c = vq[a:b] - vn[a:b]
        keep = c > (c.mean() - 2 * c.std())
        scores.append(float((c * keep).sum()))
    assert all(torch.isfinite(torch.tensor(scores))), "non-finite ICR score"
    order = sorted(range(len(docs)), key=lambda i: (-scores[i], i))
    return {"order": order, "scores": scores, "n_tokens": len(ids_q), "n_tokens_calib": len(ids_n),
            "query_tokens": qsp_q[1] - qsp_q[0], "doc_tokens": [b - a for a, b in dsp_q], "n_layers": nl,
            "seconds": time.perf_counter() - t0}


def display(title: str, body: str, max_chars: int = 1800) -> str:
    """Per-candidate display rule: the source's 'title\\nparagraph_text', body under the reader's 1,800-char allowance."""
    body = str(body or "").strip()
    if len(body) > max_chars:
        body = body[:max_chars] + "..."
    return f"{str(title or '').strip()}\n{body}".strip()


def load(path: str, dtype=torch.bfloat16, device: str = "cuda"):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    register()
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForCausalLM.from_pretrained(path, dtype=dtype, attn_implementation=ICR_ATTN).to(device).eval()
    return model, tok
