from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class SearchTraceLogger:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.records: list[dict[str, Any]] = []
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def record_step(self, step: int, parent_state_ids: list[str], candidates: list[dict[str, Any]], kept_state_ids: list[str]) -> None:
        self.records.append({'step': step, 'parent_state_ids': parent_state_ids, 'candidates': candidates, 'kept_state_ids': kept_state_ids})

    def save(self) -> None:
        if self.path:
            self.path.write_text(json.dumps(self.records, indent=2, ensure_ascii=False), encoding='utf-8')
