"""Application factory."""

import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text

from app.authorization import get_policy_engine
from app.core.config import settings
from app.core.exceptions import NotFoundError, register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.database.connection import engine
from app.routers import auth, dashboard, projects, tasks

configure_logging(settings.log_level)
logger = get_logger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load and validate the policy file at start-up: a broken policy must stop the app, not deny at runtime.
    get_policy_engine()
    logger.info("%s started (environment=%s)", settings.app_name, settings.environment)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=(
            "A lightweight project management API with JWT authentication and "
            "configurable **Policy-Based Access Control** (policies live in `policies.yaml`)."
        ),
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info("%s %s %s %.1fms rid=%s", request.method, request.url.path, response.status_code,
                    elapsed_ms, request_id)
        return response

    register_exception_handlers(app)

    for router in (auth.router, projects.router, tasks.router, dashboard.router):
        app.include_router(router, prefix=settings.api_prefix)

    @app.get("/health", tags=["Health"])
    def health():
        db_ok = True
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:  # pragma: no cover - depends on infrastructure
            db_ok = False
        return {"status": "healthy" if db_ok else "degraded", "database": "up" if db_ok else "down"}

    dist = settings.frontend_dist
    if dist and (dist / "index.html").is_file():
        _serve_client(app, dist.resolve())
    else:
        @app.get("/", include_in_schema=False)
        def root():
            return {"message": f"Welcome to {settings.app_name}", "docs": "/docs"}

    return app


def _serve_client(app: FastAPI, dist: Path) -> None:
    """Serve the built React app with a client-side-routing fallback (registered after every API route)."""
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def client(path: str):
        if path.startswith(settings.api_prefix.strip("/") + "/"):
            raise NotFoundError("Resource not found")
        candidate = (dist / path).resolve()
        if path and candidate.is_relative_to(dist) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
