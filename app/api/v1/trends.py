"""
GET /api/v1/trends
Returns top trending keywords from processed_data.
Supports: days, limit, category query parameters.
Results are cached with TTL.
"""

from typing import Optional
from fastapi import APIRouter, Query
from app.models.responses import SuccessResponse
from app.services.analytics_service import get_trends
from app.utils.cache import get_cached, set_cached, trends_cache
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/trends",
    response_model=SuccessResponse,
    summary="Get trending keywords",
    description=(
        "Returns the most frequent keywords across articles in a given time window. "
        "Supports optional category filtering."
    ),
)
async def trends_endpoint(
    days: int = Query(default=7, ge=1, le=30, description="Look-back window in days"),
    limit: int = Query(default=10, ge=1, le=50, description="Number of top keywords to return"),
    category: Optional[str] = Query(default=None, description="Filter by category (e.g. technology, business)"),
):
    cache_key = f"trends:{days}:{limit}:{category or 'all'}"
    cached = get_cached(trends_cache, cache_key)
    if cached is not None:
        return SuccessResponse(data=cached)

    results = await get_trends(days=days, limit=limit, category=category)

    response_data = {
        "days": days,
        "category": category or "all",
        "limit": limit,
        "count": len(results),
        "trends": results,
    }

    set_cached(trends_cache, cache_key, response_data)
    return SuccessResponse(data=response_data)
