"""Module 6 Service: CSV Lead Importer, Stale-Deal & AMC Sweeper, Quotation PDF & Magic-Link Client Portal."""

from __future__ import annotations

import csv
import io
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.security import _jose_jwt, _pyjwt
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
from app.domains.finance.models import CreditNote, Invoice, InvoiceItem, Payment
from app.domains.finance.service import render_invoice_html
from app.domains.iam_audit.models import NotificationItem, User
from app.domains.internships.service import build_simple_pdf
from app.domains.projects.models import Milestone, Project, Sprint, Task


def create_portal_magic_token(account_name: str, expires_days: int = 14) -> tuple[str, datetime]:
    """Generate a signed HMAC/JWT magic-link token restricted to external Client Portal access."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(days=expires_days)
    payload = {
        "sub": f"portal:{account_name}",
        "account_name": account_name,
        "scope": "client_portal",
        "aud": "peoplesync-portal",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if _pyjwt is not None:
        token = _pyjwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    else:
        token = _jose_jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, exp


def verify_portal_magic_token(token: str) -> str:
    """Validate an external Client Portal magic-link token and return the scoped account_name."""
    settings = get_settings()
    try:
        if _pyjwt is not None:
            payload = _pyjwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                audience="peoplesync-portal",
            )
        else:
            payload = _jose_jwt.decode(
                token,
                settings.jwt_secret,
                algorithms=[settings.jwt_algorithm],
                audience="peoplesync-portal",
            )
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired Client Portal link") from exc

    if payload.get("scope") != "client_portal" or not payload.get("account_name"):
        raise HTTPException(status_code=403, detail="Unauthorized portal token scope")
    return str(payload["account_name"])


def _parse_money(raw: str | None, fallback: Decimal = Decimal("500000.00")) -> Decimal:
    if not raw:
        return fallback
    cleaned = raw.strip().replace(",", "").replace("₹", "").replace("$", "").upper()
    mult = Decimal("1")
    if cleaned.endswith("L"):
        mult = Decimal("100000")
        cleaned = cleaned[:-1]
    elif cleaned.endswith("CR"):
        mult = Decimal("10000000")
        cleaned = cleaned[:-2]
    elif cleaned.endswith("K"):
        mult = Decimal("1000")
        cleaned = cleaned[:-1]
    digits = re.sub(r"[^0-9.]", "", cleaned)
    if not digits:
        return fallback
    try:
        val = (Decimal(digits) * mult).quantize(Decimal("0.01"))
        return val if val > 0 else fallback
    except Exception:
        return fallback


async def import_leads_from_csv(
    db: AsyncSession,
    *,
    csv_text: str,
    source_hint: str,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Parse LinkedIn, Apollo, or Crunchbase CSV exports into CRM Accounts, Contacts, and Deals."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV missing header row")

    normalized_headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    detected_source = source_hint
    if detected_source == "Auto":
        joined = " ".join(normalized_headers.keys())
        if "apollo" in joined or "person linkedin url" in joined:
            detected_source = "Apollo"
        elif "organization name" in joined or "total funding" in joined:
            detected_source = "Crunchbase"
        elif "linkedin" in joined or "profile url" in joined:
            detected_source = "LinkedIn"
        else:
            detected_source = "Apollo"

    imported_deals = 0
    imported_contacts = 0
    created_accounts = 0

    for row in reader:
        low = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        company = (
            low.get("company")
            or low.get("account_name")
            or low.get("company name")
            or low.get("organization name")
            or ""
        )
        if not company:
            continue

        deal_title = (
            low.get("deal_title")
            or low.get("deal title")
            or low.get("deal name")
            or low.get("title")
            or low.get("opportunity")
            or f"{company} Engagement"
        )
        value_inr = _parse_money(
            low.get("value_inr") or low.get("value") or low.get("amount") or low.get("estimated revenue")
        )
        prob_raw = low.get("probability") or low.get("probability_pct") or "25"
        try:
            prob_pct = max(5, min(100, int(re.sub(r"[^0-9]", "", prob_raw) or 25)))
        except ValueError:
            prob_pct = 25

        acct = await db.scalar(select(CrmAccount).where(CrmAccount.name == company))
        if not acct:
            acct = CrmAccount(
                name=company,
                gstin=low.get("gstin") or "33PENDING00001Z1",
                active_projects=0,
                total_billed="₹0",
                open_tickets=0,
            )
            db.add(acct)
            await db.flush()
            created_accounts += 1

        contact_name = (
            low.get("contact_name")
            or low.get("contact name")
            or low.get("full_name")
            or low.get("full name")
            or f"{low.get('first name', '')} {low.get('last name', '')}".strip()
        )
        email = low.get("email") or low.get("work email") or ""
        if contact_name or email:
            cname = contact_name or email.split("@")[0]
            existing_c = await db.scalar(
                select(Contact).where(Contact.account_name == company, Contact.full_name == cname)
            )
            if not existing_c:
                db.add(
                    Contact(
                        account_id=acct.id,
                        account_name=company,
                        full_name=cname,
                        designation=low.get("designation") or low.get("job title") or low.get("role") or "Decision Maker",
                        email=email,
                        phone=low.get("phone") or "",
                        linkedin_url=low.get("linkedin") or low.get("person linkedin url") or "",
                        is_primary=True,
                    )
                )
                imported_contacts += 1

        lakhs = float(value_inr) / 100000.0
        db.add(
            Deal(
                title=deal_title,
                account_name=company,
                value_inr=value_inr,
                meta_label=f"₹{lakhs:.1f}L · {detected_source} · {prob_pct}%",
                stage="New Lead",
                probability_pct=prob_pct,
                source=detected_source,
            )
        )
        imported_deals += 1

    if imported_deals == 0:
        raise HTTPException(status_code=400, detail="No valid lead rows detected in CSV")

    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action=f"Import {detected_source} CSV leads",
        entity_type="DealBatch",
        entity_id=f"{imported_deals}-leads",
        new_values={"source": detected_source, "deals": imported_deals, "contacts": imported_contacts},
        request=request,
    )
    await db.commit()
    return {
        "source": detected_source,
        "deals_imported": imported_deals,
        "contacts_imported": imported_contacts,
        "accounts_created": created_accounts,
    }


def build_quotation_pdf(quote: Quotation, items: list[QuotationItem]) -> bytes:
    """Render versioned Commercial Quotation PDF with GST breakdown and line items."""
    lines = [
        f"Quotation Code: {quote.quote_code} (Version v{quote.version})",
        f"Client: {quote.client_name}",
        f"Supply Type: {quote.supply_type} · Status: {quote.status} · Valid: {quote.valid_until}",
        "-" * 72,
    ]
    if items:
        for idx, it in enumerate(items, start=1):
            lines.append(
                f"{idx}. {it.description} [SAC {it.sac_code}]  Qty {it.qty} x Rs.{it.rate:,.2f} = Rs.{it.line_total:,.2f}"
            )
    else:
        lines.append(f"1. Commercial Services Scope = Rs.{quote.value_excl_gst:,.2f}")
    gst_val = quote.gst_amount or (quote.value_excl_gst * Decimal("0.18")).quantize(Decimal("0.01"))
    tot_val = quote.total_amount or (quote.value_excl_gst + gst_val)
    tax_lbl = "IGST (18%)" if quote.supply_type == "INTER" else "CGST (9%) + SGST (9%)"
    lines.extend(
        [
            "-" * 72,
            f"Subtotal (excl. GST): Rs.{quote.value_excl_gst:,.2f}",
            f"{tax_lbl}: Rs.{gst_val:,.2f}",
            f"Total Commercial Value (incl. GST): Rs.{tot_val:,.2f}",
            f"Notes: {quote.notes or 'Standard Nuvam Infotech 30% kickoff / 70% milestone terms.'}",
        ]
    )
    return build_simple_pdf(f"PeopleSync Commercial Quotation — {quote.quote_code}", lines)


async def execute_crm_alerts_sweep(db: AsyncSession) -> dict[str, Any]:
    """Scan stale pipeline deals (>5 days without activity) & AMC/contracts expiring within 30 days."""
    now = datetime.now(UTC)
    cutoff_stale = now - timedelta(days=5)
    today = date.today()
    cutoff_renewal = today + timedelta(days=30)

    deals = (await db.scalars(select(Deal))).all()
    stale_deals: list[str] = []
    for d in deals:
        if d.stage in ("Won", "Lost", "Won / Lost"):
            continue
        last_act = d.last_activity_at
        if last_act is None:
            continue
        aware = last_act.replace(tzinfo=UTC) if last_act.tzinfo is None else last_act
        if aware < cutoff_stale:
            stale_deals.append(d.title)
            title = f"Stale deal (>5d): {d.title} ({d.stage}) awaiting follow-up"
            exists = await db.scalar(select(NotificationItem).where(NotificationItem.title == title))
            if not exists:
                db.add(
                    NotificationItem(
                        title=title,
                        category="CRM",
                        module_id=6,
                        tab_index=0,
                        is_read=False,
                    )
                )

    contracts = (await db.scalars(select(Contract))).all()
    expiring_contracts: list[str] = []
    for c in contracts:
        if not c.auto_renew_alert:
            continue
        is_expiring = False
        if c.expires_on is not None and c.expires_on <= cutoff_renewal:
            is_expiring = True
            if c.status == "Signed":
                c.status = "Expiring"
        elif c.status == "Expiring":
            is_expiring = True
        if is_expiring:
            expiring_contracts.append(c.document_name)
            title = f"30-day renewal alert: {c.document_name} ({c.counterparty}) expires {c.expires_label}"
            exists = await db.scalar(select(NotificationItem).where(NotificationItem.title == title))
            if not exists:
                db.add(
                    NotificationItem(
                        title=title,
                        category="CRM",
                        module_id=6,
                        tab_index=3,
                        is_read=False,
                    )
                )

    await db.commit()
    return {
        "stale_deals_count": len(stale_deals),
        "stale_deals": stale_deals,
        "expiring_contracts_count": len(expiring_contracts),
        "expiring_contracts": expiring_contracts,
    }


async def serialize_client_360(db: AsyncSession, account: CrmAccount) -> dict[str, Any]:
    """Assemble full Client 360 summary for the drawer."""
    contacts = (
        await db.scalars(select(Contact).where(Contact.account_name == account.name))
    ).all()
    deals = (await db.scalars(select(Deal).where(Deal.account_name == account.name))).all()
    quotes = (
        await db.scalars(select(Quotation).where(Quotation.client_name == account.name))
    ).all()
    contracts = (
        await db.scalars(select(Contract).where(Contract.counterparty.ilike(f"%{account.name.split()[0]}%")))
    ).all()
    projects = (
        await db.scalars(select(Project).where(Project.client_name == account.name))
    ).all()
    token, exp = create_portal_magic_token(account.name, expires_days=14)
    return {
        "id": account.id,
        "name": account.name,
        "gstin": account.gstin,
        "active_projects": len(projects) or account.active_projects,
        "total_billed": account.total_billed,
        "open_tickets": account.open_tickets,
        "portal_path": f"/portal/{token}",
        "portal_expires_at": exp.isoformat(),
        "contacts": [
            {
                "id": c.id,
                "full_name": c.full_name,
                "designation": c.designation,
                "email": c.email,
                "phone": c.phone,
                "linkedin_url": c.linkedin_url,
                "is_primary": c.is_primary,
            }
            for c in contacts
        ],
        "deals": [
            {
                "id": d.id,
                "title": d.title,
                "stage": d.stage,
                "value_inr": float(d.value_inr),
                "probability_pct": d.probability_pct,
            }
            for d in deals
        ],
        "quotations": [
            {"id": q.id, "quote_code": q.quote_code, "value_excl_gst": float(q.value_excl_gst), "status": q.status}
            for q in quotes
        ],
        "contracts": [
            {"id": c.id, "document_name": c.document_name, "contract_type": c.contract_type, "expires_label": c.expires_label, "status": c.status}
            for c in contracts
        ],
    }


async def create_followup_task_from_interaction(
    db: AsyncSession,
    *,
    interaction_id: str,
    title: str | None,
    assignee_name: str,
    priority: str,
    story_points: int,
    actor: User,
    request: Request | None = None,
) -> dict[str, Any]:
    """Create a linked Project sprint task directly from a CRM InteractionLog."""
    log = await db.scalar(select(InteractionLog).where(InteractionLog.id == interaction_id))
    if not log:
        raise HTTPException(status_code=404, detail="Interaction log not found")
    if log.follow_up_task_id:
        return {"already_exists": True, "task_code": log.follow_up_task_id, "interaction_id": log.id}

    prefix = log.account_name.split()[0]
    proj = await db.scalar(select(Project).where(Project.client_name.ilike(f"%{prefix}%")))
    if not proj:
        proj = await db.scalar(select(Project))
    sprint = await db.scalar(select(Sprint).where(Sprint.status == "Active")) or await db.scalar(select(Sprint))

    existing_tasks = (await db.scalars(select(Task))).all()
    next_num = 220 + len(existing_tasks)
    task_code = f"CRM-{next_num}"
    task_title = title.strip() if title and title.strip() else f"Follow-up ({log.account_name}): {log.summary[:65]}"

    task = Task(
        code=task_code,
        project_id=proj.id if proj else "crm-followup",
        sprint_id=sprint.id if sprint else None,
        title=task_title,
        stage="To Do",
        task_type="Follow-Up",
        story_points=story_points,
        priority=priority,
        assignee_name=assignee_name,
    )
    db.add(task)
    log.follow_up_task_id = task_code

    await record_audit(
        db,
        actor=actor,
        module="CRM",
        action="Create CRM follow-up task",
        entity_type="InteractionLog",
        entity_id=log.id,
        new_values={"task_code": task_code, "assignee": assignee_name},
        request=request,
    )
    await db.commit()
    await event_hub.broadcast("projects.task_created", {"code": task_code, "title": task_title})
    return {"already_exists": False, "task_code": task_code, "title": task_title, "interaction_id": log.id}


async def render_portal_invoice_html_for_client(
    db: AsyncSession, account_name: str, invoice_id: str
) -> str:
    """Render HTML invoice only if owned by the token's client account (IDOR guard)."""
    inv = await db.scalar(select(Invoice).where(Invoice.id == invoice_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    first_tok = account_name.split()[0].lower()
    if inv.client_name != account_name and first_tok not in inv.client_name.lower():
        raise HTTPException(status_code=403, detail="Invoice does not belong to portal account")
    items = (await db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))).all()
    payments = (await db.scalars(select(Payment).where(Payment.invoice_id == inv.id))).all()
    cns = (await db.scalars(select(CreditNote).where(CreditNote.invoice_id == inv.id))).all()
    return render_invoice_html(inv, items, payments, cns)
