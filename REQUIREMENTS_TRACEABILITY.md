# Requirements Traceability Matrix

Maps each specification area to its implementation and tests. Status legend:
**Done** (implemented + tested), **Partial** (implemented with documented limits),
**Deferred** (recorded in the deferred-items register below).

| Spec § | Requirement | Implementation | Tests | Status |
|---|---|---|---|---|
| 3.1 / UP-001..007 | Upload & input validation (signatures, size/pixel limits, rights, thumbnail) | `services/preprocessing.py` (`validate_upload`, `make_thumbnail`), `api/routes.py` `/assets` | `test_api_flow`, `test_security` | Done |
| 3.2 | Preprocessing + image-class detection + warnings | `services/preprocessing.py`, `services/image_classifier.py` | `test_api_flow` (class returned) | Done |
| 3.3 / Table 3 | Vectorization engine (real geometry, engine abstraction, fallback) | `vector_engine/engines/*` (VTracer real, Potrace adapter, registry fallback) | `test_engine_and_refine` | Done |
| 3.4 | Refinement (speckle, precision, dedupe, outline, revertible versions) | `vector_engine/refine.py`, `/vector-artifacts/{id}/refine` | `test_engine_and_refine` | Done |
| 3.5 | Preview & diagnostics (side-by-side, outline, metrics) | web UI + `/preview.png`, `/outline.svg`, `svg_metrics` | `test_journey_smoke` | Done |
| 3.6 / Table 4 | Export SVG/PDF/EPS/PNG; no fake `.ai`; no raster-renamed-to-ai | `vector_engine/export.py`, `/download` | `test_api_flow` (PDF magic bytes) | Done |
| 4.1 | SVG validation checks (parse, embedded-raster, scripts, viewBox, nodes, speckles, render) | `vector_engine/validate.py` | `test_validation` | Done |
| 4.2 / Table 5 | Image-class suitability + warnings | `services/image_classifier.py` | `test_api_flow` | Done |
| 5.1 / Table 6 | 7-marketplace coverage | `platform_intelligence/rules/*.json`, `seed.py` | `test_intelligence` | Done |
| 5.3 / Table 7 | Rule record schema (source, verification, severity, logic, limitations) | `models.PolicyRule`, rule JSON | `test_intelligence` (provenance) | Done |
| 5.4 | Source registry, verification status, freshness, effective dates | rule JSON `sources`, `PolicySource`, `scripts/generate_source_register.py` | — | Partial (monitoring/diff deferred) |
| 6.1 | Separate readiness vs approval probability | `platform_intelligence/readiness.py` | `test_intelligence` | Done |
| 6.2 | Weighted, versioned, platform-aware readiness; blockers override | `readiness.py` (`DEFAULT_WEIGHTS`, blocker override) | `test_intelligence` | Done |
| 6.3/6.4 | Probability disabled until calibrated; cold-start honesty | `prediction/model.py`, `readiness.py`, `config.enable_probability` | `test_intelligence` | Done |
| 6.5 | Rejection-reason taxonomy | `SubmissionOutcome.reason` + taxonomy in docs | `test_api_flow` | Done |
| 7.1 | Separate microstock-download vs POD-sales scores | `market_intelligence/scoring/opportunity.py` (score_type) | `test_intelligence` | Done |
| 7.3 | Data-acquisition rules; show missing rather than fabricate | `market_intelligence/connectors/*` (unavailable states) | `test_intelligence` | Done |
| 7.5 | Time horizon on every assessment | `OpportunityAssessment.time_horizon` | `test_intelligence` | Done |
| 8 | IP / similarity risk signals (OCR, trademark scan, rights) — not legal advice | `services/ip_risk.py` | covered via analysis | Partial (OCR optional, reverse-image deferred) |
| 9 | Metadata assistance + quality checks + platform limits | `services/metadata.py` | analysis flow | Done |
| 10 | UI/UX (nav, vectorize, analysis, report, evidence/confidence) | `web/static/*` | `test_journey_smoke` | Done |
| 10.5 | Report structure (HTML/JSON, versions, sources) | `report.py`, `/reports/{id}` | `test_api_flow` | Done |
| 11 | Architecture (modular monolith, adapters, versioned schemas, background jobs) | whole `backend/vmip`, `jobs.py` | — | Done |
| 12 / 14 (table) | Data model & entities (tenant isolation, FKs, indexes) | `models.py` | `test_security` (isolation) | Done |
| 13 / Table 15 | API contract (OpenAPI, validation, structured errors, signed URLs) | `api/routes.py`, FastAPI `/openapi.json` | `test_journey_smoke` | Done |
| 14 | Security/privacy (ownership, signatures, SVG/XXE, secrets in env, deletion) | `deps.py`, `storage.py`, `validate.sanitize_svg`, `config.py` | `test_security` | Partial (prod auth deferred) |
| 15 | Performance/reliability (job states, cancel, graceful degradation) | `jobs.py`, `/vector-jobs/{id}/cancel` | `test_api_flow` | Done |
| 16 | Testing & QA (unit/integration/security/e2e; release gates) | `tests/` | pytest | Partial (load + full Playwright e2e deferred) |
| 17 / Table 16 | Phased roadmap | `docs/architecture/roadmap.md` | — | Done |
| 18.2 | Planning artifacts (traceability, architecture, ERD, API, risk) | this file + `docs/architecture/*` | — | Done |
| 18.4 | Two primary deliverables (ZIP + preview) | `COMPLETE_PROJECT.zip`, `PREVIEW.html` | — | Done |
| 19 | Acceptance criteria — definition of done | see `docs/operations/acceptance.md` | pytest | Mostly Done |
| 20 | Risks/assumptions/open decisions | `docs/architecture/risk-register.md` | — | Done |
| 21 | Reference & verification policy | rule JSON + `docs/operations/source-register.md` | — | Done |

## Deferred-items register (spec §18.1 — no silent omissions)

| Item | Reason | Impact | Planned phase |
|---|---|---|---|
| Next.js frontend | A single-session runnable package favoured the server-served SPA; identical API. | None functional; styling parity only. | §17 Phase 6+ |
| Live rule-change monitoring + source diffing | Requires scheduled crawlers within each platform's terms. | Manual re-verification needed before release. | §17 Phase 3 |
| Reverse-image / licensed similarity search | Requires a licensed provider + terms review (§8, §20.2). | Similarity risk limited to user library / OCR text. | §17 Phase 5 |
| OCR text extraction | `pytesseract` + system tesseract optional. | Brand scan limited to declaration when OCR absent. | §17 Phase 3 |
| Market data connectors (live) | Needs permitted/licensed API (§7.3, §20.2 approval). | Opportunity shows "insufficient data" until configured. | §17 Phase 4 |
| Calibrated probability model | Needs representative labelled outcomes (§6.3). | Probability stays disabled; readiness index used instead. | §17 Phase 5 |
| Distributed queue (Celery) + Postgres/S3 in prod | In-process + SQLite chosen for one-command dev. | Adapters provided; switch via env. | §17 Phase 6 |
| Load & full Playwright E2E tests | Needs browser/runtime harness. | Smoke E2E provided. | §17 Phase 6 |
| Potrace native route | VTracer binary route covers monochrome. | None; adapter present. | §17 optional |
