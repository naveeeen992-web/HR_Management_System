"""Module 4 Router: Internships ATS, Cohorts, Standups, Mentor Reviews & Public QR Verification."""

from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.core.security import hash_password
from app.domains.iam_audit.models import User
from app.domains.internships.models import (
    Applicant,
    Certificate,
    Cohort,
    Intern,
    InternStandup,
    MentorReview,
)
from app.workers.tasks import generate_certificate_qr

router = APIRouter(prefix="/internships", tags=["Module 4: Internships"])
public_verify_router = APIRouter(tags=["Public Verification"])


class StandupIn(BaseModel):
    summary: str


class ApplicantStageIn(BaseModel):
    stage: str


@router.get("/cohorts")
async def list_cohorts(
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List internship cohorts."""
    return (await db.scalars(select(Cohort))).all()


@router.get("/applicants")
async def list_applicants(
    _: Annotated[User, Depends(require_module_access(4, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List ATS Kanban applicants."""
    return (await db.scalars(select(Applicant))).all()


@router.patch("/applicants/{applicant_id}/stage")
async def move_applicant(
    applicant_id: str,
    body: ApplicantStageIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Advance an applicant in the ATS pipeline."""
    app_rec = await db.scalar(select(Applicant).where(Applicant.id == applicant_id))
    if not app_rec:
        raise HTTPException(status_code=404, detail="Applicant not found")
    old_stage = app_rec.stage
    app_rec.stage = body.stage
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Move ATS stage",
        entity_type="Applicant",
        entity_id=app_rec.id,
        old_values={"stage": old_stage},
        new_values={"stage": body.stage},
        request=request,
    )
    await db.commit()
    return app_rec


@router.get("/roster")
async def list_interns(
    user: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List intern roster; Self-only interns see only their own profile."""
    level = await get_role_access_level(db, user.role_name, 4)
    stmt = select(Intern)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(Intern.full_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.get("/standups")
async def list_standups(
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List EOD standups."""
    return (await db.scalars(select(InternStandup))).all()


@router.post("/standups", status_code=status.HTTP_201_CREATED)
async def submit_standup(
    body: StandupIn,
    user: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit a daily EOD standup log."""
    entry = InternStandup(intern_name=user.full_name, summary=body.summary)
    db.add(entry)
    await db.commit()
    return entry


@router.get("/reviews")
async def list_reviews(
    user: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List mentor rubric reviews."""
    level = await get_role_access_level(db, user.role_name, 4)
    stmt = select(MentorReview)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(MentorReview.intern_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.get("/certificates")
async def list_certificates(
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List internship certificate generation queue."""
    return (await db.scalars(select(Certificate))).all()


class ApplicantCreateIn(BaseModel):
    full_name: str
    college_track: str
    cohort_code: str = "W26"


class ConvertApplicantIn(BaseModel):
    track: str = "Full-Stack"
    mentor_name: str = "Karthik R"
    duration_label: str = "3 mo"
    monthly_stipend: Decimal = Field(ge=0, default=Decimal("8000.00"))


@router.post("/applicants", status_code=status.HTTP_201_CREATED)
async def create_applicant(
    body: ApplicantCreateIn,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Add a campus applicant to the ATS pipeline."""
    app_rec = Applicant(**body.model_dump(), stage="Applied")
    db.add(app_rec)
    await db.commit()
    return app_rec


@router.post("/applicants/{applicant_id}/convert", status_code=status.HTTP_201_CREATED)
async def convert_applicant_to_intern(
    applicant_id: str,
    body: ConvertApplicantIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Convert an ATS applicant into an active Intern + Intern-role User account."""
    app_rec = await db.scalar(select(Applicant).where(Applicant.id == applicant_id))
    if not app_rec:
        raise HTTPException(status_code=404, detail="Applicant not found")

    app_rec.stage = "Joined"
    app_rec.badge = "Joined"

    slug = app_rec.full_name.lower().replace(" ", ".")
    email = f"{slug}.{uuid4().hex[:4]}@intern.nuvam.in"
    user = User(
        email=email,
        full_name=app_rec.full_name,
        password_hash=hash_password("NuvamIntern@2026"),
        role_name="Intern",
        status="Active",
    )
    db.add(user)
    await db.flush()

    intern = Intern(
        user_id=user.id,
        full_name=app_rec.full_name,
        track=body.track,
        mentor_name=body.mentor_name,
        duration_label=body.duration_label,
        monthly_stipend=body.monthly_stipend,
        status="Active",
    )
    db.add(intern)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Convert applicant to intern",
        entity_type="Intern",
        entity_id=app_rec.full_name,
        new_values={"email": email, "track": body.track},
        request=request,
    )
    await db.commit()
    return {"intern": intern, "user_email": email}


@router.post("/certificates/{cert_id}/issue")
async def issue_certificate(
    cert_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Issue a tamper-evident certificate and render its QR verification payload."""
    cert = await db.scalar(select(Certificate).where(Certificate.id == cert_id))
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found")
    cert.status = "Issued"
    qr_meta = generate_certificate_qr(cert.cert_verification_code)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Issue certificate",
        entity_type="Certificate",
        entity_id=cert.cert_verification_code,
        new_values={"status": "Issued"},
        request=request,
    )
    await db.commit()
    return {"certificate": cert, "qr": qr_meta}


@public_verify_router.get("/verify/{cert_code}")
async def verify_certificate_public(
    cert_code: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Public tamper-evident QR verification endpoint (`nuvam.in/verify/<cert_id>`)."""
    cert = await db.scalar(
        select(Certificate).where(Certificate.cert_verification_code == cert_code)
    )
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate ID not found")
    return {
        "valid": True,
        "cert_id": cert.cert_verification_code,
        "intern_name": cert.intern_name,
        "track": cert.track,
        "cert_type": cert.cert_type,
        "status": cert.status,
        "issuer": "Nuvam Infotech Private Limited",
    }

