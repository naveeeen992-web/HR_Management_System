"""Module 2 Router: Finance, Double-Entry Ledger, GST/TDS Invoicing, Reconciliation, Payroll & Grants."""

import base64
import csv
import hashlib
import io
import json
import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.integrations import verify_razorpay_signature
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.core.ws import event_hub
from app.domains.finance.models import (
    Account,
    BankStatementLine,
    CreditNote,
    Expense,
    GrantLedger,
    Invoice,
    InvoiceItem,
    JournalEntry,
    Payment,
    PayrollRun,
    Payslip,
)
from app.domains.finance.schemas import (
    BankCsvImportIn,
    BankLineMatchIn,
    CreditNoteCreateIn,
    ExpenseCreateIn,
    ExpenseReceiptUploadIn,
    GrantSpendIn,
    InvoiceCreateIn,
    InvoicePaymentIn,
)
from app.domains.finance.service import (
    _ensure_account,
    _q,
    approve_or_reject_expense,
    compute_balance_sheet,
    compute_gst_breakdown,
    compute_project_pnl,
    generate_payroll_batch,
    import_bank_statement_csv,
    issue_credit_note,
    post_balanced_journal,
    record_grant_spend,
    record_invoice_payment,
    render_invoice_html,
    render_payslip_html,
    trigger_overdue_ar_reminders,
)
from app.domains.iam_audit.models import User, WebhookDelivery
from app.domains.infra.models import CloudResource
from app.domains.projects.models import Project, TimeLog

router = APIRouter(prefix="/finance", tags=["Module 2: Finance & GST"])


@router.get("/accounts")
async def list_accounts(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List bank, escrow, cash, and GL accounts."""
    return (await db.scalars(select(Account))).all()


@router.get("/journal-entries")
async def list_journal_entries(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List immutable double-entry journal headers."""
    return (await db.scalars(select(JournalEntry))).all()


@router.get("/reconciliation")
async def list_reconciliation(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List imported bank statement lines and cash/bank payment settlements."""
    lines = (await db.scalars(select(BankStatementLine))).all()
    payments = (await db.scalars(select(Payment))).all()
    return {"lines": lines, "payments": payments}


@router.post("/reconciliation/import", status_code=status.HTTP_201_CREATED)
async def import_bank_csv(
    body: BankCsvImportIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Import bank statement CSV rows and auto-match UTR / invoice / expense references."""
    return await import_bank_statement_csv(db, body=body, actor=actor, request=request)


@router.post("/reconciliation/{line_id}/match")
async def match_bank_line(
    line_id: str,
    body: BankLineMatchIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Manually match an imported bank statement line to an ERP reference."""
    line = await db.scalar(select(BankStatementLine).where(BankStatementLine.id == line_id))
    if not line:
        raise HTTPException(status_code=404, detail="Bank statement line not found")
    old_ref = line.matched_reference
    line.matched_reference = body.matched_reference
    line.status = "Matched"
    await record_audit(
        db,
        actor=actor,
        module="Finance",
        action="Match bank statement line",
        entity_type="BankStatementLine",
        entity_id=line.id,
        old_values={"matched_reference": old_ref},
        new_values={"matched_reference": line.matched_reference},
        request=request,
    )
    await db.commit()
    return line


@router.get("/invoices")
async def list_invoices(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = None,
):
    """List GST invoices with optional status filter."""
    stmt = select(Invoice)
    if status_filter:
        stmt = stmt.where(Invoice.status == status_filter)
    return (await db.scalars(stmt)).all()


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
async def create_invoice(
    body: InvoiceCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a GST invoice with validated GSTIN, numeric(14,2) breakup, and double-entry AR journal entry."""
    existing = await db.scalar(
        select(Invoice).where(Invoice.invoice_number == body.invoice_number)
    )
    if existing:
        raise HTTPException(status_code=409, detail="Invoice number already exists")

    raw_subtotal = sum((item.qty * item.rate for item in body.items), Decimal("0.00"))
    math = compute_gst_breakdown(raw_subtotal, body.supply_type)

    inv = Invoice(
        invoice_number=body.invoice_number,
        client_name=body.client_name,
        client_gstin=body.client_gstin,
        project_id=body.project_id,
        supply_type=body.supply_type,
        due_date=body.due_date,
        status=body.status,
        **math,
    )
    db.add(inv)
    await db.flush()

    for item in body.items:
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                description=item.description,
                sac_code=item.sac_code,
                qty=item.qty,
                rate=_q(item.rate),
                line_total=_q(item.qty * item.rate),
            )
        )

    ar_acct = await _ensure_account(db, "AR", "Accounts Receivable")
    rev_acct = await _ensure_account(db, "REVENUE", "Service Revenue")
    await post_balanced_journal(
        db,
        reference=inv.invoice_number,
        description=f"GST Invoice issued to {inv.client_name}",
        lines=[
            (ar_acct, inv.total_amount, Decimal("0.00")),
            (rev_acct, Decimal("0.00"), inv.total_amount),
        ],
    )

    await record_audit(
        db,
        actor=actor,
        module="Finance",
        action="Create invoice",
        entity_type="Invoice",
        entity_id=inv.invoice_number,
        new_values={"total_amount": str(inv.total_amount), "supply_type": inv.supply_type},
        request=request,
    )
    await db.commit()
    return inv


@router.post("/invoices/{invoice_id}/payments", status_code=status.HTTP_201_CREATED)
async def add_invoice_payment(
    invoice_id: str,
    body: InvoicePaymentIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record a partial or full payment against an invoice and post Dr Bank / Cr AR."""
    return await record_invoice_payment(
        db, invoice_id=invoice_id, body=body, actor=actor, request=request
    )


@router.post("/invoices/{invoice_id}/credit-notes", status_code=status.HTTP_201_CREATED)
async def create_credit_note(
    invoice_id: str,
    body: CreditNoteCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Issue a GST Credit Note against an invoice and reverse AR/Revenue."""
    return await issue_credit_note(
        db, invoice_id=invoice_id, body=body, actor=actor, request=request
    )


@router.get("/invoices/{invoice_id}/document", response_class=HTMLResponse)
async def get_invoice_document(
    invoice_id: str,
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Render a branded printable GST Tax Invoice document."""
    inv = await db.scalar(select(Invoice).where(Invoice.id == invoice_id))
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    items = (await db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))).all()
    payments = (await db.scalars(select(Payment).where(Payment.invoice_id == inv.id))).all()
    cns = (await db.scalars(select(CreditNote).where(CreditNote.invoice_id == inv.id))).all()
    return HTMLResponse(content=render_invoice_html(inv, items, payments, cns))


@router.post("/invoices/overdue-reminders")
async def send_overdue_reminders(
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Queue email/notification reminders for all Overdue invoices."""
    return await trigger_overdue_ar_reminders(db, actor)


@router.get("/expenses")
async def list_expenses(
    user: Annotated[User, Depends(require_module_access(2, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List expenses; Self-only roles see only their own submissions."""
    level = await get_role_access_level(db, user.role_name, 2)
    stmt = select(Expense)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(Expense.submitted_by == user.full_name)
    return (await db.scalars(stmt)).all()


@router.post("/expenses/receipt", status_code=status.HTTP_201_CREATED)
async def upload_expense_receipt(
    body: ExpenseReceiptUploadIn,
    request: Request,
    user: Annotated[User, Depends(require_module_access(2, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Receive captured mobile receipt photo (base64), verify integrity, and issue a vault receipt_key."""
    try:
        raw = base64.b64decode(body.content_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid base64 receipt payload") from exc
    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Empty receipt payload")

    digest = hashlib.sha256(raw).hexdigest()
    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "-", body.filename.strip()).strip("-") or "receipt.jpg"
    receipt_key = f"vault/receipts/{uuid4().hex[:10]}-{safe_name}"
    await record_audit(
        db,
        actor=user,
        module="Finance",
        action="Upload expense receipt",
        entity_type="ExpenseReceipt",
        entity_id=receipt_key,
        new_values={"filename": safe_name, "size_bytes": len(raw), "sha256": digest[:16]},
        request=request,
    )
    await db.commit()
    return {
        "receipt_key": receipt_key,
        "filename": safe_name,
        "size_bytes": len(raw),
        "sha256": digest,
        "content_type": body.content_type,
    }


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
async def submit_expense(
    body: ExpenseCreateIn,
    request: Request,
    user: Annotated[User, Depends(require_module_access(2, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Submit an expense claim or vendor bill with optional vendor GSTIN & input GST credit."""
    tds = _q(body.amount * Decimal("0.10")) if body.expense_type == "VENDOR_BILL" else Decimal("0.00")
    exp = Expense(
        reference=f"EXP-{uuid4().hex[:6].upper()}",
        expense_type=body.expense_type,
        category=body.category,
        submitted_by=user.full_name,
        cost_center=body.cost_center,
        amount=_q(body.amount),
        tds_deducted=tds,
        vendor_gstin=body.vendor_gstin,
        input_gst_amount=_q(body.input_gst_amount),
        has_tax_invoice=body.has_tax_invoice,
        receipt_key=body.receipt_key,
        project_id=body.project_id,
        status="Pending",
    )
    db.add(exp)
    await record_audit(
        db,
        actor=user,
        module="Finance",
        action="Submit expense",
        entity_type="Expense",
        entity_id=exp.reference,
        new_values={"amount": str(exp.amount), "cost_center": exp.cost_center, "type": exp.expense_type},
        request=request,
    )
    await db.commit()
    return exp


@router.post("/expenses/{expense_id}/decision")
async def decide_expense(
    expense_id: str,
    decision: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Approve or reject an expense claim or vendor bill, posting GL & NEFT queue on approval."""
    if decision not in ("Approved", "Rejected"):
        raise HTTPException(status_code=400, detail="Decision must be Approved or Rejected")
    exp = await db.scalar(select(Expense).where(Expense.id == expense_id))
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found")
    return await approve_or_reject_expense(
        db, exp=exp, decision=decision, actor=actor, request=request
    )


@router.get("/grant-ledgers")
async def list_grant_ledgers(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return ring-fenced grant sub-ledgers."""
    return (await db.scalars(select(GrantLedger))).all()


@router.post("/grants/{ledger_id}/spend")
async def spend_grant_head(
    ledger_id: str,
    body: GrantSpendIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "W"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record expenditure against a ring-fenced GrantLedger budget head enforcing category caps."""
    return await record_grant_spend(
        db, ledger_id=ledger_id, body=body, actor=actor, request=request
    )


@router.get("/grants/uc")
async def get_grant_uc_pack(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    format: Annotated[Literal["json", "csv"], Query()] = "json",
):
    """Generate CA-ready Grant Statement of Expenditure (SoE) and Utilization Certificate summary or CSV."""
    ledgers = (await db.scalars(select(GrantLedger))).all()
    allocated = sum((g.allocated_amount for g in ledgers), Decimal("0.00"))
    utilized = sum((g.utilized_amount for g in ledgers), Decimal("0.00"))

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Grant Name", "Budget Head", "Allocated (INR)", "Utilized (INR)", "Matching 10% (INR)", "Health"])
        for g in ledgers:
            writer.writerow([
                g.grant_name,
                g.budget_head,
                str(g.allocated_amount),
                str(g.utilized_amount),
                str(_q(g.allocated_amount * Decimal("0.10"))),
                g.health,
            ])
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="grant-soe-uc-pack.csv"'},
        )

    return {
        "allocated_total": str(_q(allocated)),
        "utilized_total": str(_q(utilized)),
        "company_matching_10pct": str(_q(allocated * Decimal("0.10"))),
        "heads": [
            {
                "id": g.id,
                "grant_name": g.grant_name,
                "budget_head": g.budget_head,
                "allocated": str(g.allocated_amount),
                "utilized": str(g.utilized_amount),
                "health": g.health,
            }
            for g in ledgers
        ],
    }


@router.get("/payroll")
async def list_payroll_runs(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List payroll runs and payslip batches."""
    runs = (await db.scalars(select(PayrollRun))).all()
    payslips = (await db.scalars(select(Payslip))).all()
    return {"runs": runs, "payslips": payslips}


@router.post("/payroll/run", status_code=status.HTTP_201_CREATED)
async def run_monthly_payroll(
    period_label: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(2, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate monthly payroll + intern stipends pulling HRMS attendance/LOP, PF, PT & TDS."""
    return await generate_payroll_batch(
        db, period_label=period_label, actor=actor, request=request
    )


@router.get("/payroll/{payslip_id}/document", response_class=HTMLResponse)
async def get_payslip_document(
    payslip_id: str,
    _: Annotated[User, Depends(require_module_access(2, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Render printable salary payslip or intern stipend voucher HTML."""
    ps = await db.scalar(select(Payslip).where(Payslip.id == payslip_id))
    if not ps:
        raise HTTPException(status_code=404, detail="Payslip not found")
    run = await db.scalar(select(PayrollRun).where(PayrollRun.id == ps.payroll_run_id))
    period = run.period_label if run else "Current Period"
    return HTMLResponse(content=render_payslip_html(ps, period))


@router.get("/pnl")
async def get_pnl_summary(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Compute true project-wise P&L comparing Revenue vs Direct Hours + Cloud + Vendor Spend."""
    invoices = (await db.scalars(select(Invoice))).all()
    expenses = (await db.scalars(select(Expense))).all()
    projects = (await db.scalars(select(Project))).all()
    timelogs = (await db.scalars(select(TimeLog))).all()
    clouds = (await db.scalars(select(CloudResource))).all()
    return compute_project_pnl(
        projects=projects,
        invoices=invoices,
        expenses=expenses,
        timelogs=timelogs,
        cloud_resources=clouds,
    )


@router.get("/balance-sheet")
async def get_balance_sheet(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return live Balance Sheet assets, liabilities, and net equity summary."""
    accounts = (await db.scalars(select(Account))).all()
    invoices = (await db.scalars(select(Invoice))).all()
    expenses = (await db.scalars(select(Expense))).all()
    runs = (await db.scalars(select(PayrollRun))).all()
    return compute_balance_sheet(
        accounts=accounts, invoices=invoices, expenses=expenses, payroll_runs=runs
    )


@router.get("/gst/export")
async def export_gst_pack(
    _: Annotated[User, Depends(require_module_access(2, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate CA-ready GSTR-1 JSON, real vendor ITC offset, missing invoice flags, TDS challan & Tally XML."""
    invoices = (await db.scalars(select(Invoice))).all()
    expenses = (await db.scalars(select(Expense))).all()

    taxable = sum((i.subtotal for i in invoices), Decimal("0.00"))
    cgst_out = sum((i.cgst for i in invoices), Decimal("0.00"))
    sgst_out = sum((i.sgst for i in invoices), Decimal("0.00"))
    igst_out = sum((i.igst for i in invoices), Decimal("0.00"))
    out_total = cgst_out + sgst_out + igst_out

    itc_total = sum(
        (e.input_gst_amount for e in expenses if e.status != "Rejected" and e.has_tax_invoice),
        Decimal("0.00"),
    )
    itc_cgst = _q(itc_total / Decimal("2"))
    itc_sgst = _q(itc_total - itc_cgst)
    net_gst = max(Decimal("0.00"), _q(out_total - itc_total))
    missing_tax_inv = [
        e.reference for e in expenses if e.expense_type == "VENDOR_BILL" and not e.has_tax_invoice
    ]
    tds_ar = sum((i.tds_amount for i in invoices), Decimal("0.00"))
    tds_ap = sum((e.tds_deducted for e in expenses if e.status != "Rejected"), Decimal("0.00"))

    return {
        "gstr1": {
            "taxable_value": str(_q(taxable)),
            "cgst": str(_q(cgst_out)),
            "sgst": str(_q(sgst_out)),
            "igst": str(_q(igst_out)),
            "invoice_count": len(invoices),
        },
        "itc": {
            "total_itc": str(_q(itc_total)),
            "cgst_itc": str(itc_cgst),
            "sgst_itc": str(itc_sgst),
            "net_gst_payable": str(net_gst),
            "missing_tax_invoices": missing_tax_inv,
        },
        "tds_receivable_total": str(_q(tds_ar)),
        "tds_payable_challan_total": str(_q(tds_ap)),
        "tally_xml_preview": f'<ENVELOPE><HEADER><TALLYREQUEST>Import Data</TALLYREQUEST></HEADER><VOUCHERS count="{len(invoices) + len(expenses)}" net_gst="{net_gst}"/></ENVELOPE>',
    }


@router.post("/webhooks/razorpay", status_code=status.HTTP_200_OK)
async def ingest_razorpay_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_razorpay_signature: Annotated[str | None, Header()] = None,
):
    """Verify Razorpay/UPI webhook HMAC-SHA256 signature and settle matching GST Invoice idempotently."""
    raw_body = await request.body()
    if not verify_razorpay_signature(raw_body, x_razorpay_signature):
        raise HTTPException(status_code=401, detail="Invalid Razorpay webhook signature")

    payload = json.loads(raw_body.decode("utf-8"))
    event_name = str(payload.get("event") or "payment.captured")
    pay_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    pay_id = str(pay_entity.get("id") or f"rzp_{uuid4().hex[:10]}")
    notes = pay_entity.get("notes") or {}
    invoice_ref = str(notes.get("invoice_number") or pay_entity.get("description") or "").strip()
    amount_paise = pay_entity.get("amount") or 0
    amount_inr = _q(Decimal(str(amount_paise)) / Decimal("100"))
    method_label = "UPI" if str(pay_entity.get("method", "upi")).lower() == "upi" else "NEFT"
    utr_ref = f"RZP-{pay_id}"

    existing_pay = await db.scalar(select(Payment).where(Payment.utr_reference == utr_ref))
    if existing_pay:
        return {"status": "already_processed", "utr_reference": utr_ref, "event": event_name}

    settled_info: dict[str, str] = {"status": "logged", "event": event_name, "utr_reference": utr_ref}
    if invoice_ref and amount_inr > 0:
        inv = await db.scalar(select(Invoice).where(Invoice.invoice_number == invoice_ref))
        if inv:
            actor = await db.scalar(select(User).where(User.role_name.in_(("Founder", "Admin", "Finance"))))
            if actor:
                res = await record_invoice_payment(
                    db,
                    invoice_id=inv.id,
                    body=InvoicePaymentIn(
                        amount=amount_inr,
                        payment_mode=method_label,  # type: ignore[arg-type]
                        utr_reference=utr_ref,
                        payment_date=date.today().strftime("%b %d"),
                    ),
                    actor=actor,
                    request=request,
                )
                settled_info.update(
                    {
                        "status": "settled",
                        "invoice_number": inv.invoice_number,
                        "invoice_status": res["invoice_status"],
                        "remaining_balance": res["remaining_balance"],
                    }
                )
                await event_hub.broadcast(
                    "finance.payment_captured",
                    {"invoice_number": inv.invoice_number, "utr": utr_ref, "amount": str(amount_inr)},
                )

    db.add(
        WebhookDelivery(
            provider="Razorpay / UPI",
            event_name=event_name,
            status="200 OK · Live",
            payload_summary=f"{utr_ref} · {invoice_ref or 'unmatched'} · ₹{amount_inr}",
        )
    )
    await db.commit()
    return settled_info
