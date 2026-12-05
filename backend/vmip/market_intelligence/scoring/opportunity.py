"""Market opportunity scoring (spec §7.1/7.4/7.5/table 11).

Produces a relative Market Opportunity Index (0-100) PER platform/category/time
window from whatever permitted signals are actually available. Crucial honesty
rules enforced here:
  * Separate Download Potential (microstock) from Sales Potential (POD) — never a
    single universal sales score (§7.1).
  * The output is an INDEX, not a guaranteed sales/download probability, unless a
    calibrated model exists (§7.4) — which is disabled by default.
  * If no signals are available, score is None with 'insufficient_data' and the
    data-coverage is reported (§7.3). We never fabricate.
  * Every assessment carries a time horizon (§7.5).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..connectors import DataResult, all_connectors

# Signals that each score type would ideally use (for coverage computation).
REQUIRED_SIGNALS = {
    "download_potential": ["search_trends", "marketplace_supply"],
    "sales_potential": ["search_trends", "marketplace_supply"],
}


@dataclass
class OpportunityAssessment:
    score_type: str                 # download_potential | sales_potential
    marketplace_type: str           # microstock | pod | ...
    score: int | None               # 0-100 index or None
    confidence: str                 # low | medium | high
    coverage: float                 # 0..1 fraction of required signals available
    time_horizon: str
    geography: str | None
    is_probability: bool            # always False unless calibrated model enabled
    signals_used: list[dict] = field(default_factory=list)
    missing_signals: list[str] = field(default_factory=list)
    note: str = ""


def assess_opportunity(score_type: str, marketplace_type: str, topic: str,
                       keywords: list[str], geography: str | None = None,
                       time_horizon: str = "current_index") -> OpportunityAssessment:
    required = REQUIRED_SIGNALS.get(score_type, [])
    connectors = {c.name: c for c in all_connectors()}

    used: list[dict] = []
    missing: list[str] = []
    values: list[float] = []

    for name in required:
        conn = connectors.get(name)
        if conn is None:
            missing.append(name)
            continue
        result: DataResult = conn.fetch(topic, keywords, geography, time_horizon)
        if result.available and result.signals:
            for s in result.signals:
                if s.value is not None:
                    values.append(float(s.value))
            used.append({"connector": name, "source": result.source,
                         "collected_at": result.collected_at})
        else:
            missing.append(name)

    coverage = (len(required) - len(missing)) / len(required) if required else 0.0

    if not values:
        return OpportunityAssessment(
            score_type=score_type, marketplace_type=marketplace_type,
            score=None, confidence="low", coverage=round(coverage, 2),
            time_horizon=time_horizon, geography=geography, is_probability=False,
            signals_used=used, missing_signals=missing,
            note=("Insufficient data: no permitted market signals are currently "
                  "available for this query. Configure market connectors to enable "
                  "an opportunity index. No value is fabricated."),
        )

    # Simple, documented, bounded index from normalized signal values.
    raw = sum(values) / len(values)
    score = int(max(0, min(100, round(raw))))
    confidence = "high" if coverage >= 0.8 else ("medium" if coverage >= 0.5 else "low")
    return OpportunityAssessment(
        score_type=score_type, marketplace_type=marketplace_type,
        score=score, confidence=confidence, coverage=round(coverage, 2),
        time_horizon=time_horizon, geography=geography, is_probability=False,
        signals_used=used, missing_signals=missing,
        note=("Relative opportunity index (0-100) for this platform/category/time "
              "window. Not a guaranteed sales/download probability."),
    )
