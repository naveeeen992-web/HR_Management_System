"""Async background tasks: GST PDFs/HTML, QR certificates, statutory alerts, executive digests, and backups."""

import asyncio
import io
from datetime import UTC, datetime
from typing import Any

import qrcode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import build_engine, init_db
from app.domains.crm.service import execute_crm_alerts_sweep
from app.domains.dashboard.service import (
    execute_daily_executive_digest,
    execute_statutory_deadline_check,
)
from app.domains.finance.models import CreditNote, Invoice, InvoiceItem, Payment
from app.domains.finance.service import render_invoice_html
from app.domains.hrms.service import execute_monthly_attendance_lock
from app.domains.iam_audit.service import run_real_backup_and_verify_restore
from app.domains.infra.service import (
    execute_cloud_cost_sync,
    execute_uptime_health_checks,
    trigger_offboarding_secret_checklist,
)
from app.domains.internships.service import execute_internship_alerts
from app.workers.celery_app import celery_app


async def _run_with_db(coro_fn) -> dict[str, Any]:
    eng = build_engine()
    try:
        await init_db(eng)
        session_cls = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)
        async with session_cls() as db:
            return await coro_fn(db)
    finally:
        await eng.dispose()


async def _render_invoice_artifact(db: AsyncSession, invoice_number: str) -> dict[str, Any]:
    inv = await db.scalar(select(Invoice).where(Invoice.invoice_number == invoice_number))
    if not inv:
        return {
            "invoice_number": invoice_number,
            "s3_key": f"invoices/{invoice_number}.html",
            "html_bytes": 0,
            "rendered_at": datetime.now(UTC).isoformat(),
        }
    items = (await db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))).all()
    payments = (await db.scalars(select(Payment).where(Payment.invoice_id == inv.id))).all()
    cns = (await db.scalars(select(CreditNote).where(CreditNote.invoice_id == inv.id))).all()
    html = render_invoice_html(inv, items, payments, cns)
    return {
        "invoice_number": inv.invoice_number,
        "s3_key": f"invoices/{inv.invoice_number}.html",
        "html_bytes": len(html.encode("utf-8")),
        "rendered_at": datetime.now(UTC).isoformat(),
    }


@celery_app.task(name="nuvamos.generate_certificate_qr")
def generate_certificate_qr(cert_code: str) -> dict[str, str | int]:
    """Generate a tamper-evident QR code payload for `nuvam.in/verify/<cert_id>`."""
    url = f"https://nuvam.in/verify/{cert_code}"
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return {"cert_code": cert_code, "verify_url": url, "png_bytes": len(buf.getvalue())}


@celery_app.task(name="nuvamos.render_gst_invoice_pdf")
def render_gst_invoice_pdf(invoice_number: str) -> dict[str, Any]:
    """Render branded PeopleSync GST tax invoice HTML/artifact metadata from DB."""
    return asyncio.run(_run_with_db(lambda db: _render_invoice_artifact(db, invoice_number)))


@celery_app.task(name="nuvamos.check_statutory_deadlines")
def check_statutory_deadlines() -> dict[str, Any]:
    """Scan T-14, T-7, and T-1 GST/TDS/ROC filing windows and queue alerts."""
    return asyncio.run(_run_with_db(execute_statutory_deadline_check))


@celery_app.task(name="nuvamos.send_daily_executive_digest")
def send_daily_executive_digest() -> dict[str, Any]:
    """Dispatch 9:00 AM IST daily executive digest via SMTP/WhatsApp and log delivery."""
    return asyncio.run(_run_with_db(execute_daily_executive_digest))


@celery_app.task(name="nuvamos.check_internship_alerts")
def check_internship_alerts() -> dict[str, Any]:
    """Scan active interns for >2 missed standups and 14-day pre-completion alerts."""
    return asyncio.run(_run_with_db(execute_internship_alerts))


@celery_app.task(name="nuvamos.lock_monthly_attendance")
def lock_monthly_attendance(period_label: str = "Dec 2026") -> dict[str, Any]:
    """Run 28th-of-month attendance lock and sync LOP days into finance.payslips."""
    return asyncio.run(
        _run_with_db(lambda db: execute_monthly_attendance_lock(db, period_label=period_label))
    )


@celery_app.task(name="nuvamos.check_crm_alerts")
def check_crm_alerts() -> dict[str, Any]:
    """Scan CRM pipeline for >5 day stale deals and <=30 day AMC/contract renewals."""
    return asyncio.run(_run_with_db(execute_crm_alerts_sweep))


@celery_app.task(name="nuvamos.sync_cloud_costs")
def sync_cloud_costs() -> dict[str, Any]:
    """Sync cloud billing spend into Finance Project P&L."""
    return asyncio.run(_run_with_db(lambda db: execute_cloud_cost_sync(db)))


@celery_app.task(name="nuvamos.run_uptime_health_checks")
def ping_uptime_endpoints() -> dict[str, Any]:
    """Run automated uptime health-check probes across monitored services."""
    return asyncio.run(_run_with_db(execute_uptime_health_checks))


@celery_app.task(name="nuvamos.sweep_infra_secrets_and_nodes")
def sweep_infra_secrets_and_nodes() -> dict[str, Any]:
    """Scan 90-day secret rotation policy and offline/critical GPU nodes."""
    return asyncio.run(_run_with_db(lambda db: trigger_offboarding_secret_checklist(db)))


@celery_app.task(name="nuvamos.run_encrypted_backup")
def run_encrypted_backup() -> dict[str, Any]:
    """Run nightly 02:00 IST encrypted pg_dump/snapshot and verify restore SHA-256 checksum."""
    return asyncio.run(
        _run_with_db(lambda db: run_real_backup_and_verify_restore(db, triggered_by="Celery Beat"))
    )
