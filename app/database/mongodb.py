"""
MongoDB async client using Motor.
- Creates and manages the database connection.
- Sets up indexes on startup.
- Exposes `get_database()` for dependency injection.
"""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel, TEXT
from app.config.settings import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_client: AsyncIOMotorClient = None
_database: AsyncIOMotorDatabase = None


async def connect_to_mongo() -> None:
    """Initialize the Motor client and create indexes."""
    global _client, _database
    logger.info("Connecting to MongoDB Atlas...")
    _client = AsyncIOMotorClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=10000,
        connectTimeoutMS=10000,
    )
    _database = _client[settings.database_name]
    await _create_indexes()
    logger.info(f"Connected to MongoDB: {settings.database_name}")


async def close_mongo_connection() -> None:
    """Close the Motor client."""
    global _client
    if _client:
        _client.close()
        logger.info("MongoDB connection closed")


def get_database() -> AsyncIOMotorDatabase:
    """Return the active database instance."""
    return _database


async def _create_indexes() -> None:
    """Create optimized indexes on both collections."""
    db = _database

    # ── raw_data indexes ──────────────────────────────────────────────────────
    raw_col = db["raw_data"]
    await raw_col.create_indexes([
        IndexModel([("url", ASCENDING)], unique=True, name="url_unique"),
        IndexModel([("published_at", DESCENDING)], name="published_at_desc"),
        IndexModel([("category", ASCENDING)], name="category_asc"),
        IndexModel([("ingestion_timestamp", DESCENDING)], name="ingestion_ts_desc"),
    ])
    logger.info("raw_data indexes created")

    # ── processed_data indexes ────────────────────────────────────────────────
    proc_col = db["processed_data"]
    await proc_col.create_indexes([
        IndexModel([("url", ASCENDING)], unique=True, name="url_unique"),
        IndexModel([("published_at", DESCENDING)], name="published_at_desc"),
        IndexModel([("trend_score", DESCENDING)], name="trend_score_desc"),
        IndexModel([("sentiment", ASCENDING)], name="sentiment_asc"),
        IndexModel([("category", ASCENDING)], name="category_asc"),
        # Text index for full-text search on title + keywords
        IndexModel(
            [("title", TEXT), ("keywords", TEXT)],
            name="text_search",
            weights={"title": 10, "keywords": 5},
        ),
    ])
    logger.info("processed_data indexes created")
