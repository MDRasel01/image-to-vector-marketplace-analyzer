"""VTracer engine — the primary, real vectorization engine (spec 11.1 table 13).

VTracer (visioncortex) produces genuine filled vector paths with stacked/
hierarchical compound paths that preserve holes and layering. This is a real
dependency (pip install vtracer); no raster is embedded in the output.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from .base import VectorEngine, VectorizeParams, VectorizeResult


class VTracerEngine(VectorEngine):
    name = "vtracer"

    def __init__(self) -> None:
        self._mod = None
        try:
            import vtracer  # type: ignore
            self._mod = vtracer
            self.version = f"vtracer-{getattr(vtracer, '__version__', '1.x')}"
        except Exception:
            self.version = "vtracer-unavailable"

    def available(self) -> bool:
        return self._mod is not None

    def vectorize(self, png_bytes: bytes, params: VectorizeParams) -> VectorizeResult:
        if self._mod is None:
            raise RuntimeError(
                "vtracer is not installed. Run: pip install vtracer"
            )

        warnings: list[str] = []
        cfg_kwargs = dict(
            mode=params.mode,
            filter_speckle=max(0, int(params.filter_speckle)),
            color_precision=max(1, min(8, int(params.color_precision))),
            layer_difference=max(0, int(params.layer_difference)),
            corner_threshold=max(0, int(params.corner_threshold)),
            path_precision=max(0, min(8, int(params.path_precision))),
            hierarchical="stacked",
        )
        if params.colormode == "binary":
            cfg_kwargs["clustering"] = "binary"
        if params.max_colors:
            cfg_kwargs["max_colors"] = int(params.max_colors)

        config = self._mod.Config(**cfg_kwargs)

        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "in.png"
            out = Path(td) / "out.svg"
            inp.write_bytes(png_bytes)
            self._mod.convert_file(str(inp), str(out), config=config)
            svg = out.read_text(encoding="utf-8")

        if "<image" in svg:
            warnings.append(
                "Engine output unexpectedly contains an <image> element; "
                "validation will flag this as not a genuine vectorization."
            )

        return VectorizeResult(
            svg=svg,
            engine=self.name,
            engine_version=self.version,
            warnings=warnings,
            diagnostics={"config": cfg_kwargs},
        )
