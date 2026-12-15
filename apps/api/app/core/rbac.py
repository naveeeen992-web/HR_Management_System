"""Least-privilege RBAC enforcement for all 10 NuvamOS modules."""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.domains.iam_audit.models import RolePermission, User, UserSession

bearer_scheme = HTTPBearer(auto_error=False)

# Ordered by least -> most permissive.
ACCESS_RANK = {"N": 0, "S": 1, "R": 2, "W": 3, "F": 4}

DEFAULT_RBAC_MATRIX: dict[str, list[str]] = {
    "Founder": ["F", "F", "F", "F", "F", "F", "F", "F", "F", "F"],
    "Admin": ["F", "F", "F", "F", "F", "F", "F", "F", "F", "F"],
    "Operations": ["R", "W", "F", "F", "W", "W", "W", "R", "F", "N"],
    "Finance": ["R", "F", "R", "R", "R", "R", "W", "R", "W", "R"],
    "Tech Lead": ["N", "S", "F", "W", "W", "R", "R", "F", "F", "N"],
    "Engineer": ["N", "S", "W", "N", "S", "N", "N", "R", "W", "N"],
    "Intern": ["N", "S", "W", "S", "S", "N", "N", "S", "R", "N"],
    "Auditor": ["N", "R", "N", "N", "R", "N", "R", "N", "N", "R"],
}

MODULE_NAMES = (
    "Command Center",
    "Finance & GST",
    "Projects & R&D",
    "Internships",
    "HRMS & People",
    "CRM & Sales",
    "Grants & Legal",
    "IT & DevOps",
    "Knowledge Base",
    "Admin & Audit",
)


async def get_current_user(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Authenticate caller via Bearer JWT or HttpOnly access cookie."""
    token = creds.credentials if creds else request.cookies.get("nuvam_access")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        user_id = str(payload["sub"])
        session_id = payload.get("sid")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    if session_id:
        sess = await db.scalar(select(UserSession).where(UserSession.id == str(session_id)))
        if sess is not None and sess.revoked:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked",
            )

    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user or user.status != "Active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or revoked",
        )
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        await db.execute(
            text(
                "SELECT set_config('app.user_role', :role, true), "
                "set_config('app.user_name', :name, true), "
                "set_config('app.user_id', :uid, true)"
            ),
            {"role": user.role_name, "name": user.full_name, "uid": user.id},
        )
    return user


async def get_role_access_level(db: AsyncSession, role_name: str, module_id: int) -> str:
    """Resolve current access level ('F'|'W'|'R'|'S'|'N') from DB with fallback to defaults."""
    perm = await db.scalar(
        select(RolePermission).where(
            RolePermission.role_name == role_name,
            RolePermission.module_id == module_id,
        )
    )
    if perm:
        return perm.access_level
    levels = DEFAULT_RBAC_MATRIX.get(role_name)
    if not levels or not (1 <= module_id <= 10):
        return "N"
    return levels[module_id - 1]


def require_module_access(
    module_id: int, min_level: str = "R", *, enforce_policy: bool = True
) -> Callable[..., User]:
    """Dependency enforcing module-level RBAC and NDA/IP PolicyAcknowledgment gate."""

    async def _dependency(
        user: Annotated[User, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> User:
        actual = await get_role_access_level(db, user.role_name, module_id)
        if ACCESS_RANK.get(actual, 0) < ACCESS_RANK.get(min_level, 0):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role_name}' lacks '{min_level}' access to module {module_id}",
            )
        if enforce_policy:
            from app.domains.hrms.models import UserPolicyAcceptance

            accepted = await db.scalar(
                select(UserPolicyAcceptance).where(
                    UserPolicyAcceptance.user_id == user.id,
                    UserPolicyAcceptance.policy_name.in_(("NDA & IP Assignment", "IP Assignment")),
                )
            )
            if not accepted:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Mandatory NDA & IP Policy acknowledgment required before system access",
                )
        return user

    return _dependency


REDACTED_SENTINEL = "[REDACTED]"
COMMERCIAL_SENSITIVE_FIELDS = frozenset(
    {
        "amount",
        "extra_cost",
        "rate",
        "hourly_rate",
        "billing_rate",
        "line_total",
        "value_excl_gst",
        "gst_amount",
        "total_amount",
        "value_inr",
        "amc_value_inr",
        "balance",
        "bank_account_masked",
    }
)
CAPACITY_SENSITIVE_FIELDS = frozenset({"quoted_hours", "budget_burn_pct"})


async def user_can_view_commercial(db: AsyncSession, user: User) -> bool:
    """Return True if user's role has Finance Read (>= R) or is executive/ops."""
    if user.role_name in ("Founder", "Admin", "Operations", "Finance", "Auditor"):
        return True
    fin_level = await get_role_access_level(db, user.role_name, 2)
    return ACCESS_RANK.get(fin_level, 0) >= ACCESS_RANK["R"]


def serialize_and_redact(
    obj: Any,
    *,
    allow_commercial: bool,
    hide_capacity: bool = False,
) -> dict[str, Any]:
    """Serialize an ORM row or dict and mask restricted commercial/bank fields by role."""
    if isinstance(obj, dict):
        data = dict(obj)
    else:
        data = {col.name: getattr(obj, col.name) for col in obj.__table__.columns}

    if allow_commercial and not hide_capacity:
        return data

    redacted: list[str] = []
    for key in list(data.keys()):
        if (not allow_commercial and key in COMMERCIAL_SENSITIVE_FIELDS) or (
            hide_capacity and key in CAPACITY_SENSITIVE_FIELDS
        ):
            data[key] = REDACTED_SENTINEL
            redacted.append(key)
    if redacted:
        data["redacted"] = True
        data["redacted_fields"] = redacted
    return data

