"""
Text cleaning utilities.
- Strip HTML tags
- Normalize whitespace
- Fix unicode characters
- Normalize category strings
"""

import re
import html
from typing import Optional


# Allowed categories for normalization
CATEGORY_MAP = {
    "business": "business",
    "technology": "technology",
    "tech": "technology",
    "science": "science",
    "health": "health",
    "sports": "sports",
    "entertainment": "entertainment",
    "crypto": "crypto",
    "cryptocurrency": "crypto",
    "finance": "finance",
    "politics": "politics",
    "world": "world",
    "general": "general",
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_CHARS_REMOVED_RE = re.compile(r"\[.*?\]")  # e.g. "[+250 chars]" from News API


def strip_html(text: str) -> str:
    """Remove HTML tags and decode HTML entities."""
    text = html.unescape(text)
    text = _HTML_TAG_RE.sub(" ", text)
    return text


def clean_text(text: Optional[str]) -> Optional[str]:
    """
    Full cleaning pipeline:
    1. Remove HTML tags
    2. Remove News API truncation markers like [+N chars]
    3. Normalize whitespace
    4. Strip leading/trailing whitespace
    """
    if not text:
        return None
    text = strip_html(text)
    text = _CHARS_REMOVED_RE.sub("", text)
    text = _WHITESPACE_RE.sub(" ", text)
    return text.strip() or None


def normalize_category(category: Optional[str]) -> str:
    """Map raw category strings to a normalized set."""
    if not category:
        return "general"
    key = category.lower().strip()
    return CATEGORY_MAP.get(key, "general")


def is_valid_article(title: Optional[str], url: Optional[str]) -> bool:
    """Return False for articles that should be skipped."""
    if not title or not url:
        return False
    if title.strip().lower() in {"[removed]", "removed", ""}:
        return False
    return True
