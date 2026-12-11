"""Module 9 Router: Knowledge Base Wiki, SOPs, ADRs & MoM-to-Task Conversion."""

from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access
from app.domains.iam_audit.models import User
from app.domains.kb.models import AdrRecord, MeetingMinuteAction, SopItem, WikiPage
from app.domains.projects.models import Task

router = APIRouter(prefix="/kb", tags=["Module 9: Knowledge Base"])


@router.get("/wiki")
async def search_wiki(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = None,
):
    """Search or list company wiki pages."""
    stmt = select(WikiPage)
    if q:
        pattern = f"%{q}%"
        stmt = stmt.where(or_(WikiPage.title.ilike(pattern), WikiPage.body.ilike(pattern)))
    return (await db.scalars(stmt)).all()


@router.get("/sops")
async def list_sops(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List department SOPs."""
    return (await db.scalars(select(SopItem))).all()


@router.get("/adrs")
async def list_adrs(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List Architecture Decision Records."""
    return (await db.scalars(select(AdrRecord))).all()


@router.get("/mom")
async def list_mom_actions(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List Meeting Minute action items."""
    return (await db.scalars(select(MeetingMinuteAction))).all()


@router.post("/mom/{action_id}/convert-task", status_code=status.HTTP_201_CREATED)
async def convert_mom_to_task(
    action_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Convert a Meeting Minute action item directly into a Project sprint task."""
    mom = await db.scalar(select(MeetingMinuteAction).where(MeetingMinuteAction.id == action_id))
    if not mom:
        raise HTTPException(status_code=404, detail="Meeting minute action not found")
    if mom.converted_task_code:
        return {"task_code": mom.converted_task_code, "already_converted": True}

    code = f"NOS-{uuid4().hex[:5].upper()}"
    task = Task(code=code, title=mom.action_text, stage="Backlog", story_points=2)
    db.add(task)
    mom.converted_task_code = code
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Convert MoM to task",
        entity_type="Task",
        entity_id=code,
        new_values={"title": mom.action_text},
        request=request,
    )
    await db.commit()
    return {"task_code": code, "title": task.title}

