"""Module 9 Router: Knowledge Base Wiki (GIN Search + Revision Diffs), SOP Read Tracking, ADRs, MoMs & Brand Kit."""

import re
from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access
from app.domains.iam_audit.models import User
from app.domains.kb.models import (
    AdrRecord,
    BrandAsset,
    MeetingMinuteAction,
    SopItem,
    WikiPage,
    WikiRevision,
)
from app.domains.kb.schemas import (
    AdrCreateIn,
    AdrUpdateIn,
    BrandAssetCreateIn,
    MomCreateIn,
    MomUpdateIn,
    SopCreateIn,
    SopUpdateIn,
    WikiCreateIn,
    WikiUpdateIn,
)
from app.domains.kb.service import build_revision_diff, search_wiki_pages
from app.domains.projects.models import Task

router = APIRouter(prefix="/kb", tags=["Module 9: Knowledge Base"])


async def _find_wiki(db: AsyncSession, slug_or_id: str) -> WikiPage:
    wp = await db.scalar(
        select(WikiPage).where((WikiPage.slug == slug_or_id) | (WikiPage.id == slug_or_id))
    )
    if not wp:
        raise HTTPException(status_code=404, detail="Wiki page not found")
    return wp


@router.get("/wiki")
async def search_wiki(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = None,
):
    """Search or list company wiki pages via full-text GIN index (PG) or ILIKE fallback."""
    return await search_wiki_pages(db, q=q)


@router.post("/wiki", status_code=status.HTTP_201_CREATED)
async def create_wiki_page(
    body: WikiCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new Markdown Wiki page and initialize v1 revision snapshot."""
    dup = await db.scalar(select(WikiPage).where(WikiPage.slug == body.slug))
    if dup:
        raise HTTPException(status_code=400, detail=f"Wiki slug '{body.slug}' already exists")

    wp = WikiPage(
        slug=body.slug,
        section=body.section,
        title=body.title,
        version_num=1,
        meta_label=f"v1 · edited by {actor.full_name}",
        body=body.body,
        code_snippet=body.code_snippet,
    )
    db.add(wp)
    await db.flush()
    db.add(
        WikiRevision(
            wiki_page_id=wp.id,
            version_num=1,
            title=wp.title,
            body=wp.body,
            code_snippet=wp.code_snippet,
            edited_by=actor.full_name,
            change_summary=body.change_summary,
        )
    )
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Create wiki page",
        entity_type="WikiPage",
        entity_id=wp.slug,
        new_values={"title": wp.title, "version": 1},
        request=request,
    )
    await db.commit()
    return wp


@router.put("/wiki/{slug_or_id}")
async def update_wiki_page(
    slug_or_id: str,
    body: WikiUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update Wiki Markdown/Code content and append a new immutable WikiRevision snapshot."""
    wp = await _find_wiki(db, slug_or_id)
    if body.section is not None:
        wp.section = body.section
    if body.title is not None:
        wp.title = body.title
    if body.body is not None:
        wp.body = body.body
    if body.code_snippet is not None:
        wp.code_snippet = body.code_snippet

    next_ver = (wp.version_num or 1) + 1
    wp.version_num = next_ver
    wp.meta_label = f"v{next_ver} · edited by {actor.full_name} · Version diff"

    rev = WikiRevision(
        wiki_page_id=wp.id,
        version_num=next_ver,
        title=wp.title,
        body=wp.body,
        code_snippet=wp.code_snippet,
        edited_by=actor.full_name,
        change_summary=body.change_summary,
    )
    db.add(rev)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Edit wiki page",
        entity_type="WikiPage",
        entity_id=wp.slug,
        new_values={"version": next_ver, "summary": body.change_summary},
        request=request,
    )
    await db.commit()
    return wp


@router.get("/wiki/{slug_or_id}/revisions")
async def list_wiki_revisions(
    slug_or_id: str,
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List chronological revision snapshots for a Wiki page."""
    wp = await _find_wiki(db, slug_or_id)
    return (
        await db.scalars(
            select(WikiRevision)
            .where(WikiRevision.wiki_page_id == wp.id)
            .order_by(desc(WikiRevision.version_num))
        )
    ).all()


@router.get("/wiki/{slug_or_id}/diff")
async def get_wiki_revision_diff(
    slug_or_id: str,
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    from_version: int | None = Query(default=None),
    to_version: int | None = Query(default=None),
):
    """Compute unified + line-by-line diff between two Wiki revisions (defaults to latest vs previous)."""
    wp = await _find_wiki(db, slug_or_id)
    revs = (
        await db.scalars(
            select(WikiRevision)
            .where(WikiRevision.wiki_page_id == wp.id)
            .order_by(WikiRevision.version_num)
        )
    ).all()
    if not revs:
        raise HTTPException(status_code=404, detail="No revisions recorded for page")

    rev_to = next((r for r in revs if r.version_num == to_version), revs[-1])
    if from_version is not None:
        rev_from = next((r for r in revs if r.version_num == from_version), revs[0])
    else:
        rev_from = revs[-2] if len(revs) >= 2 else revs[0]
    return build_revision_diff(rev_from, rev_to)


@router.get("/sops")
async def list_sops(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List department SOPs with per-user read confirmations."""
    return (await db.scalars(select(SopItem))).all()


@router.post("/sops", status_code=status.HTTP_201_CREATED)
async def create_sop(
    body: SopCreateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a department SOP with empty read confirmation list."""
    sop = SopItem(
        title=body.title,
        department=body.department,
        department_steps=body.department_steps,
        content_markdown=body.content_markdown,
        read_stats="Read by 0",
        read_confirmations=[],
    )
    db.add(sop)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Create SOP",
        entity_type="SopItem",
        entity_id=sop.title,
        new_values={"department": sop.department},
    )
    await db.commit()
    return sop


@router.put("/sops/{sop_id}")
async def update_sop(
    sop_id: str,
    body: SopUpdateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update SOP steps or Markdown instructions."""
    sop = await db.scalar(select(SopItem).where(SopItem.id == sop_id))
    if not sop:
        raise HTTPException(status_code=404, detail="SOP not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(sop, k, v)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Update SOP",
        entity_type="SopItem",
        entity_id=sop.title,
    )
    await db.commit()
    return sop


@router.post("/sops/{sop_id}/confirm-read")
async def confirm_sop_read(
    sop_id: str,
    user: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record per-user SOP read confirmation idempotently and update read_stats counter."""
    sop = await db.scalar(select(SopItem).where(SopItem.id == sop_id))
    if not sop:
        raise HTTPException(status_code=404, detail="SOP not found")
    confs = list(sop.read_confirmations or [])
    already = any(
        c.get("user_id") == user.id or c.get("user_name") == user.full_name for c in confs
    )
    if not already:
        confs.append(
            {
                "user_id": user.id,
                "user_name": user.full_name,
                "confirmed_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M"),
            }
        )
        sop.read_confirmations = confs
    total_staff = len((await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()) or 8
    sop.read_stats = f"Read by {len(confs)}/{total_staff}"
    await record_audit(
        db,
        actor=user,
        module="Knowledge Base",
        action="Confirm SOP read",
        entity_type="SopItem",
        entity_id=sop.title,
        new_values={"readers": len(confs)},
    )
    await db.commit()
    return sop


@router.get("/adrs")
async def list_adrs(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List Architecture Decision Records."""
    return (await db.scalars(select(AdrRecord))).all()


@router.post("/adrs", status_code=status.HTTP_201_CREATED)
async def create_adr(
    body: AdrCreateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new Architecture Decision Record."""
    adr = AdrRecord(**body.model_dump())
    db.add(adr)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Create ADR",
        entity_type="AdrRecord",
        entity_id=adr.code,
        new_values={"title": adr.title, "status": adr.status},
    )
    await db.commit()
    return adr


@router.put("/adrs/{adr_id}")
async def update_adr(
    adr_id: str,
    body: AdrUpdateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update ADR status, context, decision, or consequences."""
    adr = await db.scalar(select(AdrRecord).where(AdrRecord.id == adr_id))
    if not adr:
        raise HTTPException(status_code=404, detail="ADR not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(adr, k, v)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Update ADR",
        entity_type="AdrRecord",
        entity_id=adr.code,
        new_values={"status": adr.status},
    )
    await db.commit()
    return adr


@router.get("/mom")
async def list_mom_actions(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List structured Meeting Minute items."""
    return (await db.scalars(select(MeetingMinuteAction))).all()


@router.post("/mom", status_code=status.HTTP_201_CREATED)
async def create_mom_entry(
    body: MomCreateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create structured Meeting Minutes with one or more action items."""
    items_in = body.actions or (
        [{"action_text": body.action_text, "owner_name": body.owner_name, "done": False}]
        if body.action_text
        else []
    )
    if not items_in:
        raise HTTPException(status_code=400, detail="Provide at least one MoM action item")

    created: list[MeetingMinuteAction] = []
    for it in items_in:
        act_txt = it["action_text"] if isinstance(it, dict) else it.action_text
        own = it["owner_name"] if isinstance(it, dict) else it.owner_name
        dn = it["done"] if isinstance(it, dict) else it.done
        m = MeetingMinuteAction(
            meeting_title=body.meeting_title,
            attendees=body.attendees,
            agenda_notes=body.agenda_notes,
            owner_name=own,
            action_text=act_txt,
            done=dn,
        )
        db.add(m)
        created.append(m)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Create structured MoM",
        entity_type="MeetingMinuteAction",
        entity_id=body.meeting_title,
        new_values={"action_count": len(created)},
    )
    await db.commit()
    return created if len(created) > 1 else created[0]


@router.put("/mom/{action_id}")
async def update_mom_entry(
    action_id: str,
    body: MomUpdateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update MoM action item completion, owner, or discussion text."""
    mom = await db.scalar(select(MeetingMinuteAction).where(MeetingMinuteAction.id == action_id))
    if not mom:
        raise HTTPException(status_code=404, detail="Meeting minute action not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(mom, k, v)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Update MoM action",
        entity_type="MeetingMinuteAction",
        entity_id=mom.meeting_title,
        new_values={"done": mom.done},
    )
    await db.commit()
    return mom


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
    task = Task(
        code=code,
        title=mom.action_text,
        stage="Backlog",
        story_points=2,
        assignee_name=mom.owner_name,
    )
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


@router.get("/brand-assets")
async def list_brand_assets(
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List downloadable PeopleSync brand assets."""
    return (await db.scalars(select(BrandAsset))).all()


@router.post("/brand-assets", status_code=status.HTTP_201_CREATED)
async def create_brand_asset(
    body: BrandAssetCreateIn,
    actor: Annotated[User, Depends(require_module_access(9, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Add a downloadable brand asset to the kit."""
    ba = BrandAsset(**body.model_dump())
    db.add(ba)
    await record_audit(
        db,
        actor=actor,
        module="Knowledge Base",
        action="Add brand asset",
        entity_type="BrandAsset",
        entity_id=ba.asset_name,
    )
    await db.commit()
    return ba


@router.get("/brand-assets/{asset_id}/download")
async def download_brand_asset(
    asset_id: str,
    _: Annotated[User, Depends(require_module_access(9, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Download official brand asset (SVG, JSON tokens, letterhead, or HTML signature)."""
    ba = await db.scalar(select(BrandAsset).where(BrandAsset.id == asset_id))
    if not ba:
        raise HTTPException(status_code=404, detail="Brand asset not found")
    ext_tokens = re.findall(r"[a-z0-9]+", (ba.format_label or "txt").lower())
    ext = ext_tokens[0] if ext_tokens else "txt"
    safe_name = re.sub(r"[^a-z0-9-]+", "-", (ba.asset_name or "asset").lower()).strip("-") or "asset"
    return Response(
        content=(ba.download_content or f"PeopleSync Brand Asset: {ba.asset_name}").encode("utf-8"),
        media_type=ba.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.{ext}"'},
    )
