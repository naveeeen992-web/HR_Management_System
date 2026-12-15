"""Module 6 Router: CRM Pipeline, Contacts, Bulk CSV Import, Quotation PDFs, Follow-Ups & Token-Gated Client Portal."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import require_module_access, serialize_and_redact, user_can_view_commercial
from app.core.ws import event_hub
from app.domains.crm.models import (
    Contact,
    Contract,
    CrmAccount,
    Deal,
    InteractionLog,
    Quotation,
    QuotationItem,
)
from app.domains.crm.schemas import (
    ContactCreateIn,
    ContractCreateIn,
    DealCreateIn,
    DealStageIn,
    DealUpdateIn,
    FollowUpTaskIn,
    LeadImportCsvIn,
    PortalMagicLinkIn,
    PortalUatSignoffIn,
    QuotationIn,
)
from app.domains.crm.service import (
    build_quotation_pdf,
    create_followup_task_from_interaction,
    create_portal_magic_token,
    execute_crm_alerts_sweep,
    import_leads_from_csv,
    render_portal_invoice_html_for_client,
    serialize_client_360,
    verify_portal_magic_token,
)
from app.domains.finance.models import Invoice, InvoiceItem
from app.domains.finance.router import compute_gst_breakdown
from app.domains.iam_audit.models import NotificationItem, User
from app.domains.internships.service import build_simple_pdf
from app.domains.projects.models import Milestone, Project

router = APIRouter(prefix="/crm", tags=["Module 6: CRM & Sales"])
public_portal_router = APIRouter(prefix="/portal", tags=["Public Client Portal"])


@router.get("/accounts")
async def list_accounts(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List B2B/institutional CRM accounts."""
    return (await db.scalars(select(CrmAccount))).all()


@router.get("/accounts/{account_id}")
async def get_account_360(
    account_id: str,
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return full Client 360 profile (contacts, deals, quotations, contracts, portal link)."""
    acct = await db.scalar(select(CrmAccount).where(CrmAccount.id == account_id))
    if not acct:
        raise HTTPException(status_code=404, detail="CRM account not found")
    return await serialize_client_360(db, acct)


@router.post("/accounts/{account_id}/contacts", status_code=status.HTTP_201_CREATED)
async def add_account_contact(
    account_id: str,
    body: ContactCreateIn,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Add a client point of contact to a CRM account."""
    acct = await db.scalar(select(CrmAccount).where(CrmAccount.id == account_id))
    if not acct:
        raise HTTPException(status_code=404, detail="CRM account not found")
    contact = Contact(
        account_id=acct.id,
        account_name=acct.name,
        full_name=body.full_name,
        designation=body.designation,
        email=body.email,
        phone=body.phone,
        linkedin_url=body.linkedin_url,
        is_primary=body.is_primary,
    )
    db.add(contact)
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Add client contact",
        entity_type="Contact",
        entity_id=contact.full_name,
        new_values={"account": acct.name, "email": contact.email},
    )
    await db.commit()
    return contact


@router.get("/deals")
async def list_deals(
    user: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List outbound deals across Kanban pipeline stages (rates redacted if lacking Finance R)."""
    rows = (await db.scalars(select(Deal))).all()
    allow_comm = await user_can_view_commercial(db, user)
    return [serialize_and_redact(r, allow_commercial=allow_comm) for r in rows]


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
        new_values={"title": deal.title, "value_inr": str(deal.value_inr), "probability_pct": deal.probability_pct},
        request=request,
    )
    await db.commit()
    return deal


@router.post("/leads/import-csv", status_code=status.HTTP_201_CREATED)
async def bulk_import_leads_csv(
    body: LeadImportCsvIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Import LinkedIn, Apollo, or Crunchbase CSV leads into CRM Accounts, Contacts, and Deals."""
    return await import_leads_from_csv(
        db, csv_text=body.csv_text, source_hint=body.source, actor=actor, request=request
    )


@router.patch("/deals/{deal_id}")
async def update_deal_fields(
    deal_id: str,
    body: DealUpdateIn,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update deal win probability, value, or metadata and refresh activity timestamp."""
    deal = await db.scalar(select(Deal).where(Deal.id == deal_id))
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    if body.probability_pct is not None:
        deal.probability_pct = body.probability_pct
    if body.value_inr is not None:
        deal.value_inr = body.value_inr
    if body.meta_label is not None:
        deal.meta_label = body.meta_label
    if body.stage is not None:
        deal.stage = body.stage
    deal.last_activity_at = datetime.now(UTC)
    lakhs = float(deal.value_inr) / 100000.0
    if not body.meta_label:
        deal.meta_label = f"₹{lakhs:.1f}L · {deal.probability_pct}%"
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Update deal metrics",
        entity_type="Deal",
        entity_id=deal.id,
        new_values={"probability_pct": deal.probability_pct, "value_inr": str(deal.value_inr)},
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
    deal.last_activity_at = datetime.now(UTC)

    provisioned: dict[str, str] = {}
    if body.stage in ("Won", "Won / Lost") and not deal.provisioned_project_id:
        deal.badge = "Won"
        deal.probability_pct = 100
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
    user: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List versioned commercial quotations (pricing redacted for technical roles)."""
    rows = (await db.scalars(select(Quotation))).all()
    allow_comm = await user_can_view_commercial(db, user)
    return [serialize_and_redact(r, allow_commercial=allow_comm) for r in rows]


@router.post("/quotations", status_code=status.HTTP_201_CREATED)
async def create_quotation(
    body: QuotationIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a versioned commercial quotation with normalized quotation_items lines."""
    base_code = re.sub(r"\s+v\d+$", "", body.quote_code.strip(), flags=re.IGNORECASE)
    existing_same = (
        await db.scalars(select(Quotation).where(Quotation.quote_code.like(f"{base_code}%")))
    ).all()
    if body.bump_version or any(q.quote_code == body.quote_code for q in existing_same):
        next_ver = max((q.version for q in existing_same), default=0) + 1
        quote_code = f"{base_code} v{next_ver}"
    else:
        m = re.search(r"v(\d+)$", body.quote_code.strip(), flags=re.IGNORECASE)
        next_ver = int(m.group(1)) if m else 1
        quote_code = body.quote_code.strip()

    gst_amount = (body.subtotal_inr * Decimal("0.18")).quantize(Decimal("0.01"))
    total_amount = (body.subtotal_inr + gst_amount).quantize(Decimal("0.01"))

    q = Quotation(
        quote_code=quote_code,
        client_name=body.client_name,
        version=next_ver,
        supply_type=body.supply_type,
        value_excl_gst=body.subtotal_inr,
        gst_amount=gst_amount,
        total_amount=total_amount,
        valid_until=body.valid_until,
        notes=body.notes,
        created_label=date.today().strftime("%b %d"),
        status="Review",
    )
    db.add(q)
    await db.flush()

    if body.items:
        for line in body.items:
            lt = (line.qty * line.rate).quantize(Decimal("0.01"))
            db.add(
                QuotationItem(
                    quotation_id=q.id,
                    description=line.description,
                    sac_code=line.sac_code,
                    qty=line.qty,
                    rate=line.rate,
                    line_total=lt,
                )
            )
    else:
        db.add(
            QuotationItem(
                quotation_id=q.id,
                description=f"{body.client_name} Commercial Engagement",
                sac_code="998314",
                qty=Decimal("1.00"),
                rate=body.subtotal_inr,
                line_total=body.subtotal_inr,
            )
        )

    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Create quotation",
        entity_type="Quotation",
        entity_id=q.quote_code,
        new_values={"value_excl_gst": str(q.value_excl_gst), "version": q.version},
        request=request,
    )
    await db.commit()
    return q


@router.get("/quotations/{quote_id}/pdf")
async def download_quotation_pdf(
    quote_id: str,
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Export versioned Commercial Quotation as a branded PDF document."""
    q = await db.scalar(select(Quotation).where(Quotation.id == quote_id))
    if not q:
        raise HTTPException(status_code=404, detail="Quotation not found")
    items = (await db.scalars(select(QuotationItem).where(QuotationItem.quotation_id == q.id))).all()
    pdf_bytes = build_quotation_pdf(q, items)
    safe_name = q.quote_code.lower().replace(" ", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="quotation-{safe_name}.pdf"'},
    )


@router.get("/contracts")
async def list_contracts(
    user: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List MSAs, MoAs, AMCs, and NDAs (AMC values redacted if lacking Finance R)."""
    rows = (await db.scalars(select(Contract))).all()
    allow_comm = await user_can_view_commercial(db, user)
    return [serialize_and_redact(r, allow_commercial=allow_comm) for r in rows]


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
async def create_contract(
    body: ContractCreateIn,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Register an MSA/MoA/AMC/NDA document in the legal contract vault."""
    c = Contract(**body.model_dump())
    db.add(c)
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Add CRM contract",
        entity_type="Contract",
        entity_id=c.document_name,
        new_values={"type": c.contract_type, "expires": c.expires_label},
    )
    await db.commit()
    return c


@router.post("/alerts/sweep")
async def sweep_crm_alerts(
    _: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Trigger stale-deal (>5 days) and 30-day AMC renewal notification scan."""
    return await execute_crm_alerts_sweep(db)


@router.get("/interactions")
async def list_interactions(
    _: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List client communication logs."""
    return (await db.scalars(select(InteractionLog))).all()


@router.post("/interactions/{interaction_id}/followup-task", status_code=status.HTTP_201_CREATED)
async def create_interaction_followup_task(
    interaction_id: str,
    body: FollowUpTaskIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(6, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a linked Project sprint follow-up task from a CRM InteractionLog."""
    return await create_followup_task_from_interaction(
        db,
        interaction_id=interaction_id,
        title=body.title,
        assignee_name=body.assignee_name,
        priority=body.priority,
        story_points=body.story_points,
        actor=actor,
        request=request,
    )


@router.post("/client-portal/magic-link")
async def generate_client_portal_magic_link(
    body: PortalMagicLinkIn,
    actor: Annotated[User, Depends(require_module_access(6, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Issue a signed time-limited magic-link token for external read-only Client Portal access."""
    token, exp = create_portal_magic_token(body.account_name, expires_days=body.expires_days)
    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Generate Client Portal magic link",
        entity_type="CrmAccount",
        entity_id=body.account_name,
        new_values={"expires_at": exp.isoformat()},
    )
    await db.commit()
    return {
        "account_name": body.account_name,
        "token": token,
        "portal_path": f"/portal/{token}",
        "expires_at": exp.isoformat(),
    }


@router.get("/client-portal/{account_name}")
async def get_client_portal_view(
    account_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Legacy summary helper retained alongside token-gated public portal routes."""
    projs = (await db.scalars(select(Project).where(Project.client_name == account_name))).all()
    invs = (await db.scalars(select(Invoice).where(Invoice.client_name == account_name))).all()
    return {
        "client": account_name,
        "projects": [{"id": p.id, "name": p.name, "health": p.health} for p in projs],
        "invoices": [
            {"invoice_number": i.invoice_number, "total_amount": str(i.total_amount), "due_date": i.due_date, "status": i.status}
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


# ---------------------------------------------------------------------------
# Public Token-Gated Client Portal (/api/v1/portal/{token}...)
# ---------------------------------------------------------------------------


@public_portal_router.get("/{token}")
async def get_tokenized_client_portal(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Token-verified external Client Portal showing milestones, invoices, and UAT status."""
    account_name = verify_portal_magic_token(token)
    first_tok = account_name.split()[0]
    acct = await db.scalar(select(CrmAccount).where(CrmAccount.name == account_name))
    projs = (
        await db.scalars(
            select(Project).where(
                (Project.client_name == account_name) | (Project.client_name.ilike(f"%{first_tok}%"))
            )
        )
    ).all()
    proj_ids = [p.id for p in projs]
    milestones = (
        (await db.scalars(select(Milestone).where(Milestone.project_id.in_(proj_ids)))).all()
        if proj_ids
        else []
    )
    invs = (
        await db.scalars(
            select(Invoice).where(
                (Invoice.client_name == account_name) | (Invoice.client_name.ilike(f"%{first_tok}%"))
            )
        )
    ).all()
    return {
        "client": account_name,
        "gstin": acct.gstin if acct else "—",
        "projects": [{"id": p.id, "name": p.name, "health": p.health} for p in projs],
        "milestones": [
            {
                "id": m.id,
                "project_id": m.project_id,
                "title": m.title,
                "due_date": m.due_date,
                "status": m.status,
                "amount": str(m.amount),
            }
            for m in milestones
        ],
        "invoices": [
            {
                "id": i.id,
                "invoice_number": i.invoice_number,
                "total_amount": str(i.total_amount),
                "due_date": i.due_date,
                "status": i.status,
            }
            for i in invs
        ],
    }


@public_portal_router.get("/{token}/invoices/{invoice_id}/document", response_class=HTMLResponse)
async def get_portal_invoice_document(
    token: str,
    invoice_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Serve read-only branded invoice HTML scoped strictly to the signed portal token's client."""
    account_name = verify_portal_magic_token(token)
    html = await render_portal_invoice_html_for_client(db, account_name, invoice_id)
    return HTMLResponse(content=html)


@public_portal_router.get("/{token}/invoices/{invoice_id}/pdf")
async def get_portal_invoice_pdf(
    token: str,
    invoice_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Download an official PDF receipt/invoice scoped strictly to the signed portal token's client."""
    account_name = verify_portal_magic_token(token)
    inv = await db.scalar(select(Invoice).where(Invoice.id == invoice_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    first_tok = account_name.split()[0].lower()
    if inv.client_name != account_name and first_tok not in inv.client_name.lower():
        raise HTTPException(status_code=403, detail="Invoice does not belong to portal account")
    gst_sum = (inv.cgst or Decimal("0")) + (inv.sgst or Decimal("0")) + (inv.igst or Decimal("0"))
    pdf_bytes = build_simple_pdf(
        f"PeopleSync Tax Invoice — {inv.invoice_number}",
        [
            f"Billed To: {inv.client_name}",
            f"Due Date: {inv.due_date} · Status: {inv.status}",
            f"Subtotal: Rs.{inv.subtotal:,.2f} · GST: Rs.{gst_sum:,.2f}",
            f"Total Payable: Rs.{inv.total_amount:,.2f}",
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.pdf"'},
    )


@public_portal_router.post("/{token}/uat-signoff")
async def post_portal_uat_signoff(
    token: str,
    body: PortalUatSignoffIn,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record client UAT acceptance using a signed Client Portal magic-link token."""
    account_name = verify_portal_magic_token(token)
    if body.milestone_id:
        ms = await db.scalar(select(Milestone).where(Milestone.id == body.milestone_id))
        if ms and ms.status != "Signed Off":
            ms.status = "Signed Off"

    db.add(
        InteractionLog(
            actor_name=f"{body.accepted_by} ({account_name} Portal)",
            account_name=account_name,
            summary=f"Signed off UAT build {body.build_version}. {body.remarks}".strip(),
            date_label="Today",
        )
    )
    db.add(
        NotificationItem(
            title=f"Client UAT signed off by {account_name} (Build {body.build_version})",
            category="CRM",
            module_id=6,
            tab_index=5,
            is_read=False,
        )
    )
    await db.commit()
    await event_hub.broadcast(
        "crm.uat_signoff",
        {"client": account_name, "build": body.build_version, "accepted_by": body.accepted_by},
    )
    return {
        "signed_off": True,
        "client": account_name,
        "build_version": body.build_version,
        "accepted_by": body.accepted_by,
        "milestone_id": body.milestone_id,
    }
