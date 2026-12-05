"""Pytest fixtures: isolated data dir, TestClient, and synthetic test images.

All test data is clearly synthetic and generated at runtime (spec §16.1 — a
legally usable corpus). No third-party assets are bundled.
"""
import io
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Make the backend package importable.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

# Isolated, ephemeral data dir per test session.
_TMP = tempfile.mkdtemp(prefix="vmip_test_")
os.environ["VMIP_DATA_DIR"] = _TMP
os.environ["VMIP_ENABLE_PROBABILITY"] = "false"

from PIL import Image, ImageDraw  # noqa: E402


def _png(draw_fn, size=(300, 300), mode="RGBA", bg=(255, 255, 255, 0)) -> bytes:
    img = Image.new(mode, size, bg)
    draw_fn(ImageDraw.Draw(img))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="session")
def flat_illustration_png():
    def d(dr):
        dr.ellipse([30, 30, 270, 270], fill=(40, 130, 220, 255))
        dr.ellipse([110, 110, 190, 190], fill=(255, 255, 255, 255))
        dr.rectangle([140, 20, 160, 280], fill=(230, 70, 60, 255))
    return _png(d)


@pytest.fixture(scope="session")
def line_art_png():
    def d(dr):
        for i in range(6):
            dr.line([(20, 20 + i * 45), (280, 40 + i * 45)], fill=(0, 0, 0, 255), width=3)
    return _png(d, bg=(255, 255, 255, 255))


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    from vmip.main import app
    with TestClient(app) as c:
        yield c
