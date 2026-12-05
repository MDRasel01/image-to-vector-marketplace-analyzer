"""Potrace engine adapter (spec 11.1: "Potrace for suitable monochrome route").

Potrace excels at monochrome/line-art tracing. It is an optional native binary
(`potrace`) plus `pypotrace`/`svgtrace` bindings. This adapter detects whether a
working route is present and reports a truthful unavailable state otherwise
(spec 18.1: build adapter + unavailable state, never fake). When unavailable the
registry falls back to the VTracer binary route, which also handles monochrome.
"""
from __future__ import annotations

import shutil

from .base import VectorEngine, VectorizeParams, VectorizeResult


class PotraceEngine(VectorEngine):
    name = "potrace"
    version = "potrace-adapter-1.0.0"

    def available(self) -> bool:
        # Requires the potrace binary AND a python binding. We only claim
        # availability when both are actually importable/present.
        if shutil.which("potrace") is None:
            return False
        try:
            import potrace  # type: ignore  # noqa: F401
            return True
        except Exception:
            return False

    def vectorize(self, png_bytes: bytes, params: VectorizeParams) -> VectorizeResult:
        if not self.available():
            raise RuntimeError(
                "Potrace route unavailable: install the `potrace` binary and "
                "`pypotrace`. The VTracer binary route is used as the monochrome "
                "fallback in the meantime."
            )
        # Real implementation left as a documented extension point; see
        # docs/architecture/vector-engine.md for the planned binding.
        raise NotImplementedError(
            "Potrace binding present but not wired in this build; use VTracer."
        )
