"""Module 10 Pydantic schemas for Auth, 2FA, Sessions, Invites, Custom Roles, Rules, Webhooks & Backups."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class TotpVerifyIn(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class TotpDisableIn(BaseModel):
    password: str = Field(min_length=1)
    code: str | None = None


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class UserInviteIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=120)
    role_name: str = Field(min_length=2, max_length=40)
    temporary_password: str | None = Field(default=None, min_length=8, max_length=128)


class UserStatusIn(BaseModel):
    status: Literal["Active", "Suspended", "Offboarded"]


class ForceResetPasswordIn(BaseModel):
    new_password: str | None = Field(default=None, min_length=8, max_length=128)
    revoke_sessions: bool = True


class KillSessionsIn(BaseModel):
    deactivate_user: bool = False
    reason: str = "Security / Offboarding kill-switch"


class CustomRoleCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=40)
    display_name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=200)
    permissions: list[Literal["F", "W", "R", "S", "N"]] = Field(min_length=10, max_length=10)


class RuleUpdateIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    trigger_event: str | None = Field(default=None, max_length=120)
    condition_expr: str | None = Field(default=None, max_length=200)
    action_expr: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


class WebhookTestIn(BaseModel):
    provider: str = Field(min_length=2, max_length=60)
    event_name: str = Field(min_length=2, max_length=80)
    target_url: str | None = Field(default=None, max_length=300)
    payload: dict[str, Any] = Field(default_factory=dict)
