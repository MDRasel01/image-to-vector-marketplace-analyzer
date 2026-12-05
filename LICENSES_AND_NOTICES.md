# Licenses and Notices

## This project
Reference implementation delivered to the commissioning user. Add your chosen
license before distribution.

## Third-party runtime dependencies (install via `backend/requirements.txt`)
| Component | Role | License (verify at install time) |
|---|---|---|
| FastAPI, Starlette, Uvicorn | Web framework / server | MIT / BSD |
| Pydantic | Validation | MIT |
| SQLAlchemy | ORM | MIT |
| VTracer | **Vectorization engine** (raster→SVG) | MIT |
| OpenCV (headless) | Image processing | Apache-2.0 |
| Pillow | Image I/O | HPND/MIT-CMU |
| NumPy | Numerics | BSD |
| lxml | XML/SVG parsing & sanitization | BSD |
| CairoSVG | SVG render + PDF/EPS export | LGPL-3.0 |
| pytest, httpx | Testing | MIT / BSD |

Optional (not bundled): boto3 (Apache-2.0), Celery (BSD), Redis client (MIT),
psycopg (LGPL), pytesseract (Apache-2.0 + system Tesseract), scikit-learn (BSD).

> Confirm each license against the installed version for your distribution model.
> CairoSVG is LGPL; it is used as an unmodified library dependency.

## Data & marketplace notices
- No marketplace datasets, logos, or proprietary content are bundled.
- Platform rules are **summaries** of official documentation with source URLs; no
  substantial copyrighted text is reproduced.
- Marketplace names (Adobe Stock, Shutterstock, Freepik, Creative Market,
  Redbubble, TeePublic, Etsy) are trademarks of their respective owners and are
  used here only to identify the platforms whose public rules are referenced.
- Test images are generated synthetically at runtime; no third-party assets.

## Important disclaimers
- IP/similarity detection provides **risk signals only** and is **not legal advice**.
- Readiness/opportunity scores are **indices**, not guarantees of approval or sales.
- This project does not authorize scraping, bypassing access controls, or using
  unlicensed datasets.
