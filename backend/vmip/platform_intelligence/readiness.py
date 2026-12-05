"""Submission Readiness Score + Approval Probability gate (spec §6).

Readiness Score (§6.2): a configurable, platform-specific weighted index of how
well the asset satisfies KNOWN, VERIFIED requirements. It is explicitly an INDEX,
NOT a probability (§6.1). Any hard blocker overrides a high average (§6.2).

Approval Probability (§6.3/6.4): remains DISABLED until a representative, labelled
outcome dataset exists and calibration gates pass. Until then we return
`insufficient_data` and never invent a percentage.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import get_settings
from .compliance import Finding

# Category weights (platform-agnostic defaults; versioned, overridable per platform).
DEFAULT_WEIGHTS = {
    "technical": 0.20,
    "file_technical": 0.12,
    "vector_construction": 0.22,
    "intellectual_property": 0.18,
    "content": 0.10,
    "ai_content": 0.08,
    "metadata": 0.06,
    "licensing": 0.02,
    "account": 0.02,
}
WEIGHTS_VERSION = "readiness-weights-1.0.0"

_STATUS_SCORE = {"pass": 1.0, "warning": 0.5, "unknown": 0.5, "fail": 0.0}


@dataclass
class ReadinessResult:
    score: int | None             # 0-100 index, or None if undeterminable
    label: str                    # e.g. 'ready', 'needs_fixes', 'blocked'
    has_blocker: bool
    blockers: list[dict]
    breakdown: dict
    weights_version: str
    # Approval probability block (always honest):
    probability_available: bool
    probability_note: str


def compute_readiness(findings: list[Finding], outcome_count: int = 0) -> ReadinessResult:
    settings = get_settings()

    # Weighted average over categories present in findings.
    cat_scores: dict[str, list[float]] = {}
    for f in findings:
        if f.status == "unknown" and f.severity in ("informational",):
            continue
        cat_scores.setdefault(f.category, []).append(_STATUS_SCORE.get(f.status, 0.5))

    weighted_sum = 0.0
    weight_total = 0.0
    breakdown = {}
    for cat, scores in cat_scores.items():
        w = DEFAULT_WEIGHTS.get(cat, 0.03)
        avg = sum(scores) / len(scores)
        breakdown[cat] = {"avg": round(avg, 3), "weight": w, "n": len(scores)}
        weighted_sum += avg * w
        weight_total += w

    score = int(round(100 * weighted_sum / weight_total)) if weight_total else None

    # Hard blockers override (spec §6.2).
    blockers = [f.as_dict() for f in findings
                if f.severity == "blocker" and f.status == "fail"]
    has_blocker = len(blockers) > 0
    if has_blocker:
        score = min(score if score is not None else 0, 25)
        label = "blocked"
    elif score is None:
        label = "insufficient_checks"
    elif score >= 80:
        label = "ready"
    elif score >= 55:
        label = "needs_minor_fixes"
    else:
        label = "needs_fixes"

    # Approval probability gate (spec §6.3/6.4) — honest by construction.
    prob_available = (
        settings.enable_probability
        and outcome_count >= settings.min_outcomes_for_probability
    )
    if prob_available:
        prob_note = ("Calibrated probability model is enabled for this scope. "
                     "See the probability block for value, confidence interval and sample size.")
    else:
        prob_note = (
            f"Approval probability is DISABLED (insufficient data). "
            f"{outcome_count} labelled outcome(s) recorded; "
            f"{settings.min_outcomes_for_probability} required plus calibration validation. "
            "Readiness above is an index of rule compliance, not a probability of acceptance."
        )

    return ReadinessResult(
        score=score, label=label, has_blocker=has_blocker, blockers=blockers,
        breakdown=breakdown, weights_version=WEIGHTS_VERSION,
        probability_available=prob_available, probability_note=prob_note,
    )
