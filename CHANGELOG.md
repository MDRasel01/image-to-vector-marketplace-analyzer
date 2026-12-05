# Changelog

## 1.0.0 — 2026-12-05
Initial implementation baseline from Master Specification v1.0.

### Added
- Raster→vector engine (VTracer) producing genuine editable SVG paths.
- SVG validation (embedded-raster rejection, metrics, sanitization, XXE guard)
  and independent render sanity check (CairoSVG).
- Refinement (speckle/precision/dedupe/outline) with revertible versioning.
- Exports: SVG, PDF (vector-preserving), EPS (PostScript), PNG preview.
- Image-class detection and preset recommendation with photographic warnings.
- Platform intelligence for 7 marketplaces with verified, source-linked rules.
- Submission Readiness index (versioned weights, blocker override).
- Approval-probability foundation — disabled by default with calibration gates.
- Market opportunity scoring with honest "insufficient data" states.
- Submission/performance outcome capture + dataset export + calibration tooling.
- IP risk signals and metadata assistance (trademark avoidance).
- FastAPI API (OpenAPI), ownership-scoped; functional web UI (no dead buttons).
- Tests (unit/integration/security/e2e), Docker, migrations, seeds, docs.

### Known limitations
See `docs/operations/limitations.md` and the deferred-items register in
`REQUIREMENTS_TRACEABILITY.md`.
