from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..schemas import EpisodeRecord


class EpisodicStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text('', encoding='utf-8')

    def save(self, record: EpisodeRecord) -> None:
        with self.path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(asdict(record), ensure_ascii=False) + '\n')

    def load_all(self) -> list[EpisodeRecord]:
        rows: list[EpisodeRecord] = []
        if not self.path.exists():
            return rows
        for line in self.path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            rows.append(EpisodeRecord(**data))
        return rows

    def find_similar(self, query_signature: dict[str, Any], top_k: int = 10) -> list[EpisodeRecord]:
        def _sim(sig_a: dict[str, Any], sig_b: dict[str, Any]) -> float:
            score = 0.0
            total = 0.0
            if sig_a.get('answer_type') and sig_a.get('answer_type') == sig_b.get('answer_type'):
                score += 0.30
            total += 0.30
            qa = sig_a.get('question_family')
            qb = sig_b.get('question_family')
            if qa and qa == qb:
                score += 0.20
            total += 0.20
            na = sig_a.get('num_units', 0)
            nb = sig_b.get('num_units', 0)
            score += 0.20 * max(0.0, 1.0 - min(abs(na - nb), 5) / 5)
            total += 0.20
            wa = set(sig_a.get('content_words', []))
            wb = set(sig_b.get('content_words', []))
            if wa or wb:
                score += 0.30 * (len(wa & wb) / max(1, len(wa | wb)))
            total += 0.30
            return score / max(total, 1e-9)

        rows = self.load_all()
        rows.sort(key=lambda r: _sim(query_signature, r.query_signature), reverse=True)
        return rows[:top_k]
