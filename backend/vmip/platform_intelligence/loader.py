"""Load platform + rule seed data from the JSON rule files in rules/."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

RULES_DIR = Path(__file__).parent / "rules"


@lru_cache(maxsize=1)
def load_all() -> list[dict]:
    data = []
    for p in sorted(RULES_DIR.glob("*.json")):
        with p.open(encoding="utf-8") as fh:
            data.append(json.load(fh))
    return data


def platforms() -> list[dict]:
    return [d["platform"] for d in load_all()]


def rules_for(slug: str) -> dict | None:
    for d in load_all():
        if d["platform"]["slug"] == slug:
            return d
    return None
