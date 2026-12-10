from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class LessonsMemory:
    def __init__(self, path: str | Path = "lessons.json"):
        self.path = Path(path)
        self.entries: list[dict[str, Any]] = []
        self.load()

    def load(self) -> list[dict[str, Any]]:
        if self.path.exists():
            try:
                self.entries = json.loads(self.path.read_text())
            except json.JSONDecodeError:
                self.entries = []
        return self.entries

    def append(
        self,
        round_number: int,
        metrics: dict[str, Any],
        verdict: str,
        lesson: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "at": datetime.now(UTC).isoformat(),
            "round": round_number,
            "metrics": metrics,
            "verdict": verdict,
            "lesson": lesson,
            "metadata": metadata or {},
        }
        self.entries.append(entry)
        self.path.write_text(json.dumps(self.entries, indent=2))
        return entry
