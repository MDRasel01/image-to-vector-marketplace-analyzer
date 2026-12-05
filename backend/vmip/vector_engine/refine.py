"""Vector refinement (spec 3.4 / Module D).

Operates on an existing SVG and returns a new SVG string (the caller stores it
as a new artifact version so refinement is always revertible — spec 3.4 last
bullet). Implemented operations are real SVG transforms:
  * speckle removal (drop tiny shapes below an area threshold)
  * path-precision reduction (shrinks file size, simplifies coordinates)
  * duplicate-path removal
  * outline-only preview generation
Holes/compound paths and layer order are preserved because we never reorder or
rewrite path geometry beyond rounding.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from lxml import etree

from .validate import VECTOR_PRIMITIVES, _estimate_shape_area, _localname, _parse

_NUM_RE = re.compile(r"-?\d+\.\d+")


@dataclass
class RefineParams:
    remove_speckles: bool = True
    speckle_area_threshold: float = 2.0
    reduce_precision: bool = True
    precision: int = 2
    remove_duplicate_paths: bool = True


def _round_path_data(d: str, precision: int) -> str:
    def repl(m: re.Match) -> str:
        return f"{float(m.group(0)):.{precision}f}"
    return _NUM_RE.sub(repl, d)


def refine_svg(svg_text: str, params: RefineParams) -> tuple[str, dict]:
    root = _parse(svg_text)
    stats = {"removed_speckles": 0, "removed_duplicates": 0, "rounded_paths": 0}

    # 1. Speckle removal.
    if params.remove_speckles:
        for el in list(root.iter()):
            ln = _localname(el.tag)
            if ln in VECTOR_PRIMITIVES:
                area = _estimate_shape_area(el, ln)
                if 0 < area < params.speckle_area_threshold:
                    parent = el.getparent()
                    if parent is not None:
                        parent.remove(el)
                        stats["removed_speckles"] += 1

    # 2. Precision reduction on path data.
    if params.reduce_precision:
        for el in root.iter():
            if _localname(el.tag) == "path" and el.get("d"):
                el.set("d", _round_path_data(el.get("d"), params.precision))
                stats["rounded_paths"] += 1

    # 3. Duplicate path removal (identical d + fill).
    if params.remove_duplicate_paths:
        seen: set[tuple[str, str]] = set()
        for el in list(root.iter()):
            if _localname(el.tag) == "path":
                key = (el.get("d", ""), el.get("fill", ""))
                if key in seen and key[0]:
                    parent = el.getparent()
                    if parent is not None:
                        parent.remove(el)
                        stats["removed_duplicates"] += 1
                else:
                    seen.add(key)

    return etree.tostring(root, encoding="unicode"), stats


def outline_preview(svg_text: str) -> str:
    """Produce an outline-only version (spec 3.5 outline/path preview)."""
    root = _parse(svg_text)
    for el in root.iter():
        if _localname(el.tag) in VECTOR_PRIMITIVES:
            el.set("fill", "none")
            el.set("stroke", "#111111")
            el.set("stroke-width", "0.5")
    return etree.tostring(root, encoding="unicode")
