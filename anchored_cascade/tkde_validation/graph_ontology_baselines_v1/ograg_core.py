"""OG-RAG method core, copied BYTE FOR BYTE from microsoft/ograg2 (commit 768048b92bd74049d2c64627fab7327f6d5ff2bd, MIT License, Copyright (c) Microsoft
Corporation) by make_ograg_core.py. Do not edit: run `python make_ograg_core.py --check` to verify against the source.
Only two module-level constants are renamed (both are named MAX_TOKENS in the source): the answer limit of
ontograph_query_engine.py -> ANSWER_MAX_TOKENS and the mapping limit of ontology_mapping.py -> MAPPING_MAX_TOKENS; the copied
query() method refers to MAX_TOKENS, which is therefore bound to the answer limit below.
Type names from LangChain / llama-index are bound to typing.Any, because only their duck-typed methods are used.
Segments (file:lines):
  query_engine/ontograph_query_engine.py:13-13  MAX_TOKENS -> ANSWER_MAX_TOKENS
  query_engine/ontograph_query_engine.py:35-43  RAG_QUERY_PROMPT
  query_engine/ontograph_query_engine.py:46-85  HyperNode
  query_engine/ontograph_query_engine.py:88-99  HyperEdge
  query_engine/ontograph_query_engine.py:101-253  OntoHyperGraph
  query_engine/ontograph_query_engine.py:263-391  OntoHyperGraphQueryEngine
  utils/utils.py:384-394  load_graph_nodes
  utils/utils.py:412-417  cosine_similarity
  utils/utils.py:419-442  flatten_tree
  ontology_mapping/ontology_mapping.py:22-22  MAX_TOKENS -> MAPPING_MAX_TOKENS
  ontology_mapping/ontology_mapping.py:30-53  ONTOLOGY_JSONLD_DATA_CREATE_TMPL
"""
import json
import os
from typing import Any, DefaultDict, Dict, List, Optional, Union, Set
import numpy as np
Embeddings = Any
BaseLanguageModel = Any
BaseRetriever = Any
Document = Any


ANSWER_MAX_TOKENS = 1024


RAG_QUERY_PROMPT = """Given the context below, answer the following question. 
Note that the context is provided as a list of valid facts in a dictionary format and an optional set of rules.

Context: {context}

Question: {query_str}

Answer:
"""


class HyperNode: 
    def __init__(
        self, 
        key: str, 
        value: Union[str, List[str]], 
        embed_model: Embeddings, 
        edge_ids: List[int] = [], 
        key_embedding: Optional[np.ndarray] = None, 
        value_embedding: Optional[np.ndarray] = None, 
    ):
        self.key = key
        self.value = value
        if type(value) is str:
            if key_embedding is not None:
                self.key_embedding, self.value_embedding = key_embedding, value_embedding
            else:
                self.key_embedding, self.value_embedding = embed_model.embed_documents([key, value])
        elif type(value) is list:
            if key_embedding is not None:
                self.key_embedding, self.value_embedding = embed_model.embed_query(key), embed_model.embed_documents(value)
            else:
                self.key_embedding, self.value_embedding = key_embedding, value_embedding
        self.edge_ids = edge_ids

    def __str__(self):
        return f"{self.key}: {self.value}"

    def add_edge(self, edge_id: int):
        if edge_id not in self.edge_ids:
            self.edge_ids.append(edge_id)

    def similarity(self, query_embedding: np.ndarray, method='sum'):
        if method == 'sum':
            return cosine_similarity(query_embedding, self.key_embedding) + cosine_similarity(query_embedding, self.value_embedding)
        elif method == 'key_only':
            return cosine_similarity(query_embedding, self.key_embedding)
        elif method == 'value_only':
            return cosine_similarity(query_embedding, self.value_embedding)
        elif method == 'key_value_product':
            return cosine_similarity(query_embedding, self.key_embedding) * cosine_similarity(query_embedding, self.value_embedding)


class HyperEdge:
    def __init__(self, nodes: List[HyperNode] = []):
        self.nodes = nodes

    def add_node(self, node: HyperNode):
        self.nodes.append(node)

    def to_dict(self):
        return {node.key: node.value for node in self.nodes}
    
    def to_text(self):
        return ', '.join([f"{node.key} '{node.value}'" for node in self.nodes])


class OntoHyperGraph:
    def __init__(
        self, 
        edges: List[HyperEdge], 
        nodes: List[HyperNode], 
        embed_model: Embeddings, 
        chunks: List[str] = None
    ):
        self.edges = edges
        self.nodes = nodes
        self.embed_model = embed_model
        self.chunks = chunks
        if chunks != None:
            assert (len(chunks) == len(edges))

    @classmethod
    def from_fact_lists(
        cls, 
        facts: List[Dict[str, Any]], 
        embed_model: Embeddings, 
        embeddings: Dict[str, np.ndarray] = None
    ):
        # facts are given as hyperedges
        # nodes = []
        nodes = {}
        hyperedges = []
        for i, fact in enumerate(facts):
            hyperedge_nodes = []
            for k, v in fact.items():
                if (k, v) in nodes:
                    nodes[(k, v)].add_edge(i)
                    hyperedge_nodes.append(nodes[(k, v)])
                else:
                    hypernode = HyperNode(
                                    k, v, embed_model, 
                                    key_embedding=embeddings[k] if embeddings is not None else None,
                                    value_embedding=embeddings[v] if embeddings is not None else None,
                                    edge_ids=[i]
                                )
                    nodes[(k, v)] = hypernode
                    hyperedge_nodes.append(hypernode)
            hyperedges.append(HyperEdge(hyperedge_nodes))

        return cls(
            nodes=list(nodes.values()),
            edges=hyperedges,
            embed_model=embed_model
        )
    
    def get_relevant_hyperedges(self, relevant_nodes: List[HyperNode], top_k: int=5):
        retrieved_node_to_edge_map = np.zeros((len(relevant_nodes), len(self.edges)))
        for i, node in enumerate(relevant_nodes):
            retrieved_node_to_edge_map[i, node.edge_ids] = 1

        nodes_covered = []
        relevant_edges = []
        while len(nodes_covered) < len(relevant_nodes) and len(relevant_edges) < top_k:
            nnodes_per_edge = retrieved_node_to_edge_map.sum(axis=0)
            max_id = max(np.where(nnodes_per_edge == nnodes_per_edge.max())[0], 
                         key=lambda x: len(self.edges[x].to_dict()))
            hyperedge = self.edges[max_id]
            nodes_covered_this = retrieved_node_to_edge_map[:, max_id].nonzero()[0].tolist()
            retrieved_node_to_edge_map[nodes_covered_this, :] = 0
            relevant_edges.append(hyperedge)
            nodes_covered += nodes_covered_this

        return relevant_edges
    
    def get_relevant_chunks (self, relevant_nodes: List[HyperNode], top_k: int=5):
        retrieved_node_to_edge_map = np.zeros((len(relevant_nodes), len(self.edges)))
        for i, node in enumerate(relevant_nodes):
            retrieved_node_to_edge_map[i, node.edge_ids] = 1

        nodes_covered = []
        relevant_chunks = set()
        while len(nodes_covered) < len(relevant_nodes) and len(relevant_chunks) < top_k:
            nnodes_per_edge = retrieved_node_to_edge_map.sum(axis=0)
            max_id = max(np.where(nnodes_per_edge == nnodes_per_edge.max())[0], key=lambda x: len(self.edges[x].to_dict()))
            nodes_covered_this = retrieved_node_to_edge_map[:, max_id].nonzero()[0].tolist()
            retrieved_node_to_edge_map[nodes_covered_this, :] = 0
            relevant_chunks.add(self.chunks[max_id])
            nodes_covered += nodes_covered_this

        return list(relevant_chunks)
    
    def select_nodes_attr(
            self, 
            sorted_nodes: List[HyperNode], 
            query_embedding: np.ndarray, 
            attr: str ='value', 
            es_node_steps: int = 20, 
            es_edge_steps: int = 5,
            es_maxnodes: int = 20
        ):
        selected_nodes, edges_covered = [], set()
        previous_nedges, no_new_nodes_for, no_new_edges_for = 0, 0, 0
        selected_attrs = []
        curr_sim = 0
        for i, node in enumerate(sorted_nodes):
            node_attr = getattr(node, attr)
            if node_attr in selected_attrs:
                no_new_nodes_for = 0
                selected_nodes.append(node)
                edges_covered = edges_covered.union(set(node.edge_ids))
                if len(edges_covered) == previous_nedges:
                    no_new_edges_for += 1
                else:
                    no_new_edges_for = 0
                continue
            new_text = ' '.join(selected_attrs + [node_attr] if node_attr not in selected_attrs else selected_attrs)
            new_embedding = self.embed_model.embed_query(new_text)
            # marginal gain
            if cosine_similarity(query_embedding, new_embedding) > curr_sim:
                no_new_nodes_for = 0
                curr_sim = cosine_similarity(query_embedding, new_embedding)
                selected_nodes.append(node)
                edges_covered = edges_covered.union(set(node.edge_ids))
                selected_attrs.append(node_attr)
                if len(edges_covered) == previous_nedges:
                    no_new_edges_for += 1
                else:
                    no_new_edges_for = 0
            else:
                no_new_nodes_for += 1
            if ((len(selected_nodes) == es_maxnodes) or (no_new_nodes_for == es_node_steps) or (no_new_edges_for == es_edge_steps)):
                break
            previous_nedges = len(edges_covered)
        return selected_nodes, edges_covered
    
    def get_relevant_hypernodes (self, query_embedding: np.ndarray, top_k: int=5):
        hypernodes_topkey = sorted(self.nodes, key=lambda x: x.similarity(query_embedding, method='key_only'), reverse=True)
        hypernodes_topvalue = sorted(self.nodes, key=lambda x: x.similarity(query_embedding, method='value_only'), reverse=True)
        # nodes_key, edges_covered1 = self.select_nodes_attr(hypernodes_topkey, query_embedding, attr='key')
        # # nodes_key = []
        # nodes_value, edges_covered2 = self.select_nodes_attr(hypernodes_topvalue, query_embedding, attr='value')
        return hypernodes_topkey[:top_k], hypernodes_topvalue[:top_k]

    
    def get_edge (self, edge_id: int):
        return self.edges[edge_id]
    
    def retrieve_context(self, query_str: str, nodes_top_k: int=10, top_k: int=5, context_length=1024):
        query_embedding = self.embed_model.embed_query(query_str)
        key_nodes, value_nodes = self.get_relevant_hypernodes(query_embedding, top_k=nodes_top_k)
        retrieved_nodes = key_nodes + value_nodes
        if self.chunks is not None:
            relevant_chunks = self.get_relevant_chunks(retrieved_nodes, top_k=top_k)
            relevant_context = '\n'.join(relevant_chunks)
        else:
            relevant_edges = self.get_relevant_hyperedges(retrieved_nodes, top_k=top_k)
            relevant_context = [edge.to_dict() for edge in relevant_edges]
            # relevant_context = [edge.to_text() for edge in relevant_edges]
        return retrieved_nodes, relevant_context


class OntoHyperGraphQueryEngine:
    def __init__(self, llm: BaseLanguageModel, onto_hypergraph: OntoHyperGraph, vector_retriever: BaseRetriever=None):
        self._llm = llm
        self._onto_hypergraph = onto_hypergraph
        self._vector_retriever = vector_retriever
              
    @classmethod
    def from_ontology_path(
        cls,
        ontology_nodes_path: str,
        llm: BaseLanguageModel,
        embed_model: Embeddings, 
        vector_retriever: BaseRetriever=None
    ):
        nodes = []
        for node in load_graph_nodes(ontology_nodes_path):
            nodes += flatten_tree(node)

        filtered_node_mappings = []
        for node in nodes:
            for node2 in filtered_node_mappings:
                if node == node2:
                    break
            else:
                filtered_node_mappings.append(node)
        
        nodes = filtered_node_mappings

        # if 'onto_hypernode_embeddings.pkl' not in os.listdir(ontology_nodes_path):
        nodes = [{k: str(v) for k, v in node.items()} for node in nodes]
        unique_texts = set()
        for node in nodes:
            for k, v in node.items():
                unique_texts.add(k)
                unique_texts.add(v)
        unique_texts = list(unique_texts)
        embeddings = embed_model.embed_documents(unique_texts)
        embeddings_dict = {text: np.array(emb) for text, emb in zip(unique_texts, embeddings)}
            # np.save(f'{ontology_nodes_path}/onto_hypernode_embeddings.pkl', embeddings)
            # pkl.dump(embeddings_dict, open(f'{ontology_nodes_path}/onto_hypernode_embeddings.pkl', 'wb'))
        
        # embeddings = pkl.load(open(f'{ontology_nodes_path}/onto_hypernode_embeddings.pkl', 'rb'))
        hypergraph = OntoHyperGraph.from_fact_lists(nodes, embed_model, embeddings=embeddings_dict)

        return cls(
            llm=llm,
            onto_hypergraph=hypergraph,
            vector_retriever=vector_retriever
        )
    
    @classmethod
    def from_ontology_path_and_documents(
        cls,
        ontology_nodes_path: str,
        documents: List[str],
        chunk_size: int,
        llm: BaseLanguageModel,
        embed_model: Embeddings
    ):
        node_parser = SimpleNodeParser.from_defaults(chunk_size=chunk_size)
        chunks = node_parser.get_nodes_from_documents(documents)
        nodes, mapped_chunks = [], []
        for node, mapped_chunk in zip(*load_graph_nodes_chunks(ontology_nodes_path, chunks)):
            flattened_nodes = flatten_tree(node)
            nodes += flattened_nodes
            mapped_chunks += [mapped_chunk] * len(flattened_nodes)

        filtered_node_mappings = []
        filtered_chunks = []
        for node, chunk in zip(nodes, mapped_chunks):
            for node2 in filtered_node_mappings:
                if node == node2:
                    break
            else:
                filtered_chunks.append(chunk)
                filtered_node_mappings.append(node)
        
        nodes = filtered_node_mappings

        if 'onto_hypernode_embeddings.npy' in os.listdir(ontology_nodes_path):
            embeddings = np.load(f'{ontology_nodes_path}/onto_hypernode_embeddings.npy')
            hypergraph = OntoHyperGraph.from_fact_lists(nodes, embed_model, embeddings=embeddings)
        else:
            hypergraph = OntoHyperGraph.from_fact_lists(nodes, embed_model,)
            embeddings = np.array([[hypernode.key_embedding, hypernode.value_embedding] for hypernode in hypergraph.nodes])
            np.save(f'{ontology_nodes_path}/onto_hypernode_embeddings.npy', embeddings)
        
        hypergraph.chunks = filtered_chunks

        return cls(
            llm=llm,
            onto_hypergraph=hypergraph
        )
    
    def query(self, query_str: str, top_k=5, context_length: int=1024, return_context: bool=False, rules=[], **kwargs):
        # kg_triples = self._triplet_retriever(query_str=query_str)
        
        # triples_node = TextNode(text=str(kg_triples), id_="kg_triples", 
        #                         metadata_template=query_str,)
        # triples_node = NodeWithScore(node=triples_node, score=999.0)
        # retrieved_nodes = [triples_node] + retrieved_nodes    
        # return retrieved_nodes
        _, relevant_context = self.retrieve_context(query_str, top_k=top_k, context_length=context_length)

        if self._vector_retriever is not None:
            relevant_context += [node.text for node in self._vector_retriever.retrieve(query_str)]
            response = self._llm.invoke(
                RAG_QUERY_PROMPT.format(
                    context=relevant_context + rules, 
                    query_str=query_str
                ),
                max_tokens=MAX_TOKENS
            )
        else:
            response = self._llm.invoke(
                RAG_QUERY_PROMPT.format(
                    context=relevant_context + rules, 
                    query_str=query_str
                ),
                max_tokens=MAX_TOKENS
            )
        if return_context:
            return response, relevant_context
        return response
    
    def retrieve_context(self, query_str, top_k=5, nodes_top_k: int=20, context_length: int=1024):
        retrieved_nodes, relevant_context = self._onto_hypergraph.retrieve_context(
            query_str, nodes_top_k=nodes_top_k, top_k=top_k, context_length=context_length)
        return retrieved_nodes, relevant_context


def load_graph_nodes(ontology_nodes_path: str):
    nodes = []
    for ontdir in os.listdir(ontology_nodes_path):
        ontdir = os.path.join(ontology_nodes_path, ontdir)
        if os.path.isdir(ontdir) and ontdir.endswith('ontology'):
            for fname in os.listdir(ontdir):
                if fname.endswith('.jsonld'):
                    fname = os.path.join(ontdir, fname)
                    with open(f'{fname}', 'r') as f:
                        nodes += json.load(f)['@graph']
    return nodes


def cosine_similarity (x, y):
    if type(y[0]) is list:
        sims = []
        for yi in y: sims.append(cosine_similarity(x, yi))
        return sims.max()
    return np.dot(np.array(x), np.array(y))/(np.linalg.norm(np.array(x)) * np.linalg.norm(np.array(y)))


def flatten_tree (node: Dict[str, Any]):
    node_type = ''
    for k, v in node.items():
        if '@type' in k:
            node_type = v.split(':')[1] if ':' in v else v
            break
    node_context = {f'{node_type} {k}': v for k, v in node.items() if not isinstance(v, dict) and not isinstance(v, list) and not k.startswith('@')}
    flattened_nodes = [node_context]
    for k, v in node.items():
        if '@type' in k:
            continue
        elif isinstance(v, dict):
            for v_node in flatten_tree(v):
                v_node = {f'{node_type} {k} {k2}': v2 for k2, v2 in v_node.items()}
                flattened_nodes.append({**node_context, **v_node})
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    for v_node in flatten_tree(item):
                        v_node = {f'{node_type} {k} {k2}': v2 for k2, v2 in v_node.items()}
                        flattened_nodes.append({**node_context, **v_node})
                else:
                    flattened_nodes.append({**node_context, k: item})
    return flattened_nodes


MAPPING_MAX_TOKENS = 10000 #16384


ONTOLOGY_JSONLD_DATA_CREATE_TMPL = """
Here is a context definition for an ontology.

Context Definition:

{context_definition}

-----------------

Generate a JSON-LD using the following data and the above context definition for the given ontology.
Use '@graph' object namespace for the data in JSON-LD.
Be comprehensive and make sure to fill all of the data completely WITHOUT leaving the sentence in "...".
If there are multiple subfields enumerated in a 'List' namespace then do not combine them in a single subfield, keep them as separate subfields to disambiguate.
Ensure that you populate all items in the 'List' namespace, do not leave any item.
Do not include any explanations or apologies in your response.
Do not add any other text other than the generated JSON-LD in your response
Generate in Json format. 
----------------------
Data:

{data}
---------------------
JSON-LD json:
"""  # noqa: E501


MAX_TOKENS = ANSWER_MAX_TOKENS   # the name used inside the copied OntoHyperGraphQueryEngine.query
