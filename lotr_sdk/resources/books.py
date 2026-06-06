"""
BooksResource — wraps the /book family of endpoints.

Deliberately thin: no business logic. All HTTP via HTTPClient._request();
all response validation via parse_response(). An unknown book_id returns
HTTP 404 from the API, which HTTPClient maps to NotFoundError.
"""

from __future__ import annotations

from typing import Any

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import HTTPClient, parse_response
from lotr_sdk.models import Book, FilterOptions, ListResponse

__all__ = ["BooksResource"]

_ENDPOINT_LIST = "/book"
_ENDPOINT_GET = "/book/{id}"


class BooksResource:
    """Namespaced resource for the /book family of endpoints.

    Accessed via ``client.books`` — never instantiated directly by callers.
    """

    def __init__(self, http: HTTPClient) -> None:
        self._http = http

    def list(self, filters: FilterOptions | None = None) -> ListResponse[Book]:
        """Return all books, with optional pagination / filtering.

        :param filters: Pagination and field filter settings.
            Pass ``None`` (default) for no constraints.
        :type filters: FilterOptions | None
        :returns: Paginated envelope containing ``Book`` objects alongside
            ``total``, ``page``, ``pages``, ``limit``, and ``offset`` metadata.
        :rtype: ListResponse[Book]
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Book`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient, FilterOptions

            client = LotRClient()

            # All books
            books = client.books.list()
            for book in books.docs:
                print(book.name)

            # Paginate
            page1 = client.books.list(filters=FilterOptions(limit=2, page=1))
        """
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Book], data)

    def get(self, book_id: str) -> Book:
        """Fetch a single book by its API ID.

        :param book_id: The One API document ID,
            e.g. ``"5cf5805fb53e011a64671582"``.
        :type book_id: str
        :returns: Frozen Pydantic model for the matched document.
        :rtype: Book
        :raises NotFoundError: ``book_id`` does not exist in the API.
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Book`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient

            client = LotRClient()
            book = client.books.get("5cf5805fb53e011a64671582")
            print(book.name)
        """
        endpoint = _ENDPOINT_GET.format(id=book_id)
        data = self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Book], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {book_id!r}",
                resource_id=book_id,
            )
        return envelope.docs[0]
