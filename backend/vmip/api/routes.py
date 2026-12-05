"""VMIP HTTP API (spec §13 initial contract).

All inputs validated server-side; ownership enforced on every read; structured
errors; no internal paths/secrets exposed. Long-running vectorization runs as a
background job with queued→…→completed progress states (spec §15).
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from io import BytesIO
from sqlalchemy.orm import Session

from .. import ENGINE_VERSION, __version__
from ..analysis import run_analysis
from ..config import get_settings
from ..db import get_db
from ..jobs import clear_cancel, is_cancelled, new_session, request_cancel, submit
from ..models import (Asset, Platform, PerformanceOutcome, Project,
                      SubmissionOutcome, VectorArtifact, VectorJob, AuditEvent)
from ..platform_intelligence import platforms as list_platform_meta, rules_for
from ..report import report_to_html, report_to_json
from ..schemas import (AnalysisJobCreate, PerformanceOutcomeCreate, ProjectCreate,
                       RightsDeclaration, SubmissionOutcomeCreate, VectorExportRequest,
                       VectorJobCreate, VectorRefineStatelessRequest)
from ..services.image_classifier import classify_image
from ..services.preprocessing import (PreprocessParams, make_thumbnail,
                                       preprocess, validate_upload)
from ..storage import get_storage, sha256_bytes
from ..vector_engine import (RefineParams, SUPPORTED_EXPORTS, export_artifact,
                             get_engine, list_engines, outline_preview, refine_svg,
                             render_png, render_sanity_check, sanitize_svg,
                             validate_svg, VectorizeParams)
from ..market_intelligence import connector_status
from . import deps

router = APIRouter(prefix="/api/v1")
settings = get_settings()


def _err(code: str, message: str, status: int = 400):
    return JSONResponse(status_code=status, content={"code": code, "message": message})


# ----------------------------------------------------------------- health/meta
@router.get("/health")
def health():
    engines = list_engines()
    return {"status": "ok", "version": __version__,
            "engine_available": any(e["available"] for e in engines),
            "renderer_available": render_sanity_check("<svg/>")["renderer"] is not None}


@router.get("/meta/versions")
def versions():
    return {"app": __version__, "engine": ENGINE_VERSION,
            "engines": list_engines(), "market_connectors": connector_status(),
            "probability_enabled": settings.enable_probability}


# --------------------------------------------------------------------- projects
@router.get("/projects")
def list_projects(db: Session = Depends(get_db), user=Depends(deps.current_user)):
    ps = db.query(Project).filter(Project.user_id == user.id).all()
    return [{"id": p.id, "name": p.name, "status": p.status} for p in ps]


@router.post("/projects")
def create_project(body: ProjectCreate, db: Session = Depends(get_db),
                   user=Depends(deps.current_user)):
    p = Project(user_id=user.id, name=body.name)
    db.add(p); db.commit(); db.refresh(p)
    return {"id": p.id, "name": p.name, "status": p.status}


# ----------------------------------------------------------------------- assets
@router.post("/assets")
async def upload_asset(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    project_name: str | None = Form(default=None),
    db: Session = Depends(get_db), user=Depends(deps.current_user),
):
    data = await file.read()
    try:
        meta = validate_upload(data, file.content_type)
    except ValueError as e:
        return _err("invalid_upload", str(e), 422)

    if project_id:
        project = deps.owned_project(project_id, db, user)
    else:
        project = Project(user_id=user.id, name=project_name or (file.filename or "Untitled"))
        db.add(project); db.commit(); db.refresh(project)

    sha = sha256_bytes(data)
    storage = get_storage()
    key = f"users/{user.id}/{project.id}/original_{sha[:16]}"
    storage.put(key, data)
    thumb = make_thumbnail(data)
    tkey = key + "_thumb.png"
    storage.put(tkey, thumb)

    cls = classify_image(data)
    asset = Asset(project_id=project.id, original_storage_key=key,
                  preview_storage_key=tkey, mime=meta["mime"],
                  size_bytes=meta["size_bytes"] if "size_bytes" in meta else len(data),
                  width=meta["width"], height=meta["height"], sha256=sha,
                  image_class=cls.image_class)
    db.add(asset)
    db.add(AuditEvent(user_id=user.id, action="upload_asset", entity="asset",
                      entity_id=asset.id, metadata_json={"mime": meta["mime"]}))
    db.commit(); db.refresh(asset)
    return {
        "id": asset.id, "project_id": project.id, "mime": asset.mime,
        "size_bytes": asset.size_bytes, "width": asset.width, "height": asset.height,
        "image_class": cls.image_class, "classification": {
            "confidence": cls.confidence, "features": cls.features,
            "recommended_preset": cls.recommended_preset, "warning": cls.warning},
        "preview_url": f"/api/v1/assets/{asset.id}/preview",
    }


@router.get("/assets/{asset_id}")
def get_asset(asset_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    a = deps.owned_asset(asset_id, db, user)
    return {"id": a.id, "project_id": a.project_id, "mime": a.mime,
            "size_bytes": a.size_bytes, "width": a.width, "height": a.height,
            "image_class": a.image_class, "rights_declaration": a.rights_declaration,
            "preview_url": f"/api/v1/assets/{a.id}/preview"}


@router.get("/assets/{asset_id}/preview")
def asset_preview(asset_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    a = deps.owned_asset(asset_id, db, user)
    data = get_storage().get(a.preview_storage_key or a.original_storage_key)
    return Response(content=data, media_type="image/png")


@router.post("/assets/{asset_id}/rights")
def declare_rights(asset_id: str, body: RightsDeclaration,
                   db: Session = Depends(get_db), user=Depends(deps.current_user)):
    from datetime import datetime, timezone
    a = deps.owned_asset(asset_id, db, user)
    if body.basis not in {"original", "licensed", "public_domain", "other"}:
        return _err("invalid_rights", "basis must be original|licensed|public_domain|other", 422)
    a.rights_declaration = body.basis
    a.rights_declared_at = datetime.now(timezone.utc)
    db.add(AuditEvent(user_id=user.id, action="declare_rights", entity="asset",
                      entity_id=a.id, metadata_json={"basis": body.basis}))
    db.commit()
    return {"id": a.id, "rights_declaration": a.rights_declaration}


# ------------------------------------------------------------------ vector jobs
def _run_vector_job(job_id: str):
    """Background task: preprocess → vectorize → sanitize → validate → store."""
    db = new_session()
    try:
        job = db.get(VectorJob, job_id)
        if not job:
            return
        asset = db.get(Asset, job.asset_id)
        storage = get_storage()

        def set_state(status, progress):
            job.status = status; job.progress = progress; db.commit()

        if is_cancelled(job_id):
            set_state("cancelled", job.progress); return
        set_state("preprocessing", 15)
        original = storage.get(asset.original_storage_key)
        pp = job.params_json.get("preprocess") or {}
        proc_png, pp_used = preprocess(original, PreprocessParams(
            background=pp.get("background", "preserve"),
            denoise=pp.get("denoise", False),
            contrast_normalize=pp.get("contrast_normalize", False)))

        if is_cancelled(job_id):
            set_state("cancelled", job.progress); return
        set_state("vectorizing", 50)
        engine = get_engine(job.engine)
        params = VectorizeParams.from_preset(job.params_json.get("preset", ""))
        for k, v in (job.params_json.get("params") or {}).items():
            if hasattr(params, k):
                setattr(params, k, v)
        result = engine.vectorize(proc_png, params)
        job.engine = engine.name; job.engine_version = engine.version

        set_state("validating", 80)
        clean_svg = sanitize_svg(result.svg)
        vrep = validate_svg(clean_svg)
        vrep.metrics["render_check"] = render_sanity_check(clean_svg)

        akey = f"users/{asset.project_id}/{job_id}/artifact.svg"
        storage.put(akey, clean_svg.encode("utf-8"))
        art = VectorArtifact(job_id=job_id, format="svg", storage_key=akey,
                             svg_metrics=vrep.metrics,
                             validation_status=vrep.status,
                             validation_report=vrep.as_dict(), version=1)
        db.add(art)
        job.params_json = {**job.params_json, "preprocess_used": pp_used,
                           "engine_warnings": result.warnings}
        set_state("completed", 100)
        db.commit()
    except Exception as e:  # pragma: no cover
        job = db.get(VectorJob, job_id)
        if job:
            job.status = "failed"; job.error = str(e); db.commit()
    finally:
        clear_cancel(job_id)
        db.close()


@router.post("/vector-jobs")
def create_vector_job(body: VectorJobCreate, db: Session = Depends(get_db),
                      user=Depends(deps.current_user)):
    asset = deps.owned_asset(body.asset_id, db, user)
    engine_name = body.engine or settings.default_engine
    job = VectorJob(asset_id=asset.id, engine=engine_name,
                    engine_version="pending", status="queued", progress=0,
                    params_json={"preset": body.preset or "",
                                 "params": body.params or {},
                                 "preprocess": body.preprocess or {}})
    db.add(job); db.commit(); db.refresh(job)
    if settings.environment == "production":
        _run_vector_job(job.id)
        db.expire_all()
        job = db.get(VectorJob, job.id)
        art = db.query(VectorArtifact).filter(VectorArtifact.job_id == job.id)\
            .order_by(VectorArtifact.version.desc()).first()
        return {"id": job.id, "asset_id": asset.id, "status": job.status,
                "progress": job.progress, "error": job.error,
                "artifact_id": art.id if art else None,
                "warnings": (job.params_json or {}).get("engine_warnings", [])}
    submit(lambda jid=job.id: _run_vector_job(jid))
    return {"id": job.id, "asset_id": asset.id, "status": job.status, "progress": 0}


@router.post("/vectorize-direct")
async def vectorize_direct(
    file: UploadFile = File(...),
    preset: str = Form("illustration"),
    params_json: str = Form("{}"),
    preprocess_json: str = Form("{}"),
    db: Session = Depends(get_db),
    user=Depends(deps.current_user),
):
    """Single-request stateless-safe vectorization fallback for serverless environments."""
    data = await file.read()
    try:
        meta = validate_upload(data, file.content_type)
    except ValueError as e:
        return _err("invalid_upload", str(e), 422)

    try:
        raw_params = json.loads(params_json or "{}")
    except Exception:
        raw_params = {}
    try:
        pp = json.loads(preprocess_json or "{}")
    except Exception:
        pp = {}

    project = Project(user_id=user.id, name=file.filename or "Untitled")
    db.add(project); db.commit(); db.refresh(project)

    sha = sha256_bytes(data)
    storage = get_storage()
    key = f"users/{user.id}/{project.id}/original_{sha[:16]}"
    storage.put(key, data)
    thumb = make_thumbnail(data)
    tkey = key + "_thumb.png"
    storage.put(tkey, thumb)

    cls = classify_image(data)
    asset = Asset(
        project_id=project.id, original_storage_key=key,
        preview_storage_key=tkey, mime=meta["mime"],
        size_bytes=meta.get("size_bytes", len(data)),
        width=meta["width"], height=meta["height"], sha256=sha,
        image_class=cls.image_class,
    )
    db.add(asset); db.commit(); db.refresh(asset)

    proc_png, pp_used = preprocess(data, PreprocessParams(
        background=pp.get("background", "preserve"),
        denoise=pp.get("denoise", False),
        contrast_normalize=pp.get("contrast_normalize", False),
    ))
    engine = get_engine(settings.default_engine)
    vparams = VectorizeParams.from_preset(preset or "")
    for k, v in raw_params.items():
        if hasattr(vparams, k):
            setattr(vparams, k, v)
    result = engine.vectorize(proc_png, vparams)

    clean_svg = sanitize_svg(result.svg)
    vrep = validate_svg(clean_svg)
    vrep.metrics["render_check"] = render_sanity_check(clean_svg)

    job = VectorJob(
        asset_id=asset.id, engine=engine.name, engine_version=engine.version,
        status="completed", progress=100,
        params_json={"preset": preset, "params": raw_params, "preprocess": pp,
                     "preprocess_used": pp_used, "engine_warnings": result.warnings},
    )
    db.add(job); db.commit(); db.refresh(job)

    akey = f"users/{project.id}/{job.id}/artifact.svg"
    storage.put(akey, clean_svg.encode("utf-8"))
    art = VectorArtifact(
        job_id=job.id, format="svg", storage_key=akey,
        svg_metrics=vrep.metrics, validation_status=vrep.status,
        validation_report=vrep.as_dict(), version=1,
    )
    db.add(art); db.commit(); db.refresh(art)

    return {
        "id": job.id,
        "asset_id": asset.id,
        "artifact_id": art.id,
        "status": "completed",
        "progress": 100,
        "warnings": result.warnings,
        "svg": clean_svg,
        "metrics": vrep.metrics,
        "validation_status": vrep.status,
        "validation_report": vrep.as_dict(),
    }


@router.get("/vector-jobs/{job_id}")
def get_vector_job(job_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    job = db.get(VectorJob, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    deps.owned_asset(job.asset_id, db, user)  # ownership check
    art = db.query(VectorArtifact).filter(VectorArtifact.job_id == job.id)\
        .order_by(VectorArtifact.version.desc()).first()
    return {"id": job.id, "asset_id": job.asset_id, "engine": job.engine,
            "engine_version": job.engine_version, "status": job.status,
            "progress": job.progress, "error": job.error,
            "artifact_id": art.id if art else None,
            "warnings": job.params_json.get("engine_warnings", [])}


@router.post("/vector-jobs/{job_id}/cancel")
def cancel_vector_job(job_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    job = db.get(VectorJob, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    deps.owned_asset(job.asset_id, db, user)
    request_cancel(job_id)
    return {"id": job_id, "status": "cancel_requested"}


# -------------------------------------------------------------- vector artifacts
@router.get("/vector-artifacts/{artifact_id}")
def get_artifact(artifact_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg_text = None
    try:
        svg_text = get_storage().get(art.storage_key).decode("utf-8")
    except Exception:
        pass
    return {"id": art.id, "job_id": art.job_id, "format": art.format,
            "version": art.version, "validation_status": art.validation_status,
            "metrics": art.svg_metrics, "validation_report": art.validation_report,
            "svg": svg_text}


@router.get("/vector-artifacts/{artifact_id}/svg")
def get_artifact_svg(artifact_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/vector-artifacts/{artifact_id}/preview.png")
def artifact_preview_png(artifact_id: str, width: int = 512,
                         db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    try:
        png = render_png(svg, width=width)
    except Exception as e:
        return _err("render_unavailable", str(e), 503)
    return Response(content=png, media_type="image/png")


@router.get("/vector-artifacts/{artifact_id}/outline.svg")
def artifact_outline(artifact_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    return Response(content=outline_preview(svg), media_type="image/svg+xml")


@router.post("/vector-artifacts/{artifact_id}/validate")
def revalidate(artifact_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    rep = validate_svg(svg)
    rep.metrics["render_check"] = render_sanity_check(svg)
    art.validation_status = rep.status
    art.validation_report = rep.as_dict()
    art.svg_metrics = rep.metrics
    db.commit()
    return rep.as_dict()


@router.post("/vector-artifacts/{artifact_id}/refine")
def refine(artifact_id: str, body: dict, db: Session = Depends(get_db),
           user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    params = RefineParams(
        remove_speckles=body.get("remove_speckles", True),
        speckle_area_threshold=body.get("speckle_area_threshold", 2.0),
        reduce_precision=body.get("reduce_precision", True),
        precision=body.get("precision", 2),
        remove_duplicate_paths=body.get("remove_duplicate_paths", True))
    refined, stats = refine_svg(svg, params)
    refined = sanitize_svg(refined)
    rep = validate_svg(refined)
    rep.metrics["render_check"] = render_sanity_check(refined)
    storage = get_storage()
    nkey = art.storage_key.replace(".svg", f".v{art.version+1}.svg")
    storage.put(nkey, refined.encode("utf-8"))
    new_art = VectorArtifact(job_id=art.job_id, parent_artifact_id=art.id,
                             format="svg", storage_key=nkey, svg_metrics=rep.metrics,
                             validation_status=rep.status,
                             validation_report=rep.as_dict(), version=art.version + 1)
    db.add(new_art); db.commit(); db.refresh(new_art)
    return {"id": new_art.id, "version": new_art.version, "refine_stats": stats,
            "validation_status": new_art.validation_status, "metrics": new_art.svg_metrics,
            "validation_report": new_art.validation_report,
            "svg": refined,
            "reverted_from": art.id}


@router.get("/vector-artifacts/{artifact_id}/download")
def download_artifact(artifact_id: str, format: str = "svg", width: int = 2048,
                      db: Session = Depends(get_db), user=Depends(deps.current_user)):
    art = deps.owned_artifact(artifact_id, db, user)
    if format not in SUPPORTED_EXPORTS:
        return _err("bad_format", f"format must be one of {SUPPORTED_EXPORTS}", 422)
    svg = get_storage().get(art.storage_key).decode("utf-8")
    try:
        if format == "png":
            data = render_png(svg, width=width)
            ct, ext = "image/png", "png"
        else:
            res = export_artifact(svg, format, width=width)
            data, ct, ext = res.data, res.content_type, res.filename_ext
    except Exception as e:
        return _err("export_unavailable", str(e), 503)
    headers = {"Content-Disposition": f'attachment; filename="vector_{artifact_id[:8]}.{ext}"'}
    return StreamingResponse(BytesIO(data), media_type=ct, headers=headers)


@router.post("/vector-export")
def export_vector_stateless(body: VectorExportRequest):
    """Stateless export fallback for serverless environments where /tmp is ephemeral."""
    fmt = (body.format or "svg").lower()
    if fmt not in SUPPORTED_EXPORTS:
        return _err("bad_format", f"format must be one of {SUPPORTED_EXPORTS}", 422)
    clean_svg = sanitize_svg(body.svg)
    try:
        if fmt == "png":
            data = render_png(clean_svg, width=body.width)
            ct, ext = "image/png", "png"
        else:
            res = export_artifact(clean_svg, fmt, width=body.width)
            data, ct, ext = res.data, res.content_type, res.filename_ext
    except Exception as e:
        return _err("export_unavailable", str(e), 503)
    safe_name = "".join(c for c in (body.filename or "vector") if c.isalnum() or c in ("-", "_")) or "vector"
    headers = {"Content-Disposition": f'attachment; filename="{safe_name}.{ext}"'}
    return StreamingResponse(BytesIO(data), media_type=ct, headers=headers)


@router.post("/vector-refine")
def refine_vector_stateless(body: VectorRefineStatelessRequest):
    """Stateless refine fallback when an artifact is no longer in local /tmp storage."""
    clean_input = sanitize_svg(body.svg)
    params = RefineParams(
        remove_speckles=body.remove_speckles,
        speckle_area_threshold=body.speckle_area_threshold,
        reduce_precision=body.reduce_precision,
        precision=body.precision,
        remove_duplicate_paths=body.remove_duplicate_paths,
    )
    refined, stats = refine_svg(clean_input, params)
    refined = sanitize_svg(refined)
    rep = validate_svg(refined)
    rep.metrics["render_check"] = render_sanity_check(refined)
    return {
        "svg": refined,
        "refine_stats": stats,
        "validation_status": rep.status,
        "metrics": rep.metrics,
        "validation_report": rep.as_dict(),
    }


# -------------------------------------------------------------------- platforms
@router.get("/platforms")
def get_platforms(db: Session = Depends(get_db)):
    rows = db.query(Platform).all()
    if rows:
        return [{"id": p.id, "slug": p.slug, "name": p.name,
                 "marketplace_type": p.marketplace_type, "enabled": p.enabled,
                 "accepts_vector_upload": p.accepts_vector_upload, "notes": p.notes}
                for p in rows]
    return list_platform_meta()


@router.get("/platforms/{slug}/rules")
def get_platform_rules(slug: str):
    bundle = rules_for(slug)
    if not bundle:
        raise HTTPException(404, "Platform not found")
    return bundle


# --------------------------------------------------------------------- analysis
@router.post("/analysis-jobs")
def create_analysis(body: AnalysisJobCreate, db: Session = Depends(get_db),
                    user=Depends(deps.current_user)):
    slugs = body.platforms or [p["slug"] for p in list_platform_meta() if p["enabled"]]
    try:
        art = deps.owned_artifact(body.artifact_id, db, user)
        job = db.get(VectorJob, art.job_id)
        asset = db.get(Asset, job.asset_id) if job else None
        image_bytes = get_storage().get(asset.original_storage_key) if asset else b""
        report = run_analysis(db, art, slugs, image_bytes=image_bytes,
                              metadata_input=body.metadata, manual_answers=body.manual_answers,
                              export_px=body.export_px, persist=True)
        get_storage().put(f"reports/{art.id}.json", report_to_json(report).encode("utf-8"))
        return {"id": art.id, "status": "completed", "report": report}
    except HTTPException as exc:
        if exc.status_code != 404 or not body.svg_content:
            raise
        # Stateless fallback for ephemeral serverless containers: analyze directly from svg_content
        clean_svg = sanitize_svg(body.svg_content)
        vrep = validate_svg(clean_svg)
        vrep.metrics["render_check"] = render_sanity_check(clean_svg)
        synthetic_art = VectorArtifact(
            id=body.artifact_id,
            job_id="stateless",
            format="svg",
            storage_key="stateless",
            svg_metrics=vrep.metrics,
            validation_status=vrep.status,
            validation_report=vrep.as_dict(),
            version=1,
        )
        report = run_analysis(db, synthetic_art, slugs, image_bytes=b"",
                              metadata_input=body.metadata, manual_answers=body.manual_answers,
                              export_px=body.export_px, persist=False)
        if body.image_class:
            report["artwork_summary"]["image_class"] = body.image_class
        return {"id": body.artifact_id, "status": "completed", "report": report}


@router.get("/analysis-jobs/{artifact_id}")
def get_analysis(artifact_id: str, db: Session = Depends(get_db), user=Depends(deps.current_user)):
    deps.owned_artifact(artifact_id, db, user)
    try:
        data = get_storage().get(f"reports/{artifact_id}.json")
        return {"id": artifact_id, "status": "completed", "report": json.loads(data)}
    except Exception:
        return {"id": artifact_id, "status": "not_found"}


@router.get("/reports/{artifact_id}")
def get_report(artifact_id: str, format: str = "json",
               db: Session = Depends(get_db), user=Depends(deps.current_user)):
    deps.owned_artifact(artifact_id, db, user)
    try:
        report = json.loads(get_storage().get(f"reports/{artifact_id}.json"))
    except Exception:
        raise HTTPException(404, "Report not found. Run analysis first.")
    if format == "html":
        return Response(content=report_to_html(report), media_type="text/html")
    return report


@router.post("/reports/render-html")
def render_report_html_stateless(report: dict):
    """Stateless HTML report rendering from an in-memory report JSON object."""
    return Response(content=report_to_html(report), media_type="text/html")


# ---------------------------------------------------------------------- outcomes
@router.post("/submission-outcomes")
def record_submission(body: SubmissionOutcomeCreate, db: Session = Depends(get_db),
                      user=Depends(deps.current_user)):
    art = deps.owned_artifact(body.artifact_id, db, user)
    if body.outcome not in {"approved", "rejected", "pending"}:
        return _err("invalid_outcome", "outcome must be approved|rejected|pending", 422)
    so = SubmissionOutcome(user_id=user.id, artifact_id=art.id, platform_id=body.platform_id,
                           outcome=body.outcome, reason=body.reason,
                           asset_category=body.asset_category, submitted_at=body.submitted_at,
                           notes=body.notes, engine_version=ENGINE_VERSION)
    db.add(so); db.commit(); db.refresh(so)
    return {"id": so.id, "outcome": so.outcome}


@router.post("/performance-outcomes")
def record_performance(body: PerformanceOutcomeCreate, db: Session = Depends(get_db),
                       user=Depends(deps.current_user)):
    so = db.get(SubmissionOutcome, body.submission_id)
    if not so or so.user_id != user.id:
        raise HTTPException(404, "Submission not found")
    po = PerformanceOutcome(submission_id=so.id, downloads=body.downloads, sales=body.sales,
                            revenue=body.revenue, currency=body.currency,
                            measured_period=body.measured_period)
    db.add(po); db.commit(); db.refresh(po)
    return {"id": po.id}


@router.get("/submission-history")
def submission_history(db: Session = Depends(get_db), user=Depends(deps.current_user)):
    rows = db.query(SubmissionOutcome).filter(SubmissionOutcome.user_id == user.id)\
        .order_by(SubmissionOutcome.created_at.desc()).all()
    return [{"id": s.id, "artifact_id": s.artifact_id, "platform_id": s.platform_id,
             "outcome": s.outcome, "reason": s.reason, "submitted_at": s.submitted_at,
             "notes": s.notes} for s in rows]


@router.get("/market/connectors")
def market_connectors():
    return connector_status()
