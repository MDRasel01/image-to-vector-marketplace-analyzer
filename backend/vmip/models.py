"""SQLAlchemy ORM models — implements the data model in spec sections 12 & 14.

Every user-owned entity is tenant-isolated by user_id. Large binary assets are
stored in object storage (storage.py); only storage keys + metadata live here.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    projects: Mapped[list["Project"]] = relationship(back_populates="user")


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    user: Mapped[User] = relationship(back_populates="projects")
    assets: Mapped[list["Asset"]] = relationship(back_populates="project")


class Asset(Base):
    """An immutable source upload (spec 11.3 immutable source records)."""
    __tablename__ = "assets"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    original_storage_key: Mapped[str] = mapped_column(String(512))
    preview_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mime: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    image_class: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rights_declaration: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rights_declared_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    project: Mapped["Project"] = relationship(back_populates="assets")
    jobs: Mapped[list["VectorJob"]] = relationship(back_populates="asset")


class VectorJob(Base):
    __tablename__ = "vector_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    engine: Mapped[str] = mapped_column(String(40))
    engine_version: Mapped[str] = mapped_column(String(80))
    params_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    asset: Mapped[Asset] = relationship(back_populates="jobs")
    artifacts: Mapped[list["VectorArtifact"]] = relationship(back_populates="job")


class VectorArtifact(Base):
    __tablename__ = "vector_artifacts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("vector_jobs.id"), index=True)
    parent_artifact_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    format: Mapped[str] = mapped_column(String(12), default="svg")
    storage_key: Mapped[str] = mapped_column(String(512))
    svg_metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    validation_status: Mapped[str] = mapped_column(String(24), default="pending")
    validation_report: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    job: Mapped[VectorJob] = relationship(back_populates="artifacts")


class Platform(Base):
    __tablename__ = "platforms"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    marketplace_type: Mapped[str] = mapped_column(String(40))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    accepts_vector_upload: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")


class PolicySource(Base):
    __tablename__ = "policy_sources"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.id"), index=True)
    url: Mapped[str] = mapped_column(String(1024))
    title: Mapped[str] = mapped_column(String(512))
    source_type: Mapped[str] = mapped_column(String(60), default="official_help")
    checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="verified")
    fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)


class PolicyRule(Base):
    """Implements the rule record schema (spec 5.3 / table 7)."""
    __tablename__ = "policy_rules"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # stable rule_id
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.id"), index=True)
    source_id: Mapped[str | None] = mapped_column(ForeignKey("policy_sources.id"), nullable=True)
    rule_title: Mapped[str] = mapped_column(String(300))
    rule_text_summary: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), index=True)
    severity: Mapped[str] = mapped_column(String(20), default="warning")
    applicability: Mapped[dict] = mapped_column(JSON, default=dict)
    implementation_logic: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(String(1024), default="")
    source_title: Mapped[str] = mapped_column(String(512), default="")
    source_published_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_verified_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), default="needs_review")
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    effective_from: Mapped[str | None] = mapped_column(String(40), nullable=True)
    effective_to: Mapped[str | None] = mapped_column(String(40), nullable=True)


class PolicyFinding(Base):
    __tablename__ = "policy_findings"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("vector_artifacts.id"), index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.id"), index=True)
    rule_id: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))  # pass/fail/warning/unknown
    explanation: Mapped[str] = mapped_column(Text)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class MarketSignal(Base):
    __tablename__ = "market_signals"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    platform_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    topic: Mapped[str] = mapped_column(String(200))
    keyword: Mapped[str | None] = mapped_column(String(200), nullable=True)
    geography: Mapped[str | None] = mapped_column(String(40), nullable=True)
    time_window: Mapped[str | None] = mapped_column(String(40), nullable=True)
    metric: Mapped[str] = mapped_column(String(60))
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(200), default="")
    collection_method: Mapped[str] = mapped_column(String(80), default="")
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class MarketAssessment(Base):
    __tablename__ = "market_assessments"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("vector_artifacts.id"), index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.id"), index=True)
    score_type: Mapped[str] = mapped_column(String(40))  # opportunity_index/download/sales
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[str] = mapped_column(String(12), default="low")
    coverage: Mapped[float] = mapped_column(Float, default=0.0)
    time_horizon: Mapped[str] = mapped_column(String(40), default="current_index")
    is_probability: Mapped[bool] = mapped_column(Boolean, default=False)
    model_version: Mapped[str] = mapped_column(String(60), default="")
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class SubmissionOutcome(Base):
    __tablename__ = "submission_outcomes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    artifact_id: Mapped[str] = mapped_column(ForeignKey("vector_artifacts.id"), index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.id"), index=True)
    asset_category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    submitted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24))  # approved/rejected/pending
    reason: Mapped[str | None] = mapped_column(String(60), nullable=True)  # taxonomy code
    notes: Mapped[str] = mapped_column(Text, default="")
    policy_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    engine_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class PerformanceOutcome(Base):
    __tablename__ = "performance_outcomes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    submission_id: Mapped[str] = mapped_column(ForeignKey("submission_outcomes.id"), index=True)
    downloads: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sales: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    measured_period: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source: Mapped[str] = mapped_column(String(80), default="user_reported")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    model_type: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(40))
    training_data_window: Mapped[str | None] = mapped_column(String(80), nullable=True)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="disabled")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(80))
    entity: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=_now)


Index("ix_findings_artifact_platform", PolicyFinding.artifact_id, PolicyFinding.platform_id)
Index("ix_assessment_artifact_platform", MarketAssessment.artifact_id, MarketAssessment.platform_id)
