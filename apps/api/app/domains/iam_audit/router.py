"""Module 10 Router: Auth (JWT + HttpOnly Refresh + 2FA), Users, RBAC Matrix, Rules, Audit Logs."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.rbac import (
    DEFAULT_RBAC_MATRIX,
    MODULE_NAMES,
    get_current_user,
    require_module_access,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
    verify_totp,
)
from app.domains.finance.models import Invoice
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    NotificationItem,
    RolePermission,
    User,
    UserSession,
    WebhookDelivery,
)
from app.workers.tasks import run_encrypted_backup

auth_router = APIRouter(prefix="/auth", tags=["Authentication"])
admin_router = APIRouter(prefix="/admin", tags=["Module 10: Admin & Audit"])


class LoginIn(BaseModel):
    email: str
    password: str
    totp_code: str | None = None


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=8)
    role_name: str = "Intern"


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role_name: str
    mfa_enabled: bool
    status: str


class RbacCellUpdate(BaseModel):
    role_name: str
    module_id: int = Field(ge=1, le=10)
    access_level: str = Field(pattern="^[FWRSN]$")


class UserCreateIn(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=8)
    role_name: str


class RuleCreateIn(BaseModel):
    name: str
    trigger_event: str
    condition_expr: str
    action_expr: str


async def _build_rbac_dict(db: AsyncSession) -> dict[str, list[str]]:
    matrix = {role: list(levels) for role, levels in DEFAULT_RBAC_MATRIX.items()}
    rows = (await db.scalars(select(RolePermission))).all()
    for row in rows:
        if row.role_name in matrix and 1 <= row.module_id <= 10:
            matrix[row.role_name][row.module_id - 1] = row.access_level
    return matrix


@auth_router.post("/login")
async def login(
    body: LoginIn,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Authenticate via email/password (+ optional TOTP), issue JWT + HttpOnly refresh cookie."""
    clean_email = body.email.strip().lower()
    user = await db.scalar(
        select(User).where(User.email == clean_email, User.deleted_at.is_(None))
    )
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    if user.status != "Active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account inactive")
    if user.mfa_enabled and user.mfa_secret:
        if not body.totp_code or not verify_totp(user.mfa_secret, body.totp_code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid TOTP 2FA code required"
            )

    access_token = create_access_token(user.id, user.role_name)
    refresh_token = create_refresh_token(user.id, user.role_name)
    user.last_active_at = datetime.now(UTC)

    ip = request.client.host if request.client else "127.0.0.1"
    db.add(UserSession(user_id=user.id, ip_address=ip))
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="Login",
        entity_type="UserSession",
        entity_id=user.id,
        new_values={"role": user.role_name},
        request=request,
    )
    await db.commit()

    response.set_cookie(
        key="nuvam_refresh",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        max_age=7 * 86400,
    )
    matrix = await _build_rbac_dict(db)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role_name=user.role_name,
            mfa_enabled=user.mfa_enabled,
            status=user.status,
        ),
        "rbac_matrix": matrix,
    }


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_user(
    body: RegisterIn,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new user credential record in PostgreSQL and issue an authenticated session."""
    clean_email = body.email.strip().lower()
    if body.role_name not in DEFAULT_RBAC_MATRIX:
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'")
    if body.role_name in ("Founder", "Admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Founder and Admin accounts must be provisioned by an existing Admin.",
        )
    existing = await db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=clean_email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(body.password),
        role_name=body.role_name,
        mfa_enabled=False,
        status="Active",
        last_active_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()

    ip = request.client.host if request.client else "127.0.0.1"
    db.add(UserSession(user_id=user.id, ip_address=ip))
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="Register user",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "role": user.role_name},
        request=request,
    )
    await db.commit()

    access_token = create_access_token(user.id, user.role_name)
    refresh_token = create_refresh_token(user.id, user.role_name)
    response.set_cookie(
        key="nuvam_refresh",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        max_age=7 * 86400,
    )
    matrix = await _build_rbac_dict(db)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role_name=user.role_name,
            mfa_enabled=user.mfa_enabled,
            status=user.status,
        ),
        "rbac_matrix": matrix,
    }


@auth_router.post("/refresh")
async def refresh_access_token(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Rotate short-lived access token using HttpOnly refresh cookie."""
    token = request.cookies.get("nuvam_refresh")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    try:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")
        user_id = str(payload["sub"])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user or user.status != "Active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    return {"access_token": create_access_token(user.id, user.role_name), "token_type": "bearer"}


@auth_router.post("/logout")
async def logout(response: Response):
    """Clear HttpOnly refresh cookie."""
    response.delete_cookie("nuvam_refresh")
    return {"status": "logged_out"}


@auth_router.get("/me")
async def get_me(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return authenticated user profile and live RBAC permissions."""
    matrix = await _build_rbac_dict(db)
    return {
        "user": UserOut(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role_name=user.role_name,
            mfa_enabled=user.mfa_enabled,
            status=user.status,
        ),
        "permissions": matrix.get(user.role_name, ["N"] * 10),
        "rbac_matrix": matrix,
    }


@admin_router.get("/users")
async def list_users(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List directory users (requires Admin & Audit Read)."""
    users = (await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()
    return [
        UserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role_name=u.role_name,
            mfa_enabled=u.mfa_enabled,
            status=u.status,
        )
        for u in users
    ]


@admin_router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Provision a new NuvamOS user account (requires Admin Full)."""
    if body.role_name not in DEFAULT_RBAC_MATRIX:
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'")
    existing = await db.scalar(select(User).where(User.email == body.email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=body.email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role_name=body.role_name,
        mfa_enabled=body.role_name in ("Founder", "Admin", "Finance"),
    )
    db.add(user)
    await db.flush()
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Provision user",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "role": user.role_name},
        request=request,
    )
    await db.commit()
    return {"id": user.id, "email": user.email, "role_name": user.role_name}


@admin_router.get("/rbac")
async def get_rbac_matrix(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return full module x role RBAC matrix."""
    return {"modules": list(MODULE_NAMES), "matrix": await _build_rbac_dict(db)}


@admin_router.put("/rbac")
async def update_rbac_cell(
    body: RbacCellUpdate,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a module x role permission cell and log JSON diff."""
    existing = await db.scalar(
        select(RolePermission).where(
            RolePermission.role_name == body.role_name,
            RolePermission.module_id == body.module_id,
        )
    )
    old_val = existing.access_level if existing else DEFAULT_RBAC_MATRIX.get(body.role_name, ["N"] * 10)[body.module_id - 1]
    if existing:
        existing.access_level = body.access_level
    else:
        db.add(
            RolePermission(
                role_name=body.role_name,
                module_id=body.module_id,
                module_name=MODULE_NAMES[body.module_id - 1],
                access_level=body.access_level,
            )
        )
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Permission change",
        entity_type="RolePermission",
        entity_id=f"{body.role_name}:{body.module_id}",
        old_values={"access_level": old_val},
        new_values={"access_level": body.access_level},
        request=request,
    )
    await db.commit()
    return {"role_name": body.role_name, "module_id": body.module_id, "access_level": body.access_level}


@admin_router.get("/rules")
async def list_rules(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List workflow automation rules."""
    return (await db.scalars(select(AutomationRule))).all()


@admin_router.post("/rules", status_code=status.HTTP_201_CREATED)
async def create_rule(
    body: RuleCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a Trigger -> Condition -> Action automation rule."""
    rule = AutomationRule(**body.model_dump())
    db.add(rule)
    await db.flush()
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Create rule",
        entity_type="AutomationRule",
        entity_id=rule.id,
        new_values=body.model_dump(),
        request=request,
    )
    await db.commit()
    return rule


@admin_router.get("/audit-logs")
async def list_audit_logs(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 50,
):
    """Read immutable JSON-diff audit stream."""
    stmt = select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(min(limit, 200))
    return (await db.scalars(stmt)).all()


@admin_router.get("/notifications")
async def list_notifications(
    _: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return user notifications."""
    return (await db.scalars(select(NotificationItem))).all()


@admin_router.post("/notifications/{notif_id}/read")
async def mark_notification_read(
    notif_id: str,
    _: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Mark a notification as read."""
    item = await db.scalar(select(NotificationItem).where(NotificationItem.id == notif_id))
    if not item:
        raise HTTPException(status_code=404, detail="Notification not found")
    item.is_read = True
    await db.commit()
    return {"id": item.id, "is_read": True}


@admin_router.post("/rules/{rule_id}/test")
async def dry_run_rule(
    rule_id: str,
    _: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Dry-run an automation rule against live overdue invoices."""
    rule = await db.scalar(select(AutomationRule).where(AutomationRule.id == rule_id))
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    overdue = (await db.scalars(select(Invoice).where(Invoice.status == "Overdue"))).all()
    return {
        "rule": rule.name,
        "matched_entities": [i.invoice_number for i in overdue],
        "match_count": len(overdue),
    }


@admin_router.get("/webhooks")
async def list_webhooks(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List inbound/outbound webhook deliveries."""
    return (await db.scalars(select(WebhookDelivery))).all()


@admin_router.post("/backups/trigger")
async def trigger_backup(
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Trigger an encrypted PostgreSQL backup snapshot job."""
    res = run_encrypted_backup()
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Trigger backup",
        entity_type="Backup",
        entity_id="PG-SNAPSHOT",
        new_values=res,
        request=request,
    )
    await db.commit()
    return res

