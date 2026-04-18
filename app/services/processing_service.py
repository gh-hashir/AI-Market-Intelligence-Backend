"""
Data Processing Engine.

Responsibilities:
- Read unprocessed articles from raw_data
- Extract top keywords using NLTK
- Perform sentiment analysis with TextBlob
- Compute a recency-weighted trend score
- Bulk upsert enriched records into processed_data
"""

import time
from datetime import datetime, timezone, timedelta
from typing import List, Optional

import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from textblob import TextBlob

from app.database.mongodb import get_database
from app.models.processed_article import ProcessedArticle
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── NLTK setup ────────────────────────────────────────────────────────────────
_NLTK_READY = False


def ensure_nltk_data() -> None:
    """Download required NLTK datasets once."""
    global _NLTK_READY
    if _NLTK_READY:
        return
    for resource in ["punkt", "stopwords", "punkt_tab"]:
        try:
            nltk.download(resource, quiet=True)
        except Exception as e:
            logger.warning(f"NLTK download failed for {resource}: {e}")
    _NLTK_READY = True


# ── Keyword Extraction ────────────────────────────────────────────────────────
_EXTRA_STOPWORDS = {
    "said", "says", "also", "would", "could", "one", "two", "three",
    "first", "new", "like", "year", "years", "make", "made", "use",
    "using", "used", "get", "got", "may", "will", "even", "back",
    "us", "u", "s", "n", "–", "-", "'s", "``", "''",
}

TOP_KEYWORDS = 10


def extract_keywords(text: Optional[str]) -> List[str]:
    """
    Tokenize text, remove stopwords and punctuation,
    count frequency, return top N keywords.
    """
    if not text:
        return []

    ensure_nltk_data()

    try:
        sw = set(stopwords.words("english")) | _EXTRA_STOPWORDS
    except LookupError:
        sw = _EXTRA_STOPWORDS

    try:
        tokens = word_tokenize(text.lower())
    except Exception:
        tokens = text.lower().split()

    # Keep alpha tokens longer than 2 chars that aren't stopwords
    filtered = [
        t for t in tokens
        if t.isalpha() and len(t) > 2 and t not in sw
    ]

    if not filtered:
        return []

    freq: dict = {}
    for t in filtered:
        freq[t] = freq.get(t, 0) + 1

    sorted_tokens = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [word for word, _ in sorted_tokens[:TOP_KEYWORDS]]


# ── Sentiment Analysis ────────────────────────────────────────────────────────

def analyze_sentiment(text: Optional[str]) -> tuple[str, float]:
    """
    Use TextBlob polarity score to classify sentiment.
    Returns (label, score) where score ∈ [-1.0, 1.0].
    """
    if not text:
        return "neutral", 0.0

    try:
        blob = TextBlob(text)
        score = round(blob.sentiment.polarity, 4)
    except Exception:
        return "neutral", 0.0

    if score > 0.05:
        label = "positive"
    elif score < -0.05:
        label = "negative"
    else:
        label = "neutral"

    return label, score


# ── Trend Score ───────────────────────────────────────────────────────────────

# Source tier weights (higher = more reputable source)
SOURCE_WEIGHTS = {
    "reuters": 1.3,
    "bbc news": 1.3,
    "the new york times": 1.2,
    "bloomberg": 1.2,
    "techcrunch": 1.1,
    "the verge": 1.1,
    "cnn": 1.0,
    "default": 0.9,
}

NOW = None  # Will use datetime.utcnow() each call


def _recency_weight(published_at: datetime) -> float:
    """
    Compute recency weight based on article age.
    - Last 6h  → 1.0
    - Last 24h → 0.7
    - Last 7d  → 0.3
    - Older    → 0.1
    """
    now = datetime.utcnow()
    age = now - published_at

    if age <= timedelta(hours=6):
        return 1.0
    elif age <= timedelta(hours=24):
        return 0.7
    elif age <= timedelta(days=7):
        return 0.3
    else:
        return 0.1


def _source_weight(source: Optional[str]) -> float:
    """Return weight for a news source name."""
    if not source:
        return SOURCE_WEIGHTS["default"]
    key = source.lower().strip()
    return SOURCE_WEIGHTS.get(key, SOURCE_WEIGHTS["default"])


def compute_trend_score(
    keywords: List[str],
    published_at: datetime,
    source: Optional[str],
    sentiment_score: float,
) -> float:
    """
    Trend Score = keyword_density × recency_weight × source_weight × sentiment_boost
    """
    keyword_density = min(len(keywords) / TOP_KEYWORDS, 1.0)  # normalize 0–1
    recency = _recency_weight(published_at)
    source_w = _source_weight(source)
    sentiment_boost = 1.0 + abs(sentiment_score) * 0.2  # stronger sentiment → more trend

    score = keyword_density * recency * source_w * sentiment_boost
    return round(score, 4)


# ── Main Processing Pipeline ──────────────────────────────────────────────────

async def run_processing() -> int:
    """
    Process all articles in raw_data that haven't been processed yet.
    Returns count of articles processed.
    """
    ensure_nltk_data()
    db = get_database()
    raw_col = db["raw_data"]
    proc_col = db["processed_data"]

    # Find URLs already in processed_data (async for cannot be used inside set())
    processed_urls: set = set()
    async for doc in proc_col.find({}, {"url": 1, "_id": 0}):
        processed_urls.add(doc["url"])
    logger.info(f"Already processed: {len(processed_urls)} articles")

    # Fetch raw articles not yet processed
    cursor = raw_col.find({"url": {"$nin": list(processed_urls)}})
    raw_docs = await cursor.to_list(length=None)
    logger.info(f"Articles to process: {len(raw_docs)}")

    if not raw_docs:
        return 0

    processed: List[dict] = []

    for doc in raw_docs:
        text = " ".join(filter(None, [doc.get("title"), doc.get("content")]))
        keywords = extract_keywords(text)
        sentiment_label, sentiment_score = analyze_sentiment(text)
        trend_score = compute_trend_score(
            keywords,
            published_at=doc.get("published_at", datetime.utcnow()),
            source=doc.get("source"),
            sentiment_score=sentiment_score,
        )

        article = ProcessedArticle(
            url=doc["url"],
            title=doc.get("title", ""),
            category=doc.get("category", "general"),
            published_at=doc.get("published_at", datetime.utcnow()),
            keywords=keywords,
            sentiment=sentiment_label,
            sentiment_score=sentiment_score,
            trend_score=trend_score,
        )
        processed.append(article.to_document())

    # ── Bulk upsert into processed_data ──────────────────────────────────────
    if processed:
        from pymongo import UpdateOne
        operations = [
            UpdateOne(
                {"url": doc["url"]},
                {"$set": doc},
                upsert=True,
            )
            for doc in processed
        ]
        result = await proc_col.bulk_write(operations, ordered=False)
        logger.info(
            f"Processing complete: upserted={result.upserted_count}, "
            f"modified={result.modified_count}"
        )

    return len(processed)
