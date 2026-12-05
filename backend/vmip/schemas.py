"""Pydantic request/response schemas (spec §13)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class ProjectOut(BaseModel):
    id: str
    name: str
    status: str


class AssetOut(BaseModel):
    id: str
    project_id: str
    mime: str
    size_bytes: int
    width: int
    height: int
    image_class: str | None = None
    rights_declaration: str | None = None
    preview_url: str | None = None


class RightsDeclaration(BaseModel):
    basis: str = Field(description="original | licensed | public_domain | other")


class VectorJobCreate(BaseModel):
    asset_id: str
    preset: str | None = None
    engine: str | None = None
    params: dict | None = None
    preprocess: dict | None = None


class VectorJobOut(BaseModel):
    id: str
    asset_id: str
    engine: str
    engine_version: str
    status: str
    progress: int
    error: str | None = None
    artifact_id: str | None = None


class RefineRequest(BaseModel):
    remove_speckles: bool = True
    speckle_area_threshold: float = 2.0
    reduce_precision: bool = True
    precision: int = 2
    remove_duplicate_paths: bool = True


class VectorExportRequest(BaseModel):
    svg: str = Field(min_length=1)
    format: str = "svg"
    width: int = 2048
    filename: str = "vector"


class VectorRefineStatelessRequest(BaseModel):
    svg: str = Field(min_length=1)
    remove_speckles: bool = True
    speckle_area_threshold: float = 2.0
    reduce_precision: bool = True
    precision: int = 2
    remove_duplicate_paths: bool = True


class AnalysisJobCreate(BaseModel):
    artifact_id: str
    platforms: list[str] | None = None
    metadata: dict | None = None
    manual_answers: dict | None = None
    export_px: dict | None = None
    svg_content: str | None = None
    image_class: str | None = None
    rights_declaration: str | None = None


class SubmissionOutcomeCreate(BaseModel):
    artifact_id: str
    platform_id: str
    outcome: str = Field(description="approved | rejected | pending")
    reason: str | None = None
    asset_category: str | None = None
    submitted_at: str | None = None
    notes: str = ""


class PerformanceOutcomeCreate(BaseModel):
    submission_id: str
    downloads: int | None = None
    sales: int | None = None
    revenue: float | None = None
    currency: str | None = None
    measured_period: str | None = None


class ErrorOut(BaseModel):
    code: str
    message: str
