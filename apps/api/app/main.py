"""NuvamOS Modular Monolith FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.core.limiter import limiter
from app.core.seed import seed_database
from app.core.ws import event_hub
from app.domains.compliance.router import router as compliance_router
from app.domains.crm.router import public_portal_router
from app.domains.crm.router import router as crm_router
from app.domains.dashboard.router import router as dashboard_router
from app.domains.finance.router import router as finance_router
from app.domains.hrms.router import router as hrms_router
from app.domains.iam_audit.router import admin_router, auth_router
from app.domains.infra.router import router as infra_router
from app.domains.internships.router import public_verify_router
from app.domains.internships.router import router as internships_router
from app.domains.kb.router import router as kb_router
from app.domains.projects.router import router as projects_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize PostgreSQL/SQLite schemas and seed initial reference data."""
    await init_db()
    async with SessionLocal() as db:
        await seed_database(db)
    yield


def create_app() -> FastAPI:
    """Construct and configure the NuvamOS FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Unified Internal Enterprise Operating System for PeopleSync",
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = settings.api_prefix
    app.include_router(auth_router, prefix=prefix)
    app.include_router(dashboard_router, prefix=prefix)
    app.include_router(finance_router, prefix=prefix)
    app.include_router(projects_router, prefix=prefix)
    app.include_router(internships_router, prefix=prefix)
    app.include_router(public_verify_router, prefix=prefix)
    app.include_router(hrms_router, prefix=prefix)
    app.include_router(crm_router, prefix=prefix)
    app.include_router(public_portal_router, prefix=prefix)
    app.include_router(compliance_router, prefix=prefix)
    app.include_router(infra_router, prefix=prefix)
    app.include_router(kb_router, prefix=prefix)
    app.include_router(admin_router, prefix=prefix)

    @app.get("/health", tags=["Health"])
    async def health_check():
        """Liveness & readiness probe for Docker / Cloudflare Tunnel."""
        return {"status": "healthy", "service": settings.app_name, "version": settings.app_version}

    @app.websocket("/ws/events")
    async def websocket_events(websocket: WebSocket):
        """Real-time WebSocket stream for check-ins, approvals, and Kanban moves."""
        await event_hub.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            event_hub.disconnect(websocket)

    return app


app = create_app()

