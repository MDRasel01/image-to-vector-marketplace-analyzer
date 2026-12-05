"""Approval-probability model foundation (spec §6.3/6.4, §17 phase 5).

The probability model is DISABLED by default and returns an honest
`insufficient_data` response. It becomes available only when BOTH:
  (1) VMIP_ENABLE_PROBABILITY is explicitly true, AND
  (2) a representative labelled outcome dataset passes the calibration gates in
      evaluation/calibration.py.
This guarantees the UI never shows an invented percentage (spec §6.4).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import get_settings


@dataclass
class ProbabilityResult:
    available: bool
    probability: float | None
    confidence_interval: tuple[float, float] | None
    sample_size: int
    platform: str
    note: str


class ApprovalProbabilityModel:
    model_type = "approval_probability"
    version = "disabled-1.0.0"

    def predict(self, platform: str, features: dict, outcome_count: int) -> ProbabilityResult:
        settings = get_settings()
        gate_ok = (settings.enable_probability
                   and outcome_count >= settings.min_outcomes_for_probability)
        if not gate_ok:
            return ProbabilityResult(
                available=False, probability=None, confidence_interval=None,
                sample_size=outcome_count, platform=platform,
                note=("Approval probability is disabled: a representative, calibrated "
                      f"outcome dataset is required ({outcome_count}/"
                      f"{settings.min_outcomes_for_probability} outcomes). "
                      "Use the Submission Readiness index instead."),
            )
        # A calibrated model would be loaded and applied here. Until a validated
        # model artifact is registered (ModelVersion.status == 'enabled'), we keep
        # this honest rather than emitting an uncalibrated guess.
        return ProbabilityResult(
            available=False, probability=None, confidence_interval=None,
            sample_size=outcome_count, platform=platform,
            note=("Data gate passed but no validated model artifact is registered. "
                  "Train and calibrate via prediction/evaluation/calibration.py, then "
                  "register a ModelVersion with status='enabled'."),
        )
