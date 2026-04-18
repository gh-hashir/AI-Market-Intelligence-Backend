"""
Structured logging configuration.
Use: from app.utils.logger import get_logger; logger = get_logger(__name__)
"""

import logging
import sys
from typing import Optional


LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Return a configured logger for the given module name.
    Each logger writes to stdout with a consistent format.
    """
    logger = logging.getLogger(name or "ai_market")

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    return logger


# Root application logger
app_logger = get_logger("ai_market")
