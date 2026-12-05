"""Calibration & validation gates for approval probability (spec §6.3 / §16.2).

Provides:
  * grouped train/val/test split that prevents near-duplicate designs leaking
    across sets (group key = design hash / cluster id);
  * a reliability-based calibration metric (Expected Calibration Error);
  * a gate function that decides whether probability display may be enabled.

This is a dependency-light reference implementation (numpy only) so it runs in
the base environment. Swap in scikit-learn / isotonic regression for production.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class CalibrationReport:
    n: int
    n_groups: int
    ece: float | None
    brier: float | None
    passes_gate: bool
    reasons: list[str]


def grouped_split(group_ids: list, test_frac=0.2, val_frac=0.2, seed=42):
    """Split by GROUP so near-duplicate designs never cross splits (§6.3)."""
    rng = np.random.default_rng(seed)
    groups = list(dict.fromkeys(group_ids))
    rng.shuffle(groups)
    n = len(groups)
    n_test = int(n * test_frac)
    n_val = int(n * val_frac)
    test = set(groups[:n_test])
    val = set(groups[n_test:n_test + n_val])
    train = set(groups[n_test + n_val:])
    assign = []
    for g in group_ids:
        assign.append("test" if g in test else "val" if g in val else "train")
    return assign


def expected_calibration_error(probs: np.ndarray, labels: np.ndarray, bins=10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    n = len(probs)
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (probs > lo) & (probs <= hi) if i > 0 else (probs >= lo) & (probs <= hi)
        if mask.sum() == 0:
            continue
        conf = probs[mask].mean()
        acc = labels[mask].mean()
        ece += (mask.sum() / n) * abs(acc - conf)
    return float(ece)


def evaluate_calibration(probs, labels, group_ids,
                         min_samples=200, min_groups=50,
                         max_ece=0.1) -> CalibrationReport:
    probs = np.asarray(probs, dtype=float)
    labels = np.asarray(labels, dtype=float)
    n = len(probs)
    n_groups = len(set(group_ids))
    reasons: list[str] = []

    if n < min_samples:
        reasons.append(f"Too few samples: {n} < {min_samples}.")
    if n_groups < min_groups:
        reasons.append(f"Too few independent design groups: {n_groups} < {min_groups}.")

    ece = brier = None
    if n > 0:
        ece = expected_calibration_error(probs, labels)
        brier = float(np.mean((probs - labels) ** 2))
        if ece > max_ece:
            reasons.append(f"Calibration too weak: ECE {ece:.3f} > {max_ece}.")

    passes = len(reasons) == 0
    if passes:
        reasons.append("All calibration gates passed; probability display may be enabled.")
    return CalibrationReport(n=n, n_groups=n_groups, ece=ece, brier=brier,
                             passes_gate=passes, reasons=reasons)
