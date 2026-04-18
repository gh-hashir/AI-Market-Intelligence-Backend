"""
Pydantic models for processed articles stored in MongoDB processed_data collection.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class ProcessedArticle(BaseModel):
    """Represents an article enriched with NLP features."""

    url: str                           # unique key (matches raw_data)
    title: str
    category: str = "general"
    published_at: datetime

    # NLP features
    keywords: List[str] = Field(default_factory=list)
    sentiment: str = "neutral"         # positive | negative | neutral
    sentiment_score: float = 0.0       # -1.0 to +1.0
    trend_score: float = 0.0           # computed score

    processed_timestamp: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"populate_by_name": True}

    def to_document(self) -> dict:
        """Convert to a MongoDB-ready dict."""
        return {
            "url": self.url,
            "title": self.title,
            "category": self.category,
            "published_at": self.published_at,
            "keywords": self.keywords,
            "sentiment": self.sentiment,
            "sentiment_score": self.sentiment_score,
            "trend_score": self.trend_score,
            "processed_timestamp": self.processed_timestamp,
        }
