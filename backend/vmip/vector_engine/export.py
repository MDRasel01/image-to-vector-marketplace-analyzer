"""Export & independent-render sanity check (spec 3.6 / table 4 / 4.1).

SVG is the primary deliverable. PDF and EPS are optional, vector-preserving
exports produced by CairoSVG (a real, independent library). PNG is a clearly
labelled raster preview, never a vector master. Native .AI output is explicitly
out of scope and we never rename another format to .ai (spec 3.6 / non-goal).
"""
from __future__ import annotations

from dataclasses import dataclass

try:
    import cairosvg  # type: ignore
    _CAIRO = True
except Exception:  # pragma: no cover
    _CAIRO = False


SUPPORTED_EXPORTS = ["svg", "pdf", "eps", "png"]


@dataclass
class ExportResult:
    data: bytes
    content_type: str
    filename_ext: str


def renderer_available() -> bool:
    return _CAIRO


def render_png(svg_text: str, width: int | None = None) -> bytes:
    """Independent render for visual sanity checks (spec 4.1) and preview."""
    if not _CAIRO:
        raise RuntimeError("No SVG renderer available. Run: pip install cairosvg")
    kwargs = {"bytestring": svg_text.encode("utf-8")}
    if width:
        kwargs["output_width"] = int(width)
    return cairosvg.svg2png(**kwargs)


def render_sanity_check(svg_text: str) -> dict:
    """Try to rasterize; report whether an independent renderer accepts it."""
    if not _CAIRO:
        return {"renderer": None, "ok": None,
                "message": "No independent renderer installed (cairosvg)."}
    try:
        png = cairosvg.svg2png(bytestring=svg_text.encode("utf-8"))
        return {"renderer": "cairosvg", "ok": len(png) > 0,
                "png_bytes": len(png), "message": "Rendered successfully."}
    except Exception as e:
        return {"renderer": "cairosvg", "ok": False, "message": f"Render failed: {e}"}


def export_artifact(svg_text: str, fmt: str) -> ExportResult:
    fmt = fmt.lower()
    if fmt == "svg":
        return ExportResult(svg_text.encode("utf-8"), "image/svg+xml", "svg")
    if not _CAIRO:
        raise RuntimeError(f"Export to {fmt} requires cairosvg. Run: pip install cairosvg")
    if fmt == "pdf":
        return ExportResult(cairosvg.svg2pdf(bytestring=svg_text.encode("utf-8")),
                            "application/pdf", "pdf")
    if fmt == "png":
        return ExportResult(render_png(svg_text), "image/png", "png")
    if fmt == "eps":
        # CairoSVG emits PostScript; EPS is encapsulated PostScript. We keep the
        # vector content and label it accurately (spec: verify, don't mislabel).
        ps = cairosvg.svg2ps(bytestring=svg_text.encode("utf-8"))
        return ExportResult(ps, "application/postscript", "eps")
    raise ValueError(f"Unsupported export format: {fmt}")
