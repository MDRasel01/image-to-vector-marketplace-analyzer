"""Idempotent seeding of platforms, sources and rules from rules/*.json."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import Platform, PolicyRule, PolicySource
from .platform_intelligence.loader import load_all


def seed_platforms_and_rules(db: Session) -> dict:
    counts = {"platforms": 0, "sources": 0, "rules": 0}
    for bundle in load_all():
        pm = bundle["platform"]
        platform = db.query(Platform).filter(Platform.slug == pm["slug"]).first()
        if platform is None:
            platform = Platform(slug=pm["slug"], name=pm["name"],
                                marketplace_type=pm["marketplace_type"],
                                enabled=pm["enabled"],
                                accepts_vector_upload=pm.get("accepts_vector_upload", True),
                                notes=pm.get("notes", ""))
            db.add(platform); db.flush(); counts["platforms"] += 1
        else:
            platform.name = pm["name"]
            platform.marketplace_type = pm["marketplace_type"]
            platform.accepts_vector_upload = pm.get("accepts_vector_upload", True)
            platform.notes = pm.get("notes", "")

        for s in bundle.get("sources", []):
            existing = db.get(PolicySource, s["id"])
            if existing is None:
                db.add(PolicySource(id=s["id"], platform_id=platform.id, url=s["url"],
                                    title=s["title"], source_type=s.get("source_type", "official_help"),
                                    published_at=s.get("published_at"), status=s.get("status", "verified")))
                counts["sources"] += 1

        for r in bundle.get("rules", []):
            existing = db.get(PolicyRule, r["id"])
            payload = dict(
                platform_id=platform.id, rule_title=r["rule_title"],
                rule_text_summary=r["rule_text_summary"], category=r["category"],
                severity=r["severity"], applicability=r.get("applicability", {}),
                implementation_logic=r.get("implementation_logic", {}),
                limitations=r.get("limitations", ""), source_url=r.get("source_url", ""),
                source_title=r.get("source_title", ""),
                source_published_at=r.get("source_published_at"),
                last_verified_at=r.get("last_verified_at"),
                verification_status=r.get("verification_status", "needs_review"),
                version=r.get("version", "1.0.0"))
            if existing is None:
                db.add(PolicyRule(id=r["id"], **payload)); counts["rules"] += 1
            else:
                for k, v in payload.items():
                    setattr(existing, k, v)
    db.commit()
    return counts
