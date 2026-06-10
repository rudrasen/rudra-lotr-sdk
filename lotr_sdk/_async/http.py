"""
AsyncHTTPClient — single authenticated httpx.AsyncClient for The One API.

Async counterpart of ``lotr_sdk.http.HTTPClient``. It mirrors the same
three-layer request flow and shares all status-mapping and retry decisions with
the sync client via ``lotr_sdk._http_core`` — the only differences are the wait
primitive (``await asyncio.sleep`` instead of ``time.sleep``) and the dog-pile
lock type (``asyncio.Lock`` instead of ``threading.Lock``).

Request flow (when cache and retry are configured):

    _request()               cache-aware outer wrapper
        ↓ cache miss
    _execute_with_retry()    retry loop (exponential backoff / Retry-After)
        ↓ each attempt
    _raw_request()           bare HTTP — one request, no cache, no retry
"""

from __future__ import annotations

import asyncio
import threading
import weakref
from typing import Any

import httpx

from lotr_sdk._http_core import (
    RAISE,
    effective_ttl,
    make_cache_key,
    next_retry_sleep,
    raise_for_status,
)
from lotr_sdk.cache import CacheConfig, CacheProtocol
from lotr_sdk.exceptions import APIError, RateLimitError
from lotr_sdk.http import RetryConfig

__all__ = ["AsyncHTTPClient"]


class AsyncHTTPClient:
    """Single-session authenticated async HTTP client for The One API.

    Wraps ``httpx.AsyncClient`` with Bearer-token auth, timeout enforcement,
    HTTP status → SDK exception mapping (shared with the sync client), optional
    LRU/TTL caching, and optional retry-with-backoff.

    Concurrency safety:
    - The ``Authorization`` header is set once at construction and never
      modified.
    - Per-key ``asyncio.Lock`` objects (held in a ``WeakValueDictionary``)
      prevent the dog-pile problem within the event loop: only one coroutine
      fetches a given cache key at a time; waiters re-check the cache after the
      lock is released. A ``threading.Lock`` is NOT used here because it would
      block the event loop.

    Args mirror :class:`lotr_sdk.http.HTTPClient`.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        timeout: int | float | tuple[float, float] = 10,
        cache: CacheProtocol | None = None,
        cache_config: CacheConfig | None = None,
        retry_config: RetryConfig | None = None,
    ) -> None:
        self._base_url = base_url
        self._cache = cache
        self._cache_config = cache_config
        self._retry_config = retry_config
        # httpx accepts a (connect, read) tuple via httpx.Timeout; a scalar
        # applies to all phases. Pass it through unchanged.
        if isinstance(timeout, tuple):
            connect, read = timeout
            httpx_timeout: Any = httpx.Timeout(read, connect=connect)
        else:
            httpx_timeout = timeout
        self._client = httpx.AsyncClient(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx_timeout,
        )
        # Per-key locks for dog-pile prevention. The metadata map is guarded by
        # a plain threading.Lock — get_key_lock never awaits, so it cannot be
        # preempted between the get and the insert within a single event loop.
        self._key_locks: weakref.WeakValueDictionary[
            str, asyncio.Lock
        ] = weakref.WeakValueDictionary()
        self._key_locks_meta = threading.Lock()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an authenticated request; return the JSON body as a dict.

        Cache layer (GET only) and 429 TTL extension behave identically to the
        sync client. Non-GET methods and requests with no cache bypass the
        cache layer entirely.
        """
        if self._cache is None or method.upper() != "GET":
            return await self._execute_with_retry(method, endpoint, params)

        key = make_cache_key(endpoint, params)

        # Fast path.
        cached = self._cache.get(key)
        if cached is not None:
            return cached  # type: ignore[return-value]

        # Slow path — dog-pile lock.
        key_lock = self._get_key_lock(key)
        async with key_lock:
            # Double-check: another coroutine may have populated the cache
            # while we were waiting for the key lock.
            cached = self._cache.get(key)
            if cached is not None:
                return cached  # type: ignore[return-value]

            try:
                result = await self._execute_with_retry(method, endpoint, params)
            except RateLimitError as exc:
                # Extend cached entries so they survive the rate-limit window.
                if hasattr(self._cache, "extend_all_ttl"):
                    self._cache.extend_all_ttl(  # type: ignore[union-attr]
                        exc.retry_after if exc.retry_after > 0 else 60
                    )
                raise

            self._cache.set(
                key, result, ttl=effective_ttl(self._cache_config, endpoint)
            )
            return result

    # ------------------------------------------------------------------
    # Retry layer
    # ------------------------------------------------------------------

    async def _execute_with_retry(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Wrap ``_raw_request`` in the configured retry loop.

        Retry rules are shared with the sync client via ``next_retry_sleep``;
        the only difference is ``await asyncio.sleep`` so the event loop stays
        free during backoff. When ``retry_config`` is ``None``, a single
        attempt is made.
        """
        if self._retry_config is None:
            return await self._raw_request(method, endpoint, params)

        cfg = self._retry_config
        last_exc: Exception | None = None

        for attempt in range(1, cfg.max_attempts + 1):
            try:
                return await self._raw_request(method, endpoint, params)
            except (RateLimitError, APIError) as exc:
                sleep_for = next_retry_sleep(exc, attempt, cfg)
                if sleep_for is RAISE:
                    raise
                await asyncio.sleep(sleep_for)  # type: ignore[arg-type]
                last_exc = exc

        # Unreachable: the last iteration always raises.  Satisfies type checker.
        raise last_exc  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Raw HTTP layer
    # ------------------------------------------------------------------

    async def _raw_request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute one authenticated HTTP request; return the JSON body as a dict.

        Non-2xx responses always raise an SDK exception. JSON-decode failure on
        a 2xx is raised as APIError. Pydantic validation is NOT done here; call
        parse_response() after.

        Raises:
            AuthError:       HTTP 401
            NotFoundError:   HTTP 404
            RateLimitError:  HTTP 429
            APIError:        HTTP 5xx, unexpected 4xx, network failure, bad JSON
        """
        try:
            response = await self._client.request(
                method=method,
                url=endpoint,
                params=params,
            )
        except httpx.RequestError as exc:
            # Never reached the server — no status code available.
            raise APIError(
                f"Network error contacting {self._base_url}{endpoint!r}: {exc}",
                status_code=0,
            ) from exc

        raise_for_status(response.status_code, response.headers, endpoint)

        try:
            return response.json()  # type: ignore[no-any-return]
        except ValueError as exc:
            raise APIError(
                f"Response from {endpoint!r} is not valid JSON: {exc}",
                status_code=response.status_code,
            ) from exc

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_key_lock(self, key: str) -> asyncio.Lock:
        """Return (or create) the per-key ``asyncio.Lock`` for dog-pile prevention.

        The WeakValueDictionary releases the Lock once no coroutine holds a
        local reference. Callers MUST assign the result to a local variable
        before entering the ``async with`` block so the GC cannot collect it
        mid-operation.
        """
        with self._key_locks_meta:
            lock = self._key_locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._key_locks[key] = lock
            return lock

    async def aclose(self) -> None:
        """Release the underlying connection pool."""
        await self._client.aclose()

    async def __aenter__(self) -> AsyncHTTPClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()
