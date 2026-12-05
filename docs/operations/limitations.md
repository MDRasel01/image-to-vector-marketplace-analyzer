# Known Limitations & Honesty Notes

- **Marketplace rules must be re-verified before release.** Seeded rules were
  verified from official sources on **2026-12-05**; platform policies change.
  Some rules are marked `needs_review`. See `source-register.md`.
- **No fabricated performance data.** No approval rates, sales, or download counts
  are invented anywhere. Where data is absent the UI shows `insufficient_data` /
  `unavailable`.
- **Approval probability is disabled** until a representative, calibrated outcome
  dataset exists (spec §6.3/6.4). Readiness is an index, not a probability.
- **Market connectors are interfaces** returning truthful unavailable states;
  enabling them requires a permitted/licensed data source (spec §7.3, §20.2).
- **IP detection is a risk signal, not legal advice.** Reverse-image/licensed
  similarity search is not implemented (needs licensed provider). OCR is optional.
- **EPS export** is CairoSVG PostScript; verify EPS 8/10 compatibility in a vector
  editor for Shutterstock. **Native `.ai` is out of scope** and never faked.
- **Raster POD (Redbubble/TeePublic)** take a high-resolution PNG, not SVG; the
  tool exports PNG and recommends sizes.
- **Vectorization quality varies by input**; photographic/textured images produce
  large, complex SVGs (warned at classification).
- **MVP auth** uses an `X-User-Email` header for tenant isolation; replace with real
  authentication before production.
- **Default infra** is SQLite + in-process jobs for one-command runnability;
  PostgreSQL, S3 and Celery are available via adapters + env.
- **Next.js frontend** is a scaffold; the functional UI is the server-served SPA.
- **Load tests & full Playwright E2E** are deferred (need a runtime harness).

Full deferred-items register: `REQUIREMENTS_TRACEABILITY.md`.
