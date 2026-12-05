"""Integration test: upload → job → artifact → validate → analyze → export → outcome
(spec §16.2 integration tests; §19 acceptance criteria)."""
import time


def _vectorize(client, png):
    r = client.post("/api/v1/assets", files={"file": ("t.png", png, "image/png")})
    assert r.status_code == 200, r.text
    aid = r.json()["id"]
    client.post(f"/api/v1/assets/{aid}/rights", json={"basis": "original"})
    job = client.post("/api/v1/vector-jobs", json={"asset_id": aid, "preset": "illustration"}).json()
    for _ in range(100):
        j = client.get(f"/api/v1/vector-jobs/{job['id']}").json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return aid, j
        time.sleep(0.2)
    raise AssertionError("job did not finish")


def test_full_journey(client, flat_illustration_png):
    aid, j = _vectorize(client, flat_illustration_png)
    assert j["status"] == "completed"
    art = j["artifact_id"]

    a = client.get(f"/api/v1/vector-artifacts/{art}").json()
    assert a["validation_report"]["is_genuine_vector"] is True
    assert a["metrics"]["embedded_raster"] is False

    # analysis across all platforms
    rep = client.post("/api/v1/analysis-jobs", json={"artifact_id": art,
          "metadata": {"title": "blue circle", "keywords": ["blue"]}}).json()["report"]
    assert len(rep["platforms"]) == 7
    for p in rep["platforms"]:
        assert p["readiness"]["probability_available"] is False  # disabled (§6.4)
        assert p["market_opportunity"]["is_probability"] is False

    # exports preserve/produce the right types
    for fmt in ("svg", "pdf", "png"):
        rr = client.get(f"/api/v1/vector-artifacts/{art}/download?format={fmt}")
        assert rr.status_code == 200 and len(rr.content) > 0
    assert client.get(f"/api/v1/vector-artifacts/{art}/download?format=pdf").content[:4] == b"%PDF"

    # record an outcome
    pid = [p for p in client.get("/api/v1/platforms").json() if p["slug"] == "adobe_stock"][0]["id"]
    so = client.post("/api/v1/submission-outcomes",
                     json={"artifact_id": art, "platform_id": pid, "outcome": "approved"})
    assert so.status_code == 200


def test_rejects_non_image_upload(client):
    r = client.post("/api/v1/assets", files={"file": ("x.png", b"not an image", "image/png")})
    assert r.status_code == 422


def test_report_html_available(client, flat_illustration_png):
    aid, j = _vectorize(client, flat_illustration_png)
    art = j["artifact_id"]
    client.post("/api/v1/analysis-jobs", json={"artifact_id": art})
    rr = client.get(f"/api/v1/reports/{art}?format=html")
    assert rr.status_code == 200 and b"Analysis Report" in rr.content
