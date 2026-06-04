from __future__ import annotations

from pathlib import Path

import yaml

from config.settings import SOURCES_YAML


def load_sources() -> list[dict]:
    path = Path(SOURCES_YAML)
    if not path.exists():
        raise FileNotFoundError(f"Missing sources config: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    return [s for s in data.get("sources", []) if s.get("enabled", False)]