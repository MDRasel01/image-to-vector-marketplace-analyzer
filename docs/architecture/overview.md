# Architecture Overview

## Style
A **modular monolith** (spec §11.3): one deployable FastAPI service composed of
clearly separated modules, each behind an interface so it can later be extracted
into a service if measured scale justifies it.

## Logical services / modules (spec §11.2)
| Module | Package | Responsibility |
|---|---|---|
| Web app | `vmip/web` | Served SPA (dashboard, vectorize, analysis, history, rules) |
| API/auth | `vmip/api` | HTTP endpoints, ownership enforcement |
| Upload/storage | `vmip/storage.py` | Local/S3 object storage behind one interface |
| Preprocessing | `vmip/services/preprocessing.py` | Validation, normalization, background |
| Classification | `vmip/services/image_classifier.py` | Image-class detection |
| Vectorization | `vmip/vector_engine/engines` | VTracer (real), Potrace adapter, registry |
| Validation/export | `vmip/vector_engine/{validate,export,refine}.py` | SVG QA, exports |
| Rules ingestion | `vmip/platform_intelligence/{loader,seed}` | Verified rule records |
| Compliance | `vmip/platform_intelligence/compliance.py` | Findings per platform |
| Readiness | `vmip/platform_intelligence/readiness.py` | Index + probability gate |
| Market connectors | `vmip/market_intelligence/connectors` | Permitted signals / unavailable |
| Market scoring | `vmip/market_intelligence/scoring` | Opportunity index |
| Prediction | `vmip/prediction` | Disabled probability + calibration |
| Report | `vmip/report.py` | HTML/JSON report |

## Data flow (the core user journey, spec §2.3)
```
upload ──> validate+classify ──> [VectorJob] ──> preprocess ──> vectorize(VTracer)
      ──> sanitize ──> validate SVG ──> [VectorArtifact + metrics]
      ──> (refine ↻ new version) ──> export(SVG/PDF/EPS/PNG)
      ──> [AnalysisJob] ──> per-platform compliance ──> readiness + market index
      ──> IP risk + metadata ──> Report(HTML/JSON)
      ──> record SubmissionOutcome/PerformanceOutcome ──> dataset ──> calibration gate
```
All long work runs as a background job with states: queued → preprocessing →
vectorizing → refining → validating → analyzing → completed/failed/cancelled.

## ERD (entities — spec §12/§14)
`User 1─* Project 1─* Asset 1─* VectorJob 1─* VectorArtifact`
`VectorArtifact *─ PolicyFinding ─* Platform ─* PolicyRule ─ PolicySource`
`VectorArtifact 1─* MarketAssessment`,
`User 1─* SubmissionOutcome 1─* PerformanceOutcome`,
`ModelVersion`, `MarketSignal`, `AuditEvent`.
Tenant isolation: every user-owned read is scoped by `user_id` (see `api/deps.py`).
Binary assets live in object storage; only keys + metadata are in the database.

## Architecture Decision Records (summary)
- **ADR-1 VTracer as primary engine.** Produces genuine stacked compound paths
  that preserve holes; MIT-licensed; pip-installable. Potrace kept as a monochrome
  adapter. *Benchmarking alternatives is a Phase-0 activity (spec §18.2).*
- **ADR-2 In-process jobs + SQLite by default.** Keeps the deliverable runnable
  with one command; Celery/Redis and PostgreSQL are drop-in via env + adapters.
- **ADR-3 Server-served SPA for the MVP UI.** Avoids a Node build step in the
  package; the Next.js scaffold is a documented Phase-6 migration. Same API.
- **ADR-4 Rules as versioned JSON.** Inspectable, reviewable, source-linked; seeded
  idempotently into the DB. Enables effective dates + verification status.
- **ADR-5 Probability disabled by default.** Honesty-by-construction: readiness is
  an index; probability needs calibrated, representative outcomes.

See also `roadmap.md` and `risk-register.md`.
