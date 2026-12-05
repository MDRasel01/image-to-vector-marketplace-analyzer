# API (spec §13)

Base URL: `/api/v1`. Interactive docs: **`/docs`** (Swagger) and `/redoc`.
Machine-readable contract: **`/openapi.json`**.

Identity (MVP): send `X-User-Email: you@example.com` to scope data to a tenant.
Production replaces this with real auth (see `docs/operations/runbook.md`).

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness + engine/renderer availability |
| GET | `/meta/versions` | App/engine versions, connector + probability status |
| GET/POST | `/projects` | List / create projects |
| POST | `/assets` | Upload (multipart) → validate, classify, create asset |
| GET | `/assets/{id}` | Asset metadata |
| GET | `/assets/{id}/preview` | Thumbnail PNG |
| POST | `/assets/{id}/rights` | Record rights declaration |
| POST | `/vector-jobs` | Start vectorization (preset/params/preprocess) |
| GET | `/vector-jobs/{id}` | Job status/progress + artifact id |
| POST | `/vector-jobs/{id}/cancel` | Cooperative cancel |
| GET | `/vector-artifacts/{id}` | Metrics + validation report |
| GET | `/vector-artifacts/{id}/svg` | Raw SVG |
| GET | `/vector-artifacts/{id}/preview.png` | Rasterized preview |
| GET | `/vector-artifacts/{id}/outline.svg` | Outline-only preview |
| POST | `/vector-artifacts/{id}/validate` | Re-run validation |
| POST | `/vector-artifacts/{id}/refine` | New refined version |
| GET | `/vector-artifacts/{id}/download?format=svg\|pdf\|eps\|png` | Export |
| GET | `/platforms` | Enabled marketplaces (with ids) |
| GET | `/platforms/{slug}/rules` | Rules + sources + verification |
| POST | `/analysis-jobs` | Run platform analysis → report |
| GET | `/analysis-jobs/{artifact_id}` | Fetch stored analysis |
| GET | `/reports/{artifact_id}?format=json\|html` | Full report |
| POST | `/submission-outcomes` | Record approval/rejection |
| POST | `/performance-outcomes` | Record downloads/sales |
| GET | `/submission-history` | User's recorded outcomes |
| GET | `/market/connectors` | Connector availability |

## Conventions
- Inputs validated server-side; errors return `{code, message}` with proper HTTP status.
- Ownership enforced on every read (404 on cross-tenant access).
- No internal storage paths or secrets are exposed; downloads go through
  ownership-checked routes (object-storage signed URLs in production).
