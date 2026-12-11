"""Module 6 Router: CRM Pipeline, Automated Deal-Won Provisioning, Quotations & Client Portal."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access
from app.core.ws import event_hub
from app.domains.crm.models import Contract, CrmAccount, Deal, InteractionLog, Quotation
from app.domains.finance.models import Invoice, InvoiceItem
from app.domains.finance.router import compute_gst_breakdown
from app.domains.iam_audit.models import User
from app.domains.projects.models import Milestone, Project

router = APIRouter(prefix="/crm", tags=["Module 6: CRM & Sales"])


class DealCreateIn(BaseModel):
    title: str
    account_name: str
    value_inr: Decimal = Field(gt=0)
    meta_label: str = "Outbound"
    stage: str = "New Lead"


class DealStageIn(BaseModel):
    stage: str
    lead_name: str = "Karthik R"


class QuotationIn(BaseModel):
    quote_code: str
    client_name: str
    subtotal_inr: Decimal = Field(gt=0)


@router.get("/accounts")
async def list_accounts(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List B2B/institutional CRM accounts."""
    return (await db.scalars(select(CrmAccount))).all()


@router.get("/deals")
async def list_deals(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List outbound deals across Kanban pipeline stages."""
    return (await db.scalars(select(Deal))).all()


@router.post("/deals", status_code=status.HTTP_201_CREATED)
async def create_deal(
    body: DealCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new outbound CRM deal."""
    deal = Deal(**body.model_dump())
    db.add(deal)
    await db.flush()
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Create deal",
        entity_type="Deal",
        entity_id=deal.id,
        new_values={"title": deal.title, "value_inr": str(deal.value_inr)},
        request=request,
    )
    await db.commit()
    return deal


@router.patch("/deals/{deal_id}/stage")
async def update_deal_stage(
    deal_id: str,
    body: DealStageIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Move deal stage; moving to `Won` auto-provisions Project + Milestone + Draft Invoice."""
    deal = await db.scalar(select(Deal).where(Deal.id == deal_id))
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")

    old_stage = deal.stage
    deal.stage = body.stage

    provisioned: dict[str, str] = {}
    if body.stage in ("Won", "Won / Lost") and not deal.provisioned_project_id:
        deal.badge = "Won"
        project = Project(
            name=deal.title,
            project_type="CLIENT",
            client_name=deal.account_name,
            lead_name=body.lead_name,
            health="Green",
            deal_id=deal.id,
        )
        db.add(project)
        await db.flush()
        deal.provisioned_project_id = project.id

        kickoff_amount = (deal.value_inr * Decimal("0.30")).quantize(Decimal("0.01"))
        milestone = Milestone(
            project_id=project.id,
            title="M1 Discovery & Kickoff",
            amount=kickoff_amount,
            due_date="Dec 20",
            status="In Progress",
        )
        db.add(milestone)

        # Auto-issue Draft kickoff invoice in Finance
        inv_num = f"INV-AUTO-{deal.id[:6].upper()}"
        gst = compute_gst_breakdown(kickoff_amount, "INTRA")
        inv = Invoice(
            invoice_number=inv_num,
            client_name=deal.account_name,
            project_id=project.id,
            supply_type="INTRA",
            due_date="Jan 10",
            status="Draft",
            **gst,
        )
        db.add(inv)
        await db.flush()
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                description=f"{deal.title} · Kickoff Milestone (30%)",
                qty=Decimal("1.00"),
                rate=kickoff_amount,
                line_total=kickoff_amount,
            )
        )
        provisioned = {"project_id": project.id, "invoice_number": inv.invoice_number}

    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Deal stage transition",
        entity_type="Deal",
        entity_id=deal.id,
        old_values={"stage": old_stage},
        new_values={"stage": deal.stage, **provisioned},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("crm.deal_updated", {"deal_id": deal.id, "stage": deal.stage, **provisioned})
    return {"deal": deal, "provisioned": provisioned}


@router.get("/quotations")
async def list_quotations(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List versioned commercial quotations."""
    return (await db.scalars(select(Quotation))).all()


@router.post("/quotations", status_code=status.HTTP_201_CREATED)
async def create_quotation(
    body: QuotationIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a versioned commercial quotation."""
    q = Quotation(
        quote_code=body.quote_code,
        client_name=body.client_name,
        value_excl_gst=body.subtotal_inr,
        status="Review",
    )
    db.add(q)
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Create quotation",
        entity_type="Quotation",
        entity_id=q.quote_code,
        new_values={"value_excl_gst": str(q.value_excl_gst)},
        request=request,
    )
    await db.commit()
    return q


@router.get("/contracts")
async def list_contracts(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List MSAs, MoAs, AMCs, and NDAs."""
    return (await db.scalars(select(Contract))).all()


@router.get("/interactions")
async def list_interactions(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List client communication logs."""
    return (await db.scalars(select(InteractionLog))).all()


@router.get("/client-portal/{account_name}")
async def get_client_portal_view(
    account_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Read-only magic-link external Client Portal summary (no internal margins or chat)."""
    projs = (await db.scalars(select(Project).where(Project.client_name == account_name))).all()
    invs = (await db.scalars(select(Invoice).where(Invoice.client_name == account_name))).all()
    return {
        "client": account_name,
        "projects": [
            {"id": p.id, "name": p.name, "health": p.health}
            for p in projs
        ],
        "invoices": [
            {
                "invoice_number": i.invoice_number,
                "total_amount": str(i.total_amount),
                "due_date": i.due_date,
                "status": i.status,
            }
            for i in invs
        ],
    }


@router.post("/client-portal/{account_name}/uat-signoff")
async def client_portal_uat_signoff(
    account_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    build_version: str = "3.2",
):
    """Timestamp client UAT acceptance directly into Projects and Finance."""
    projs = (await db.scalars(select(Project).where(Project.client_name == account_name))).all()
    if not projs:
        raise HTTPException(status_code=404, detail="Client project not found")
    db.add(
        InteractionLog(
            actor_name=f"{account_name} (Client Portal)",
            account_name=account_name,
            summary=f"Signed off UAT build {build_version}",
            date_label="Today",
        )
    )
    await db.commit()
    await event_hub.broadcast("crm.uat_signoff", {"client": account_name, "build": build_version})
    return {"signed_off": True, "client": account_name, "build": build_version}

