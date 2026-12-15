"""Module 7 Router: Grants, Knowledge Partners/KYC, Tranche Gate, Statutory Filings & Encrypted Legal Vault."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.integrations import generate_presigned_object_url
from app.core.rbac import require_module_access
from app.domains.compliance.models import (
    ComplianceObligation,
    Grant,
    GrantTranche,
    KnowledgePartner,
    LegalDocument,
    VaultFile,
)
from app.domains.compliance.schemas import (
    GrantCreateIn,
    ObligationUpdateIn,
    PartnerCreateIn,
    PartnerKycVerifyIn,
    TrancheArtifactsIn,
    TrancheDispatchIn,
    VaultFileUploadIn,
    VaultShareRequestIn,
)
from app.domains.compliance.service import (
    create_watermarked_vault_token,
    extract_watermarked_bytes,
    store_encrypted_vault_file,
    validate_and_mask_partner_bank,
    validate_tranche_artifact_gate,
    verify_watermarked_vault_token,
)
from app.domains.iam_audit.models import User

router = APIRouter(prefix="/compliance", tags=["Module 7: Grants & Compliance"])


@router.get("/grants")
async def list_grants(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List active government grants & vouchers."""
    return (await db.scalars(select(Grant))).all()


@router.post("/grants", status_code=status.HTTP_201_CREATED)
async def create_grant(
    body: GrantCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Register a new government R&D grant scheme and initial tranche scaffold."""
    if body.knowledge_partner_id:
        kp = await db.scalar(select(KnowledgePartner).where(KnowledgePartner.id == body.knowledge_partner_id))
        if not kp:
            raise HTTPException(status_code=404, detail="Referenced Knowledge Partner not found")

    grant = Grant(**body.model_dump())
    db.add(grant)
    await db.flush()
    db.add(
        GrantTranche(
            grant_name=grant.name,
            tranche_label=f"{grant.scheme_code} Tranche 1 · UC + SoE",
            progress_pct=0,
            tracking_id="—",
            status="Upcoming",
        )
    )
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Create grant scheme",
        entity_type="Grant",
        entity_id=grant.name,
        new_values={"sanctioned_amount": str(grant.sanctioned_amount), "scheme_code": grant.scheme_code},
        request=request,
    )
    await db.commit()
    return grant


@router.get("/tranches")
async def list_tranches(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List grant tranche & dispatch milestones."""
    return (await db.scalars(select(GrantTranche))).all()


@router.patch("/tranches/{tranche_id}/artifacts")
async def update_tranche_artifacts(
    tranche_id: str,
    body: TrancheArtifactsIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Upload/mark Utilization Certificate, SoE, and CA Audit Report artifact flags on a GrantTranche."""
    tranche = await db.scalar(select(GrantTranche).where(GrantTranche.id == tranche_id))
    if not tranche:
        raise HTTPException(status_code=404, detail="Grant tranche not found")
    tranche.uc_uploaded = body.uc_uploaded
    tranche.soe_uploaded = body.soe_uploaded
    tranche.audit_report_uploaded = body.audit_report_uploaded
    done_cnt = sum([int(tranche.uc_uploaded), int(tranche.soe_uploaded), int(tranche.audit_report_uploaded)])
    tranche.progress_pct = max(tranche.progress_pct, round((done_cnt / 3) * 80))
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Update tranche artifacts",
        entity_type="GrantTranche",
        entity_id=tranche.tranche_label,
        new_values=body.model_dump(),
        request=request,
    )
    await db.commit()
    return tranche


@router.post("/tranches/{tranche_id}/dispatch")
async def record_tranche_dispatch(
    tranche_id: str,
    body: TrancheDispatchIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Enforce missing-artifact gate (UC, SoE, Audit Report) and record Speed Post tracking ID."""
    tranche = await db.scalar(select(GrantTranche).where(GrantTranche.id == tranche_id))
    if not tranche:
        raise HTTPException(status_code=404, detail="Grant tranche not found")

    if body.uc_uploaded is not None:
        tranche.uc_uploaded = body.uc_uploaded
    if body.soe_uploaded is not None:
        tranche.soe_uploaded = body.soe_uploaded
    if body.audit_report_uploaded is not None:
        tranche.audit_report_uploaded = body.audit_report_uploaded

    await validate_tranche_artifact_gate(db, tranche)

    tranche.tracking_id = body.tracking_id
    tranche.dispatched_label = body.dispatched_label
    tranche.status = body.status
    tranche.submitted_at = datetime.now(UTC)
    if tranche.status == "Done":
        tranche.progress_pct = 100
    else:
        tranche.progress_pct = max(tranche.progress_pct, 85)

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


@router.post("/tranches/{tranche_id}/submit")
async def submit_grant_tranche(
    tranche_id: str,
    body: TrancheDispatchIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Alias enforcing artifact gate and submitting grant tranche to sanctioning body."""
    return await record_tranche_dispatch(tranche_id, body, request, actor, db)


@router.get("/partners")
async def list_partners(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List academic/incubator MoU partners."""
    return (await db.scalars(select(KnowledgePartner))).all()


@router.post("/partners", status_code=status.HTTP_201_CREATED)
async def create_partner(
    body: PartnerCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Register a Knowledge Partner MoU with optional cancelled cheque & bank KYC verification."""
    masked, ifsc, cheque_key, verified = validate_and_mask_partner_bank(
        body.bank_account_number,
        body.ifsc_code,
        body.cancelled_cheque_uploaded,
        body.cancelled_cheque_ref,
    )
    kp = KnowledgePartner(
        partner_name=body.partner_name,
        partner_type=body.partner_type,
        contact_person=body.contact_person,
        validity=body.validity,
        bank_account_masked=masked,
        ifsc_code=ifsc,
        cancelled_cheque_key=cheque_key,
        cancelled_cheque_verified=verified,
        status="Active" if verified else "Pending",
    )
    db.add(kp)
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Register Knowledge Partner",
        entity_type="KnowledgePartner",
        entity_id=kp.partner_name,
        new_values={"ifsc": ifsc, "kyc_verified": verified},
        request=request,
    )
    await db.commit()
    return kp


@router.post("/partners/{partner_id}/verify-kyc")
async def verify_partner_bank_kyc(
    partner_id: str,
    body: PartnerKycVerifyIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Complete cancelled cheque & IFSC bank KYC verification for an existing Knowledge Partner."""
    kp = await db.scalar(select(KnowledgePartner).where(KnowledgePartner.id == partner_id))
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge Partner not found")
    masked, ifsc, cheque_key, verified = validate_and_mask_partner_bank(
        body.bank_account_number, body.ifsc_code, True, body.cancelled_cheque_ref
    )
    kp.bank_account_masked = masked
    kp.ifsc_code = ifsc
    kp.cancelled_cheque_key = cheque_key
    kp.cancelled_cheque_verified = verified
    kp.status = "Active"
    await record_audit(
        db,
        actor=actor,
        module="Compliance",
        action="Verify Partner Bank KYC",
        entity_type="KnowledgePartner",
        entity_id=kp.partner_name,
        new_values={"ifsc": ifsc, "bank_masked": masked},
        request=request,
    )
    await db.commit()
    return kp


@router.get("/obligations")
async def list_obligations(
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List ROC, GST, TDS, Advance Tax, and MSME statutory filing deadlines."""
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
    if body.srn_arn is not None:
        item.srn_arn = body.srn_arn.strip() or item.srn_arn
    if body.status in ("Filed", "Paid"):
        item.window_label = "Filed"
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


@router.get("/vault/download/{share_token}")
async def download_watermarked_vault_file(
    share_token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Verify temporary watermarked share link and stream decrypted watermarked document."""
    claims = verify_watermarked_vault_token(share_token)
    doc_id = claims["doc_id"]
    file_id = claims.get("file_id") or None
    if file_id:
        vf = await db.scalar(select(VaultFile).where(VaultFile.id == file_id, VaultFile.folder_id == doc_id))
    else:
        vf = await db.scalar(select(VaultFile).where(VaultFile.folder_id == doc_id))
    if not vf:
        raise HTTPException(status_code=404, detail="Encrypted vault file not found")

    data_bytes, content_type = extract_watermarked_bytes(
        vf,
        actor=str(claims.get("actor", "PeopleSync")),
        recipient=str(claims.get("recipient", "Authorized Recipient")),
    )
    return Response(
        content=data_bytes,
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="watermarked-{vf.filename}"',
            "X-PeopleSync-Watermark": f"Issued-To:{claims.get('recipient', 'Audit')}",
        },
    )


@router.get("/vault/{doc_id}/files")
async def list_vault_folder_files(
    doc_id: str,
    _: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List encrypted file objects stored inside a Legal Vault folder."""
    doc = await db.scalar(select(LegalDocument).where(LegalDocument.id == doc_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Vault folder not found")
    files = (await db.scalars(select(VaultFile).where(VaultFile.folder_id == doc_id))).all()
    return [
        {
            "id": f.id,
            "filename": f.filename,
            "content_type": f.content_type,
            "byte_size": f.byte_size,
            "s3_object_key": f.s3_object_key,
            "sha256_hash": f.sha256_hash,
            "uploaded_by": f.uploaded_by,
        }
        for f in files
    ]


@router.post("/vault/{doc_id}/upload", status_code=status.HTTP_201_CREATED)
async def upload_vault_document(
    doc_id: str,
    body: VaultFileUploadIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Encrypt & store a legal document in OCI/S3-backed Legal Vault."""
    doc = await db.scalar(select(LegalDocument).where(LegalDocument.id == doc_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Vault folder not found")
    return await store_encrypted_vault_file(
        db,
        doc=doc,
        filename=body.filename,
        content_base64=body.content_base64,
        content_type=body.content_type,
        actor=actor,
        request=request,
    )


@router.get("/vault/{doc_id}/presigned-url")
async def get_vault_presigned_url(
    doc_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    file_id: str | None = Query(default=None),
    recipient: str = Query(default="External CA / Auditor"),
):
    """Generate a time-limited watermarked pre-signed OCI/S3 + temporary share URL and audit access."""
    doc = await db.scalar(select(LegalDocument).where(LegalDocument.id == doc_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Vault folder not found")
    settings = get_settings()
    token, exp = create_watermarked_vault_token(
        doc_id=doc.id,
        file_id=file_id,
        actor_name=actor.full_name,
        recipient=recipient,
        expires_seconds=900,
    )
    await record_audit(
        db,
        actor=actor,
        module="Legal",
        action="Download",
        entity_type="LegalDocument",
        entity_id=doc.folder_name,
        new_values={"s3_prefix": doc.s3_key_prefix, "recipient": recipient, "file_id": file_id},
        request=request,
    )
    await db.commit()
    presigned = generate_presigned_object_url(f"{doc.s3_key_prefix}{doc.id}", expires_seconds=900)
    return {
        "folder": doc.folder_name,
        "presigned_url": presigned,
        "watermarked_download_path": f"/api/v1/compliance/vault/download/{token}",
        "expires_at": exp.isoformat(),
        "expires_in_seconds": 900,
    }


@router.post("/vault/{doc_id}/share-link")
async def create_vault_share_link(
    doc_id: str,
    body: VaultShareRequestIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(7, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Issue a watermarked temporary download link for a specific vault document."""
    doc = await db.scalar(select(LegalDocument).where(LegalDocument.id == doc_id))
    if not doc:
        raise HTTPException(status_code=404, detail="Vault folder not found")
    token, exp = create_watermarked_vault_token(
        doc_id=doc.id,
        file_id=body.file_id,
        actor_name=actor.full_name,
        recipient=body.recipient,
        expires_seconds=body.expires_seconds,
    )
    await record_audit(
        db,
        actor=actor,
        module="Legal",
        action="Issue watermarked share link",
        entity_type="LegalDocument",
        entity_id=doc.folder_name,
        new_values={"recipient": body.recipient, "expires_seconds": body.expires_seconds},
        request=request,
    )
    await db.commit()
    return {
        "folder": doc.folder_name,
        "watermarked_download_path": f"/api/v1/compliance/vault/download/{token}",
        "expires_at": exp.isoformat(),
        "expires_in_seconds": body.expires_seconds,
    }
