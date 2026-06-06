"""
QuotesResource — wraps the /quote family of endpoints.

Deliberately thin: no business logic. All HTTP via HTTPClient._request();
all response validation via parse_response(). An unknown quote_id returns
HTTP 404 from the API, which HTTPClient maps to NotFoundError.
"""

from __future__ import annotations

from typing import Any

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import HTTPClient, parse_response
from lotr_sdk.models import FilterOptions, ListResponse, Quote

__all__ = ["QuotesResource"]

_ENDPOINT_LIST = "/quote"
_ENDPOINT_GET = "/quote/{id}"


class QuotesResource:
    """Namespaced resource for the /quote family of endpoints.

    Accessed via ``client.quotes`` — never instantiated directly by callers.
    """

    def __init__(self, http: HTTPClient) -> None:
        self._http = http

    def list(self, filters: FilterOptions | None = None) -> ListResponse[Quote]:
        """Return all quotes, with optional pagination / filtering.

        :param filters: Pagination and field filter settings.
            Pass ``None`` (default) for no constraints.
        :type filters: FilterOptions | None
        :returns: Paginated envelope containing ``Quote`` objects alongside
            ``total``, ``page``, ``pages``, ``limit``, and ``offset`` metadata.
        :rtype: ListResponse[Quote]
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Quote`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient, FilterOptions

            client = LotRClient()

            # All quotes
            quotes = client.quotes.list()
            print(f"{quotes.total} quotes total")

            # Paginate
            page1 = client.quotes.list(filters=FilterOptions(limit=10, page=1))
        """
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Quote], data)

    def get(self, quote_id: str) -> Quote:
        """Fetch a single quote by its API ID.

        :param quote_id: The One API document ID,
            e.g. ``"5cd96e05de30eff6ebcce7e9"``.
        :type quote_id: str
        :returns: Frozen Pydantic model for the matched document.
        :rtype: Quote
        :raises NotFoundError: ``quote_id`` does not exist in the API.
        :raises AuthError: API key is missing or invalid.
        :raises RateLimitError: Too many requests; check ``retry_after``.
        :raises APIError: Network failure, server error, or malformed JSON.
        :raises ValidationError: Response shape did not match the ``Quote`` schema.

        :Example:

        .. code-block:: python

            from lotr_sdk import LotRClient

            client = LotRClient()
            quote = client.quotes.get("5cd96e05de30eff6ebcce7e9")
            print(quote.dialog)
        """
        endpoint = _ENDPOINT_GET.format(id=quote_id)
        data = self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Quote], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {quote_id!r}",
                resource_id=quote_id,
            )
        return envelope.docs[0]
