"""Inventory loading and validation."""

import json
from pathlib import Path
from typing import Any

import yaml

from netops.models import Inventory, ValidationError


def load_inventory(path: str | Path) -> Inventory:
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(f"cannot read inventory: {exc}") from exc
    try:
        data: Any = json.loads(text) if source.suffix.lower() == ".json" else yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ValidationError(f"invalid inventory syntax: {exc}") from exc
    return Inventory.from_dict(data)
