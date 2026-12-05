"""Shared API dependencies: tenant resolution and ownership enforcement.

NOTE (spec §14): This MVP uses a lightweight identity via the `X-User-Email`
header (defaulting to a demo user) so that ownership checks are real and every
read is scoped to the owner. Production must replace this with proper
authentication (OAuth/JWT/session) — see docs/operations/runbook.md. The
ownership-enforcement helpers below do not change when auth is swapped in.
"""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, Project, User, VectorArtifact, VectorJob

DEFAULT_USER_EMAIL = "demo@vmip.local"


def current_user(
    db: Session = Depends(get_db),
    x_user_email: str | None = Header(default=None),
) -> User:
    email = (x_user_email or DEFAULT_USER_EMAIL).strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(email=email, display_name=email.split("@")[0])
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def owned_project(project_id: str, db: Session, user: User) -> Project:
    p = db.get(Project, project_id)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, detail="Project not found")
    return p


def owned_asset(asset_id: str, db: Session, user: User) -> Asset:
    a = db.get(Asset, asset_id)
    if a is None:
        raise HTTPException(404, detail="Asset not found")
    proj = db.get(Project, a.project_id)
    if proj is None or proj.user_id != user.id:
        raise HTTPException(404, detail="Asset not found")
    return a


def owned_artifact(artifact_id: str, db: Session, user: User) -> VectorArtifact:
    art = db.get(VectorArtifact, artifact_id)
    if art is None:
        raise HTTPException(404, detail="Artifact not found")
    job = db.get(VectorJob, art.job_id)
    asset = db.get(Asset, job.asset_id) if job else None
    proj = db.get(Project, asset.project_id) if asset else None
    if proj is None or proj.user_id != user.id:
        raise HTTPException(404, detail="Artifact not found")
    return art
