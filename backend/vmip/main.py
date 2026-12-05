"""FastAPI application entrypoint.

Run locally:  uvicorn vmip.main:app --reload --app-dir backend
The web UI is served at /, the JSON API under /api/v1, OpenAPI docs at /docs.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api import router as api_router
from .config import get_settings
from .db import SessionLocal, init_db
from .seed import seed_platforms_and_rules

settings = get_settings()

app = FastAPI(
    title="Vector Market Intelligence Platform API",
    version=__version__,
    description="Raster-to-vector conversion + microstock/POD marketplace intelligence.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Security-Policy"] = "frame-ancestors *"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.on_event("startup")
def _startup():
    init_db()
    db = SessionLocal()
    try:
        seed_platforms_and_rules(db)
    finally:
        db.close()


app.include_router(api_router)

_STATIC = Path(__file__).parent / "web" / "static"
if _STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    idx = _STATIC / "index.html"
    if idx.exists():
        return HTMLResponse(idx.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>VMIP</h1><p>Frontend not found. See /docs for the API.</p>")
