"""
POST /api/v1/ingest
Triggers the full ingestion + processing pipeline.
Runs as a FastAPI BackgroundTask (non-blocking).
"""

import time
from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.models.responses import SuccessResponse, IngestStats
from app.services.ingestion_service import run_ingestion
from app.services.processing_service import run_processing
from app.utils.cache import invalidate_all
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)

# Track last ingestion result for status polling
_last_stats: dict = {}


async def _full_pipeline() -> None:
    """Run ingestion → processing → cache invalidation."""
    global _last_stats
    logger.info("=== Ingestion pipeline started ===")
    start = time.monotonic()

    try:
        stats = await run_ingestion()
        processed_count = await run_processing()
        invalidate_all()

        elapsed = round(time.monotonic() - start, 2)
        _last_stats = {
            **stats.model_dump(),
            "articles_processed": processed_count,
            "processing_time_seconds": elapsed,
            "status": "completed",
        }
        logger.info(f"=== Pipeline complete in {elapsed}s ===")
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        _last_stats = {"status": "failed", "error": str(e)}


@router.post(
    "/ingest",
    response_model=SuccessResponse,
    summary="Trigger data ingestion",
    description=(
        "Fetches news from News API, processes articles with NLP, "
        "and stores them in MongoDB. Runs as a background task."
    ),
)
async def trigger_ingestion(background_tasks: BackgroundTasks):
    """
    Trigger the full ingestion + processing pipeline.
    Returns immediately with acknowledgment; pipeline runs in background.
    """
    background_tasks.add_task(_full_pipeline)
    return SuccessResponse(
        data={
            "message": "Ingestion pipeline triggered successfully.",
            "note": "Check /api/v1/ingest/status for results.",
        }
    )


@router.get(
    "/ingest/status",
    response_model=SuccessResponse,
    summary="Get last ingestion status",
)
async def get_ingest_status():
    """Return the result of the most recent ingestion run."""
    if not _last_stats:
        return SuccessResponse(data={"status": "no_run", "message": "No ingestion has been triggered yet."})
    return SuccessResponse(data=_last_stats)
