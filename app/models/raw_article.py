"""
Pydantic models for raw ingested articles stored in MongoDB raw_data collection.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, HttpUrl


class RawArticle(BaseModel):
    """Represents a cleaned, normalized article as stored in raw_data."""

    title: str
    content: Optional[str] = None
    source: Optional[str] = None
    author: Optional[str] = None
    published_at: datetime
    category: str = "general"
    url: str               # unique key
    ingestion_timestamp: datetime = Field(default_factory=datetime.utcnow)

    model_config = {"populate_by_name": True}

    def to_document(self) -> dict:
        """Convert to a MongoDB-ready dict."""
        return {
            "title": self.title,
            "content": self.content,
            "source": self.source,
            "author": self.author,
            "published_at": self.published_at,
            "category": self.category,
            "url": self.url,
            "ingestion_timestamp": self.ingestion_timestamp,
        }
