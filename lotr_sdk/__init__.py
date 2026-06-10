"""
LOTR SDK — Python client for The One API (Lord of the Rings).
"""

from typing import TYPE_CHECKING, Any

from lotr_sdk.cache import CacheConfig, CacheProtocol, InMemoryCache
from lotr_sdk.client import LotRClient
from lotr_sdk.exceptions import (
    APIError,
    AuthError,
    LotRError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from lotr_sdk.http import RetryConfig
from lotr_sdk.models import FilterOperator, FilterOptions, ListResponse, Movie, Quote

__all__ = [
    "LotRClient",
    "AsyncLotRClient",
    # cache
    "CacheConfig",
    "CacheProtocol",
    "InMemoryCache",
    # retry
    "RetryConfig",
    # exceptions
    "LotRError",
    "AuthError",
    "NotFoundError",
    "RateLimitError",
    "APIError",
    "ValidationError",
    # models
    "FilterOptions",
    "FilterOperator",
    "ListResponse",
    "Movie",
    "Quote",
]

if TYPE_CHECKING:
    from lotr_sdk._async.client import AsyncLotRClient


def __getattr__(name: str) -> Any:
    """Lazily expose AsyncLotRClient so importing lotr_sdk never requires httpx.

    The async client depends on httpx, which is an optional extra
    (``pip install rudra-sdk[async]``). Importing it eagerly would force httpx
    on every user, including sync-only callers. PEP 562 module ``__getattr__``
    defers the import until ``lotr_sdk.AsyncLotRClient`` is actually accessed,
    and turns a missing httpx into an actionable error.
    """
    if name == "AsyncLotRClient":
        try:
            from lotr_sdk._async.client import AsyncLotRClient
        except ImportError as exc:
            raise ImportError(
                "AsyncLotRClient requires the optional 'async' extra. "
                "Install it with: pip install 'rudra-sdk[async]'"
            ) from exc
        return AsyncLotRClient
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
