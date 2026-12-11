"""Module 3 Service: Time burn tracking, CR decisions, RICE scoring, Bug triage, Release UAT & Workspace aggregations."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.ws import event_hub
from app.domains.hrms.models import EmployeeProfile
from app.domains.iam_audit.models import NotificationItem, User
from app.domains.infra.models import Incident, ServerGpuNode
from app.domains.kb.models import WikiPage
from app.domains.projects.models import (
    BugReport,
    ChangeRequest,
    Milestone,
    Project,
    Release,
    RiceFeature,
    RoadmapItem,
    Task,
    TaskComment,
    TimeLog,
)
from app.domains.projects.schemas import ReleaseSignoffIn, TimeLogIn


def calculate_rice_score(
    reach: int, impact: Decimal | float, confidence: int, effort: Decimal | float
) -> int:
    """Compute canonical RICE score: (Reach * Impact * Confidence%) / Effort."""
    eff = max(0.25, float(effort))
    return round((reach * float(impact) * (confidence / 100.0)) / eff)


async def log_project_time(
    db: AsyncSession,
    *,
    body: TimeLogIn,
    actor: User,
) -> dict[str, Any]:
    """Record hours against a task/project, update burn %, and fire >80% threshold alert."""
    target_project_id = body.project_id
    if not target_project_id:
        task = await db.scalar(select(Task).where(Task.code == body.task_code))
        if task and task.project_id:
            target_project_id = task.project_id

    entry = TimeLog(
        task_code=body.task_code,
        user_name=actor.full_name,
        hours=body.hours,
        billable=body.billable,
        notes=body.notes,
    )
    db.add(entry)

    burn_alert = False
    if target_project_id:
        proj = await db.scalar(select(Project).where(Project.id == target_project_id))
        if proj:
            proj.logged_hours = proj.logged_hours + body.hours
            if proj.quoted_hours > 0:
                proj.budget_burn_pct = int((proj.logged_hours / proj.quoted_hours) * 100)
            if proj.budget_burn_pct >= 80:
                burn_alert = True
                if proj.health == "Green":
                    proj.health = "Amber"
                alert_title = f"Hour burn {proj.budget_burn_pct}% (>80%): {proj.name}"
                existing = await db.scalar(
                    select(NotificationItem).where(NotificationItem.title == alert_title)
                )
                if not existing:
                    db.add(
                        NotificationItem(
                            title=alert_title,
                            category="Projects",
                            module_id=3,
                            tab_index=4,
                            is_read=False,
                        )
                    )

    await db.commit()
    await db.refresh(entry)
    if burn_alert:
        await event_hub.broadcast("projects.burn_alert", {"task_code": body.task_code})
    return {"entry": entry, "burn_alert": burn_alert}


async def decide_change_request(
    db: AsyncSession,
    *,
    cr_id: str,
    decision: str,
    actor: User,
    request: Request | None = None,
) -> ChangeRequest:
    """Approve or Reject an out-of-scope Change Request and expand Project quoted hours on approval."""
    cr = await db.scalar(select(ChangeRequest).where(ChangeRequest.id == cr_id))
    if not cr:
        raise HTTPException(status_code=404, detail="Change request not found")

    old_status = cr.status
    cr.status = decision
    if decision == "Approved" and old_status != "Approved":
        proj = await db.scalar(select(Project).where(Project.id == cr.project_id))
        if proj and cr.extra_cost > 0:
            added_hours = max(Decimal("1.00"), (cr.extra_cost / Decimal("1500.00")).quantize(Decimal("0.01")))
            proj.quoted_hours = proj.quoted_hours + added_hours
            if proj.quoted_hours > 0:
                proj.budget_burn_pct = int((proj.logged_hours / proj.quoted_hours) * 100)

    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action=f"{decision} change request",
        entity_type="ChangeRequest",
        entity_id=cr.code,
        old_values={"status": old_status},
        new_values={"status": decision, "extra_cost": str(cr.extra_cost)},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.cr_decided", {"code": cr.code, "status": cr.status})
    return cr


async def signoff_release_and_sync_kb(
    db: AsyncSession,
    *,
    release_id: str,
    body: ReleaseSignoffIn,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Stamp release UAT sign-off, promote Live status, update KB changelog & notify Client Portal."""
    rel = await db.scalar(select(Release).where(Release.id == release_id))
    if not rel:
        raise HTTPException(status_code=404, detail="Release not found")

    old_uat = rel.uat_status
    rel.uat_status = "Signed"
    rel.status = "Live"
    rel.changelog_notes = body.changelog_notes
    rel.signed_off_at = datetime.now(UTC)

    # Auto-update Knowledge Base changelog wiki page
    wiki = await db.scalar(select(WikiPage).where(WikiPage.slug == "release-changelog"))
    entry_line = f"- {rel.version} ({rel.project_name} · {rel.environment}): {body.changelog_notes}"
    if wiki:
        wiki.body = f"{wiki.body}\n{entry_line}".strip()
        wiki.meta_label = f"Updated by {actor.full_name} · {rel.version}"
    else:
        db.add(
            WikiPage(
                slug="release-changelog",
                section="Releases",
                title="Production Release Changelog",
                meta_label=f"Updated by {actor.full_name} · {rel.version}",
                body=entry_line,
                code_snippet=f"GET /api/v1/projects/releases ({rel.version} · Signed)",
            )
        )

    db.add(
        NotificationItem(
            title=f"Release {rel.version} ({rel.project_name}) signed off → KB Changelog updated",
            category="Projects",
            module_id=6,
            tab_index=3,
            is_read=False,
        )
    )

    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Release UAT sign-off",
        entity_type="Release",
        entity_id=rel.version,
        old_values={"uat_status": old_uat},
        new_values={"uat_status": "Signed", "status": "Live"},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.release_signed_off", {"version": rel.version, "status": rel.status})
    return {"release": rel, "kb_synced": True}


def compute_projects_workspace_blocks(
    *,
    projects: list[Project],
    milestones: list[Milestone],
    crs: list[ChangeRequest],
    tasks: list[Task],
    task_comments: list[TaskComment],
    timelogs: list[TimeLog],
    releases: list[Release],
    rice_features: list[RiceFeature],
    roadmap_items: list[RoadmapItem],
    bugs: list[BugReport],
    employees: list[EmployeeProfile],
    gpu_nodes: list[ServerGpuNode],
    incidents: list[Incident],
) -> dict[str, Any]:
    """Compute live Module 3 KPIs, RICE backlog, sprint burndown, Mon-Fri timesheet, and bugs."""
    proj_by_id = {p.id: p for p in projects}
    client_projects = [p for p in projects if p.project_type == "CLIENT"]

    client_hub_card = [
        {
            "title": p.name,
            "subtitle": p.client_name or "Client SOW",
            "detail": f"Lead: {p.lead_name} · {p.budget_burn_pct}% hrs used",
            "badge": p.health,
        }
        for p in client_projects[:4]
    ]

    rice_rows = [
        [
            r.feature_name,
            str(r.reach),
            str(r.impact).rstrip("0").rstrip(".") if "." in str(r.impact) else str(r.impact),
            str(r.rice_score),
            r.status,
        ]
        for r in sorted(rice_features, key=lambda x: x.rice_score, reverse=True)
    ]

    visiongate_roadmap = [
        {"label": rm.version_label, "percent": rm.progress_pct, "badge": rm.health}
        for rm in roadmap_items
    ]

    bug_rows = [
        [b.title, b.project_name, b.severity, b.owner_name, b.status]
        for b in bugs
    ]

    # Live Sprint Burndown computed from Task story points across stages
    total_points = sum(t.story_points for t in tasks)
    done_points = sum(t.story_points for t in tasks if t.stage == "Done")
    qa_review_points = sum(t.story_points for t in tasks if t.stage in ("QA", "Code Review"))
    in_prog_points = sum(t.story_points for t in tasks if t.stage == "In Progress")
    remaining = max(0, total_points - done_points)
    burndown_area = {
        "labels": ["D1", "D3", "D5", "D7", "D9", "D11", "Today"],
        "series": [
            [
                total_points,
                max(remaining, round(total_points * 0.85)),
                max(remaining, round(total_points * 0.7)),
                max(remaining, total_points - round(done_points * 0.35)),
                max(remaining, remaining + qa_review_points),
                max(remaining, remaining + round(in_prog_points * 0.5)),
                remaining,
            ],
            [
                total_points,
                round(total_points * 5 / 6),
                round(total_points * 4 / 6),
                round(total_points * 3 / 6),
                round(total_points * 2 / 6),
                round(total_points * 1 / 6),
                0,
            ],
        ],
    }

    # Weekly Timesheet pivoted by task_code across Mon-Fri
    ts_grid: dict[str, list[float]] = {}
    for tl in timelogs:
        row = ts_grid.setdefault(tl.task_code, [0.0, 0.0, 0.0, 0.0, 0.0])
        wd = tl.logged_at.weekday() if tl.logged_at else 0
        col_idx = min(4, wd)  # Sat/Sun folded into Fri bucket
        row[col_idx] += float(tl.hours)

    weekly_timesheet: list[list[str]] = []
    for code, days in ts_grid.items():
        total_h = sum(days)
        weekly_timesheet.append(
            [code]
            + [f"{h:.1f}".rstrip("0").rstrip(".") if h > 0 else "—" for h in days]
            + [f"{total_h:.1f}".rstrip("0").rstrip(".")]
        )

    # Billable vs Internal R&D vs Non-billable split
    bill_hrs = sum((float(tl.hours) for tl in timelogs if tl.billable), 0.0)
    non_bill_hrs = sum((float(tl.hours) for tl in timelogs if not tl.billable), 0.0)
    # Distinguish Internal R&D logs when notes/task mention VisionGate or internal product
    internal_rd_hrs = sum(
        (
            float(tl.hours)
            for tl in timelogs
            if tl.billable and any(k in f"{tl.task_code} {tl.notes}".lower() for k in ("visiongate", "r&d", "nos-146"))
        ),
        0.0,
    )
    pure_client_bill = max(0.0, bill_hrs - internal_rd_hrs)
    tot_hrs = pure_client_bill + internal_rd_hrs + non_bill_hrs
    if tot_hrs > 0:
        p_bill = round(pure_client_bill / tot_hrs * 100)
        p_rnd = round(internal_rd_hrs / tot_hrs * 100)
        p_non = max(0, 100 - p_bill - p_rnd)
    else:
        p_bill, p_rnd, p_non = 0, 0, 0

    billable_split = [
        {"label": "Billable", "percent": p_bill},
        {"label": "Internal R&D", "percent": p_rnd},
        {"label": "Non-billable", "percent": p_non},
    ]

    # Portfolio & Tech Lead KPIs
    avg_burn = round(sum(p.budget_burn_pct for p in projects) / max(1, len(projects)))
    capacity_pct = min(100, round(((bill_hrs + non_bill_hrs) / max(1.0, len(employees) * 40.0)) * 100)) if employees else 0
    sprint_pct = round((done_points / max(1, total_points)) * 100)
    gpu_health = gpu_nodes[0].status if gpu_nodes else "Offline"
    open_inc_count = sum(1 for inc in incidents if inc.status != "Closed")

    proj_portfolio = [
        {"label": "Budget burn avg", "value": f"{avg_burn}%", "delta": "Live"},
        {"label": "Resource capacity", "value": f"{capacity_pct}%", "delta": "40h wk"},
        {"label": "At risk", "value": str(sum(1 for p in projects if p.health in ("Red", "Amber"))), "delta": "RAG"},
        {"label": "Releases tracked", "value": str(len(releases)), "delta": f"{sum(1 for r in releases if r.status == 'Live')} live"},
    ]
    tl_desk = [
        {"label": "Sprint progress", "value": f"{sprint_pct}%", "delta": f"{done_points}/{total_points} pts"},
        {"label": "PRs awaiting review", "value": str(sum(1 for t in tasks if t.stage == "Code Review")), "delta": "Review"},
        {"label": "GPU node", "value": gpu_health, "delta": gpu_nodes[0].name if gpu_nodes else "—"},
        {"label": "Open incidents", "value": str(open_inc_count), "delta": "Live"},
    ]

    comments_by_task: dict[str, list[dict[str, str]]] = {}
    for c in sorted(task_comments, key=lambda x: x.created_at, reverse=True):
        comments_by_task.setdefault(c.task_code, []).append(
            {
                "actor": c.author_name,
                "comment": c.body,
                "time": c.created_at.strftime("%d %b %H:%M"),
            }
        )

    task_details = {
        t.code: {
            "id": t.id,
            "code": t.code,
            "title": t.title,
            "stage": t.stage,
            "story_points": t.story_points,
            "priority": t.priority or "Medium",
            "assignee_name": t.assignee_name or "Unassigned",
            "task_type": t.task_type,
            "pr_url": t.pr_url,
            "comments": comments_by_task.get(t.code, []),
        }
        for t in tasks
    }

    return {
        "client_hub_card": client_hub_card,
        "rice_rows": rice_rows,
        "visiongate_roadmap": visiongate_roadmap,
        "bug_rows": bug_rows,
        "burndown_area": burndown_area,
        "weekly_timesheet": weekly_timesheet,
        "billable_split": billable_split,
        "proj_portfolio": proj_portfolio,
        "tl_desk": tl_desk,
        "milestone_ids": [m.id for m in milestones],
        "cr_ids": [c.id for c in crs],
        "release_ids": [r.id for r in releases],
        "bug_ids": [b.id for b in bugs],
        "task_details": task_details,
        "project_options": [{"id": p.id, "name": p.name} for p in projects],
        "proj_by_id": proj_by_id,
    }
