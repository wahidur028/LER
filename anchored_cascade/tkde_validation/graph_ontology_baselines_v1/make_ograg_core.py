#!/usr/bin/env python3
"""Build ograg_core.py from the official OG-RAG source (microsoft/ograg2, commit 768048b9) by copying the method's code
segments BYTE FOR BYTE (located with the Python parser), and record their provenance. Also: --check re-extracts every
segment from the source and compares it with ograg_core.py (exit 1 on any difference). PROTOCOL_GO.md section 2.

    python make_ograg_core.py            # write ograg_core.py
    python make_ograg_core.py --check    # verify ograg_core.py against the source
"""
from __future__ import annotations
import ast, hashlib, json, subprocess, sys
from pathlib import Path

SRC = Path("/home/jovyan/wahidur_vol/RECOVER_ASTAR/external_baselines/ograg2")
OUT = Path(__file__).resolve().parent / "ograg_core.py"
COMMIT = "768048b92bd74049d2c64627fab7327f6d5ff2bd"
# (source file, top-level name, name in ograg_core if renamed)
SEGMENTS = [
    ("query_engine/ontograph_query_engine.py", "MAX_TOKENS", "ANSWER_MAX_TOKENS"),
    ("query_engine/ontograph_query_engine.py", "RAG_QUERY_PROMPT", None),
    ("query_engine/ontograph_query_engine.py", "HyperNode", None),
    ("query_engine/ontograph_query_engine.py", "HyperEdge", None),
    ("query_engine/ontograph_query_engine.py", "OntoHyperGraph", None),
    ("query_engine/ontograph_query_engine.py", "OntoHyperGraphQueryEngine", None),
    ("utils/utils.py", "load_graph_nodes", None),
    ("utils/utils.py", "cosine_similarity", None),
    ("utils/utils.py", "flatten_tree", None),
    ("ontology_mapping/ontology_mapping.py", "MAX_TOKENS", "MAPPING_MAX_TOKENS"),
    ("ontology_mapping/ontology_mapping.py", "ONTOLOGY_JSONLD_DATA_CREATE_TMPL", None),
]
HEADER = '''"""OG-RAG method core, copied BYTE FOR BYTE from microsoft/ograg2 (commit {commit}, MIT License, Copyright (c) Microsoft
Corporation) by make_ograg_core.py. Do not edit: run `python make_ograg_core.py --check` to verify against the source.
Only two module-level constants are renamed (both are named MAX_TOKENS in the source): the answer limit of
ontograph_query_engine.py -> ANSWER_MAX_TOKENS and the mapping limit of ontology_mapping.py -> MAPPING_MAX_TOKENS; the copied
query() method refers to MAX_TOKENS, which is therefore bound to the answer limit below.
Type names from LangChain / llama-index are bound to typing.Any, because only their duck-typed methods are used.
Segments (file:lines):
{prov}
"""
import json
import os
from typing import Any, DefaultDict, Dict, List, Optional, Union, Set
import numpy as np
Embeddings = Any
BaseLanguageModel = Any
BaseRetriever = Any
Document = Any
'''


def segment(path: Path, name: str):
    src = path.read_text(encoding="utf-8"); tree = ast.parse(src)
    for node in tree.body:
        hit = (isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name) or \
              (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets))
        if hit:
            lines = src.splitlines(keepends=True)
            return "".join(lines[node.lineno - 1: node.end_lineno]), node.lineno, node.end_lineno
    raise KeyError(f"{name} not found in {path}")


def build() -> tuple[str, list]:
    head = subprocess.run(["git", "-C", str(SRC), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert head == COMMIT, f"source commit {head} != {COMMIT}"
    parts, prov = [], []
    for rel, name, new in SEGMENTS:
        text, a, b = segment(SRC / rel, name)
        if new: text = text.replace(name, new, 1)          # renames only the assigned constant name (first occurrence)
        parts.append(text); prov.append({"file": rel, "name": name, "as": new or name, "lines": [a, b],
                                         "sha256": hashlib.sha256(segment(SRC / rel, name)[0].encode()).hexdigest()})
    body = "\n\n".join(parts)
    head_txt = HEADER.format(commit=COMMIT, prov="\n".join(f"  {p['file']}:{p['lines'][0]}-{p['lines'][1]}  {p['name']}" + (f" -> {p['as']}" if p['as'] != p['name'] else "") for p in prov))
    return head_txt + "\n\n" + body + "\n\nMAX_TOKENS = ANSWER_MAX_TOKENS   # the name used inside the copied OntoHyperGraphQueryEngine.query\n", prov


def main() -> int:
    text, prov = build()
    if "--check" in sys.argv:
        cur = OUT.read_text(encoding="utf-8")
        ok = cur == text
        bad = [p for p in prov if (segment(SRC / p["file"], p["name"])[0].replace(p["name"], p["as"], 1) if p["as"] != p["name"] else segment(SRC / p["file"], p["name"])[0]) not in cur]
        print(json.dumps({"ograg_core_equals_rebuild": ok, "segments_missing": [f"{p['file']}:{p['name']}" for p in bad], "n_segments": len(prov)}))
        return 0 if ok and not bad else 1
    OUT.write_text(text, encoding="utf-8")
    (OUT.parent / "ograg_core_provenance.json").write_text(json.dumps({"commit": COMMIT, "segments": prov}, indent=1))
    print(f"wrote {OUT} ({len(prov)} segments)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
