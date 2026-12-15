"""Module 8 Router: Hardware Custody, Handover PDF, GPU Heartbeat, Cloud P&L Sync, Uptime, Secrets & Incidents."""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rbac import ACCESS_RANK, get_role_access_level, require_module_access
from app.domains.iam_audit.models import User
from app.domains.infra.models import (
    AssetAssignment,
    CloudResource,
    DomainSslLicense,
    HardwareAsset,
    Incident,
    SaasLicense,
    SecretMetadata,
    ServerGpuNode,
)
from app.domains.infra.schemas import (
    AssetAssignIn,
    CloudSyncIn,
    GpuHeartbeatIn,
    IncidentCreateIn,
    IncidentUpdateIn,
    SaasLicenseCreateIn,
    UptimePingTargetIn,
)
from app.domains.infra.service import (
    build_asset_handover_pdf,
    execute_cloud_cost_sync,
    execute_uptime_health_checks,
    record_node_heartbeat,
    trigger_offboarding_secret_checklist,
)

router = APIRouter(prefix="/infra", tags=["Module 8: IT & DevOps"])


@router.get("/hardware")
async def list_hardware(
    user: Annotated[User, Depends(require_module_access(8, "S"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List hardware assets; Self-only interns see only their assigned device."""
    level = await get_role_access_level(db, user.role_name, 8)
    stmt = select(HardwareAsset)
    if ACCESS_RANK[level] < ACCESS_RANK["R"]:
        stmt = stmt.where(HardwareAsset.holder_name == user.full_name)
    return (await db.scalars(stmt)).all()


@router.get("/hardware/{asset_id}/assignments")
async def list_asset_assignments(
    asset_id: str,
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return full custody assignment history for a hardware asset."""
    return (
        await db.scalars(
            select(AssetAssignment)
            .where(AssetAssignment.asset_id == asset_id)
            .order_by(desc(AssetAssignment.assigned_at))
        )
    ).all()


@router.post("/hardware/{asset_id}/assign", status_code=status.HTTP_201_CREATED)
async def assign_hardware_asset(
    asset_id: str,
    body: AssetAssignIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Assign hardware asset custody to an employee or intern."""
    asset = await db.scalar(select(HardwareAsset).where(HardwareAsset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail="Hardware asset not found")

    active_prev = (
        await db.scalars(
            select(AssetAssignment).where(
                AssetAssignment.asset_id == asset_id,
                AssetAssignment.status == "Active",
            )
        )
    ).all()
    for prev in active_prev:
        prev.status = "Returned"
        prev.returned_at = datetime.now(UTC)

    old_holder = asset.holder_name
    asset.holder_name = body.holder_name
    asset.status = "Active"
    assignment = AssetAssignment(
        asset_id=asset.id,
        asset_name=asset.asset_name,
        holder_name=body.holder_name,
        assigned_by=actor.full_name,
        condition_notes=body.condition_notes,
        status="Active",
    )
    db.add(assignment)
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Assign hardware custody",
        entity_type="HardwareAsset",
        entity_id=asset.asset_name,
        old_values={"holder": old_holder},
        new_values={"holder": body.holder_name},
        request=request,
    )
    await db.commit()
    return {"asset": asset, "assignment": assignment}


@router.post("/hardware/{asset_id}/return")
async def mark_hardware_returned(
    asset_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Mark a company hardware asset returned to IT custody (unblocks HRMS offboarding)."""
    asset = await db.scalar(select(HardwareAsset).where(HardwareAsset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail="Hardware asset not found")
    old_holder = asset.holder_name
    asset.holder_name = "IT Custody"
    asset.status = "Returned"
    active_assignments = (
        await db.scalars(
            select(AssetAssignment).where(
                AssetAssignment.asset_id == asset.id,
                AssetAssignment.status == "Active",
            )
        )
    ).all()
    for aa in active_assignments:
        aa.status = "Returned"
        aa.returned_at = datetime.now(UTC)

    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Hardware returned",
        entity_type="HardwareAsset",
        entity_id=asset.asset_name,
        old_values={"holder": old_holder},
        new_values={"holder": "IT Custody", "status": "Returned"},
        request=request,
    )
    await db.commit()
    return asset


@router.get("/hardware/{asset_id}/handover-pdf")
async def download_asset_handover_pdf(
    asset_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate and download IT Asset Handover & Custody Receipt PDF."""
    asset = await db.scalar(select(HardwareAsset).where(HardwareAsset.id == asset_id))
    if not asset:
        raise HTTPException(status_code=404, detail="Hardware asset not found")
    assignment = await db.scalar(
        select(AssetAssignment)
        .where(AssetAssignment.asset_id == asset.id)
        .order_by(desc(AssetAssignment.assigned_at))
    )
    if assignment:
        assignment.handover_pdf_issued = True
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Download Asset Handover PDF",
        entity_type="HardwareAsset",
        entity_id=asset.asset_name,
        new_values={"holder": asset.holder_name},
        request=request,
    )
    await db.commit()
    pdf_bytes = build_asset_handover_pdf(asset, assignment)
    safe_sn = asset.serial_number.lower().replace(" ", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="asset-handover-{safe_sn}.pdf"'},
    )


@router.get("/nodes")
async def list_nodes(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List local GPU nodes and workstations."""
    return (await db.scalars(select(ServerGpuNode))).all()


@router.post("/nodes/heartbeat", status_code=status.HTTP_201_CREATED)
async def ingest_node_heartbeat(
    body: GpuHeartbeatIn,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_infra_secret: Annotated[str | None, Header()] = None,
    authorization: Annotated[str | None, Header()] = None,
):
    """Ingest GPU/workstation telemetry heartbeat; triggers >85% disk critical alerts."""
    settings = get_settings()
    if x_infra_secret != settings.visiongate_webhook_secret and not authorization:
        raise HTTPException(status_code=401, detail="Missing node agent secret or bearer token")
    return await record_node_heartbeat(
        db,
        node_name=body.node_name,
        gpu_pct=body.gpu_pct,
        disk_pct=body.disk_pct,
        ram_pct=body.ram_pct,
        cpu_temp_c=body.cpu_temp_c,
        services=body.services,
    )


@router.get("/cloud")
async def list_cloud_resources(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List cloud & hosting resources with monthly INR spend."""
    return (await db.scalars(select(CloudResource))).all()


@router.post("/cloud/sync")
async def sync_cloud_costs_to_pnl(
    body: CloudSyncIn,
    actor: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Sync cloud resources spend and feed updated figures into Finance Project P&L."""
    return await execute_cloud_cost_sync(
        db,
        resource_id=body.resource_id,
        updated_monthly_cost_inr=body.updated_monthly_cost_inr,
        sync_source=body.sync_source,
        actor=actor,
    )


@router.get("/domains")
async def list_domains_ssl(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List domain, SSL, and SaaS license expiry countdowns."""
    return (await db.scalars(select(DomainSslLicense))).all()


@router.get("/saas-licenses")
async def list_saas_licenses(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List SaaS subscription seats & monthly recurring spend."""
    return (await db.scalars(select(SaasLicense))).all()


@router.post("/saas-licenses", status_code=status.HTTP_201_CREATED)
async def create_saas_license(
    body: SaasLicenseCreateIn,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Register a SaaS tool license seat allocation."""
    lic = SaasLicense(**body.model_dump())
    db.add(lic)
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Add SaaS license",
        entity_type="SaasLicense",
        entity_id=lic.tool_name,
        new_values={"seats": lic.seat_count, "monthly_cost_inr": str(lic.monthly_cost_inr)},
    )
    await db.commit()
    return lic


@router.get("/secrets")
async def list_secrets_metadata(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return zero-plaintext encrypted secret metadata index."""
    return (await db.scalars(select(SecretMetadata))).all()


@router.post("/secrets/{secret_id}/rotate")
async def rotate_secret_metadata(
    secret_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Record zero-plaintext secret rotation timestamp."""
    secret = await db.scalar(select(SecretMetadata).where(SecretMetadata.id == secret_id))
    if not secret:
        raise HTTPException(status_code=404, detail="Secret key not found")
    secret.last_rotated = "0 days"
    secret.last_rotated_on = date.today()
    secret.status = "Active"
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Rotate secret metadata",
        entity_type="SecretMetadata",
        entity_id=secret.key_name,
        new_values={"last_rotated": "0 days"},
        request=request,
    )
    await db.commit()
    return secret


@router.post("/secrets/rotation-sweep")
async def run_secret_rotation_sweep(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    person_name: str | None = None,
):
    """Check 90-day secret rotation policy & offline GPU nodes."""
    return await trigger_offboarding_secret_checklist(db, person_name=person_name)


@router.post("/uptime/ping")
async def run_uptime_ping_probe(
    body: UptimePingTargetIn,
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Execute automated uptime health-check probes and open incidents on degraded targets."""
    return await execute_uptime_health_checks(db, probes=body.probes or None)


@router.get("/incidents")
async def list_incidents(
    _: Annotated[User, Depends(require_module_access(8, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List service uptime post-mortems."""
    return (await db.scalars(select(Incident))).all()


@router.post("/incidents", status_code=status.HTTP_201_CREATED)
async def create_incident(
    body: IncidentCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Log a new production uptime Incident Post-Mortem."""
    existing = (await db.scalars(select(Incident))).all()
    code = f"INC-{20 + len(existing):03d}"
    inc = Incident(code=code, **body.model_dump())
    db.add(inc)
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Create incident post-mortem",
        entity_type="Incident",
        entity_id=code,
        new_values={"service": body.service_name, "severity": body.severity, "status": body.status},
        request=request,
    )
    await db.commit()
    return inc


@router.patch("/incidents/{incident_id}")
async def update_incident(
    incident_id: str,
    body: IncidentUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(8, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update Incident Post-Mortem root cause, MTTR, timeline, action items, or resolution status."""
    inc = await db.scalar(select(Incident).where(Incident.id == incident_id))
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    for field, val in body.model_dump(exclude_none=True).items():
        setattr(inc, field, val)
    await record_audit(
        db,
        actor=actor,
        module="IT & DevOps",
        action="Update incident post-mortem",
        entity_type="Incident",
        entity_id=inc.code,
        new_values=body.model_dump(exclude_none=True),
        request=request,
    )
    await db.commit()
    return inc
