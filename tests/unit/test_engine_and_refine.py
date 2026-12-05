"""Unit tests for the vectorization engine and refinement (spec §3.3, §3.4)."""
from vmip.vector_engine import (get_engine, list_engines, VectorizeParams,
                                validate_svg, refine_svg, RefineParams, outline_preview)


def test_vtracer_available():
    assert any(e["name"] == "vtracer" and e["available"] for e in list_engines())


def test_vectorize_produces_genuine_geometry(flat_illustration_png):
    eng = get_engine("vtracer")
    res = eng.vectorize(flat_illustration_png, VectorizeParams.from_preset("illustration"))
    assert "<image" not in res.svg  # not an embedded raster
    rep = validate_svg(res.svg)
    assert rep.is_genuine_vector and rep.metrics["path_count"] >= 1


def test_presets_differ():
    a = VectorizeParams.from_preset("logo")
    b = VectorizeParams.from_preset("line_art")
    assert a.colormode != b.colormode or a.corner_threshold != b.corner_threshold


def test_refine_reduces_or_preserves(flat_illustration_png):
    eng = get_engine("vtracer")
    svg = eng.vectorize(flat_illustration_png, VectorizeParams.from_preset("illustration")).svg
    refined, stats = refine_svg(svg, RefineParams())
    assert "rounded_paths" in stats
    assert validate_svg(refined).is_genuine_vector  # still a genuine vector


def test_outline_preview_has_no_fill(flat_illustration_png):
    eng = get_engine("vtracer")
    svg = eng.vectorize(flat_illustration_png, VectorizeParams.from_preset("illustration")).svg
    outline = outline_preview(svg)
    assert 'fill="none"' in outline
