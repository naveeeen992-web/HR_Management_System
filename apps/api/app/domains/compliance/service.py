"""Module 7 Service: Partner Bank KYC Verification, GrantTranche Artifact Gate, & Encrypted Legal Vault."""

from __future__ import annotations

import base64
import hashlib
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.integrations import upload_to_object_storage
from app.core.security import _jose_jwt, _pyjwt, decrypt_kyc_value, encrypt_kyc_value
from app.domains.compliance.models import Grant, GrantTranche, KnowledgePartner, LegalDocument, VaultFile
from app.domains.iam_audit.models import User

IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


def validate_and_mask_partner_bank(
    bank_account_number: str,
    ifsc_code: str,
    cancelled_cheque_uploaded: bool,
    cancelled_cheque_ref: str,
) -> tuple[str, str, str, bool]:
    """Validate Indian IFSC code, mask bank account, and check cancelled cheque evidence."""
    cleaned_ifsc = (ifsc_code or "").strip().upper()
    digits = "".join(ch for ch in (bank_account_number or "") if ch.isalnum())
    has_bank_input = bool(cleaned_ifsc or digits or cancelled_cheque_uploaded or cancelled_cheque_ref.strip())
    if not has_bank_input:
        return "", "", "", False

    if not digits or len(digits) < 6:
        raise HTTPException(status_code=400, detail="Valid bank account number (>=6 chars) required for partner KYC")
    if not IFSC_REGEX.match(cleaned_ifsc):
        raise HTTPException(status_code=400, detail="Invalid Indian IFSC format (expected e.g. SBIN0004123)")
    if not (cancelled_cheque_uploaded and cancelled_cheque_ref.strip()):
        raise HTTPException(
            status_code=400,
            detail="Cancelled cheque leaf upload & reference required to verify Knowledge Partner bank KYC",
        )
    masked = f"{'X' * max(4, len(digits) - 4)}{digits[-4:]}"
    return masked, cleaned_ifsc, cancelled_cheque_ref.strip(), True


async def validate_tranche_artifact_gate(
    db: AsyncSession,
    tranche: GrantTranche,
    *,
    uc_override: bool | None = None,
    soe_override: bool | None = None,
    audit_override: bool | None = None,
) -> None:
    """Enforce missing-artifact gate (UC, SoE, Audit Report + Knowledge Partner KYC) before dispatch/submission."""
    uc = tranche.uc_uploaded if uc_override is None else uc_override
    soe = tranche.soe_uploaded if soe_override is None else soe_override
    aud = tranche.audit_report_uploaded if audit_override is None else audit_override

    missing: list[str] = []
    if not uc:
        missing.append("Utilization Certificate (UC)")
    if not soe:
        missing.append("Statement of Expenditure (SoE)")
    if not aud:
        missing.append("CA Audit Report")

    grant = await db.scalar(select(Grant).where(Grant.name == tranche.grant_name))
    if grant and grant.knowledge_partner_id:
        kp = await db.scalar(select(KnowledgePartner).where(KnowledgePartner.id == grant.knowledge_partner_id))
        if kp and not kp.cancelled_cheque_verified:
            missing.append(f"Partner Bank KYC / Cancelled Cheque ({kp.partner_name})")

    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Tranche submission blocked; missing mandatory artifacts: {', '.join(missing)}",
        )


def _upload_to_oci_s3_if_configured(object_key: str, raw_bytes: bytes, content_type: str) -> bool:
    """Delegate encrypted upload to shared OCI/S3 connector."""
    return upload_to_object_storage(object_key, raw_bytes, content_type)


async def store_encrypted_vault_file(
    db: AsyncSession,
    *,
    doc: LegalDocument,
    filename: str,
    content_base64: str,
    content_type: str,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Encrypt uploaded document at rest, store OCI/S3 metadata, and audit upload."""
    try:
        raw_bytes = base64.b64decode(content_base64, validate=False)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid base64 document payload") from exc

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded vault document cannot be empty")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename.strip())
    object_key = f"{doc.s3_key_prefix}{doc.id[:8]}/{sha256[:10]}_{safe_name}"

    oci_synced = _upload_to_oci_s3_if_configured(object_key, raw_bytes, content_type)
    # Always store encrypted payload backup at rest in encrypted_payload column
    encoded_b64 = base64.b64encode(raw_bytes).decode("ascii")
    encrypted_blob = encrypt_kyc_value(encoded_b64)

    vf = VaultFile(
        folder_id=doc.id,
        filename=safe_name,
        content_type=content_type or "application/octet-stream",
        byte_size=len(raw_bytes),
        s3_object_key=object_key,
        encrypted_payload=encrypted_blob,
        sha256_hash=sha256,
        uploaded_by=actor.full_name,
    )
    db.add(vf)
    doc.file_count = (doc.file_count or 0) + 1
    await record_audit(
        db,
        actor=actor,
        module="Legal",
        action="Upload encrypted document",
        entity_type="VaultFile",
        entity_id=f"{doc.folder_name}/{safe_name}",
        new_values={"s3_object_key": object_key, "sha256": sha256[:16], "oci_synced": oci_synced},
        request=request,
    )
    await db.commit()
    return {
        "id": vf.id,
        "folder_id": doc.id,
        "folder": doc.folder_name,
        "filename": vf.filename,
        "byte_size": vf.byte_size,
        "s3_object_key": vf.s3_object_key,
        "sha256_hash": vf.sha256_hash,
        "oci_synced": oci_synced,
        "uploaded_by": vf.uploaded_by,
    }


def create_watermarked_vault_token(
    *,
    doc_id: str,
    file_id: str | None,
    actor_name: str,
    recipient: str = "Internal Audit",
    expires_seconds: int = 900,
) -> tuple[str, datetime]:
    """Issue a signed short-lived watermarked temporary share token for a Legal Vault file."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(seconds=expires_seconds)
    payload = {
        "sub": f"vault:{doc_id}",
        "doc_id": doc_id,
        "file_id": file_id or "",
        "actor": actor_name,
        "recipient": recipient,
        "scope": "legal_vault_share",
        "aud": "peoplesync-vault",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if _pyjwt is not None:
        token = _pyjwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    else:
        token = _jose_jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, exp


def verify_watermarked_vault_token(token: str) -> dict[str, Any]:
    """Validate temporary watermarked Legal Vault share link."""
    settings = get_settings()
    try:
        if _pyjwt is not None:
            payload = _pyjwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                audience="peoplesync-vault",
            )
        else:
            payload = _jose_jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                audience="peoplesync-vault",
            )
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Expired or invalid Legal Vault share link") from exc

    if payload.get("scope") != "legal_vault_share":
        raise HTTPException(status_code=403, detail="Unauthorized vault token scope")
    return payload


def extract_watermarked_bytes(vf: VaultFile, actor: str, recipient: str) -> tuple[bytes, str]:
    """Decrypt vault payload and attach visible confidential watermark metadata."""
    dec_b64 = decrypt_kyc_value(vf.encrypted_payload)
    try:
        raw = base64.b64decode(dec_b64) if dec_b64 else b"Confidential PeopleSync Legal Vault Document"
    except Exception:
        raw = dec_b64.encode("utf-8") if dec_b64 else b"Confidential Legal Vault Document"

    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    watermark = (
        f"\n\n--- CONFIDENTIAL WATERMARK ---\n"
        f"Nuvam Infotech / PeopleSync Legal Vault | File: {vf.filename}\n"
        f"Issued By: {actor} | Recipient: {recipient} | Time: {stamp} | SHA256: {vf.sha256_hash[:16]}\n"
    ).encode("utf-8")

    if vf.content_type.startswith("text/") or vf.filename.lower().endswith((".txt", ".csv", ".md", ".json")):
        return raw + watermark, vf.content_type
    return raw, vf.content_type
