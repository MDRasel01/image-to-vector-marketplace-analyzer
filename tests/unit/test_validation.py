"""Unit tests for SVG validation & sanitization (spec §4, §14, §16.2)."""
from vmip.vector_engine import validate_svg, sanitize_svg

GENUINE = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M1 1 L9 1 L9 9 Z" fill="#f00"/></svg>'
RASTER_ONLY = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
               '<image xlink:href="data:image/png;base64,iVBORw0KG" width="10" height="10"/></svg>')
SCRIPTED = ('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script>'
            '<path d="M0 0 L5 5 Z" fill="#000" onclick="x()"/></svg>')


def test_genuine_vector_passes():
    rep = validate_svg(GENUINE)
    assert rep.is_genuine_vector is True
    assert rep.metrics["shape_count"] >= 1
    assert rep.metrics["embedded_raster"] is False


def test_raster_only_is_rejected():
    rep = validate_svg(RASTER_ONLY)
    assert rep.is_genuine_vector is False
    assert rep.status == "fail"
    assert any(c["id"] == "VEC-GENUINE" and not c["ok"] for c in rep.checks)


def test_malformed_svg_fails_parse():
    rep = validate_svg("<svg><path d='M0 0' ")
    assert rep.status == "fail"


def test_sanitizer_strips_scripts_and_handlers():
    cleaned = sanitize_svg(SCRIPTED)
    assert "<script" not in cleaned
    assert "onclick" not in cleaned
    rep = validate_svg(cleaned)
    assert any(c["id"] == "SEC-SCRIPT" and c["ok"] for c in rep.checks)


def test_metrics_counts_paths_and_nodes():
    rep = validate_svg(GENUINE)
    assert rep.metrics["path_count"] == 1
    assert rep.metrics["node_count"] >= 3
