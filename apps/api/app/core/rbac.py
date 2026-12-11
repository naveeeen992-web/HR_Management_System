"""Least-privilege RBAC enforcement for all 10 NuvamOS modules."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.domains.iam_audit.models import RolePermission, User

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
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    user = await db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if not user or user.status != "Active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or revoked",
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


def require_module_access(module_id: int, min_level: str = "R") -> Callable[..., User]:
    """Dependency enforcing module-level RBAC (raises HTTP 403 when insufficient)."""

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
        return user

    return _dependency

