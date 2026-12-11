import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.utils.exceptions import AppError, error_handler

settings = get_settings()
logging.basicConfig(level=logging.INFO if settings.debug else logging.WARNING)
logger = logging.getLogger("hazardsense")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _ensure_upload_dirs()
    _seed_if_empty()
    yield


def _ensure_upload_dirs() -> None:
    for sub in ("snapshots", "videos", "clips"):
        (Path(settings.upload_dir) / sub).mkdir(parents=True, exist_ok=True)


def _seed_if_empty() -> None:
    from app.services.seed import seed_database

    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title="HazardSense API",
        version="1.0.0",
        description="AI-powered industrial safety monitoring backend",
        lifespan=lifespan,
    )

    origins = [o.strip() for o in settings.frontend_url.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, error_handler)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error", "code": "internal"})

    app.include_router(api_router, prefix=settings.api_prefix)

    @app.get("/health")
    def health():
        return {"status": "ok", "app": settings.app_name}

    @app.get("/api/v1/health")
    def health_v1():
        return {"status": "ok"}

    return app


app = create_app()
