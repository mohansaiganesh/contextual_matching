"""JSON helpers. An interrupted write leaves the previous file intact."""

from __future__ import annotations

import json
import os
from pathlib import Path


def read_json(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found at {path}. See data/README.md.")
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: str | Path, records: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(records, indent=4), encoding="utf-8")
    os.replace(temporary, path)
