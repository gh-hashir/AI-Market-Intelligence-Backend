"""
Data Ingestion Service.

Responsibilities:
- Fetch paginated articles from News API across multiple categories
- Handle rate limits with exponential backoff
- Clean and normalize each article
- Deduplicate via unique URL constraint
- Bulk-insert into MongoDB raw_data
- Return ingestion statistics
"""

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config.settings import settings
from app.database.mongodb import get_database
from app.models.raw_article import RawArticle
from app.models.responses import IngestStats
from app.utils.logger import get_logger
from app.utils.text_cleaner import clean_text, normalize_category, is_valid_article

logger = get_logger(__name__)

# News API categories to pull from
CATEGORIES = ["business", "technology", "science", "health", "sports", "entertainment", "general"]
MAX_PAGES = 3          # max pages per category (100 articles/page max for free tier → use 1)
PAGE_SIZE = 100        # News API max per page
MAX_RETRIES = 3
BACKOFF_BASE = 2       # seconds


def _parse_datetime(dt_str: Optional[str]) -> datetime:
    """Parse ISO-8601 datetime from News API → UTC datetime."""
    if not dt_str:
        return datetime.now(timezone.utc)
    try:
        # News API returns "2024-01-02T03:04:05Z"
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, AttributeError):
        return datetime.now(timezone.utc).replace(tzinfo=None)


def _normalize_article(raw: Dict[str, Any], category: str) -> Optional[RawArticle]:
    """Convert a News API article dict into a validated RawArticle."""
    title = clean_text(raw.get("title"))
    url = raw.get("url", "").strip()

    if not is_valid_article(title, url):
        return None

    source_obj = raw.get("source") or {}
    source = source_obj.get("name") if isinstance(source_obj, dict) else str(source_obj)

    return RawArticle(
        title=title,
        content=clean_text(raw.get("content") or raw.get("description")),
        source=clean_text(source),
        author=clean_text(raw.get("author")),
        published_at=_parse_datetime(raw.get("publishedAt")),
        category=normalize_category(category),
        url=url,
        ingestion_timestamp=datetime.utcnow(),
    )


async def _fetch_category(
    client: httpx.AsyncClient, category: str, page: int
) -> List[Dict[str, Any]]:
    """
    Fetch one page of top headlines for a category.
    Retries with exponential backoff on rate limits (429).
    """
    params = {
        "apiKey": settings.news_api_key,
        "category": category,
        "language": "en",
        "pageSize": PAGE_SIZE,
        "page": page,
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = await client.get(
                f"{settings.news_api_base_url}/top-headlines",
                params=params,
                timeout=30.0,
            )

            if response.status_code == 429:
                wait = BACKOFF_BASE ** attempt
                logger.warning(f"Rate limited (429). Waiting {wait}s before retry {attempt}/{MAX_RETRIES}")
                await asyncio.sleep(wait)
                continue

            if response.status_code == 426:
                # Free-tier limitation — page > 1 not available
                logger.warning(f"News API free-tier limit for category={category} page={page}")
                return []

            response.raise_for_status()
            data = response.json()

            if data.get("status") != "ok":
                logger.error(f"News API error: {data.get('message', 'Unknown error')}")
                return []

            articles = data.get("articles", [])
            logger.info(f"Fetched {len(articles)} articles: category={category}, page={page}")
            return articles

        except httpx.TimeoutException:
            logger.warning(f"Timeout fetching category={category} page={page} (attempt {attempt})")
            if attempt < MAX_RETRIES:
                await asyncio.sleep(BACKOFF_BASE ** attempt)
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error {e.response.status_code} for category={category}: {e}")
            break
        except Exception as e:
            logger.error(f"Unexpected error fetching category={category}: {e}")
            break

    return []


async def run_ingestion() -> IngestStats:
    """
    Main ingestion entry point.
    Fetches all categories, normalizes articles, and bulk-inserts into MongoDB.
    """
    start_time = time.monotonic()
    db = get_database()
    collection = db["raw_data"]

    all_articles: List[RawArticle] = []
    total_fetched = 0

    async with httpx.AsyncClient() as client:
        for category in CATEGORIES:
            for page in range(1, MAX_PAGES + 1):
                raw_articles = await _fetch_category(client, category, page)
                total_fetched += len(raw_articles)

                for raw in raw_articles:
                    article = _normalize_article(raw, category)
                    if article:
                        all_articles.append(article)

                # Stop paginating if we got fewer than PAGE_SIZE results
                if len(raw_articles) < PAGE_SIZE:
                    break

                # Small delay to avoid hammering the API
                await asyncio.sleep(0.3)

    logger.info(f"Total valid articles after cleaning: {len(all_articles)}")

    # ── Bulk upsert into raw_data ─────────────────────────────────────────────
    stored = 0
    duplicates = 0

    if all_articles:
        from pymongo import UpdateOne
        operations = [
            UpdateOne(
                {"url": article.url},
                {"$setOnInsert": article.to_document()},
                upsert=True,
            )
            for article in all_articles
        ]

        result = await collection.bulk_write(operations, ordered=False)
        stored = result.upserted_count
        duplicates = len(all_articles) - stored
        logger.info(f"Bulk write: inserted={stored}, duplicates_skipped={duplicates}")

    elapsed = round(time.monotonic() - start_time, 2)

    return IngestStats(
        total_fetched=total_fetched,
        stored=stored,
        duplicates_removed=duplicates,
        processing_time_seconds=elapsed,
    )
