"""GO-v1 OG-RAG adapter (PROTOCOL_GO.md section 5). It uses only the byte-for-byte core in ograg_core.py for the method:
the mapping prompt and limit, flatten_tree, the hypergraph, OntoHyperGraphQueryEngine.from_ontology_path and
retrieve_context (top_k 5, nodes_top_k 20), RAG_QUERY_PROMPT and the answer limit. The adapter supplies: the language and
embedding models (duck-typed like LangChain), the document and chunks, output validation (failure policy), a sorted
directory listing (determinism; the source uses os.listdir order), and the short-answer line in the answer prompt only."""
from __future__ import annotations
import json, os, re, shutil, time
from pathlib import Path
from types import SimpleNamespace

import ograg_core as oc
from go_common import STUDY

ONTOLOGY = STUDY / "ontology/wikidata_general_ontology_jsonld.json"
CHUNK_TOKENS = 2048                  # repository configs use 4096; halved so the JSON-LD output fits the 10,000-token limit (protocol 5)
TOP_K, NODES_TOP_K = 5, 20           # hyperedges (paper sweep, larger value); nodes per list (value the code uses)
ANSWER_SUFFIX = "\nAnswer with a short phrase only."   # EM/F1 adaptation; added to the answer prompt only


class _SortedOS:
    """os with a sorted listdir, bound as ograg_core.os so that load_graph_nodes reads files in a fixed order."""
    def __getattr__(self, name): return getattr(os, name)
    @staticmethod
    def listdir(p): return sorted(os.listdir(p))


oc.os = _SortedOS()


class GOLangLLM:
    """Duck-typed LangChain chat model over GOClient: invoke(prompt, max_tokens, response_format) -> object with .content."""
    def __init__(self, client): self.client = client

    def invoke(self, prompt, max_tokens: int = 4096, response_format=None, **kw):
        json_mode = bool(response_format and response_format.get("type") == "json_object")
        content, meta = self.client.chat([{"role": "user", "content": str(prompt)}], int(max_tokens), "map" if json_mode else "answer", json_mode)
        return SimpleNamespace(content=content, meta=meta)


class GOEmbeddings:
    """Duck-typed LangChain Embeddings over BGEM3CLS."""
    def __init__(self, embedder): self.embedder = embedder

    def embed_documents(self, texts):
        """Encodes in sorted order and returns in input order, so the result does not depend on the input order."""
        texts = [str(t) for t in texts]; order = sorted(range(len(texts)), key=lambda i: texts[i])
        vecs = self.embedder.encode([texts[i] for i in order]); out = [None] * len(texts)
        for j, i in enumerate(order): out[i] = vecs[j]
        return out
    def embed_query(self, text): return self.embedder.encode([str(text)])[0]


def make_chunks(pool, enc) -> list[str]:
    """The question's document = its pool passages in pool order ("Title: <title>\\n<text>", blank line between passages),
    split at passage boundaries into chunks of at most CHUNK_TOKENS cl100k_base tokens."""
    chunks, cur, n_cur = [], [], 0
    for p in pool:
        t = f"Title: {p.title}\n{p.text}"; n = len(enc.encode(t)) + 2
        if cur and n_cur + n > CHUNK_TOKENS:
            chunks.append("\n\n".join(cur)); cur, n_cur = [], 0
        cur.append(t); n_cur += n
    if cur: chunks.append("\n\n".join(cur))
    return chunks


def drop_nulls(x, st):
    """JSON-LD semantics: a property whose value is null has no value. Remove such properties (and null list items)."""
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if v is None: st["null_values_removed"] += 1; continue
            out[k] = drop_nulls(v, st)
        return out
    if isinstance(x, list):
        kept = [drop_nulls(v, st) for v in x if v is not None]
        st["null_values_removed"] += len(x) - len(kept)
        return kept
    return x


def validate(content: str) -> tuple[dict | None, dict]:
    """Failure policy: invalid JSON or no @graph -> no facts from this chunk; a @graph that is one object is wrapped in a
    list; null values are removed (JSON-LD semantics); an item that flatten_tree cannot read is dropped. Counts returned."""
    st = {"invalid_json": 0, "no_graph": 0, "graph_dict_wrapped": 0, "items_in": 0, "items_dropped": 0, "null_values_removed": 0}
    try: data = json.loads(content)
    except Exception: st["invalid_json"] = 1; return None, st
    g = data.get("@graph") if isinstance(data, dict) else None
    if isinstance(g, dict): g = [g]; st["graph_dict_wrapped"] = 1
    if not isinstance(g, list): st["no_graph"] = 1; return None, st
    keep = []
    for it in g:
        st["items_in"] += 1
        try:
            if not isinstance(it, dict): raise TypeError("item is not an object")
            it = drop_nulls(it, st)
            oc.flatten_tree(it); keep.append(it)
        except Exception:
            st["items_dropped"] += 1
    return ({"@graph": keep} if keep else None), st


def run_question(item: dict, client, embedder, work_root: Path, enc, ontology_text: str, keep_files: bool = False) -> dict:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", item["example_id"])
    qdir = Path(work_root) / item["cohort"] / item["dataset"] / safe
    if qdir.exists(): shutil.rmtree(qdir)
    (qdir / "ontology").mkdir(parents=True)
    llm, emb = GOLangLLM(client), GOEmbeddings(embedder)
    try:
        client.phase = "index"; t0 = time.perf_counter(); e0 = embedder.seconds
        chunks = make_chunks(item["pool"], enc); stats = []; n_files = 0
        for i, ch in enumerate(chunks):
            prompt = oc.ONTOLOGY_JSONLD_DATA_CREATE_TMPL.format(data=ch, context_definition=ontology_text)
            resp = llm.invoke(prompt, max_tokens=oc.MAPPING_MAX_TOKENS, response_format={"type": "json_object"})
            g, st = validate(resp.content); st["done_reason"] = resp.meta.get("done_reason"); stats.append(st)
            if g is not None:
                (qdir / "ontology" / f"ontology_node_{i:03d}.jsonld").write_text(json.dumps(g, ensure_ascii=False)); n_files += 1
        engine, n_nodes, n_edges = None, 0, 0
        if n_files:
            engine = oc.OntoHyperGraphQueryEngine.from_ontology_path(str(qdir), llm=llm, embed_model=emb)
            n_nodes, n_edges = len(engine._onto_hypergraph.nodes), len(engine._onto_hypergraph.edges)
        t_index, emb_index = time.perf_counter() - t0, embedder.seconds - e0
        client.phase = "query"; t1 = time.perf_counter(); e1 = embedder.seconds
        context = []
        if engine is not None and n_edges:
            _, context = engine.retrieve_context(item["question"], top_k=TOP_K, nodes_top_k=NODES_TOP_K)
        prompt = oc.RAG_QUERY_PROMPT.format(context=context + [], query_str=item["question"] + ANSWER_SUFFIX)
        resp = llm.invoke(prompt, max_tokens=oc.MAX_TOKENS)
        t_query, emb_query = time.perf_counter() - t1, embedder.seconds - e1
        return {"answer": str(resp.content or "").strip(), "context": context, "n_chunks": len(chunks), "map_stats": stats,
                "n_files": n_files, "hypergraph": {"nodes": n_nodes, "hyperedges": n_edges}, "empty_context": not context,
                "time_s": {"index_wall": t_index, "query_wall": t_query, "embed_index": emb_index, "embed_query": emb_query}}
    finally:
        client.phase = "?"
        if not keep_files: shutil.rmtree(qdir, ignore_errors=True)
