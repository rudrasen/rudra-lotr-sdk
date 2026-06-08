"""
CharactersResource — wraps the /character family of endpoints.

Deliberately thin: no business logic. All HTTP via HTTPClient._request();
all response validation via parse_response(). An unknown character_id returns
HTTP 404 from the API, which HTTPClient maps to NotFoundError.

filters passed to quotes() apply to the quote list, not the character lookup.
"""

from __future__ import annotations

from typing import Any

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.http import HTTPClient, parse_response
from lotr_sdk.models import Character, FilterOptions, ListResponse, Quote

__all__ = ["CharactersResource"]

_ENDPOINT_LIST = "/character"
_ENDPOINT_GET = "/character/{id}"
_ENDPOINT_QUOTES = "/character/{id}/quote"


class CharactersResource:
    """Namespaced resource for the /character family of endpoints.

    Accessed via ``client.characters`` — never instantiated directly by callers.
    """

    def __init__(self, http: HTTPClient) -> None:
        self._http = http

    def list(self, filters: FilterOptions | None = None) -> ListResponse[Character]:
        """Return all characters, with optional pagination / filtering.

        Args:
            filters: Optional FilterOptions controlling pagination, sort, and
                     field filters. Pass ``None`` (default) for no constraints.

        Returns:
            ListResponse[Character] — paginated envelope with docs, total, pages, etc.

        Raises:
            AuthError:        API key is missing or invalid.
            RateLimitError:   Too many requests; check retry_after.
            APIError:         Network failure, server error, or malformed JSON.
            ValidationError:  Response shape did not match Character schema.
        """
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", _ENDPOINT_LIST, params=params)
        return parse_response(ListResponse[Character], data)

    def get(self, character_id: str) -> Character:
        """Fetch a single character by its API ID.

        Args:
            character_id: The One API document ID, e.g. ``"5cd99d4bde30eff6ebccfbe6"``.

        Returns:
            Character — frozen Pydantic model for the matched document.

        Raises:
            NotFoundError:    character_id does not exist in the API.
            AuthError:        API key is missing or invalid.
            RateLimitError:   Too many requests; check retry_after.
            APIError:         Network failure, server error, or malformed JSON.
            ValidationError:  Response shape did not match Character schema.

        """
        endpoint = _ENDPOINT_GET.format(id=character_id)
        data = self._http._request("GET", endpoint)
        # Single-item responses use the same {"docs": [...]} envelope as list endpoints.
        envelope = parse_response(ListResponse[Character], data)
        if not envelope.docs:
            raise NotFoundError(
                f"Resource not found: no document returned for ID {character_id!r}",
                resource_id=character_id,
            )
        return envelope.docs[0]

    def quotes(
        self,
        character_id: str,
        filters: FilterOptions | None = None,
    ) -> ListResponse[Quote]:
        """Return quotes for a given character, with optional filtering.

        **API limitation:** quotes are only stored for characters that appear
        in the trilogy films. Calling this method with a character ID that has
        no quote data returns an empty ``docs`` list rather than a 404 — the
        API accepts the request but has nothing to return.

        Args:
            character_id: The One API document ID of the character.
            filters:      Optional FilterOptions for pagination / sort / field filter.

        Returns:
            ListResponse[Quote] — paginated quote envelope. ``docs`` will be
            empty for characters with no quote data.

        Raises:
            NotFoundError:    character_id does not exist.
            AuthError:        API key is missing or invalid.
            RateLimitError:   Too many requests; check retry_after.
            APIError:         Network failure, server error, or malformed JSON.
            ValidationError:  Response shape did not match Quote schema.
        """
        endpoint = _ENDPOINT_QUOTES.format(id=character_id)
        params: dict[str, Any] | None = (
            filters.to_query_params() or None if filters is not None else None
        )
        data = self._http._request("GET", endpoint, params=params)
        return parse_response(ListResponse[Quote], data)
