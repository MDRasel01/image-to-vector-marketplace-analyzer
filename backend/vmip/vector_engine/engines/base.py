"""Vectorization engine adapter interface (spec 3.3 / table 3 / 11.3).

Multiple engines live behind one interface. Each engine must produce genuine
vector geometry; an SVG containing only an <image> element is NOT a successful
result (enforced downstream by validate.py).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class VectorizeParams:
    """User-facing vectorization controls (spec 3.4 / 10.3)."""
    colormode: str = "color"          # 'color' | 'binary'
    mode: str = "spline"              # 'spline' | 'polygon' | 'pixel'
    filter_speckle: int = 4           # speckle/noise removal threshold
    color_precision: int = 6          # bits of color precision
    layer_difference: int = 16        # gradient step
    corner_threshold: int = 60        # preserve sharp corners
    path_precision: int = 5           # decimal precision of coordinates
    max_colors: int | None = None     # palette reduction target
    background_handling: str = "preserve"  # 'preserve' | 'remove'

    @classmethod
    def from_preset(cls, preset: str) -> "VectorizeParams":
        presets = {
            "illustration": cls(colormode="color", mode="spline", filter_speckle=4,
                                color_precision=6, corner_threshold=60),
            "logo": cls(colormode="color", mode="spline", filter_speckle=2,
                        color_precision=8, corner_threshold=80, max_colors=12),
            "line_art": cls(colormode="binary", mode="spline", filter_speckle=2,
                            corner_threshold=90),
            "pattern": cls(colormode="color", mode="spline", filter_speckle=6,
                           color_precision=6),
            "detailed": cls(colormode="color", mode="spline", filter_speckle=2,
                            color_precision=8, path_precision=6),
            "photo_warning": cls(colormode="color", mode="spline", filter_speckle=8,
                                 color_precision=5),
        }
        return presets.get(preset, cls())


@dataclass
class VectorizeResult:
    svg: str
    engine: str
    engine_version: str
    warnings: list[str] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)


class VectorEngine(ABC):
    name: str = "base"
    version: str = "0.0.0"

    @abstractmethod
    def available(self) -> bool:
        """Return True if this engine can run in the current environment."""

    @abstractmethod
    def vectorize(self, png_bytes: bytes, params: VectorizeParams) -> VectorizeResult:
        """Convert a (preprocessed) raster PNG into an SVG string."""
