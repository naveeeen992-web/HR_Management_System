"""Module 8 Pydantic schemas for Hardware Custody, GPU Heartbeat, Cloud Sync, SaaS Licenses, Secrets & Incidents."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class AssetAssignIn(BaseModel):
    holder_name: str = Field(min_length=2, max_length=100)
    condition_notes: str = Field(default="Issued with charger & accessories", max_length=200)


class GpuHeartbeatIn(BaseModel):
    node_name: str = Field(min_length=2, max_length=100)
    gpu_pct: int = Field(ge=0, le=100)
    disk_pct: int = Field(ge=0, le=100)
    ram_pct: int = Field(ge=0, le=100)
    cpu_temp_c: int = Field(default=52, ge=0, le=120)
    services: str | None = None


class CloudSyncIn(BaseModel):
    resource_id: str | None = None
    updated_monthly_cost_inr: Decimal | None = Field(default=None, ge=0)
    sync_source: str = "OCI / Render Billing API"


class SaasLicenseCreateIn(BaseModel):
    tool_name: str = Field(min_length=2, max_length=120)
    vendor: str = Field(min_length=2, max_length=80)
    seat_count: int = Field(default=1, ge=1)
    assigned_to: str = "Core Team"
    monthly_cost_inr: Decimal = Field(default=Decimal("0.00"), ge=0)
    renewal_label: str = "Monthly"
    auto_renew: bool = True


class IncidentCreateIn(BaseModel):
    service_name: str = Field(min_length=2, max_length=100)
    severity: Literal["Critical", "High", "Medium", "Low"] = "High"
    mttr_label: str = Field(default="In Progress", max_length=40)
    root_cause: str = Field(min_length=3, max_length=200)
    timeline_notes: str = ""
    action_items: str = ""
    status: Literal["Investigating", "Mitigated", "Resolved"] = "Investigating"


class IncidentUpdateIn(BaseModel):
    severity: Literal["Critical", "High", "Medium", "Low"] | None = None
    mttr_label: str | None = Field(default=None, max_length=40)
    root_cause: str | None = Field(default=None, max_length=200)
    timeline_notes: str | None = None
    action_items: str | None = None
    status: Literal["Investigating", "Mitigated", "Resolved"] | None = None


class UptimePingTargetIn(BaseModel):
    probes: list[dict[str, str]] = []
