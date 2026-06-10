"""
AsyncLotRClient — async entry point for the LOTR SDK.

Async counterpart of ``lotr_sdk.client.LotRClient``. Same API-key resolution
and configuration; the only differences are that resource methods are awaitable
and the client is an async context manager (``async with`` / ``aclose()``).

Does not load .env files; call python-dotenv's load_dotenv() before
constructing AsyncLotRClient if env-file-based key management is needed.
"""

from __future__ import annotations

import os

from lotr_sdk._async.http import AsyncHTTPClient
from lotr_sdk._async.resources.movies import AsyncMoviesResource
from lotr_sdk._async.resources.quotes import AsyncQuotesResource
from lotr_sdk.cache import CacheConfig, InMemoryCache
from lotr_sdk.exceptions import AuthError
from lotr_sdk.http import RetryConfig

__all__ = ["AsyncLotRClient"]

_BASE_URL = "https://the-one-api.dev/v2"
_ENV_KEY = "LOTR_API_KEY"


class AsyncLotRClient:
    """Async entry point for the LOTR SDK.

    Instantiate once per application; share the instance freely across
    coroutines on the same event loop. The underlying ``httpx.AsyncClient`` is
    connection-pooled.

    Args mirror :class:`lotr_sdk.client.LotRClient`. The ``InMemoryCache`` is
    reused unchanged — its operations are non-blocking and safe to call from
    async code without ``await``.

    Example::

        from lotr_sdk import AsyncLotRClient

        async with AsyncLotRClient.with_defaults() as client:
            movies = await client.movies.list()
            quote  = await client.quotes.get("5cd96e05de30eff6ebcce7e9")

    Raises:
        AuthError: Neither ``api_key`` nor ``LOTR_API_KEY`` env var is set.
    """

    def __init__(
        self,
        api_key: str | None = None,
        timeout: int | float | tuple[float, float] = 10,
        cache_config: CacheConfig | None = None,
        retry_config: RetryConfig | None = None,
        base_url: str = _BASE_URL,
    ) -> None:
        resolved_key = (api_key or os.environ.get(_ENV_KEY, "")).strip() or None
        if not resolved_key:
            raise AuthError(
                f"No API key provided. Pass api_key= to AsyncLotRClient() or set "
                f"the {_ENV_KEY!r} environment variable before constructing the client."
            )

        cache = InMemoryCache(cache_config) if cache_config is not None else None

        self._http = AsyncHTTPClient(
            api_key=resolved_key,
            base_url=base_url,
            timeout=timeout,
            cache=cache,
            cache_config=cache_config,
            retry_config=retry_config,
        )

        self.movies: AsyncMoviesResource = AsyncMoviesResource(self._http)
        self.quotes: AsyncQuotesResource = AsyncQuotesResource(self._http)

        # Public-facing config for __repr__. The API key is deliberately
        # excluded — repr must be safe to log without leaking credentials.
        self._repr_base_url = base_url
        self._repr_timeout = timeout
        self._repr_cache = "enabled" if cache_config is not None else "disabled"
        self._repr_retry = "enabled" if retry_config is not None else "disabled"

    @classmethod
    def with_defaults(
        cls,
        api_key: str | None = None,
        timeout: int | float | tuple[float, float] = 10,
        base_url: str = _BASE_URL,
        cache_config: CacheConfig | None = None,
        retry_config: RetryConfig | None = None,
    ) -> AsyncLotRClient:
        """Construct with production-ready cache and retry settings pre-configured.

        Equivalent to passing ``CacheConfig(ttl=600, jitter=0.1)`` and
        ``RetryConfig(max_attempts=3, backoff_factor=1.0)``. Any explicitly
        provided config overrides the corresponding default.
        """
        return cls(
            api_key=api_key,
            timeout=timeout,
            base_url=base_url,
            cache_config=cache_config or CacheConfig(ttl=600, jitter=0.1),
            retry_config=retry_config or RetryConfig(max_attempts=3, backoff_factor=1.0),
        )

    def __repr__(self) -> str:
        """Return a log-safe representation showing configuration, never credentials."""
        return (
            f"AsyncLotRClient("
            f"base_url={self._repr_base_url!r}, "
            f"timeout={self._repr_timeout}, "
            f"cache={self._repr_cache}, "
            f"retry={self._repr_retry})"
        )

    async def aclose(self) -> None:
        """Release the underlying connection pool. Safe to call multiple times."""
        await self._http.aclose()

    async def __aenter__(self) -> AsyncLotRClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()
