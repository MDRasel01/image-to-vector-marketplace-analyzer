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
