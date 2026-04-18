"""
AI Market Intelligence — FastAPI Application Entry Point

Startup sequence:
  1. Connect to MongoDB Atlas + create indexes
  2. Download NLTK data
  3. Start APScheduler (auto-ingest every 30 min)

Includes:
  - API versioning under /api/v1/
  - Global exception handlers (structured JSON errors)
  - Health check endpoint
  - Interactive docs at /docs and /redoc
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config.settings import settings
from app.database.mongodb import connect_to_mongo, close_mongo_connection
from app.api.v1.router import api_v1_router
from app.services.processing_service import ensure_nltk_data
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── APScheduler ───────────────────────────────────────────────────────────────
scheduler = AsyncIOScheduler(timezone="UTC")


async def _scheduled_ingestion():
    """Background job: runs the full ingestion + processing pipeline."""
    try:
        from app.api.v1.ingest import _full_pipeline
        logger.info("[Scheduler] Auto-ingestion triggered")
        await _full_pipeline()
    except Exception as e:
        logger.error(f"[Scheduler] Auto-ingestion failed: {e}")


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    # Startup
    logger.info("=== AI Market Intelligence starting up ===")
    await connect_to_mongo()
    ensure_nltk_data()

    scheduler.add_job(
        _scheduled_ingestion,
        trigger="interval",
        minutes=settings.scheduler_interval_minutes,
        id="auto_ingest",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        f"Scheduler started: auto-ingest every {settings.scheduler_interval_minutes} minutes"
    )

    yield  # App runs here

    # Shutdown
    scheduler.shutdown(wait=False)
    await close_mongo_connection()
    logger.info("=== AI Market Intelligence shut down ===")


# ── FastAPI App ───────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Production-grade AI Market Intelligence system.\n\n"
        "Ingests global news, extracts keywords, performs sentiment analysis, "
        "computes trend scores, and exposes a clean REST API."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(api_v1_router)


# ── Global Exception Handlers ─────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": "error",
            "code": 500,
            "message": "An internal server error occurred. Please try again later.",
        },
    )


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(
        status_code=404,
        content={"status": "error", "code": 404, "message": "Resource not found."},
    )


# ── Health Check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["System"], summary="Health check")
async def health_check():
    """Returns service health status and version."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }


@app.get("/", tags=["System"], summary="Root")
async def root():
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "endpoints": {
            "ingest": "POST /api/v1/ingest",
            "ingest_status": "GET /api/v1/ingest/status",
            "trends": "GET /api/v1/trends",
            "search": "GET /api/v1/search",
            "insights": "GET /api/v1/insights",
            "analytics": "GET /api/v1/analytics/summary",
            "docs": "/docs",
            "health": "/health",
        },
    }
