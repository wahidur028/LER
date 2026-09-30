from __future__ import annotations
from pathlib import Path
from ...schemas import BenchmarkExample, EvidenceItem
from ._shared import read_jsonlike_rows

def _paragraphs_to_docs(paragraphs) -> tuple[list[EvidenceItem], list[str]]:
    docs = []
    gold = []
    for idx, p in enumerate(paragraphs or []):
        title = str(p.get('title') or p.get('idx') or p.get('paragraph_id') or f'para_{idx}')
        text = p.get('paragraph_text') or p.get('text') or p.get('paragraph') or ''
        docs.append(EvidenceItem(evidence_id=f'{title}__{idx}', source_doc_id=title, text=text, retriever_source='benchmark_context', metadata={'title': title}))
        if bool(p.get('is_supporting', False)) and title not in gold:
            gold.append(title)
    return docs, gold

def load_musique_examples(path: str | Path) -> list[BenchmarkExample]:
    rows = read_jsonlike_rows(path)
    examples = []
    for idx, row in enumerate(rows):
        docs, gold = _paragraphs_to_docs(row.get('paragraphs', row.get('context', [])))
        if not gold:
            for key in ['supporting_paragraphs', 'supporting_titles', 'supporting_facts']:
                vals = row.get(key)
                if vals:
                    gold = [str(v.get('title') if isinstance(v, dict) else v[0] if isinstance(v, list) else v) for v in vals]
                    break
        answer = row.get('answer', '')
        if not answer and row.get('golden_answers'):
            answer = row['golden_answers'][0]
        examples.append(BenchmarkExample(example_id=str(row.get('id') or row.get('_id') or f'musique_{idx}'), question=row['question'], answer=answer, supporting_facts=gold, context_docs=docs, metadata={'dataset': 'musique', 'num_context_docs': len(docs)}))
    return examples
