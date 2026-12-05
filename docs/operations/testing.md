# Testing & QA (spec §16)

## Run
```bash
pip install -r backend/requirements.txt
python -m pytest           # all suites
python -m pytest tests/unit tests/integration
```

## Suites
- **unit** — SVG validation/sanitization, engine + refinement, intelligence
  (readiness, opportunity, calibration gate, rule provenance).
- **integration** — full upload→job→artifact→validate→analyze→export→outcome;
  invalid-upload rejection; HTML report.
- **security** — tenant isolation, XXE non-expansion, SVG script sanitization,
  storage path-traversal rejection.
- **e2e** — public routes + UI assets + per-platform source-linked rules.

## Test corpus (spec §16.1)
Synthetic images are generated at runtime (`tests/conftest.py`) — flat
illustration, line art — so the corpus is legally usable with no bundled assets.
Extend with rights-cleared logos/patterns/gradients as needed.

## Release gates (spec §16.3) — current status
- [x] No successful conversion is embedded-raster-only (validator blocks it).
- [x] Exported SVGs pass parser validation + render sanity check.
- [x] All active rules carry provenance + verification status.
- [x] All score outputs show methodology/confidence/coverage.
- [x] Probability display disabled unless calibration gates pass.
- [ ] Load tests + full Playwright E2E — **deferred** (need runtime harness).
- [ ] Backup/restore + deletion workflow tests — interfaces present; **deferred**.

## Deferred
Load testing and browser-driven E2E (Playwright) require a browser/runtime not
included here; see the deferred-items register in `REQUIREMENTS_TRACEABILITY.md`.
