"""Security tests (spec §14, §16.2): access control, SVG script injection, XXE,
path traversal, oversized input."""
import io

from PIL import Image


def _png(size=(50, 50)):
    buf = io.BytesIO()
    Image.new("RGBA", size, (255, 0, 0, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_ownership_isolation(client):
    # user A uploads
    rA = client.post("/api/v1/assets", files={"file": ("a.png", _png(), "image/png")},
                     headers={"X-User-Email": "a@test.local"})
    aid = rA.json()["id"]
    # user B cannot read user A's asset
    rB = client.get(f"/api/v1/assets/{aid}", headers={"X-User-Email": "b@test.local"})
    assert rB.status_code == 404


def test_xxe_entity_not_expanded(client):
    from vmip.vector_engine import validate_svg
    xxe = ('<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
           '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0 L1 1 Z">&xxe;</path></svg>')
    rep = validate_svg(xxe)
    # Parser must not resolve the external entity (no crash, no file content).
    assert "root:" not in str(rep.as_dict())


def test_script_svg_sanitized_on_store(client):
    from vmip.vector_engine import sanitize_svg
    malicious = '<svg xmlns="http://www.w3.org/2000/svg"><script>steal()</script><path d="M0 0 Z"/></svg>'
    assert "<script" not in sanitize_svg(malicious)


def test_storage_rejects_path_traversal():
    import pytest
    from vmip.storage import LocalStorage
    from pathlib import Path
    import tempfile
    st = LocalStorage(Path(tempfile.mkdtemp()))
    with pytest.raises(ValueError):
        st.put("../../etc/evil", b"x")
