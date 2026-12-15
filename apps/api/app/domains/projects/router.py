"""Module 3 Router: Projects, Milestones, Change Requests, Sprint Kanban, Time Logs, RICE, Bugs & Releases."""

from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access, serialize_and_redact, user_can_view_commercial
from app.core.ws import event_hub
from app.domains.finance.models import Invoice, InvoiceItem
from app.domains.finance.service import compute_gst_breakdown
from app.domains.iam_audit.models import User
from app.domains.projects.models import (
    BugReport,
    ChangeRequest,
    Milestone,
    Project,
    Release,
    RiceFeature,
    Task,
    TaskComment,
    TimeLog,
)
from app.domains.projects.schemas import (
    BugReportCreateIn,
    BugStatusUpdateIn,
    ChangeRequestDecisionIn,
    ChangeRequestIn,
    ProjectCreateIn,
    ReleaseCreateIn,
    ReleaseSignoffIn,
    RiceFeatureCreateIn,
    TaskCommentIn,
    TaskCreateIn,
    TaskStageIn,
    TaskUpdateIn,
    TimeLogIn,
)
from app.domains.projects.service import (
    calculate_rice_score,
    decide_change_request,
    log_project_time,
    signoff_release_and_sync_kb,
)

router = APIRouter(prefix="/projects", tags=["Module 3: Projects & R&D"])


@router.get("")
async def list_projects(
    user: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all client SOW and internal R&D projects with field-level commercial redaction."""
    rows = (await db.scalars(select(Project))).all()
    allow_comm = await user_can_view_commercial(db, user)
    hide_cap = user.role_name in ("Engineer", "Intern")
    return [serialize_and_redact(r, allow_commercial=allow_comm, hide_capacity=hide_cap) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new client SOW or internal R&D project."""
    proj = Project(**body.model_dump())
    db.add(proj)
    await db.flush()
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Create project",
        entity_type="Project",
        entity_id=proj.id,
        new_values={"name": proj.name, "project_type": proj.project_type},
        request=request,
    )
    await db.commit()
    return proj


@router.get("/milestones")
async def list_milestones(
    user: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List project milestones (commercial amounts redacted for technical roles)."""
    rows = (await db.scalars(select(Milestone))).all()
    allow_comm = await user_can_view_commercial(db, user)
    return [serialize_and_redact(r, allow_commercial=allow_comm) for r in rows]


@router.post("/milestones/{milestone_id}/signoff")
async def signoff_milestone(
    milestone_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Sign off a client milestone and auto-trigger a Draft invoice in Finance."""
    ms = await db.scalar(select(Milestone).where(Milestone.id == milestone_id))
    if not ms:
        raise HTTPException(status_code=404, detail="Milestone not found")
    project = await db.scalar(select(Project).where(Project.id == ms.project_id))

    ms.status = "Done"
    inv = None
    if ms.amount > 0 and project:
        inv_num = f"INV-MS-{ms.id[:6].upper()}"
        existing = await db.scalar(select(Invoice).where(Invoice.invoice_number == inv_num))
        if not existing:
            gst = compute_gst_breakdown(ms.amount, "INTRA")
            inv = Invoice(
                invoice_number=inv_num,
                client_name=project.client_name or project.name,
                project_id=project.id,
                supply_type="INTRA",
                due_date="Net 15",
                status="Draft",
                **gst,
            )
            db.add(inv)
            await db.flush()
            db.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    description=f"{project.name} · {ms.title}",
                    qty=Decimal("1.00"),
                    rate=ms.amount,
                    line_total=ms.amount,
                )
            )
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Milestone UAT sign-off",
        entity_type="Milestone",
        entity_id=ms.id,
        new_values={"status": "Done", "invoice": inv.invoice_number if inv else None},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.milestone_signed_off", {"milestone_id": ms.id, "invoice": inv.invoice_number if inv else None})
    return {"milestone": ms, "triggered_invoice": inv.invoice_number if inv else None}


@router.get("/tasks")
async def list_tasks(
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List sprint Kanban tasks."""
    return (await db.scalars(select(Task))).all()


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def create_task(
    body: TaskCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a sprint Kanban task."""
    code = body.code or f"NOS-{uuid4().hex[:5].upper()}"
    task = Task(
        code=code,
        title=body.title,
        project_id=body.project_id,
        stage=body.stage,
        story_points=body.story_points,
        priority=body.priority,
        assignee_name=body.assignee_name,
        task_type=body.task_type,
        pr_url=body.pr_url,
    )
    db.add(task)
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Create task",
        entity_type="Task",
        entity_id=code,
        new_values={"title": body.title, "stage": body.stage},
        request=request,
    )
    await db.commit()
    return task


@router.patch("/tasks/{task_code}/stage")
async def move_task_stage(
    task_code: str,
    body: TaskStageIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Move a sprint task across Kanban columns."""
    task = await db.scalar(select(Task).where(Task.code == task_code))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    old_stage = task.stage
    task.stage = body.stage
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Move task",
        entity_type="Task",
        entity_id=task.code,
        old_values={"stage": old_stage},
        new_values={"stage": body.stage},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.task_moved", {"code": task.code, "stage": task.stage})
    return task


@router.patch("/tasks/{task_code}")
async def update_task(
    task_code: str,
    body: TaskUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update sprint task metadata (PR URL, assignee, story points, priority, task type)."""
    task = await db.scalar(select(Task).where(Task.code == task_code))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    updates = body.model_dump(exclude_none=True)
    for k, v in updates.items():
        setattr(task, k, v)
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Update task",
        entity_type="Task",
        entity_id=task.code,
        new_values=updates,
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.task_updated", {"code": task.code})
    return task


@router.get("/tasks/{task_code}/comments")
async def list_task_comments(
    task_code: str,
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List persisted comments on a sprint task."""
    return (
        await db.scalars(
            select(TaskComment)
            .where(TaskComment.task_code == task_code)
            .order_by(desc(TaskComment.created_at))
        )
    ).all()


@router.post("/tasks/{task_code}/comments", status_code=status.HTTP_201_CREATED)
async def add_task_comment(
    task_code: str,
    body: TaskCommentIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Append an engineering comment to a sprint task."""
    task = await db.scalar(select(Task).where(Task.code == task_code))
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    comment = TaskComment(task_code=task_code, author_name=actor.full_name, body=body.body.strip())
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    await event_hub.broadcast("projects.task_commented", {"code": task_code, "actor": actor.full_name})
    return comment


@router.get("/time-logs")
async def list_time_logs(
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List logged engineering hours."""
    return (await db.scalars(select(TimeLog))).all()


@router.post("/time-logs", status_code=status.HTTP_201_CREATED)
async def log_time(
    body: TimeLogIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Log billable or R&D hours against a task/project and alert when burn crosses 80%."""
    result = await log_project_time(db, body=body, actor=actor)
    entry = result["entry"]
    return {
        "id": entry.id,
        "task_code": entry.task_code,
        "user_name": entry.user_name,
        "hours": str(entry.hours),
        "billable": entry.billable,
        "burn_alert": result["burn_alert"],
    }


@router.get("/change-requests")
async def list_change_requests(
    user: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List project Change Requests (extra billing cost redacted for technical roles)."""
    rows = (await db.scalars(select(ChangeRequest))).all()
    allow_comm = await user_can_view_commercial(db, user)
    return [serialize_and_redact(r, allow_commercial=allow_comm) for r in rows]


@router.post("/change-requests", status_code=status.HTTP_201_CREATED)
async def create_change_request(
    body: ChangeRequestIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Log an out-of-scope Change Request."""
    cr = ChangeRequest(
        code=f"CR-{uuid4().hex[:4].upper()}",
        project_id=body.project_id,
        description=body.description,
        extra_cost=body.extra_cost,
        status="Pending",
    )
    db.add(cr)
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Create CR",
        entity_type="ChangeRequest",
        entity_id=cr.code,
        new_values={"extra_cost": str(cr.extra_cost)},
        request=request,
    )
    await db.commit()
    return cr


@router.post("/change-requests/{cr_id}/decision")
async def decide_cr(
    cr_id: str,
    body: ChangeRequestDecisionIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Approve or Reject a Change Request and expand quoted hours on approval."""
    return await decide_change_request(
        db, cr_id=cr_id, decision=body.decision, actor=actor, request=request
    )


@router.get("/rice")
async def list_rice_features(
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List internal R&D features ordered by RICE score."""
    items = (await db.scalars(select(RiceFeature))).all()
    return sorted(items, key=lambda x: x.rice_score, reverse=True)


@router.post("/rice", status_code=status.HTTP_201_CREATED)
async def create_rice_feature(
    body: RiceFeatureCreateIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create and score a product backlog feature using RICE formula."""
    score = calculate_rice_score(body.reach, body.impact, body.confidence, body.effort)
    feat = RiceFeature(
        project_name=body.project_name,
        feature_name=body.feature_name,
        reach=body.reach,
        impact=body.impact,
        confidence=body.confidence,
        effort=body.effort,
        rice_score=score,
        status=body.status,
    )
    db.add(feat)
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Add RICE feature",
        entity_type="RiceFeature",
        entity_id=body.feature_name,
        new_values={"rice_score": score},
    )
    await db.commit()
    return feat


@router.get("/bugs")
async def list_bugs(
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List QA bug severity triage items."""
    return (await db.scalars(select(BugReport))).all()


@router.post("/bugs", status_code=status.HTTP_201_CREATED)
async def create_bug(
    body: BugReportCreateIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Log a new QA bug report."""
    code = f"BUG-{uuid4().hex[:4].upper()}"
    bug = BugReport(
        code=code,
        title=f"{code} {body.title}",
        project_name=body.project_name,
        severity=body.severity,
        owner_name=body.owner_name,
        status="Open",
    )
    db.add(bug)
    await db.commit()
    return bug


@router.patch("/bugs/{bug_id}")
async def update_bug_status(
    bug_id: str,
    body: BugStatusUpdateIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update QA bug status."""
    bug = await db.scalar(select(BugReport).where(BugReport.id == bug_id))
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found")
    old = bug.status
    bug.status = body.status
    await record_audit(
        db,
        actor=actor,
        module="Projects",
        action="Update bug status",
        entity_type="BugReport",
        entity_id=bug.code,
        old_values={"status": old},
        new_values={"status": body.status},
    )
    await db.commit()
    return bug


@router.get("/releases")
async def list_releases(
    _: Annotated[User, Depends(require_module_access(3, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List deployment releases."""
    return (await db.scalars(select(Release))).all()


@router.post("/releases", status_code=status.HTTP_201_CREATED)
async def create_release(
    body: ReleaseCreateIn,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Log a deployment release."""
    rel = Release(**body.model_dump())
    db.add(rel)
    await db.commit()
    return rel


@router.post("/releases/{release_id}/signoff")
async def signoff_release(
    release_id: str,
    body: ReleaseSignoffIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(3, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Sign off a release UAT, promote to Live, and update KB changelog + Client Portal alert."""
    return await signoff_release_and_sync_kb(
        db, release_id=release_id, body=body, actor=actor, request=request
    )
