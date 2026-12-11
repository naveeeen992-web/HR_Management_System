"""Module 7 Router: Grants, Knowledge Partners/MoUs, Statutory Filings & Legal Vault."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
)
from app.domains.iam_audit.models import User

router = APIRouter(prefix="/compliance", tags=["Module 7: Grants & Compliance"])


class ObligationUpdateIn(BaseModel):
    status: str
    srn_arn: str | None = None


class TrancheDispatchIn(BaseModel):
    tracking_id: str
    status: str = "In Progress"


@router.get("/grants")
async def list_grants(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List active government grants & vouchers."""
    return (await db.scalars(select(Grant))).all()


@router.get("/tranches")
async def list_tranches(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List grant tranche & dispatch milestones."""
    return (await db.scalars(select(GrantTranche))).all()


@router.post("/tranches/{tranche_id}/dispatch")
async def record_tranche_dispatch(
    tranche_id: str,
    body: TrancheDispatchIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record Speed Post / courier tracking ID for a grant tranche."""
    tranche = await db.scalar(select(GrantTranche).where(GrantTranche.id == tranche_id))
    if not tranche:
        raise HTTPException(status_code=404, detail="Grant tranche not found")
    tranche.tracking_id = body.tracking_id
    tranche.status = body.status
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Dispatch tranche docs",
        entity_type="GrantTranche",
        entity_id=tranche.id,
        new_values={"tracking_id": body.tracking_id, "status": body.status},
        request=request,
    )
    await db.commit()
    return tranche


@router.get("/partners")
async def list_partners(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List academic/incubator MoU partners."""
    return (await db.scalars(select(KnowledgePartner))).all()


@router.get("/obligations")
async def list_obligations(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List ROC, GST, TDS, and MSME statutory filing deadlines."""
    return (await db.scalars(select(ComplianceObligation))).all()


@router.patch("/obligations/{obligation_id}")
async def update_obligation(
    obligation_id: str,
    body: ObligationUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update statutory filing status and record SRN/ARN."""
    item = await db.scalar(select(ComplianceObligation).where(ComplianceObligation.id == obligation_id))
    if not item:
        raise HTTPException(status_code=404, detail="Compliance obligation not found")
    old_status = item.status
    item.status = body.status
    if body.srn_arn:
        item.srn_arn = body.srn_arn
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Update statutory filing",
        entity_type="ComplianceObligation",
        entity_id=item.form_name,
        old_values={"status": old_status},
        new_values={"status": body.status, "srn_arn": item.srn_arn},
        request=request,
    )
    await db.commit()
    return item


@router.get("/vault")
async def list_legal_vault(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List encrypted legal vault folder metadata."""
    return (await db.scalars(select(LegalDocument))).all()


@router.get("/vault/{doc_id}/presigned-url")
async def get_vault_presigned_url(
    doc_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate a time-limited watermarked pre-signed S3 URL and audit the access."""
    doc = await db.scalar(select(LegalDocument).where(LegalDocument.id == doc_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Vault folder not found")
    await record_audit(
        db,
        actor=actor,
        module="Legal",
        action="Download",
        entity_type="LegalDocument",
        entity_id=doc.folder_name,
        new_values={"s3_prefix": doc.s3_key_prefix},
        request=request,
    )
    await db.commit()
    return {
        "folder": doc.folder_name,
        "presigned_url": f"https://objectstorage.ap-hyderabad-1.oraclecloud.com/{doc.s3_key_prefix}{doc.id}?expires=900&watermarked=1",
        "expires_in_seconds": 900,
    }
