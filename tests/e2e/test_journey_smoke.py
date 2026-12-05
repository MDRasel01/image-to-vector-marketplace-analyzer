"""E2E smoke of the documented user journey (spec §2.3).

A lightweight end-to-end check that the public routes used by the web UI respond.
Full browser-based E2E (Playwright) is documented in docs/operations/testing.md
as a deferred item requiring a browser runtime.
"""


def test_ui_and_core_routes(client):
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert len(client.get("/api/v1/platforms").json()) == 7
    # every platform exposes source-linked rules
    for p in client.get("/api/v1/platforms").json():
        bundle = client.get(f"/api/v1/platforms/{p['slug']}/rules").json()
        assert bundle["rules"] and all(r["source_url"] for r in bundle["rules"])


def test_ui_layout_and_stateless_fallbacks(client):
    html = client.get("/").text
    assert 'data-view="history"' not in html
    assert 'data-view="analysis" disabled' in html
    assert 'id="inlineAnalysis"' in html
    assert '<option value="psd">' in html

    sample_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="80" height="80" fill="#4c8dff"/></svg>'
    exp = client.post("/api/v1/vector-export", json={"svg": sample_svg, "format": "svg", "filename": "test_vec"})
    assert exp.status_code == 200
    assert b"<svg" in exp.content

    ref = client.post("/api/v1/vector-refine", json={"svg": sample_svg})
    assert ref.status_code == 200
    assert "<svg" in ref.json()["svg"]

    ana = client.post("/api/v1/analysis-jobs", json={
        "artifact_id": "nonexistent-id",
        "svg_content": sample_svg,
        "metadata": {"title": "blue square", "keywords": ["blue", "square"]},
    })
    assert ana.status_code == 200
    rep = ana.json()["report"]
    assert len(rep["platforms"]) == 7

    rep_html = client.post("/api/v1/reports/render-html", json=rep)
    assert rep_html.status_code == 200
    assert b"Analysis Report" in rep_html.content
