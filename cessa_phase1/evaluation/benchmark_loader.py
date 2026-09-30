from __future__ import annotations
import json, random
from pathlib import Path
from ..schemas import BenchmarkExample
from .datasets.hotpotqa import load_hotpotqa_examples
from .datasets.musique import load_musique_examples
from .datasets.twowiki import load_twowiki_examples

def load_benchmark(name: str, path: str | Path, limit: int | None = None, seed: int = 42, shuffle: bool = False, offset: int = 0) -> list[BenchmarkExample]:
    name_norm = name.lower().replace('-', '').replace('_', '')
    path = Path(path)
    if name_norm == 'hotpotqa':
        examples = load_hotpotqa_examples(path)
    elif name_norm in {'musique', 'musiqueqa'}:
        examples = load_musique_examples(path)
    elif name_norm in {'2wiki', 'twowiki', '2wikimultihopqa', 'twowikimultihopqa'}:
        examples = load_twowiki_examples(path)
    else:
        raise ValueError(f'Unsupported benchmark: {name}')
    if shuffle:
        rnd = random.Random(seed)
        rnd.shuffle(examples)
    if offset:
        examples = examples[offset:]
    return examples[:limit] if limit is not None else examples

def save_json(data, path: str | Path) -> None:
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
