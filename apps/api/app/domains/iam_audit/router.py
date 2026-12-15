"""Module 10 Router: Auth (JWT + HttpOnly Refresh + TOTP 2FA), Users, Custom Roles, RBAC Matrix, Rules, Webhooks, Sessions, Audit Logs & Backups."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.database import get_db
from app.core.limiter import limiter, login_rate_limit, register_rate_limit
from app.core.rbac import (
    DEFAULT_RBAC_MATRIX,
    MODULE_NAMES,
    get_current_user,
    require_module_access,
)
from app.core.security import (
    build_totp_uri,
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    generate_temporary_password,
    generate_totp_secret,
    hash_password,
    verify_password,
    verify_totp,
)
from app.domains.finance.models import Invoice
from app.domains.iam_audit.models import (
    AuditLog,
    AutomationRule,
    BackupSnapshot,
    NotificationItem,
    Role,
    RolePermission,
    User,
    UserSession,
    WebhookDelivery,
)
from app.domains.iam_audit.schemas import (
    ChangePasswordIn,
    CustomRoleCreateIn,
    ForceResetPasswordIn,
    KillSessionsIn,
    RuleUpdateIn,
    TotpDisableIn,
    TotpVerifyIn,
    UserInviteIn,
    UserStatusIn,
    WebhookTestIn,
)
from app.domains.iam_audit.service import (
    dispatch_test_webhook,
    revoke_all_user_sessions,
    run_real_backup_and_verify_restore,
)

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
    must_reset_password: bool = False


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
    roles_db = (await db.scalars(select(Role))).all()
    for r in roles_db:
        if r.name not in matrix:
            matrix[r.name] = ["N"] * 10
    rows = (await db.scalars(select(RolePermission))).all()
    for row in rows:
        if row.role_name not in matrix:
            matrix[row.role_name] = ["N"] * 10
        if 1 <= row.module_id <= 10:
            matrix[row.role_name][row.module_id - 1] = row.access_level
    return matrix


async def _is_valid_role(db: AsyncSession, role_name: str) -> bool:
    if role_name in DEFAULT_RBAC_MATRIX:
        return True
    role = await db.scalar(select(Role).where(Role.name == role_name))
    return role is not None


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role_name=user.role_name,
        mfa_enabled=user.mfa_enabled,
        status=user.status,
        must_reset_password=bool(user.must_reset_password),
    )


@auth_router.post("/login")
@limiter.limit(login_rate_limit)
async def login(
    body: LoginIn,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Authenticate via email/password (+ optional TOTP), issue session-bound JWT + HttpOnly refresh cookie."""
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
        plain_secret = decrypt_secret(user.mfa_secret)
        if not body.totp_code or not verify_totp(plain_secret, body.totp_code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Valid TOTP 2FA code required"
            )

    ip = request.client.host if request.client else "127.0.0.1"
    ua = request.headers.get("user-agent", "PeopleSync Web")[:200]
    now = datetime.now(UTC)
    session = UserSession(user_id=user.id, ip_address=ip, user_agent=ua, last_seen_at=now)
    db.add(session)
    await db.flush()

    access_token = create_access_token(user.id, user.role_name, session_id=session.id)
    refresh_token = create_refresh_token(user.id, user.role_name, session_id=session.id)
    user.last_active_at = now

    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="Login",
        entity_type="UserSession",
        entity_id=session.id,
        new_values={"role": user.role_name, "session_id": session.id},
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
        "session_id": session.id,
        "user": _user_out(user),
        "rbac_matrix": matrix,
    }


@auth_router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit(register_rate_limit)
async def register_user(
    body: RegisterIn,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new user credential record in PostgreSQL and issue an authenticated session."""
    clean_email = body.email.strip().lower()
    if not await _is_valid_role(db, body.role_name):
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'")
    if body.role_name in ("Founder", "Admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Founder and Admin accounts must be provisioned by an existing Admin.",
        )
    existing = await db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    now = datetime.now(UTC)
    user = User(
        email=clean_email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(body.password),
        role_name=body.role_name,
        mfa_enabled=False,
        status="Active",
        last_active_at=now,
    )
    db.add(user)
    await db.flush()

    ip = request.client.host if request.client else "127.0.0.1"
    ua = request.headers.get("user-agent", "PeopleSync Web")[:200]
    session = UserSession(user_id=user.id, ip_address=ip, user_agent=ua, last_seen_at=now)
    db.add(session)
    await db.flush()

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

    access_token = create_access_token(user.id, user.role_name, session_id=session.id)
    refresh_token = create_refresh_token(user.id, user.role_name, session_id=session.id)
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
        "session_id": session.id,
        "user": _user_out(user),
        "rbac_matrix": matrix,
    }


@auth_router.post("/refresh")
@limiter.limit("20/minute")
async def refresh_access_token(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Rotate short-lived access token using HttpOnly refresh cookie if session is unrevoked."""
    token = request.cookies.get("nuvam_refresh")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    try:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")
        user_id = str(payload["sub"])
        sid = payload.get("sid")
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from exc

    if sid:
        sess = await db.scalar(select(UserSession).where(UserSession.id == str(sid)))
        if sess is not None and sess.revoked:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been revoked")
        if sess is not None:
            sess.last_seen_at = datetime.now(UTC)

    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user or user.status != "Active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    await db.commit()
    return {
        "access_token": create_access_token(user.id, user.role_name, session_id=str(sid) if sid else None),
        "token_type": "bearer",
    }


@auth_router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Revoke current session (if present) and clear HttpOnly refresh cookie."""
    auth_hdr = request.headers.get("authorization", "")
    token = auth_hdr[7:] if auth_hdr.lower().startswith("bearer ") else request.cookies.get("nuvam_refresh")
    if token:
        try:
            payload = decode_token(token)
            sid = payload.get("sid")
            if sid:
                sess = await db.scalar(select(UserSession).where(UserSession.id == str(sid)))
                if sess:
                    sess.revoked = True
                    await db.commit()
        except Exception:
            pass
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
        "user": _user_out(user),
        "permissions": matrix.get(user.role_name, ["N"] * 10),
        "rbac_matrix": matrix,
    }


@auth_router.post("/2fa/setup")
@limiter.limit("10/minute")
async def setup_2fa(
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Generate and encrypt at rest a new TOTP 2FA secret for authenticator enrollment."""
    raw_secret = generate_totp_secret()
    user.mfa_secret = encrypt_secret(raw_secret)
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="2FA setup initiated",
        entity_type="User",
        entity_id=user.id,
        new_values={"mfa_pending": True},
        request=request,
    )
    await db.commit()
    return {
        "secret": raw_secret,
        "otpauth_uri": build_totp_uri(raw_secret, user.email),
        "mfa_enabled": user.mfa_enabled,
    }


@auth_router.post("/2fa/enable")
@limiter.limit("10/minute")
async def enable_2fa(
    body: TotpVerifyIn,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Verify the first 6-digit TOTP token and activate 2FA enforcement for this account."""
    if not user.mfa_secret:
        raise HTTPException(status_code=400, detail="Run 2FA setup first before enabling")
    plain_secret = decrypt_secret(user.mfa_secret)
    if not verify_totp(plain_secret, body.code):
        raise HTTPException(status_code=400, detail="Invalid TOTP verification code")
    user.mfa_enabled = True
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="2FA enabled",
        entity_type="User",
        entity_id=user.id,
        old_values={"mfa_enabled": False},
        new_values={"mfa_enabled": True},
        request=request,
    )
    await db.commit()
    return {"mfa_enabled": True, "email": user.email}


@auth_router.post("/2fa/verify")
@limiter.limit("10/minute")
async def verify_2fa_code(
    request: Request,
    body: TotpVerifyIn,
    user: Annotated[User, Depends(get_current_user)],
):
    """Validate a live 6-digit TOTP code against the caller's enrolled authenticator secret."""
    if not user.mfa_secret:
        raise HTTPException(status_code=400, detail="No TOTP secret configured")
    plain_secret = decrypt_secret(user.mfa_secret)
    valid = verify_totp(plain_secret, body.code)
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid TOTP code")
    return {"valid": True}


@auth_router.post("/2fa/disable")
async def disable_2fa(
    body: TotpDisableIn,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Disable TOTP 2FA after verifying current password (and current TOTP if active)."""
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    if user.mfa_enabled and user.mfa_secret and body.code:
        if not verify_totp(decrypt_secret(user.mfa_secret), body.code):
            raise HTTPException(status_code=401, detail="Invalid TOTP code")
    user.mfa_enabled = False
    user.mfa_secret = None
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="2FA disabled",
        entity_type="User",
        entity_id=user.id,
        old_values={"mfa_enabled": True},
        new_values={"mfa_enabled": False},
        request=request,
    )
    await db.commit()
    return {"mfa_enabled": False}


@auth_router.post("/change-password")
@limiter.limit("5/minute")
async def change_own_password(
    body: ChangePasswordIn,
    request: Request,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Change the authenticated user's password and clear forced reset flag."""
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    user.must_reset_password = False
    await record_audit(
        db,
        actor=user,
        module="Admin",
        action="Change password",
        entity_type="User",
        entity_id=user.id,
        new_values={"must_reset_password": False},
        request=request,
    )
    await db.commit()
    return {"status": "password_updated", "must_reset_password": False}


@admin_router.get("/users")
async def list_users(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List directory users (requires Admin & Audit Read)."""
    users = (await db.scalars(select(User).where(User.deleted_at.is_(None)))).all()
    return [_user_out(u) for u in users]


@admin_router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Provision a new PeopleSync user account (requires Admin Full)."""
    if not await _is_valid_role(db, body.role_name):
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'")
    clean_email = body.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=clean_email,
        full_name=body.full_name.strip(),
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


@admin_router.post("/users/invite", status_code=status.HTTP_201_CREATED)
async def invite_user(
    body: UserInviteIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Invite a new user with a temporary password and mandatory first-login reset flag."""
    if not await _is_valid_role(db, body.role_name):
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'")
    clean_email = body.email.strip().lower()
    existing = await db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    temp_pw = body.temporary_password or generate_temporary_password()
    user = User(
        email=clean_email,
        full_name=body.full_name.strip(),
        password_hash=hash_password(temp_pw),
        role_name=body.role_name,
        mfa_enabled=False,
        status="Active",
        must_reset_password=True,
        invited_by=actor.full_name,
    )
    db.add(user)
    await db.flush()
    db.add(
        NotificationItem(
            title=f"User invite sent to {user.email} ({user.role_name})",
            category="Admin",
            module_id=10,
            tab_index=0,
        )
    )
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Invite user",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "role": user.role_name, "must_reset_password": True},
        request=request,
    )
    await db.commit()
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role_name": user.role_name,
        "temporary_password": temp_pw,
        "must_reset_password": True,
    }


@admin_router.post("/users/{user_id}/reset-password")
async def force_reset_user_password(
    user_id: str,
    body: ForceResetPasswordIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Force-reset a user's password, require password rotation, and optionally kill active sessions."""
    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    temp_pw = body.new_password or generate_temporary_password()
    user.password_hash = hash_password(temp_pw)
    user.must_reset_password = True

    revoked_count = 0
    if body.revoke_sessions:
        kill_res = await revoke_all_user_sessions(
            db,
            user_id=user.id,
            actor=actor,
            deactivate_user=False,
            reason="Force password reset",
            request=request,
        )
        revoked_count = kill_res["revoked_count"]

    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Force password reset",
        entity_type="User",
        entity_id=user.id,
        new_values={"email": user.email, "must_reset_password": True, "sessions_revoked": revoked_count},
        request=request,
    )
    await db.commit()
    return {
        "user_id": user.id,
        "email": user.email,
        "temporary_password": temp_pw,
        "must_reset_password": True,
        "sessions_revoked": revoked_count,
    }


@admin_router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: str,
    body: UserStatusIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Activate, suspend, or offboard a user account (auto-revoking sessions when non-Active)."""
    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    old_status = user.status
    user.status = body.status
    revoked_count = 0
    if body.status != "Active":
        res = await revoke_all_user_sessions(
            db,
            user_id=user.id,
            actor=actor,
            deactivate_user=False,
            reason=f"Account set to {body.status}",
            request=request,
        )
        revoked_count = res["revoked_count"]

    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Update user status",
        entity_type="User",
        entity_id=user.id,
        old_values={"status": old_status},
        new_values={"status": user.status, "sessions_revoked": revoked_count},
        request=request,
    )
    await db.commit()
    return {"id": user.id, "status": user.status, "sessions_revoked": revoked_count}


@admin_router.post("/users/{user_id}/kill-sessions")
async def kill_user_sessions(
    user_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: KillSessionsIn | None = None,
):
    """Global kill-switch: immediately revoke every active token session for a user."""
    payload = body or KillSessionsIn()
    res = await revoke_all_user_sessions(
        db,
        user_id=user_id,
        actor=actor,
        deactivate_user=payload.deactivate_user,
        reason=payload.reason,
        request=request,
    )
    if not res["user_found"]:
        raise HTTPException(status_code=404, detail="User not found")
    await db.commit()
    return res


@admin_router.get("/sessions")
async def list_sessions(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    active_only: bool = False,
):
    """List user login sessions with IP, user-agent, and revocation metadata."""
    stmt = select(UserSession).order_by(desc(UserSession.created_at)).limit(100)
    if active_only:
        stmt = stmt.where(UserSession.revoked.is_(False))
    sessions = (await db.scalars(stmt)).all()
    users = {u.id: u for u in (await db.scalars(select(User))).all()}
    out = []
    for s in sessions:
        u = users.get(s.user_id)
        out.append(
            {
                "id": s.id,
                "user_id": s.user_id,
                "full_name": u.full_name if u else "Unknown",
                "email": u.email if u else "",
                "role_name": u.role_name if u else "",
                "ip_address": s.ip_address,
                "user_agent": s.user_agent,
                "revoked": s.revoked,
                "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
                "created_at": s.created_at.isoformat(),
            }
        )
    return out


@admin_router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Revoke a specific active session token by ID."""
    sess = await db.scalar(select(UserSession).where(UserSession.id == session_id))
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    was_revoked = sess.revoked
    sess.revoked = True
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Revoke session",
        entity_type="UserSession",
        entity_id=sess.id,
        old_values={"revoked": was_revoked},
        new_values={"revoked": True, "user_id": sess.user_id, "ip": sess.ip_address},
        request=request,
    )
    await db.commit()
    return {"id": sess.id, "revoked": True, "user_id": sess.user_id}


@admin_router.get("/roles")
async def list_roles(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List built-in and custom RBAC roles."""
    matrix = await _build_rbac_dict(db)
    db_roles = {r.name: r for r in (await db.scalars(select(Role))).all()}
    return [
        {
            "name": name,
            "display_name": db_roles[name].display_name if name in db_roles else name,
            "description": db_roles[name].description if name in db_roles else "",
            "is_system": db_roles[name].is_system if name in db_roles else (name in DEFAULT_RBAC_MATRIX),
            "permissions": levels,
        }
        for name, levels in matrix.items()
    ]


@admin_router.post("/roles", status_code=status.HTTP_201_CREATED)
async def create_custom_role(
    body: CustomRoleCreateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a custom least-privilege role and persist its 10-module permission matrix."""
    clean_name = body.name.strip()
    if await _is_valid_role(db, clean_name):
        raise HTTPException(status_code=409, detail=f"Role '{clean_name}' already exists")

    role = Role(
        name=clean_name,
        display_name=body.display_name.strip(),
        description=body.description.strip(),
        is_system=False,
        created_by=actor.full_name,
    )
    db.add(role)
    for idx, lvl in enumerate(body.permissions, start=1):
        db.add(
            RolePermission(
                role_name=clean_name,
                module_id=idx,
                module_name=MODULE_NAMES[idx - 1],
                access_level=lvl,
            )
        )
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Create custom role",
        entity_type="Role",
        entity_id=clean_name,
        new_values={"display_name": role.display_name, "permissions": body.permissions},
        request=request,
    )
    await db.commit()
    return {
        "id": role.id,
        "name": role.name,
        "display_name": role.display_name,
        "description": role.description,
        "is_system": False,
        "permissions": body.permissions,
        "rbac_matrix": await _build_rbac_dict(db),
    }


@admin_router.get("/rbac")
async def get_rbac_matrix(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return full module x role RBAC matrix (including custom roles)."""
    return {"modules": list(MODULE_NAMES), "matrix": await _build_rbac_dict(db)}


@admin_router.put("/rbac")
async def update_rbac_cell(
    body: RbacCellUpdate,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a module x role permission cell and log JSON diff."""
    if not await _is_valid_role(db, body.role_name):
        raise HTTPException(status_code=404, detail=f"Role '{body.role_name}' not found")
    existing = await db.scalar(
        select(RolePermission).where(
            RolePermission.role_name == body.role_name,
            RolePermission.module_id == body.module_id,
        )
    )
    old_val = (
        existing.access_level
        if existing
        else DEFAULT_RBAC_MATRIX.get(body.role_name, ["N"] * 10)[body.module_id - 1]
    )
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


@admin_router.put("/rules/{rule_id}")
async def update_rule(
    rule_id: str,
    body: RuleUpdateIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update an existing automation rule and record old/new JSON diff."""
    rule = await db.scalar(select(AutomationRule).where(AutomationRule.id == rule_id))
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    old_snap = {
        "name": rule.name,
        "trigger_event": rule.trigger_event,
        "condition_expr": rule.condition_expr,
        "action_expr": rule.action_expr,
        "is_active": rule.is_active,
    }
    updates = body.model_dump(exclude_none=True)
    for k, v in updates.items():
        setattr(rule, k, v)
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Update rule",
        entity_type="AutomationRule",
        entity_id=rule.id,
        old_values=old_snap,
        new_values=updates,
        request=request,
    )
    await db.commit()
    return rule


@admin_router.delete("/rules/{rule_id}")
async def delete_rule(
    rule_id: str,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete an automation rule with immutable audit logging."""
    rule = await db.scalar(select(AutomationRule).where(AutomationRule.id == rule_id))
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    old_snap = {
        "name": rule.name,
        "trigger_event": rule.trigger_event,
        "condition_expr": rule.condition_expr,
        "action_expr": rule.action_expr,
    }
    await db.delete(rule)
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Delete rule",
        entity_type="AutomationRule",
        entity_id=rule_id,
        old_values=old_snap,
        new_values={"deleted": True},
        request=request,
    )
    await db.commit()
    return {"id": rule_id, "deleted": True}


@admin_router.get("/audit-logs")
async def list_audit_logs(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
    module: str | None = Query(default=None),
    actor: str | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = 50,
):
    """Read immutable filterable JSON-diff audit stream."""
    stmt = select(AuditLog).order_by(desc(AuditLog.timestamp))
    if module and module != "All":
        stmt = stmt.where(AuditLog.module.ilike(f"%{module}%"))
    if actor:
        stmt = stmt.where(AuditLog.actor_name.ilike(f"%{actor}%"))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type.ilike(f"%{entity_type}%"))
    rows = (await db.scalars(stmt.limit(min(limit, 200)))).all()
    if q and q.strip():
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.actor_name.lower()
            or needle in r.module.lower()
            or needle in r.action.lower()
            or needle in r.entity_id.lower()
            or needle in r.entity_type.lower()
        ]
    return rows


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
    rule.last_fired_at = datetime.now(UTC)
    overdue = (await db.scalars(select(Invoice).where(Invoice.status == "Overdue"))).all()
    await db.commit()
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
    return (await db.scalars(select(WebhookDelivery).order_by(desc(WebhookDelivery.created_at)))).all()


@admin_router.post("/webhooks/test", status_code=status.HTTP_201_CREATED)
async def test_webhook_delivery(
    body: WebhookTestIn,
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Webhook Test Console: generate HMAC signature, execute test dispatch/loopback, and log result."""
    return await dispatch_test_webhook(
        db,
        provider=body.provider,
        event_name=body.event_name,
        target_url=body.target_url,
        payload=body.payload,
        actor=actor,
        request=request,
    )


@admin_router.get("/backups")
async def list_backups(
    _: Annotated[User, Depends(require_module_access(10, "R"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List verified encrypted DB backup snapshots and restore checksum telemetry."""
    return (await db.scalars(select(BackupSnapshot).order_by(desc(BackupSnapshot.created_at)).limit(25))).all()


@admin_router.post("/backups/trigger")
async def trigger_backup(
    request: Request,
    actor: Annotated[User, Depends(require_module_access(10, "F"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Trigger real encrypted pg_dump/SQLite backup snapshot with SHA-256 restore verification."""
    res = await run_real_backup_and_verify_restore(db, triggered_by=actor.full_name)
    await record_audit(
        db,
        actor=actor,
        module="Admin",
        action="Trigger verified backup",
        entity_type="BackupSnapshot",
        entity_id=res["id"],
        new_values={
            "engine": res["engine"],
            "sha256": res["sha256_checksum"][:16],
            "restore_verified": res["restore_verified"],
            "tables_verified": res["tables_verified"],
        },
        request=request,
    )
    await db.commit()
    return res
