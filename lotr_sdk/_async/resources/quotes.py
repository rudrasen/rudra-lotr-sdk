"""
AsyncQuotesResource — async wrapper for the /quote family of endpoints.

Async counterpart of ``lotr_sdk.resources.quotes.QuotesResource``. Deliberately
thin: no business logic. All HTTP via AsyncHTTPClient._request(); all response
validation via the shared synchronous parse_response().
"""

from __future__ import annotations

from typing import Any

from lotr_sdk._async.http import AsyncHTTPClient
from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import parse_response
from lotr_sdk.models import FilterOptions, ListResponse, Quote

__all__ = ["AsyncQuotesResource"]

_ENDPOINT_LIST = "/quote"
_ENDPOINT_GET = "/quote/{id}"


class AsyncQuotesResource:
    """Async namespaced resource for the /quote family of endpoints.

    Accessed via ``client.quotes`` — never instantiated directly by callers.
    """

    def __init__(self, http: AsyncHTTPClient) -> None:
        self._http = http

    async def list(
        self, filters: FilterOptions | None = None
    ) -> ListResponse[Quote]:
        """Return all quotes, with optional pagination / filtering."""
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = await self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Quote], data)

    async def get(self, quote_id: str) -> Quote:
        """Fetch a single quote by its API ID.

        Raises:
            NotFoundError when ``quote_id`` does not exist; plus AuthError,
            RateLimitError, APIError, ValidationError.
        """
        endpoint = _ENDPOINT_GET.format(id=quote_id)
        data = await self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Quote], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {quote_id!r}",
                resource_id=quote_id,
            )
        return envelope.docs[0]
