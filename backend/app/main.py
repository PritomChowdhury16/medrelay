from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.analytics import expiry_router, predictions_router
from app.api.routes.auth import admin_router, auth_router
from app.api.routes.catalog import facilities_router, medicines_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.inventory import router as inventory_router
from app.api.routes.operations import (
    audit_router,
    decisions_router,
    notifications_router,
    procurement_router,
    reset_demo_repository_endpoint,
    simulator_router,
)
from app.api.routes.redistribution import router as redistribution_router
from app.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import logger
from app.dependencies import get_repository
from app.schemas.common import HealthResponse


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        active_settings = get_settings()
        repo = get_repository()
        try:
            logger.info(
                "MedRelay AI started (%s) | Facilities=%d | Medicines=%d | Batches=%d",
                active_settings.ENVIRONMENT,
                len(repo.list_facilities()),
                len(repo.list_medicines()),
                len(repo.list_batches()),
            )
        except Exception as exc:
            logger.warning(
                "MedRelay AI started (%s) | Startup count check skipped (%s)",
                active_settings.ENVIRONMENT,
                exc.__class__.__name__,
            )
        yield

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "MedRelay AI — Predict Shortages. Prevent Waste. Save Lives. "
            "Modular healthcare supply-chain intelligence backend running on synthetic demo data."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Demo-Role", "X-Demo-User"],
    )

    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX

    @app.get(f"{prefix}/health", response_model=HealthResponse, tags=["System"])
    def health_check() -> HealthResponse:
        active_repo = get_repository()
        dialect = getattr(active_repo, "dialect_name", None)
        repo_mode = f"sqlalchemy-{dialect}" if dialect else "in-memory-seeded-demo"
        return HealthResponse(
            status="ok",
            app_name=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=settings.ENVIRONMENT,
            repository_mode=repo_mode,
            timestamp=datetime.now(timezone.utc),
        )

    app.add_api_route(
        f"{prefix}/demo/reset",
        reset_demo_repository_endpoint,
        methods=["POST"],
        tags=["System"],
    )

    app.include_router(auth_router, prefix=prefix)
    app.include_router(admin_router, prefix=prefix)
    app.include_router(dashboard_router, prefix=prefix)
    app.include_router(facilities_router, prefix=prefix)
    app.include_router(medicines_router, prefix=prefix)
    app.include_router(inventory_router, prefix=prefix)
    app.include_router(predictions_router, prefix=prefix)
    app.include_router(expiry_router, prefix=prefix)
    app.include_router(redistribution_router, prefix=prefix)
    app.include_router(procurement_router, prefix=prefix)
    app.include_router(simulator_router, prefix=prefix)
    app.include_router(decisions_router, prefix=prefix)
    app.include_router(audit_router, prefix=prefix)
    app.include_router(notifications_router, prefix=prefix)

    return app


app = create_app()
