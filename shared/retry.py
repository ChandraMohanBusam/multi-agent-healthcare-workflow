"""
Retry decorator with exponential backoff for all agent tool calls.
Applied to any function that makes external calls: MySQL, Redis, notifications.
"""

import time
import functools
from typing import Type, Tuple

from shared.logger import get_logger

logger = get_logger("retry")


def with_retry(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    correlation_id: str = "system",
):
    """
    Decorator that retries a function on failure with exponential backoff.

    Args:
        max_attempts: Maximum number of attempts before raising.
        initial_delay: Initial wait time in seconds.
        backoff_factor: Multiplier applied to delay after each attempt.
        exceptions: Tuple of exception types to catch and retry.
        correlation_id: Used for structured log entries.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exception = exc
                    logger.warning(
                        "retry_attempt",
                        correlation_id=correlation_id,
                        function=func.__name__,
                        attempt=attempt,
                        max_attempts=max_attempts,
                        error=str(exc),
                        next_delay_seconds=delay if attempt < max_attempts else None,
                    )
                    if attempt < max_attempts:
                        time.sleep(delay)
                        delay *= backoff_factor
            logger.error(
                "retry_exhausted",
                correlation_id=correlation_id,
                function=func.__name__,
                max_attempts=max_attempts,
                error=str(last_exception),
            )
            raise last_exception
        return wrapper
    return decorator
