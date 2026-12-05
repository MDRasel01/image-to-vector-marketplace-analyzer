# Next.js Frontend (deferred scaffold)

The functional, shipped UI is the server-served SPA in
`backend/vmip/web/static/` (dashboard, vectorize, analysis, history, rules,
settings) — fully wired to the API with no placeholder buttons.

This directory is a placeholder for the optional Phase-6 migration to a Next.js +
React + TypeScript + Tailwind frontend (spec §11.1). It would consume the same
`/api/v1` contract (`/openapi.json`). Deferred so the deliverable runs with a
single command and no Node build step. See the deferred-items register in
`REQUIREMENTS_TRACEABILITY.md`.
