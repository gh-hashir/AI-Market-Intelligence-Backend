"""
GET /api/v1/search?q=AI&page=1&page_size=10
Full-text search over processed articles using MongoDB $text index.
Supports pagination.
"""

from fastapi import APIRouter, Query, HTTPException
from app.models.responses import PaginatedResponse
from app.services.analytics_service import search_articles
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/search",
    response_model=PaginatedResponse,
    summary="Search articles",
    description=(
        "Full-text search over article titles and keywords. "
        "Supports pagination via page and page_size parameters."
    ),
)
async def search_endpoint(
    q: str = Query(..., min_length=1, max_length=200, description="Search query string"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=10, ge=1, le=100, description="Results per page"),
):
    if not q.strip():
        raise HTTPException(status_code=400, detail="Query parameter 'q' must not be empty.")

    logger.info(f"Search: q={q!r}, page={page}, page_size={page_size}")
    result = await search_articles(query=q.strip(), page=page, page_size=page_size)

    return PaginatedResponse(
        page=page,
        page_size=page_size,
        total=result["total"],
        data=result["results"],
    )
