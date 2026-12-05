"""Export labelled submission outcomes into a training dataset (spec §6.3).

Captures the fields required for calibration: platform, asset category,
submission date, policy version, engine version, design features, outcome and
rejection reason. Produces a JSONL file the evaluation scripts can consume.
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from ...models import PerformanceOutcome, SubmissionOutcome


def export_outcomes(db: Session, out_path: str) -> dict:
    rows = []
    for so in db.query(SubmissionOutcome).all():
        perf = (db.query(PerformanceOutcome)
                .filter(PerformanceOutcome.submission_id == so.id).first())
        rows.append({
            "submission_id": so.id,
            "platform_id": so.platform_id,
            "asset_category": so.asset_category,
            "artifact_id": so.artifact_id,  # used as design group key
            "submitted_at": so.submitted_at,
            "outcome": so.outcome,
            "reason": so.reason,
            "policy_version": so.policy_version,
            "engine_version": so.engine_version,
            "downloads": perf.downloads if perf else None,
            "sales": perf.sales if perf else None,
        })
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    labelled = sum(1 for r in rows if r["outcome"] in ("approved", "rejected"))
    return {"total": len(rows), "labelled": labelled, "path": str(p)}
