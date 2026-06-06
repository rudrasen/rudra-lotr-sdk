"""
MoviesResource — wraps the /movie family of endpoints.

Deliberately thin: no business logic. All HTTP via HTTPClient._request();
all response validation via parse_response(). An unknown movie_id returns
HTTP 404 from the API, which HTTPClient maps to NotFoundError.

filters passed to quotes() apply to the quote list, not the movie lookup.
"""

from __future__ import annotations

from typing import Any

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import HTTPClient, parse_response
from lotr_sdk.models import FilterOptions, ListResponse, Movie, Quote

__all__ = ["MoviesResource"]

_ENDPOINT_LIST = "/movie"
_ENDPOINT_GET = "/movie/{id}"
_ENDPOINT_QUOTES = "/movie/{id}/quote"


class MoviesResource:
    """Namespaced resource for the /movie family of endpoints.

    Accessed via ``client.movies`` — never instantiated directly by callers.
    """

    def __init__(self, http: HTTPClient) -> None:
        self._http = http

    def list(self, filters: FilterOptions | None = None) -> ListResponse[Movie]:
        """Return all movies, with optional pagination / filtering.

        :param filters: Pagination and field filter settings.
            Pass ``None`` (default) for no constraints.
        :type filters: FilterOptions | None
        :returns: Paginated envelope containing ``Movie`` objects alongside
            ``total``, ``page``, ``pages``, ``limit``, and ``offset`` metadata.
        :rtype: ListResponse[Movie]
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Movie`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient, FilterOptions

            client = LotRClient()

            # All movies
            movies = client.movies.list()
            for movie in movies.docs:
                print(movie.name, movie.rotten_tomatoes_score)

            # First 5 movies only
            movies = client.movies.list(filters=FilterOptions(limit=5))
        """
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Movie], data)

    def get(self, movie_id: str) -> Movie:
        """Fetch a single movie by its API ID.

        :param movie_id: The One API document ID,
            e.g. ``"5cd95395de30eff6ebccde5b"``.
        :type movie_id: str
        :returns: Frozen Pydantic model for the matched document.
        :rtype: Movie
        :raises NotFoundError: ``movie_id`` does not exist in the API.
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Movie`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient

            client = LotRClient()
            movie = client.movies.get("5cd95395de30eff6ebccde5b")
            print(movie.name, movie.runtime_in_minutes)
        """
        endpoint = _ENDPOINT_GET.format(id=movie_id)
        data = self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Movie], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {movie_id!r}",
                resource_id=movie_id,
            )
        return envelope.docs[0]

    def quotes(
        self,
        movie_id: str,
        filters: FilterOptions | None = None,
    ) -> ListResponse[Quote]:
        """Return quotes for a given movie, with optional filtering.

        **API limitation:** The One API only stores quotes for the three core
        Lord of the Rings trilogy films. Calling this method with any other
        movie ID (e.g. The Hobbit films) returns an empty ``docs`` list rather
        than a 404 — the API accepts the request but has no quote data for it.

        Trilogy movie IDs with quote data:

        +-----------------------------------------+------------------------------+
        | Movie                                   | ID                           |
        +=========================================+==============================+
        | The Fellowship of the Ring              | 5cd95395de30eff6ebccde5c     |
        +-----------------------------------------+------------------------------+
        | The Two Towers                          | 5cd95395de30eff6ebccde5b     |
        +-----------------------------------------+------------------------------+
        | The Return of the King                  | 5cd95395de30eff6ebccde5d     |
        +-----------------------------------------+------------------------------+

        :param movie_id: The One API document ID of the movie.
        :type movie_id: str
        :param filters: Pagination and field filter settings. Applied to the
            quote list, not the movie lookup.
        :type filters: FilterOptions | None
        :returns: Paginated quote envelope. ``docs`` will be empty for
            non-trilogy movie IDs.
        :rtype: ListResponse[Quote]
        :raises NotFoundError: ``movie_id`` does not exist.
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Quote`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient

            client = LotRClient()
            # The Fellowship of the Ring
            quotes = client.movies.quotes("5cd95395de30eff6ebccde5c")
            for quote in quotes.docs:
                print(quote.dialog)
        """
        endpoint = _ENDPOINT_QUOTES.format(id=movie_id)
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", endpoint, params=params)
        return parse_response(ListResponse[Quote], data)
