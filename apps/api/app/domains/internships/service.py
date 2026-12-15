"""Module 4 Service: Pure-Python PDF generation, onboarding activation gate, reviews, and alert sweeps."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.ws import event_hub
from app.domains.iam_audit.models import NotificationItem, User
from app.domains.internships.models import (
    Cohort,
    Intern,
    InternStandup,
    MentorReview,
)
from app.domains.internships.schemas import MentorReviewCreateIn
from app.domains.projects.models import Task


def _escape_pdf_text(val: str) -> str:
    ascii_safe = val.encode("latin-1", "replace").decode("latin-1")
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_simple_pdf(title: str, lines: list[str]) -> bytes:
    """Build a valid single-page PDF 1.4 binary document using standard Helvetica font."""
    stream_cmds = [
        "BT",
        "/F1 15 Tf",
        "48 770 Td",
        f"({_escape_pdf_text(title)}) Tj",
        "/F1 10 Tf",
        "0 -24 Td",
    ]
    for line in lines[:42]:
        stream_cmds.append(f"({_escape_pdf_text(line)}) Tj")
        stream_cmds.append("0 -16 Td")
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream\nendobj\n",
    ]

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.extend(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(buf)


def build_offer_nda_pdf(intern: Intern) -> bytes:
    """Render official PeopleSync Internship Offer Letter & NDA Pack PDF."""
    stipend_str = f"INR {intern.monthly_stipend}/mo" if intern.monthly_stipend > 0 else "Unpaid / Academic Credit"
    lines = [
        "Organization: PeopleSync / Nuvam Infotech Private Limited (Coimbatore, TN)",
        f"Candidate: {intern.full_name}",
        f"Track: {intern.track} | Mentor: {intern.mentor_name}",
        f"Duration: {intern.duration_label} | Stipend: {stipend_str}",
        "",
        "PART A: INTERNSHIP OFFER TERMS",
        "1. You will contribute to live sprint tickets tracked in PeopleSync Projects.",
        "2. Mandatory daily EOD standups and bi-weekly competency evaluations apply.",
        f"3. Offer E-Sign Status: {'SIGNED' if intern.offer_letter_signed else 'PENDING E-SIGN'}",
        "",
        "PART B: MUTUAL NDA & IP ASSIGNMENT",
        "1. All source code, models, and client artifacts remain proprietary to Nuvam Infotech.",
        "2. Confidentiality obligations survive completion of the internship cohort.",
        f"3. NDA E-Sign Status: {'SIGNED' if intern.nda_signed else 'PENDING E-SIGN'}",
        f"4. GitHub Handle: {intern.github_handle or 'Not linked'} | College NOC: {'Verified' if intern.noc_uploaded else 'Pending'}",
    ]
    return build_simple_pdf(f"PeopleSync Offer Letter & NDA · {intern.full_name}", lines)


def build_performance_report_pdf(
    intern: Intern,
    reviews: list[MentorReview],
    standup_count: int,
    assigned_tasks: list[Task],
) -> bytes:
    """Render official college-ready Internship Performance Report PDF."""
    latest = reviews[-1] if reviews else None
    lines = [
        "Issuer: PeopleSync / Nuvam Infotech Private Limited",
        f"Intern Name: {intern.full_name} | Track: {intern.track}",
        f"Mentor: {intern.mentor_name} | Duration: {intern.duration_label} | Status: {intern.status}",
        f"GitHub Handle: {intern.github_handle or 'N/A'} | College NOC: {'Verified' if intern.noc_uploaded else 'Pending'}",
        "",
        "DELIVERY & ATTENDANCE SUMMARY",
        f"- Daily EOD Standups Submitted: {standup_count}",
        f"- Assigned Sprint Tickets: {len(assigned_tasks)} ({sum(1 for t in assigned_tasks if t.stage == 'Done')} completed)",
        "",
        "BI-WEEKLY COMPETENCY RUBRIC (1-5 SCALE)",
    ]
    if latest:
        lines.extend(
            [
                f"- Code Quality: {latest.code_quality} / 5",
                f"- Punctuality: {latest.punctuality} / 5",
                f"- Problem Solving: {latest.problem_solving} / 5",
                f"- Ownership: {latest.ownership} / 5",
                f"- PPO Eligibility Score: {latest.ppo_score_pct}% ({latest.eligibility})",
                f"- Mentor Remarks: {latest.notes or 'Strong consistent contribution.'}",
            ]
        )
    else:
        lines.append("- No mentor rubric review recorded yet.")
    return build_simple_pdf(f"Internship Performance Report · {intern.full_name}", lines)


async def activate_intern_profile(
    db: AsyncSession,
    *,
    intern_id: str,
    actor: User,
    request: Request | None = None,
) -> Intern:
    """Verify GitHub handle, NOC upload, Offer e-sign, and NDA e-sign before activating an intern."""
    intern = await db.scalar(select(Intern).where(Intern.id == intern_id))
    if not intern:
        raise HTTPException(status_code=404, detail="Intern record not found")

    missing: list[str] = []
    if not (intern.github_handle or "").strip():
        missing.append("GitHub handle required")
    if not intern.noc_uploaded:
        missing.append("College NOC upload required")
    if not intern.offer_letter_signed:
        missing.append("Offer Letter e-sign required")
    if not intern.nda_signed:
        missing.append("NDA e-sign required")

    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot activate intern; missing prerequisites: {', '.join(missing)}",
        )

    old_status = intern.status
    intern.status = "Active"
    db.add(
        NotificationItem(
            title=f"IT Repo Access Ticket: provision {intern.github_handle} for {intern.full_name} ({intern.track})",
            category="IT",
            module_id=8,
            tab_index=0,
            is_read=False,
        )
    )
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Activate intern",
        entity_type="Intern",
        entity_id=intern.full_name,
        old_values={"status": old_status},
        new_values={"status": "Active", "github_handle": intern.github_handle, "noc_uploaded": True},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("internships.activated", {"intern_id": intern.id, "full_name": intern.full_name})
    return intern


async def create_mentor_review(
    db: AsyncSession,
    *,
    body: MentorReviewCreateIn,
    actor: User,
    request: Request | None = None,
) -> MentorReview:
    """Save a 1-5 competency rubric evaluation and compute PPO conversion eligibility."""
    avg_score = (body.code_quality + body.punctuality + body.problem_solving + body.ownership) / 20.0
    ppo_pct = round(avg_score * 100)
    eligibility = "PPO Ready" if ppo_pct >= 85 else "Review" if ppo_pct >= 70 else "Needs Support"

    review = MentorReview(
        intern_name=body.intern_name,
        mentor_name=actor.full_name,
        code_quality=body.code_quality,
        punctuality=body.punctuality,
        problem_solving=body.problem_solving,
        ownership=body.ownership,
        ppo_score_pct=ppo_pct,
        eligibility=eligibility,
        notes=body.notes.strip(),
    )
    db.add(review)
    await record_audit(
        db,
        actor=actor,
        module="Internships",
        action="Submit mentor review",
        entity_type="MentorReview",
        entity_id=body.intern_name,
        new_values={"ppo_score_pct": ppo_pct, "eligibility": eligibility},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("internships.review_submitted", {"intern_name": body.intern_name, "ppo_score_pct": ppo_pct})
    return review


async def execute_internship_alerts(db: AsyncSession) -> dict[str, Any]:
    """Scan active interns for >2 missed standups (trailing 5 days) & 14-day pre-completion alerts."""
    now = datetime.now(UTC)
    today = now.date()
    cutoff = (now - timedelta(days=5)).replace(tzinfo=None)

    interns = (await db.scalars(select(Intern).where(Intern.status == "Active"))).all()
    standups = (await db.scalars(select(InternStandup))).all()
    cohorts = (await db.scalars(select(Cohort))).all()

    recent_standups_by_intern: dict[str, int] = {}
    for st in standups:
        sub_naive = st.submitted_at.astimezone(UTC).replace(tzinfo=None) if st.submitted_at and st.submitted_at.tzinfo else (st.submitted_at or now.replace(tzinfo=None))
        if sub_naive >= cutoff:
            recent_standups_by_intern[st.intern_name] = recent_standups_by_intern.get(st.intern_name, 0) + 1

    existing_titles = {
        n.title
        for n in (
            await db.scalars(select(NotificationItem).where(NotificationItem.category == "Internships"))
        ).all()
    }

    queued: list[str] = []
    missed_alerts = 0
    completion_alerts = 0

    for intern in interns:
        submitted = recent_standups_by_intern.get(intern.full_name, 0)
        missed = max(0, 5 - submitted)
        if missed > 2:
            title = f"Standup alert: {intern.full_name} missed {missed} of 5 recent standups"
            if title not in existing_titles:
                db.add(
                    NotificationItem(
                        title=title,
                        category="Internships",
                        module_id=4,
                        tab_index=3,
                        is_read=False,
                    )
                )
                existing_titles.add(title)
                queued.append(title)
                missed_alerts += 1

        if intern.end_date is not None:
            days_left = (intern.end_date - today).days
            if 0 <= days_left <= 14:
                title = f"14-day pre-completion: {intern.full_name} ({intern.track}) ends in {days_left} days — prep review & cert"
                if title not in existing_titles:
                    db.add(
                        NotificationItem(
                            title=title,
                            category="Internships",
                            module_id=4,
                            tab_index=5,
                            is_read=False,
                        )
                    )
                    existing_titles.add(title)
                    queued.append(title)
                    completion_alerts += 1

    for cohort in cohorts:
        if cohort.status == "Active" and cohort.end_date is not None:
            days_left = (cohort.end_date - today).days
            if 0 <= days_left <= 14:
                title = f"Cohort {cohort.code} completes in {days_left} days — initiate final reviews"
                if title not in existing_titles:
                    db.add(
                        NotificationItem(
                            title=title,
                            category="Internships",
                            module_id=4,
                            tab_index=1,
                            is_read=False,
                        )
                    )
                    existing_titles.add(title)
                    queued.append(title)
                    completion_alerts += 1

    await db.commit()
    if queued:
        await event_hub.broadcast("internships.alerts_queued", {"count": len(queued)})

    return {
        "status": "checked",
        "missed_standup_alerts": missed_alerts,
        "pre_completion_alerts": completion_alerts,
        "alerts_queued": len(queued),
        "checked_at": now.isoformat(),
    }


def compute_internships_workspace_blocks(
    *,
    interns: list[Intern],
    standups: list[InternStandup],
    reviews: list[MentorReview],
    tasks: list[Task],
    scorecards: list[Any],
    user_full_name: str,
) -> dict[str, Any]:
    """Compute live Module 4 doc-vault, onboarding stepper, intern tasks, desk KPIs & radar series."""
    doc_vault: list[list[str]] = []
    for i in interns:
        doc_vault.append(["College NOC", i.full_name, "Verified" if i.noc_uploaded else "Pending"])
        doc_vault.append(["Offer & NDA", i.full_name, "Signed" if (i.offer_letter_signed and i.nda_signed) else "Pending"])
        doc_vault.append(["GitHub Handle", i.full_name, i.github_handle or "Missing"])

    focus_intern = next((i for i in interns if i.full_name == user_full_name), interns[0] if interns else None)
    onboarding_done = 0
    if focus_intern:
        onboarding_done = (
            (1 if focus_intern.offer_letter_signed else 0)
            + (1 if focus_intern.nda_signed else 0)
            + (1 if focus_intern.noc_uploaded else 0)
            + (1 if bool(focus_intern.github_handle) else 0)
            + (1 if focus_intern.status == "Active" else 0)
        )

    intern_names = {i.full_name for i in interns}
    intern_assigned_tasks = [t for t in tasks if t.assignee_name in intern_names or t.code in ("NOS-146", "NOS-139", "NOS-137")]
    intern_tasks_kanban = [
        {
            "name": col_name,
            "cards": [
                {"id": t.code, "title": f"{t.code} {t.title}", "meta": t.assignee_name or "Unassigned", "badge": t.priority}
                for t in intern_assigned_tasks
                if (t.stage in ("Backlog", "Ready") if col_name == "To Do" else t.stage == col_name if col_name == "Done" else t.stage in ("In Progress", "Code Review", "QA"))
            ],
        }
        for col_name in ("To Do", "In Progress", "Done")
    ]

    latest_rev = reviews[-1] if reviews else None
    prev_rev = reviews[-2] if len(reviews) >= 2 else None
    rubric_radar = {
        "axes": ["Code quality", "Punctuality", "Problem solving", "Ownership"],
        "max": 5,
        "series": (
            [
                {
                    "name": f"Latest ({latest_rev.intern_name})",
                    "values": [latest_rev.code_quality, latest_rev.punctuality, latest_rev.problem_solving, latest_rev.ownership],
                },
                {
                    "name": f"Previous ({prev_rev.intern_name})" if prev_rev else "Baseline target",
                    "values": [prev_rev.code_quality, prev_rev.punctuality, prev_rev.problem_solving, prev_rev.ownership]
                    if prev_rev
                    else [3, 3, 3, 3],
                },
            ]
            if latest_rev
            else [{"name": "Baseline", "values": [3, 3, 3, 3]}]
        ),
    }

    my_standups = [s for s in standups if not focus_intern or s.intern_name == focus_intern.full_name]
    my_done_tasks = sum(1 for t in intern_assigned_tasks if t.stage == "Done")
    avg_score = (
        round((latest_rev.code_quality + latest_rev.punctuality + latest_rev.problem_solving + latest_rev.ownership) / 4.0, 1)
        if latest_rev
        else 0.0
    )

    intern_desk = [
        {"label": "Monthly Stipend", "value": f"₹{round(float(focus_intern.monthly_stipend)):,}" if focus_intern else "₹0", "delta": focus_intern.status if focus_intern else "—"},
        {"label": "Standups logged", "value": f"{len(my_standups)}", "delta": "EOD"},
        {"label": "Tasks done", "value": str(my_done_tasks), "delta": f"{len(intern_assigned_tasks)} total"},
        {"label": "Mentor score", "value": f"{avg_score} / 5", "delta": latest_rev.eligibility if latest_rev else "Pending"},
    ]

    scorecards_by_applicant: dict[str, list[dict[str, Any]]] = {}
    for sc in sorted(scorecards, key=lambda x: x.created_at, reverse=True):
        scorecards_by_applicant.setdefault(sc.applicant_id, []).append(
            {
                "id": sc.id,
                "interviewer": sc.interviewer_name,
                "technical": sc.technical_score,
                "problem_solving": sc.problem_solving_score,
                "communication": sc.communication_score,
                "recommendation": sc.recommendation,
                "notes": sc.notes,
                "time": sc.created_at.strftime("%d %b %H:%M"),
            }
        )

    intern_details = {
        i.id: {
            "id": i.id,
            "full_name": i.full_name,
            "track": i.track,
            "mentor_name": i.mentor_name,
            "github_handle": i.github_handle,
            "noc_uploaded": i.noc_uploaded,
            "offer_letter_signed": i.offer_letter_signed,
            "nda_signed": i.nda_signed,
            "status": i.status,
            "end_date": i.end_date.isoformat() if i.end_date else None,
        }
        for i in interns
    }

    return {
        "doc_vault": doc_vault,
        "onboarding_done": onboarding_done,
        "intern_tasks_kanban": intern_tasks_kanban,
        "rubric_radar": rubric_radar,
        "intern_desk": intern_desk,
        "scorecards_by_applicant": scorecards_by_applicant,
        "intern_details": intern_details,
    }
