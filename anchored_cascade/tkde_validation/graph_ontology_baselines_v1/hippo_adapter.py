"""GO-v1 HippoRAG 2 adapter (PROTOCOL_GO.md section 4). The official package (OSU-NLP-Group/HippoRAG, commit d5c83294,
installed unchanged with `pip install --no-deps -e`) runs one graph for each question. This file only injects the language
model and the embedding model through HippoRAG's public constructor and sets the configuration of section 4."""
from __future__ import annotations
import re, shutil, time
from pathlib import Path

from hipporag import HippoRAG
from hipporag.embedding_model.base import BaseEmbeddingModel
from hipporag.llm.base import BaseLLM
from hipporag.utils.config_utils import BaseConfig
from hipporag.information_extraction.openie_openai import _extract_json_list_field, _extract_ner_from_response
from hipporag.utils.llm_utils import fix_broken_generated_json, filter_invalid_triples

IDENTITY = "gemma4-bge-m3-cls"
EMPTY_OUTPUT = {"ner": '{"named_entities": []}', "triples": '{"triples": []}'}   # protocol amendment 1


def purpose_of(messages: list, phase: str) -> str:
    text = " ".join(str(m.get("content", "")) for m in messages)
    if "[[ ## fact_before_filter ## ]]" in text: return "filter"
    if phase == "index":
        last = str(messages[-1].get("content", "")) if messages else ""
        return "triples" if '"named_entities"' in last else "ner"
    return "qa"


class GOHippoLLM(BaseLLM):
    """BaseLLM over GOClient: returns (content, metadata, cache_hit) as the library expects."""

    def __init__(self, client, global_config: BaseConfig):
        super().__init__(global_config); self.client = client; self.replaced = []; self._init_llm_config()

    def _init_llm_config(self) -> None:
        self.llm_config = {"model": "gemma4:latest", "max_new_tokens": self.global_config.max_new_tokens}

    def infer(self, messages, **kwargs):
        max_new = kwargs.get("max_new_tokens") or self.global_config.max_new_tokens
        purpose = purpose_of(messages, self.client.phase)
        content, meta = self.client.chat(list(messages), max_new, purpose, json_mode=False)
        finish = "length" if meta["done_reason"] == "length" else "stop"
        if purpose in EMPTY_OUTPUT:
            # Amendment 1 (v1.2): run the library's complete try-block steps on the output (openie_openai.py ner():
            # length fix, _extract_ner_from_response, list(dict.fromkeys(...)); triple_extraction(): length fix,
            # _extract_json_list_field(..., "triples"), filter_invalid_triples). If any step raises, give the library an
            # empty result, so that this passage adds no entities/triples and the question continues.
            try:
                real = fix_broken_generated_json(content) if finish == "length" else content
                if purpose == "ner": list(dict.fromkeys(_extract_ner_from_response(real)))
                else: filter_invalid_triples(triples=_extract_json_list_field(real, "triples"))
            except Exception as exc:
                rid = self.client.mem[-1]["request_id"] if self.client.mem else None
                self.replaced.append({"purpose": purpose, "request_id": rid, "done_reason": meta["done_reason"], "reason": f"{type(exc).__name__}: {str(exc)[:120]}"})
                content, finish = EMPTY_OUTPUT[purpose], "stop"
        md = {"prompt_tokens": meta["prompt_tokens"], "completion_tokens": meta["completion_tokens"], "finish_reason": finish}
        return content, md, bool(meta.get("cache_hit"))


class GOHippoEmbedding(BaseEmbeddingModel):
    """BaseEmbeddingModel over BGEM3CLS ([CLS] + L2, no instruction); accepts a string or a list; returns (n, d) float32."""
    query_instruction_mode = "ignored"

    def __init__(self, embedder, global_config: BaseConfig):
        super().__init__(global_config); self.embedder = embedder
        self.embedding_model_name = "bge-m3-cls"; self.embedding_dim = embedder.dim

    def batch_encode(self, texts, **kwargs):
        if isinstance(texts, str): texts = [texts]
        return self.embedder.encode(list(texts))


def make_config(save_dir: Path) -> BaseConfig:
    c = BaseConfig()
    c.save_dir = str(save_dir); c.llm_name = "gemma4"; c.embedding_model_name = "bge-m3-cls"
    c.openie_mode = "online"; c.openie_max_workers = 1; c.max_retry_attempts = 0
    c.retrieval_top_k, c.linking_top_k, c.qa_top_k, c.max_qa_steps = 200, 5, 5, 1
    c.damping, c.passage_node_weight = 0.5, 0.05
    c.max_new_tokens, c.openie_ner_max_tokens, c.openie_triple_max_tokens = 2048, 2048, 4096
    c.embedding_batch_size, c.embedding_max_seq_len = 16, 2048
    c.synonymy_edge_topk, c.synonymy_edge_sim_threshold = 2047, 0.8
    c.temperature, c.seed = 0, 42
    c.rerank_dspy_file_path = None
    return c


def run_question(item: dict, client, embedder, graphs_root: Path, keep_graph: bool = False) -> dict:
    """Index the question's pool into a new graph, then HippoRAG 2 retrieval + QA. Returns answer, top-5 and diagnostics."""
    pool = item["pool"]
    docs = [f"{p.title}\n{p.text}" for p in pool]
    doc2pid = {}
    for d, p in zip(docs, pool): doc2pid.setdefault(d, p.pid)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", item["example_id"])
    save_dir = Path(graphs_root) / item["cohort"] / item["dataset"] / safe
    if save_dir.exists(): shutil.rmtree(save_dir)           # a fresh graph for every question (no carry-over)
    cfg = make_config(save_dir)
    llm = GOHippoLLM(client, cfg); emb = GOHippoEmbedding(embedder, cfg)
    h = HippoRAG(global_config=cfg, extraction_llm=llm, qa_llm=llm, embedding_model=emb, index_identity=IDENTITY)
    try:
        client.phase = "index"; t0 = time.perf_counter(); e0 = embedder.seconds
        h.index(docs)
        t_index, emb_index = time.perf_counter() - t0, embedder.seconds - e0
        info = h.get_graph_info()
        client.phase = "query"; t1 = time.perf_counter(); e1 = embedder.seconds
        sols, responses, metas = h.rag_qa(queries=[item["question"]])
        t_query, emb_query = time.perf_counter() - t1, embedder.seconds - e1
        s = sols[0]
        top = list(s.docs[:5])
        seeds = s.graph_seeds
        return {"answer": "" if s.answer is None else str(s.answer).strip(), "qa_response": responses[0],
                "top5_pids": [doc2pid.get(d) for d in top], "top5_scores": [float(x) for x in (list(s.doc_scores[:5]) if s.doc_scores is not None else [])],
                "graph_seeds_empty": not seeds, "openie_outputs_replaced": llm.replaced, "graph_info": {k: (int(v) if isinstance(v, (int, float)) and float(v).is_integer() else v) for k, v in (info or {}).items()},
                "time_s": {"index_wall": t_index, "query_wall": t_query, "embed_index": emb_index, "embed_query": emb_query},
                "n_docs": len(docs), "n_unique_docs": len(set(docs))}
    finally:
        client.phase = "?"
        try: h.close()
        except Exception: pass
        if not keep_graph and save_dir.exists(): shutil.rmtree(save_dir, ignore_errors=True)
