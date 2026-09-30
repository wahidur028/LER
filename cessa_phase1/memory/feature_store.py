from __future__ import annotations

import json
from pathlib import Path


class FeatureStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.read_text(encoding='utf-8').strip():
            self._data = json.loads(self.path.read_text(encoding='utf-8'))
        else:
            self._data = {}

    def update(self, feature_key: str, outcome: float) -> None:
        row = self._data.setdefault(feature_key, {'count': 0, 'sum_outcome': 0.0, 'avg_outcome': 0.0})
        row['count'] += 1
        row['sum_outcome'] += float(outcome)
        row['avg_outcome'] = row['sum_outcome'] / max(1, row['count'])
        self.flush()

    def score(self, feature_key: str) -> float:
        row = self._data.get(feature_key)
        if not row:
            return 0.0
        return float(row.get('avg_outcome', 0.0))

    def top_features(self, n: int = 10) -> list[tuple[str, float, int]]:
        items = [(k, float(v.get('avg_outcome', 0.0)), int(v.get('count', 0))) for k, v in self._data.items()]
        items.sort(key=lambda x: x[1], reverse=True)
        return items[:n]

    def flush(self) -> None:
        self.path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding='utf-8')
