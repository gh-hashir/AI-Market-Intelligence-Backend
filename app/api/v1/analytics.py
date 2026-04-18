"""
GET /api/v1/analytics/summary
Returns high-level time-series analytics and growth metrics.
Supports ?days= parameter for flexible time windows.
Cached with TTL.
"""

from fastapi import APIRouter, Query
from app.models.responses import SuccessResponse
from app.services.analytics_service import get_summary
from app.utils.cache import get_cached, set_cached, summary_cache
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/analytics/summary",
    response_model=SuccessResponse,
    summary="Get analytics summary",
    description=(
        "Returns total articles, growth percentage, sentiment breakdown, "
        "most active category, and per-day breakdown for the selected time window. "
        "Use ?days=1 for 24h, ?days=7 for last week, ?days=30 for last month."
    ),
)
async def analytics_summary_endpoint(
    days: int = Query(default=7, ge=1, le=365, description="Look-back window in days"),
):
    cache_key = f"summary:{days}"
    cached = get_cached(summary_cache, cache_key)
    if cached is not None:
        return SuccessResponse(data=cached)

    data = await get_summary(days=days)
    set_cached(summary_cache, cache_key, data)
    return SuccessResponse(data=data)

