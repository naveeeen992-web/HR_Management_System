"""Module 4 Router: Internships ATS, Scorecards, Onboarding/E-Sign, Reviews, Alerts & Public QR Verification."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import desc, select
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
    InterviewScorecard,
    MentorReview,
)
from app.domains.internships.schemas import (
    ApplicantCreateIn,
    ApplicantStageIn,
    ConvertApplicantIn,
    InternEsignIn,
    InternOnboardingIn,
    MentorReviewCreateIn,
    ScorecardCreateIn,
    StandupIn,
)
from app.domains.internships.service import (
    activate_intern_profile,
    build_offer_nda_pdf,
    build_performance_report_pdf,
    create_mentor_review,
    execute_internship_alerts,
)
from app.domains.projects.models import Task
from app.workers.tasks import generate_certificate_qr

router = APIRouter(prefix="/internships", tags=["Module 4: Internships"])
public_verify_router = APIRouter(tags=["Public Verification"])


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


@router.get("/applicants/{applicant_id}/scorecards")
async def list_applicant_scorecards(
    applicant_id: str,
    _: Annotated[User, Depends(require_module_access(4, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List structured interview evaluation scorecards for an applicant."""
    return (
        await db.scalars(
            select(InterviewScorecard)
            .where(InterviewScorecard.applicant_id == applicant_id)
            .order_by(desc(InterviewScorecard.created_at))
        )
    ).all()


@router.post("/applicants/{applicant_id}/scorecards", status_code=status.HTTP_201_CREATED)
async def submit_applicant_scorecard(
    applicant_id: str,
    body: ScorecardCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit a standardized interview scorecard for an ATS candidate."""
    app_rec = await db.scalar(select(Applicant).where(Applicant.id == applicant_id))
    if not app_rec:
        raise HTTPException(status_code=404, detail="Applicant not found")

    sc = InterviewScorecard(
        applicant_id=applicant_id,
        interviewer_name=actor.full_name,
        **body.model_dump(),
    )
    db.add(sc)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Submit interview scorecard",
        entity_type="InterviewScorecard",
        entity_id=app_rec.full_name,
        new_values={"recommendation": body.recommendation, "tech": body.technical_score},
        request=request,
    )
    await db.commit()
    await db.refresh(sc)
    return sc


@router.post("/applicants/{applicant_id}/convert", status_code=status.HTTP_201_CREATED)
async def convert_applicant_to_intern(
    applicant_id: str,
    body: ConvertApplicantIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Convert an ATS applicant into an Intern + User account (Active only when GitHub/NOC/Offer/NDA ready)."""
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

    all_docs_ready = (
        bool(body.github_handle.strip())
        and body.noc_uploaded
        and body.offer_letter_signed
        and body.nda_signed
    )
    intern = Intern(
        user_id=user.id,
        full_name=app_rec.full_name,
        track=body.track,
        mentor_name=body.mentor_name,
        duration_label=body.duration_label,
        monthly_stipend=body.monthly_stipend,
        github_handle=body.github_handle.strip(),
        noc_uploaded=body.noc_uploaded,
        offer_letter_signed=body.offer_letter_signed,
        nda_signed=body.nda_signed,
        signed_at=datetime.now(UTC) if (body.offer_letter_signed and body.nda_signed) else None,
        status="Active" if all_docs_ready else "Pending Docs",
    )
    db.add(intern)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Convert applicant to intern",
        entity_type="Intern",
        entity_id=app_rec.full_name,
        new_values={"email": email, "track": body.track, "status": intern.status},
        request=request,
    )
    await db.commit()
    return {"intern": intern, "user_email": email}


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


@router.post("/roster/{intern_id}/onboarding")
async def update_intern_onboarding(
    intern_id: str,
    body: InternOnboardingIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record intern GitHub handle and College NOC document upload."""
    intern = await db.scalar(select(Intern).where(Intern.id == intern_id))
    if not intern:
        raise HTTPException(status_code=404, detail="Intern record not found")
    intern.github_handle = body.github_handle.strip()
    intern.noc_uploaded = body.noc_uploaded
    intern.noc_document_key = body.noc_document_key or f"noc/{intern.id[:8]}.pdf"
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Update intern onboarding docs",
        entity_type="Intern",
        entity_id=intern.full_name,
        new_values={"github_handle": intern.github_handle, "noc_uploaded": intern.noc_uploaded},
        request=request,
    )
    await db.commit()
    return intern


@router.post("/roster/{intern_id}/esign")
async def esign_intern_documents(
    intern_id: str,
    body: InternEsignIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record digital e-sign confirmation for Offer Letter and NDA."""
    intern = await db.scalar(select(Intern).where(Intern.id == intern_id))
    if not intern:
        raise HTTPException(status_code=404, detail="Intern record not found")
    intern.offer_letter_signed = body.offer_letter_signed
    intern.nda_signed = body.nda_signed
    intern.signed_at = datetime.now(UTC)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="E-Sign Offer & NDA",
        entity_type="Intern",
        entity_id=intern.full_name,
        new_values={"offer_letter_signed": intern.offer_letter_signed, "nda_signed": intern.nda_signed},
        request=request,
    )
    await db.commit()
    return intern


@router.post("/roster/{intern_id}/activate")
async def activate_intern(
    intern_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Activate an intern after verifying GitHub handle, NOC upload, and Offer/NDA e-sign."""
    return await activate_intern_profile(db, intern_id=intern_id, actor=actor, request=request)


@router.get("/roster/{intern_id}/offer-nda-pdf")
async def download_offer_nda_pdf(
    intern_id: str,
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate and return branded PeopleSync Offer Letter & NDA PDF document."""
    intern = await db.scalar(select(Intern).where(Intern.id == intern_id))
    if not intern:
        raise HTTPException(status_code=404, detail="Intern record not found")
    pdf_bytes = build_offer_nda_pdf(intern)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="offer-nda-{intern.id[:8]}.pdf"'},
    )


@router.get("/roster/{intern_id}/performance-report")
async def download_performance_report_pdf(
    intern_id: str,
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Compile and export official Internship Performance Report PDF for colleges."""
    intern = await db.scalar(select(Intern).where(Intern.id == intern_id))
    if not intern:
        raise HTTPException(status_code=404, detail="Intern record not found")
    reviews = (
        await db.scalars(select(MentorReview).where(MentorReview.intern_name == intern.full_name))
    ).all()
    standups = (
        await db.scalars(select(InternStandup).where(InternStandup.intern_name == intern.full_name))
    ).all()
    tasks = (
        await db.scalars(select(Task).where(Task.assignee_name == intern.full_name))
    ).all()
    pdf_bytes = build_performance_report_pdf(intern, reviews, len(standups), tasks)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="performance-report-{intern.id[:8]}.pdf"'},
    )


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


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
async def submit_mentor_review(
    body: MentorReviewCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit a bi-weekly 1-5 mentor rubric evaluation and compute PPO conversion eligibility."""
    return await create_mentor_review(db, body=body, actor=actor, request=request)


@router.get("/certificates")
async def list_certificates(
    _: Annotated[User, Depends(require_module_access(4, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List internship certificate generation queue."""
    return (await db.scalars(select(Certificate))).all()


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


@router.post("/alerts/sweep")
async def sweep_internship_alerts(
    _: Annotated[User, Depends(require_module_access(4, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Trigger >2 missed standup & 14-day pre-completion alert sweep."""
    return await execute_internship_alerts(db)


@public_verify_router.get("/verify/{cert_code}")
async def verify_certificate_public(
    cert_code: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Public tamper-evident QR verification endpoint (`peoplesync.in/verify/<cert_id>`)."""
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
        "issued_at": cert.issued_at.isoformat() if cert.issued_at else None,
        "issuer": "Nuvam Infotech Private Limited",
    }
