# Vector Market Intelligence Platform (VMIP)

Convert raster artwork into **genuine editable vector files**, then evaluate
platform-specific submission readiness and market opportunity using official
policy evidence and lawful, traceable signals.

This is a focused **raster-to-vector + marketplace intelligence** product — a
Recraft-style *image-to-vector / vectorizer* with an intelligence layer. It is
**not** a general image editor, Photoshop/PSD replacement, or full design studio.

> Built to the *Master Product & Engineering Specification v1.0 (05 Dec 2026)*.
> Requirement-by-requirement mapping is in [`REQUIREMENTS_TRACEABILITY.md`](REQUIREMENTS_TRACEABILITY.md).

---

## What actually works (real, not mocked)

- **Genuine vectorization** via **VTracer** → real `<path>` geometry, never an
  SVG wrapping an embedded raster. The validator *rejects* raster-only output.
- **SVG technical validation** — parse, embedded-raster detection, node/complexity
  metrics, script/XXE sanitization, viewBox checks, independent render (CairoSVG).
- **Refinement** — speckle removal, precision reduction, duplicate-path removal,
  outline preview; every refine creates a new revertible version.
- **Exports** — SVG (master), vector-preserving **PDF**, **EPS** (PostScript), and
  high-res **PNG** (for raster POD). Native `.ai` is out of scope and never faked.
- **Platform intelligence** — 7 marketplaces seeded with **source-linked, verified
  rules** (Adobe Stock, Shutterstock, Freepik, Creative Market, Redbubble,
  TeePublic, Etsy). Each finding links to its official source + verification date.
- **Readiness score** — a documented, versioned *index* (not a probability).
- **Approval probability** — **disabled by default**; enabled only after a
  calibrated, representative outcome dataset passes validation gates.
- **Market opportunity** — separate microstock-download vs POD-sales indices; shows
  **“insufficient data”** honestly when no permitted connector is configured.
- **Outcome capture** — approvals/rejections/downloads/sales feed the dataset that
  later unlocks calibrated probability.
- **IP risk & metadata assistance** — risk signals + keyword/title suggestions with
  trademark avoidance (explicitly *not* legal advice).

Everything is wired end-to-end through a real FastAPI backend and a functional web
UI — **no placeholder buttons**.

---

## Quick start (one command, no Redis/Postgres needed)

```bash
cd complete-project
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn vmip.main:app --app-dir backend --reload
# open http://localhost:8000   (API docs at /docs)
```

Or with Docker:

```bash
docker compose up --build       # → http://localhost:8000
```

Or use the helper script:

```bash
bash scripts/run_dev.sh
```

The database (SQLite) is created and seeded with verified platform rules on first
start. To seed manually: `python scripts/seed_db.py`.

### Try the flow
1. **Vectorize** → drop an image (PNG/JPG/WebP/BMP/TIFF). It is classified and a
   preset is recommended.
2. Declare rights, click **Vectorize**, watch progress.
3. Inspect side-by-side / vector / outline, metrics and validation checks. Refine
   or export (SVG/PDF/EPS/PNG).
4. **Platform Analysis** → run analysis across all 7 marketplaces; click a platform
   for source-linked findings; open the full HTML report.
5. **Submission History** → record real outcomes. **Rules Library** → browse
   verified official rules.

---

## Project structure

```
complete-project/
  backend/vmip/            modular-monolith FastAPI app (the runnable product)
    api/                   HTTP endpoints (spec §13)
    services/              preprocessing, image classification, IP, metadata
    vector_engine/         engines (VTracer, Potrace adapter), validate, refine, export
    platform_intelligence/ rules/ (verified JSON), compliance, readiness, adapters
    market_intelligence/   connectors (honest unavailable states), scoring
    prediction/            probability model (disabled), calibration, dataset export
    web/static/            functional web UI (SPA, no dead buttons)
  frontend-nextjs/         Next.js migration scaffold (deferred — see traceability)
  workers/                 optional Celery adapter
  database/                migrations + seed docs
  tests/                   unit / integration / security / e2e (pytest)
  docs/                    architecture / api / operations / user-guide
  scripts/                 run, seed, source-register generator
  deployment/              Dockerfile
  docker-compose.yml  .env.example  REQUIREMENTS_TRACEABILITY.md  CHANGELOG.md
  LICENSES_AND_NOTICES.md
```

## Tests

```bash
pip install -r backend/requirements.txt
python -m pytest            # unit + integration + security + e2e
```

See [`docs/operations/testing.md`](docs/operations/testing.md) for coverage and
release gates.

## Honesty & scope notes
- No fabricated approval rates, sales, or download counts anywhere.
- Unverified rules are labelled `needs_review`; connectors show `unavailable`.
- Marketplace rules **must be re-verified** against live official sources before
  release (spec §21) — see [`docs/operations/source-register.md`](docs/operations/source-register.md).

Full limitations: [`docs/operations/limitations.md`](docs/operations/limitations.md).
