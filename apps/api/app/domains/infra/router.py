"""Module 8 Router: Hardware Custody, GPU Nodes, Cloud Spend, Domains/SSL, Secrets & Incidents."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.domains.iam_audit.models import User
from app.domains.infra.models import (
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SecretMetadata,
    ServerGpuNode,
)

router = APIRouter(prefix="/infra", tags=["Module 8: IT & DevOps"])


@router.get("/hardware")
async def list_hardware(
    user: Annotated[User, Depends(require_module_access(8, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List hardware assets; Self-only interns see only their assigned device."""
    level = await get_role_access_level(db, user.role_name, 8)
    stmt = select(HardwareAsset)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(HardwareAsset.holder_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/hardware/{asset_id}/return")
async def mark_hardware_returned(
    asset_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Mark a company hardware asset returned to IT custody (unblocks HRMS offboarding)."""
    asset = await db.scalar(select(HardwareAsset).where(HardwareAsset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail="Hardware asset not found")
    old_holder = asset.holder_name
    asset.holder_name = "IT Custody"
    asset.status = "Returned"
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Hardware returned",
        entity_type="HardwareAsset",
        entity_id=asset.asset_name,
        old_values={"holder": old_holder},
        new_values={"holder": "IT Custody", "status": "Returned"},
        request=request,
    )
    await db.commit()
    return asset


@router.post("/secrets/{secret_id}/rotate")
async def rotate_secret_metadata(
    secret_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record zero-plaintext secret rotation timestamp."""
    secret = await db.scalar(select(SecretMetadata).where(SecretMetadata.id == secret_id))
    if not secret:
        raise HTTPException(status_code=404, detail="Secret key not found")
    secret.last_rotated = "0 days"
    secret.status = "Active"
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Rotate secret metadata",
        entity_type="SecretMetadata",
        entity_id=secret.key_name,
        new_values={"last_rotated": "0 days"},
        request=request,
    )
    await db.commit()
    return secret


@router.get("/nodes")
async def list_nodes(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List local GPU nodes and workstations."""
    return (await db.scalars(select(ServerGpuNode))).all()


@router.get("/cloud")
async def list_cloud_resources(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List cloud & hosting resources with monthly INR spend."""
    return (await db.scalars(select(CloudResource))).all()


@router.get("/domains")
async def list_domains_ssl(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List domain, SSL, and SaaS license expiry countdowns."""
    return (await db.scalars(select(DomainSslLicense))).all()


@router.get("/secrets")
async def list_secrets_metadata(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return zero-plaintext encrypted secret metadata index."""
    return (await db.scalars(select(SecretMetadata))).all()


@router.get("/incidents")
async def list_incidents(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List service uptime post-mortems."""
    return (await db.scalars(select(Incident))).all()

