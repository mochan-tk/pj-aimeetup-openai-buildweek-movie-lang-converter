"""OpenAI client construction and bounded exponential retry helpers."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

from openai import OpenAI, RateLimitError

T = TypeVar("T")


def get_openai_client() -> OpenAI:
    """Create a client using the standard ``OPENAI_API_KEY`` environment variable."""

    return OpenAI()


def with_rate_limit_retry(
    operation: Callable[[], T],
    *,
    attempts: int = 5,
    initial_delay: float = 1.0,
    logger: logging.Logger | None = None,
) -> T:
    """Retry HTTP 429 responses with exponential backoff."""

    active_logger = logger or logging.getLogger(__name__)
    delay = initial_delay
    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except RateLimitError:
            if attempt == attempts:
                raise
            active_logger.warning(
                "OpenAI rate limit on attempt %d/%d; retrying in %.1fs",
                attempt,
                attempts,
                delay,
            )
            time.sleep(delay)
            delay *= 2
    raise RuntimeError("unreachable")
