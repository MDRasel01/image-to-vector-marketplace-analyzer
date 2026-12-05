# Risk Register (spec §20)

| Risk / assumption | Mitigation in this build |
|---|---|
| Marketplace policies change frequently | Versioned rules, `verification_status`, `last_verified_at`, freshness window config, source register; re-verify before release. |
| Private approval data unavailable | Readiness **index** first; first-party outcome capture; probability gated by calibration. |
| Sales/download data inaccessible | Connectors return honest `unavailable`; opportunity shows `insufficient_data`; no fabrication. |
| Vectorization quality varies by image type | Image-class detection, presets, photographic/textured warnings, reduced-detail preset. |
| Photographs create huge SVGs | Warning + node-complexity check + cancel support + reduced-detail preset. |
| IP detection incomplete | Presented as risk signals + required rights declaration; not legal clearance. |
| External API credentials may not exist | Adapter interfaces + truthful unavailable states; never fake connectivity. |
| Native AI export infeasible | Deliver genuine SVG/PDF/EPS; never rename to `.ai`; Illustrator compatibility described accurately. |
| Prediction underpowered initially | Readiness/opportunity indices; collect outcomes before enabling probability. |
| Data privacy / model-training concerns | Private-by-default assets; no shared-training use; audit log; deletion/export planned. |

## Decisions requiring user approval before production (spec §20.2)
- Paid third-party data providers / API subscriptions (market connectors).
- Any platform integration requiring account authorization or auto-publishing.
- Using uploaded assets for shared model training.
- Commercial licensing that creates recurring cost.
- Any feature expanding beyond vectorization + platform intelligence.
