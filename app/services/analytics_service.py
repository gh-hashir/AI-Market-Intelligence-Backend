"""
Analytics Service.

Implements all aggregation pipeline logic for:
- Trending keywords (GET /trends)
- Sentiment distribution (GET /insights)
- Time-series summary (GET /analytics/summary)
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from app.database.mongodb import get_database
from app.utils.logger import get_logger

logger = get_logger(__name__)


# ── Trend Detection ───────────────────────────────────────────────────────────

async def get_trends(
    days: int = 7,
    limit: int = 10,
    category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Return top trending keywords sorted by frequency and average trend score.

    Pipeline:
      1. Filter by date range (and optional category)
      2. Unwind keywords array
      3. Group by keyword → count + avg trend_score
      4. Sort by count desc, then avg_trend_score desc
      5. Limit
    """
    db = get_database()
    collection = db["processed_data"]

    since = datetime.utcnow() - timedelta(days=days)

    match_stage: Dict[str, Any] = {"published_at": {"$gte": since}}
    if category:
        match_stage["category"] = category.lower()

    pipeline = [
        {"$match": match_stage},
        {"$unwind": "$keywords"},
        {
            "$group": {
                "_id": "$keywords",
                "frequency": {"$sum": 1},
                "avg_trend_score": {"$avg": "$trend_score"},
            }
        },
        {"$sort": {"frequency": -1, "avg_trend_score": -1}},
        {"$limit": limit},
        {
            "$project": {
                "_id": 0,
                "keyword": "$_id",
                "frequency": 1,
                "avg_trend_score": {"$round": ["$avg_trend_score", 4]},
            }
        },
    ]

    cursor = collection.aggregate(pipeline)
    results = await cursor.to_list(length=None)
    logger.info(f"Trends query: days={days}, category={category}, results={len(results)}")
    return results


# ── Sentiment Insights ────────────────────────────────────────────────────────

async def get_insights(days: int = 7) -> Dict[str, Any]:
    """
    Return aggregated sentiment distribution and keyword analysis
    for the given time window (days).
    """
    db = get_database()
    collection = db["processed_data"]

    since = datetime.utcnow() - timedelta(days=days)
    match_filter: Dict[str, Any] = {"published_at": {"$gte": since}}

    # Total count within window
    total = await collection.count_documents(match_filter)
    if total == 0:
        return {
            "total_articles": 0,
            "sentiment_distribution": {"positive": 0, "neutral": 0, "negative": 0},
            "avg_sentiment_score": 0.0,
            "most_positive_keyword": None,
            "most_negative_keyword": None,
            "top_category": None,
        }

    # Sentiment distribution
    sentiment_pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": "$sentiment", "count": {"$sum": 1}}},
        {"$project": {"_id": 0, "sentiment": "$_id", "count": 1}},
    ]
    sentiment_cursor = collection.aggregate(sentiment_pipeline)
    sentiment_raw = await sentiment_cursor.to_list(length=None)

    distribution: Dict[str, float] = {}
    for item in sentiment_raw:
        pct = round((item["count"] / total) * 100, 1)
        distribution[item["sentiment"]] = pct

    # Average sentiment score
    avg_pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": None, "avg_score": {"$avg": "$sentiment_score"}}},
    ]
    avg_cursor = collection.aggregate(avg_pipeline)
    avg_result = await avg_cursor.to_list(length=1)
    avg_score = round(avg_result[0]["avg_score"], 4) if avg_result else 0.0

    # Most positive keyword (avg sentiment_score desc)
    pos_pipeline = [
        {"$match": {**match_filter, "sentiment": "positive"}},
        {"$unwind": "$keywords"},
        {"$group": {
            "_id": "$keywords",
            "avg_score": {"$avg": "$sentiment_score"},
            "count": {"$sum": 1},
        }},
        {"$sort": {"avg_score": -1, "count": -1}},
        {"$limit": 1},
    ]
    pos_cursor = collection.aggregate(pos_pipeline)
    pos_result = await pos_cursor.to_list(length=1)
    most_positive = pos_result[0]["_id"] if pos_result else None

    # Most negative keyword
    neg_pipeline = [
        {"$match": {**match_filter, "sentiment": "negative"}},
        {"$unwind": "$keywords"},
        {"$group": {
            "_id": "$keywords",
            "avg_score": {"$avg": "$sentiment_score"},
            "count": {"$sum": 1},
        }},
        {"$sort": {"avg_score": 1, "count": -1}},
        {"$limit": 1},
    ]
    neg_cursor = collection.aggregate(neg_pipeline)
    neg_result = await neg_cursor.to_list(length=1)
    most_negative = neg_result[0]["_id"] if neg_result else None

    # Top category
    cat_pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 1},
    ]
    cat_cursor = collection.aggregate(cat_pipeline)
    cat_result = await cat_cursor.to_list(length=1)
    top_category = cat_result[0]["_id"] if cat_result else None

    return {
        "total_articles": total,
        "sentiment_distribution": distribution,
        "avg_sentiment_score": avg_score,
        "most_positive_keyword": most_positive,
        "most_negative_keyword": most_negative,
        "top_category": top_category,
    }


# ── Time-Series Summary ───────────────────────────────────────────────────────

async def get_summary(days: int = 7) -> Dict[str, Any]:
    """
    Return high-level analytics summary with time-series and growth metrics
    for the selected time window (days).
    """
    db = get_database()
    proc_col = db["processed_data"]

    now = datetime.utcnow()
    window_start = now - timedelta(days=days)
    prev_window_start = now - timedelta(days=days * 2)

    # Total in selected window
    total_articles = await proc_col.count_documents({"published_at": {"$gte": window_start}})

    # Previous window for growth comparison
    prev_count = await proc_col.count_documents({
        "published_at": {"$gte": prev_window_start, "$lt": window_start}
    })

    if prev_count > 0:
        growth_pct = round(((total_articles - prev_count) / prev_count) * 100, 1)
    else:
        growth_pct = 100.0 if total_articles > 0 else 0.0

    # Category distribution and Most active category in window
    cat_dist_pipeline = [
        {"$match": {"published_at": {"$gte": window_start}}},
        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    cat_dist_result = await proc_col.aggregate(cat_dist_pipeline).to_list(length=None)
    category_distribution = [{"name": item["_id"].title(), "value": item["count"]} for item in cat_dist_result if item["_id"]]
    most_active_category = category_distribution[0]["name"].lower() if category_distribution else None

    # Sentiment distribution in window
    sentiment_pipeline = [
        {"$match": {"published_at": {"$gte": window_start}}},
        {"$group": {"_id": "$sentiment", "count": {"$sum": 1}}},
    ]
    sentiment_raw = await proc_col.aggregate(sentiment_pipeline).to_list(length=None)
    sentiment_map = {s["_id"]: s["count"] for s in sentiment_raw}
    total_s = sum(sentiment_map.values()) or 1
    sentiment_distribution = {
        "positive": round(sentiment_map.get("positive", 0) / total_s * 100, 1),
        "neutral": round(sentiment_map.get("neutral", 0) / total_s * 100, 1),
        "negative": round(sentiment_map.get("negative", 0) / total_s * 100, 1),
    }

    # Articles per day in window
    daily_pipeline = [
        {"$match": {"published_at": {"$gte": window_start}}},
        {
            "$group": {
                "_id": {
                    "year": {"$year": "$published_at"},
                    "month": {"$month": "$published_at"},
                    "day": {"$dayOfMonth": "$published_at"},
                },
                "count": {"$sum": 1},
            }
        },
        {"$sort": {"_id.year": 1, "_id.month": 1, "_id.day": 1}},
    ]
    daily_raw = await proc_col.aggregate(daily_pipeline).to_list(length=None)
    articles_per_day = [
        {
            "date": f"{d['_id']['year']}-{d['_id']['month']:02d}-{d['_id']['day']:02d}",
            "count": d["count"],
        }
        for d in daily_raw
    ]

    avg_daily = round(total_articles / days, 1) if total_articles else 0.0

    return {
        "total_articles": total_articles,
        "growth_pct": growth_pct,
        "avg_daily_articles": avg_daily,
        "most_active_category": most_active_category,
        "category_distribution": category_distribution,
        "sentiment_distribution": sentiment_distribution,
        "articles_per_day": articles_per_day,
        "days": days,
    }


# ── Full-Text Search ──────────────────────────────────────────────────────────

async def search_articles(
    query: str,
    page: int = 1,
    page_size: int = 10,
) -> Dict[str, Any]:
    """
    Full-text search on processed_data using MongoDB $text index.
    Returns paginated results.
    """
    db = get_database()
    collection = db["processed_data"]

    skip = (page - 1) * page_size

    match = {"$text": {"$search": query}}
    sort = [("score", {"$meta": "textScore"}), ("published_at", -1)]

    total = await collection.count_documents(match)

    cursor = (
        collection.find(
            match,
            {"score": {"$meta": "textScore"}, "_id": 0},
        )
        .sort(sort)
        .skip(skip)
        .limit(page_size)
    )
    docs = await cursor.to_list(length=page_size)

    # Serialize datetime fields
    for doc in docs:
        for field in ("published_at", "processed_timestamp"):
            if field in doc and isinstance(doc[field], datetime):
                doc[field] = doc[field].isoformat()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "results": docs,
    }
