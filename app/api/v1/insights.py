"""
GET /api/v1/insights
Returns sentiment distribution, top category, and keyword analytics.
Supports ?days= parameter for flexible time windows.
Cached with TTL.
"""

from fastapi import APIRouter, Query
from app.models.responses import SuccessResponse
from app.services.analytics_service import get_insights
from app.utils.cache import get_cached, set_cached, insights_cache
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/insights",
    response_model=SuccessResponse,
    summary="Get sentiment insights",
    description=(
        "Returns aggregated sentiment distribution (% positive/negative/neutral), "
        "average sentiment score, most positive/negative keywords, and top category "
        "for the selected time window."
    ),
)
async def insights_endpoint(
    days: int = Query(default=7, ge=1, le=365, description="Look-back window in days"),
):
    cache_key = f"insights:{days}"
    cached = get_cached(insights_cache, cache_key)
    if cached is not None:
        return SuccessResponse(data=cached)

    data = await get_insights(days=days)
    set_cached(insights_cache, cache_key, data)
    return SuccessResponse(data=data)

