from __future__ import annotations

import re
from pathlib import Path

from ...schemas import BenchmarkExample, EvidenceItem
from ._shared import read_jsonlike_rows


def _clean_title(x: str) -> str:
    s = str(x).strip().replace("_", " ")
    s = re.sub(r"\s+", " ", s)
    return s


def _to_text(sentences) -> str:
    if sentences is None:
        return ""
    if isinstance(sentences, str):
        return sentences.strip()
    if isinstance(sentences, list):
        return " ".join(str(s) for s in sentences if s is not None).strip()
    return str(sentences).strip()


def _context_to_docs(context) -> list[EvidenceItem]:
    docs: list[EvidenceItem] = []

    # dict shape like {"title": [...], "sentences": [...]}
    if isinstance(context, dict) and "title" in context:
        titles = context.get("title", [])
        sentences = context.get("sentences") or context.get("content") or []
        for idx, title in enumerate(titles):
            title_clean = _clean_title(title)
            sent = sentences[idx] if idx < len(sentences) else []
            text = _to_text(sent)
            docs.append(
                EvidenceItem(
                    evidence_id=f"{title_clean}__{idx}",
                    source_doc_id=title_clean,
                    text=text,
                    retriever_source="benchmark_context",
                    metadata={"title": title, "title_clean": title_clean},
                )
            )
        return docs

    # list shape
    for idx, item in enumerate(context or []):
        if isinstance(item, dict):
            title = item.get("title", f"doc_{idx}")
            title_clean = _clean_title(title)
            sentences = (
                item.get("sentences")
                or item.get("text")
                or item.get("paragraphs")
                or item.get("content")
                or []
            )
            text = _to_text(sentences)
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            title = item[0]
            title_clean = _clean_title(title)
            text = _to_text(item[1])
        else:
            title = f"doc_{idx}"
            title_clean = _clean_title(title)
            text = _to_text(item)

        docs.append(
            EvidenceItem(
                evidence_id=f"{title_clean}__{idx}",
                source_doc_id=title_clean,
                text=text,
                retriever_source="benchmark_context",
                metadata={"title": title, "title_clean": title_clean},
            )
        )
    return docs


def _support_titles(meta_supporting_facts=None, row_supporting_facts=None) -> list[str]:
    titles = []

    # Case 1: metadata dict
    if isinstance(meta_supporting_facts, dict):
        for t in meta_supporting_facts.get("title", []):
            t = _clean_title(t)
            if t not in titles:
                titles.append(t)

    # Case 2: row-level dict like {"title": [...], "sent_id": [...]}
    if isinstance(row_supporting_facts, dict):
        for t in row_supporting_facts.get("title", []):
            t = _clean_title(t)
            if t not in titles:
                titles.append(t)
        return titles

    # Case 3: row-level list
    for sf in row_supporting_facts or []:
        if isinstance(sf, dict):
            title = sf.get("title") or sf.get("doc_title")
        elif isinstance(sf, (list, tuple)) and len(sf) >= 1:
            title = sf[0]
        else:
            title = sf

        if title is not None:
            title = _clean_title(title)
            if title not in titles:
                titles.append(title)

    return titles


def load_hotpotqa_examples(path: str | Path) -> list[BenchmarkExample]:
    rows = read_jsonlike_rows(path)
    examples = []

    for idx, row in enumerate(rows):
        metadata = row.get("metadata", {})
        context = metadata.get("context", row.get("context", []))
        docs = _context_to_docs(context)

        support_titles = _support_titles(
            metadata.get("supporting_facts"),
            row.get("supporting_facts", []),
        )

        golden_answers = row.get("golden_answers") or []
        answer = row.get("answer") or (golden_answers[0] if golden_answers else "")

        merged_meta = dict(row)
        merged_meta["dataset"] = "hotpotqa"
        merged_meta["num_context_docs"] = len(docs)

        examples.append(
            BenchmarkExample(
                example_id=str(row.get("_id") or row.get("id") or f"hotpot_{idx}"),
                question=row["question"],
                answer=answer,
                supporting_facts=support_titles,
                context_docs=docs,
                metadata=merged_meta,
            )
        )

    return examples