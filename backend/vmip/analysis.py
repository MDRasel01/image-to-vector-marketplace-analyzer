"""Analysis orchestrator (spec §10.4/10.5, §6, §7, §8, §9).

Ties the intelligence layers together for one vector artifact across one or more
platforms, and assembles the structured report (spec §10.5). All scores carry
methodology, confidence and data-coverage; nothing is fabricated.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from . import ENGINE_VERSION, MODEL_VERSION, RULES_SCHEMA_VERSION
from .models import (Asset, PolicyFinding, SubmissionOutcome, VectorArtifact,
                     VectorJob)
from .platform_intelligence import (ComplianceContext, compute_readiness,
                                     evaluate_platform, rules_for)
from .platform_intelligence.adapters.base import get_adapter
from .market_intelligence import assess_opportunity
from .services.ip_risk import analyze_ip_risk
from .services.metadata import suggest_metadata


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _outcome_count(db: Session, platform_id: str) -> int:
    return (db.query(SubmissionOutcome)
            .filter(SubmissionOutcome.platform_id == platform_id,
                    SubmissionOutcome.outcome.in_(["approved", "rejected"]))
            .count())


def run_analysis(db: Session, artifact: VectorArtifact, platform_slugs: list[str],
                 *, image_bytes: bytes | None = None, metadata_input: dict | None = None,
                 manual_answers: dict | None = None, export_px: dict | None = None,
                 persist: bool = True) -> dict:
    job = db.get(VectorJob, artifact.job_id)
    asset = db.get(Asset, job.asset_id) if job else None
    metrics = artifact.svg_metrics or {}
    def _num(val):
        if val is None:
            return None
        try:
            return int(float(str(val).replace("px", "").strip()))
        except (TypeError, ValueError):
            return None

    asset_info = {
        "width": asset.width if asset else _num(metrics.get("width")),
        "height": asset.height if asset else _num(metrics.get("height")),
        "rights_declaration": asset.rights_declaration if asset else None,
        "image_class": asset.image_class if asset else None,
    }

    from .platform_intelligence.loader import load_all
    slug_to_platform = {d["platform"]["slug"]: d["platform"] for d in load_all()}

    platform_reports = []
    for slug in platform_slugs:
        bundle = rules_for(slug)
        if not bundle:
            continue
        platform_meta = bundle["platform"]
        adapter = get_adapter(slug)
        rec_export = adapter.recommended_export(ComplianceContext(
            metrics=metrics, asset=asset_info,
            target_format="png" if not platform_meta["accepts_vector_upload"] else "svg"))

        ctx = ComplianceContext(
            metrics=metrics, asset=asset_info,
            target_format=rec_export["format"],
            export_px=export_px, metadata=metadata_input,
            manual_answers=manual_answers,
        )
        findings = evaluate_platform(bundle, ctx)
        findings = adapter.post_process(findings, ctx)

        # Persist findings for traceability (spec §10.4 'every finding links to source').
        if persist:
            for f in findings:
                db.add(PolicyFinding(
                    artifact_id=artifact.id, platform_id=_platform_id(db, slug),
                    rule_id=f.rule_id, status=f.status,
                    explanation=f.explanation, evidence=f.evidence,
                ))

        outcome_n = _outcome_count(db, _platform_id(db, slug) or "") if persist else 0
        readiness = compute_readiness(findings, outcome_count=outcome_n)

        # Market opportunity — separate microstock vs POD (spec §7.1).
        mtype = platform_meta["marketplace_type"]
        score_type = "sales_potential" if mtype == "pod" else "download_potential"
        topic = (metadata_input or {}).get("title", "") or asset_info.get("image_class") or "vector design"
        opp = assess_opportunity(
            score_type=score_type, marketplace_type=mtype, topic=topic,
            keywords=(metadata_input or {}).get("keywords", []),
            time_horizon="current_index",
        )

        # Order findings: blockers → warnings → opportunities (spec §10.4).
        order = {"fail": 0, "warning": 1, "unknown": 2, "pass": 3}
        findings_sorted = sorted(findings, key=lambda f: (order.get(f.status, 4), f.severity))

        platform_reports.append({
            "platform": platform_meta,
            "recommended_export": rec_export,
            "readiness": readiness.__dict__,
            "market_opportunity": opp.__dict__,
            "findings": [f.as_dict() for f in findings_sorted],
            "sources": bundle.get("sources", []),
        })

    # IP risk (asset-level, spec §8).
    ip = analyze_ip_risk(image_bytes or b"", asset_info.get("rights_declaration"),
                         declared_text=(metadata_input or {}).get("title", "")) if True else None

    # Metadata assistance (spec §9) — tie to first platform if given.
    meta_suggestion = None
    if image_bytes and asset_info.get("image_class"):
        first = platform_slugs[0] if platform_slugs else None
        meta_suggestion = suggest_metadata(
            image_bytes, asset_info["image_class"], platform_slug=first,
            user_subject=(metadata_input or {}).get("title", "")).as_dict()

    report = {
        "generated_at": _now_iso(),
        "artifact_id": artifact.id,
        "artwork_summary": {
            "image_class": asset_info.get("image_class"),
            "source_dimensions": [asset_info.get("width"), asset_info.get("height")],
        },
        "vector_quality": {
            "validation_status": artifact.validation_status,
            "metrics": metrics,
            "report": artifact.validation_report,
        },
        "platforms": platform_reports,
        "ip_risk": ip.as_dict() if ip else None,
        "metadata_suggestion": meta_suggestion,
        "versions": {
            "engine_version": ENGINE_VERSION,
            "rules_schema_version": RULES_SCHEMA_VERSION,
            "model_version": MODEL_VERSION,
        },
        "disclaimers": [
            "IP detection provides risk signals only and is not legal advice.",
            "Readiness is an index of rule compliance, not a probability of acceptance.",
            "Market scores are relative opportunity indices, not guaranteed sales/downloads.",
            "Approval probability is disabled until calibrated outcome data exists.",
        ],
    }
    if persist:
        db.commit()
    return report


def _platform_id(db: Session, slug: str) -> str | None:
    from .models import Platform
    p = db.query(Platform).filter(Platform.slug == slug).first()
    return p.id if p else None
