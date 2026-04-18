"""
API v1 Router — assembles all endpoint routers under /api/v1/
"""

from fastapi import APIRouter
from app.api.v1 import ingest, trends, search, insights, analytics

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(ingest.router, tags=["Ingestion"])
api_v1_router.include_router(trends.router, tags=["Trends"])
api_v1_router.include_router(search.router, tags=["Search"])
api_v1_router.include_router(insights.router, tags=["Insights"])
api_v1_router.include_router(analytics.router, tags=["Analytics"])
