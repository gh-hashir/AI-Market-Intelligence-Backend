"""
Standardized API response models for consistent envelope format.

All endpoints return:
  { "status": "success", "data": {...} }
  { "status": "error",   "code": 4xx, "message": "..." }
"""

from typing import Any, Optional
from pydantic import BaseModel


class SuccessResponse(BaseModel):
    status: str = "success"
    data: Any = None


class ErrorResponse(BaseModel):
    status: str = "error"
    code: int
    message: str


class IngestStats(BaseModel):
    total_fetched: int = 0
    stored: int = 0
    duplicates_removed: int = 0
    processing_time_seconds: float = 0.0
    articles_processed: int = 0


class PaginatedResponse(BaseModel):
    status: str = "success"
    page: int
    page_size: int
    total: int
    data: Any = None
