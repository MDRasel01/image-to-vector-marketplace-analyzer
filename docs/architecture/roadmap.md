# Development Roadmap (spec §17)

| Phase | Scope | Exit criteria | State in this build |
|---|---|---|---|
| 0 Discovery & verification | Sources, access, engine benchmark, infra | Verified source register, ADRs | Sources verified (2026-12-05); ADRs in overview |
| 1 Core upload & vectorization MVP | Upload→preprocess→vectorize→preview→export | End-to-end editable SVG | **Done** |
| 2 Quality validation & exports | SVG validation, metrics, PDF/EPS, report | Quality gates pass | **Done** |
| 3 Official rules intelligence | Registry, schema, ingestion, versioning, findings | 7 platforms seeded w/ sources | **Done** (live monitoring deferred) |
| 4 Market opportunity | Permitted connectors, signals, scores, coverage | Evidence-linked index, no fabrication | **Interfaces done**; live data deferred (needs licensed source) |
| 5 Feedback & prediction | Outcome capture, taxonomy, calibration | Probability only after gates | **Capture + gates done**; model disabled |
| 6 Hardening & deployment | Security, perf, monitoring, backup, CI/CD | Prod readiness checklist | Partial (Docker + adapters; prod auth/queue deferred) |
| 7 Optional expansion | More platforms, batch, teams | Separate approval | Not started (by design) |
