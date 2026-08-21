from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel


def load_json(path: str | Path, default: Any):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    serializable = data
    if isinstance(data, list):
        serializable = [
            item.model_dump(mode="json") if isinstance(item, BaseModel) else item
            for item in data
        ]
    elif isinstance(data, BaseModel):
        serializable = data.model_dump(mode="json")
    p.write_text(json.dumps(serializable, indent=2, ensure_ascii=False), encoding="utf-8")


def load_rules(path: str | Path):
    from engine.models import PolicyRule
    raw = load_json(path, [])
    valid = []
    for item in raw:
        try:
            valid.append(PolicyRule.model_validate(item))
        except Exception:
            continue
    return valid


def load_audit_log(path: str | Path):
    from engine.models import AuditRecord
    raw = load_json(path, [])
    valid = []
    for item in raw:
        try:
            valid.append(AuditRecord.model_validate(item))
        except Exception:
            continue
    return valid
