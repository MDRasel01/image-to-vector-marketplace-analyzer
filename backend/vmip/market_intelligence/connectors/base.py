"""Market data connector interfaces (spec §7.3 / §20.1 / table 10).

Every connector returns a DataResult that is explicit about availability and
provenance. When a source is not configured or not permitted, the connector
returns available=False with a setup note — it NEVER fabricates values
(spec 18.1 / 7.3: "Show missing data rather than filling it with fabricated
estimates").
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class SignalPoint:
    metric: str
    value: float | None
    time_window: str
    geography: str | None = None
    note: str = ""


@dataclass
class DataResult:
    connector: str
    available: bool
    signals: list[SignalPoint] = field(default_factory=list)
    source: str = ""
    collection_method: str = ""
    collected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    setup_instructions: str = ""
    reason_unavailable: str = ""


class MarketConnector(ABC):
    name: str = "base"

    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def fetch(self, topic: str, keywords: list[str], geography: str | None,
              time_window: str) -> DataResult: ...
