"""
Backend-neutral HTTP helpers shared by the sync and async clients.

This module holds the pure, side-effect-free decision logic that both
``lotr_sdk.http.HTTPClient`` (requests) and ``lotr_sdk._async.http.AsyncHTTPClient``
(httpx) depend on. None of these functions perform I/O or sleep — keeping the
status-mapping and retry rules in one place means a fix applies to both clients.

The only thing the two request stacks differ on is the wait primitive
(``time.sleep`` vs ``await asyncio.sleep``) and the lock type
(``threading.Lock`` vs ``asyncio.Lock``).
"""

from __future__ import annotations

import random
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from lotr_sdk.exceptions import (
    APIError,
    AuthError,
    NotFoundError,
    RateLimitError,
)

if TYPE_CHECKING:
    from lotr_sdk.cache import CacheConfig
    from lotr_sdk.http import RetryConfig

__all__ = [
    "make_cache_key",
    "raise_for_status",
    "jittered_backoff",
    "effective_ttl",
    "next_retry_sleep",
    "RAISE",
]

# Named constants so status codes never appear as bare integers.
_HTTP_UNAUTHORIZED = 401
_HTTP_NOT_FOUND = 404
_HTTP_TOO_MANY_REQUESTS = 429
_HTTP_SERVER_ERROR_MIN = 500
_HTTP_SERVER_ERROR_MAX = 599

# Sentinel returned by next_retry_sleep() meaning "do not retry — re-raise now".
RAISE = object()


def make_cache_key(endpoint: str, params: dict[str, Any] | None) -> str:
    """Build a deterministic cache key for a GET request.

    ``sorted()`` on the params dict guarantees the same key regardless of
    insertion order — necessary because ``FilterOptions.to_query_params()``
    returns a plain dict whose ordering is an implementation detail.
    """
    if params:
        pairs = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        return f"GET:{endpoint}?{pairs}"
    return f"GET:{endpoint}"


def raise_for_status(
    status: int, headers: Mapping[str, str], endpoint: str
) -> None:
    """Map an HTTP error status to an SDK exception.

    Backend-neutral: takes the status code and a header mapping rather than a
    library-specific response object, so both requests and httpx responses
    feed the same logic. The only place in the SDK where HTTP status codes are
    inspected. 2xx returns without raising; everything else raises.
    """
    if 200 <= status < 300:
        return

    if status == _HTTP_UNAUTHORIZED:
        raise AuthError(
            f"Authentication failed (HTTP {status}): "
            "check that LOTR_API_KEY is set and valid"
        )

    if status == _HTTP_NOT_FOUND:
        parts = endpoint.strip("/").split("/")
        resource_id = parts[1] if len(parts) > 1 else parts[0]
        raise NotFoundError(
            f"Resource not found: {endpoint!r} (HTTP {status})",
            resource_id=resource_id,
        )

    if status == _HTTP_TOO_MANY_REQUESTS:
        retry_after_raw = headers.get("Retry-After", "0")
        try:
            retry_after = int(retry_after_raw)
        except ValueError:
            retry_after = 0
        raise RateLimitError(
            f"Rate limit exceeded (HTTP {status}). Retry after {retry_after}s.",
            retry_after=retry_after,
        )

    if _HTTP_SERVER_ERROR_MIN <= status <= _HTTP_SERVER_ERROR_MAX:
        raise APIError(
            f"Server error (HTTP {status}): {endpoint!r}",
            status_code=status,
        )

    raise APIError(
        f"Unexpected client error (HTTP {status}): {endpoint!r}",
        status_code=status,
    )


def jittered_backoff(attempt: int, factor: float) -> float:
    """Exponential backoff with ±50% jitter.

    Multiplies the base sleep by ``uniform(0.5, 1.5)`` so concurrent callers
    that failed at the same time do not retry in lock-step. The minimum sleep
    is always 50% of the base value.
    """
    base = factor * (2 ** (attempt - 1))
    return base * random.uniform(0.5, 1.5)


def effective_ttl(cache_config: CacheConfig | None, endpoint: str) -> int:
    """Resolve the TTL for a given endpoint.

    Strips the leading slash and takes the first path segment as the resource
    name (``/movie/123/quote`` → ``"movie"``). Looks it up in
    ``cache_config.resource_ttl``; falls back to ``cache_config.ttl``. Returns
    300 when no cache config is present.
    """
    if cache_config is None:
        return 300
    resource = endpoint.strip("/").split("/")[0]
    return cache_config.resource_ttl.get(resource, cache_config.ttl)


def next_retry_sleep(
    exc: Exception, attempt: int, cfg: RetryConfig
) -> float | object:
    """Decide what to do after a failed attempt.

    Encodes the retry rules in one place:
    - 429 (RateLimitError): honour ``Retry-After`` when present, otherwise
      jittered backoff; either way capped at ``max_wait``.
    - 5xx / unexpected (APIError): exponential jittered backoff capped at
      ``max_wait``.
    - 401 / 404 and any status not in ``retry_on``: never retried.

    Returns the number of seconds to sleep before the next attempt, or the
    ``RAISE`` sentinel meaning the caller must re-raise ``exc`` immediately
    (status not retryable, or the final attempt has been exhausted).
    """
    if isinstance(exc, RateLimitError):
        if _HTTP_TOO_MANY_REQUESTS not in cfg.retry_on:
            return RAISE
        if attempt == cfg.max_attempts:
            return RAISE
        if exc.retry_after > 0:
            raw_wait = float(exc.retry_after)
        else:
            raw_wait = jittered_backoff(attempt, cfg.backoff_factor)
        return min(raw_wait, cfg.max_wait)

    if isinstance(exc, APIError):
        if exc.status_code not in cfg.retry_on:
            return RAISE
        if attempt == cfg.max_attempts:
            return RAISE
        return min(jittered_backoff(attempt, cfg.backoff_factor), cfg.max_wait)

    return RAISE
