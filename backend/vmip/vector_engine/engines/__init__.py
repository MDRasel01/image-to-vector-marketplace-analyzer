"""Engine registry with fallback (spec table 3: 'Fallback')."""
from __future__ import annotations

from .base import VectorEngine, VectorizeParams, VectorizeResult
from .potrace_engine import PotraceEngine
from .vtracer_engine import VTracerEngine

_REGISTRY: dict[str, VectorEngine] = {}


def _registry() -> dict[str, VectorEngine]:
    if not _REGISTRY:
        for eng in (VTracerEngine(), PotraceEngine()):
            _REGISTRY[eng.name] = eng
    return _REGISTRY


def get_engine(name: str) -> VectorEngine:
    reg = _registry()
    if name in reg and reg[name].available():
        return reg[name]
    # Fallback: first available engine.
    for eng in reg.values():
        if eng.available():
            return eng
    raise RuntimeError("No vectorization engine available. Run: pip install vtracer")


def list_engines() -> list[dict]:
    return [
        {"name": e.name, "version": e.version, "available": e.available()}
        for e in _registry().values()
    ]


__all__ = [
    "VectorEngine", "VectorizeParams", "VectorizeResult",
    "get_engine", "list_engines",
]
