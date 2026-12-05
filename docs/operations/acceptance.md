# Acceptance Criteria — Definition of Done (spec §19)

| Criterion | Status | Evidence |
|---|---|---|
| Upload supported raster + clear validation feedback | ✅ | `/assets`, `test_api_flow`, `test_security` (422 on non-image) |
| Generate SVG with editable vector geometry (not embedded raster) | ✅ | VTracer + validator; `test_engine_and_refine`, `test_validation` |
| Preview source & vector, adjust refinement, export | ✅ | web UI, `/refine`, `/download`; `test_engine_and_refine` |
| SVG passes parser + renderer validation + diagnostics | ✅ | `validate.py` + CairoSVG render check; `test_validation` |
| PDF/EPS exports preserve vector content | ✅ | `export.py`; `test_api_flow` (PDF magic bytes) |
| Each marketplace has source-linked ruleset + verification status | ✅ | rule JSON; `test_intelligence` |
| Analysis identifies blockers/warnings/unknowns + fixes per platform | ✅ | `compliance.py`, `analysis.py`; report |
| Market analysis shows only traceable, timestamped signals | ✅ | connectors + `opportunity.py` (insufficient_data) |
| Download/sales not presented as guaranteed probabilities | ✅ | `is_probability=False`; `test_api_flow` |
| Approval probability disabled until calibrated gates pass | ✅ | `model.py`, `readiness.py`; `test_intelligence` |
| User can record approval/rejection + downloads/sales | ✅ | `/submission-outcomes`, `/performance-outcomes` |
| Privacy, ownership, security, deletion controls | ◑ | ownership + sanitization + storage done; prod auth & deletion UI deferred |
| Automated tests + documented manual QA pass | ✅ | 25 passing tests; `testing.md` |
| Installable and runnable from documented steps | ✅ | README quick start; Docker |
| Final handoff: one ZIP + one preview | ✅ | `COMPLETE_PROJECT.zip` + `PREVIEW.html` |

Legend: ✅ done · ◑ partial (documented in `limitations.md`).
