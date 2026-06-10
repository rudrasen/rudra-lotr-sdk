"""
AsyncMoviesResource — async wrapper for the /movie family of endpoints.

Async counterpart of ``lotr_sdk.resources.movies.MoviesResource``. Deliberately
thin: no business logic. All HTTP via AsyncHTTPClient._request(); all response
validation via the shared synchronous parse_response(). An unknown movie_id
returns HTTP 404 from the API, which maps to NotFoundError.

filters passed to quotes() apply to the quote list, not the movie lookup.
"""

from __future__ import annotations

from typing import Any

from lotr_sdk._async.http import AsyncHTTPClient
from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import parse_response
from lotr_sdk.models import FilterOptions, ListResponse, Movie, Quote

__all__ = ["AsyncMoviesResource"]

_ENDPOINT_LIST = "/movie"
_ENDPOINT_GET = "/movie/{id}"
_ENDPOINT_QUOTES = "/movie/{id}/quote"


class AsyncMoviesResource:
    """Async namespaced resource for the /movie family of endpoints.

    Accessed via ``client.movies`` — never instantiated directly by callers.
    """

    def __init__(self, http: AsyncHTTPClient) -> None:
        self._http = http

    async def list(
        self, filters: FilterOptions | None = None
    ) -> ListResponse[Movie]:
        """Return all movies, with optional pagination / filtering.

        Raises:
            AuthError, RateLimitError, APIError, ValidationError — see the sync
            :class:`~lotr_sdk.resources.movies.MoviesResource` for details.
        """
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = await self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Movie], data)

    async def get(self, movie_id: str) -> Movie:
        """Fetch a single movie by its API ID.

        Raises:
            NotFoundError when ``movie_id`` does not exist; plus AuthError,
            RateLimitError, APIError, ValidationError.
        """
        endpoint = _ENDPOINT_GET.format(id=movie_id)
        data = await self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Movie], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {movie_id!r}",
                resource_id=movie_id,
            )
        return envelope.docs[0]

    async def quotes(
        self,
        movie_id: str,
        filters: FilterOptions | None = None,
    ) -> ListResponse[Quote]:
        """Return quotes for a given movie, with optional filtering.

        **API limitation:** The One API only stores quotes for the three core
        trilogy films. Other movie IDs return an empty ``docs`` list rather
        than a 404.
        """
        endpoint = _ENDPOINT_QUOTES.format(id=movie_id)
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = await self._http._request("GET", endpoint, params=params)
        return parse_response(ListResponse[Quote], data)
