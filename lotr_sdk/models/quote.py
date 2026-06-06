"""
Quote model — maps the /quote and /movie/{id}/quote response shape.

frozen=True: API responses are immutable facts; frozen models are hashable
for v2 cache key construction.

The API returns both "_id" and "id" for every quote (always identical).
With populate_by_name=True, both resolve to the same field; Pydantic v2
accepts duplicate keys pointing to the same field — last-seen wins, safe
because values are identical.

"movie" and "character" are always opaque ID strings for the in-scope
endpoints; they are surfaced as movie_id / character_id to signal that
they are foreign-key references, not resolved nested objects.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Quote"]


class Quote(BaseModel):
    """Immutable snapshot of a single quote record from the API.

    ``movie_id`` and ``character_id`` are foreign-key ID strings pointing
    to the associated movie and character documents. They are not resolved
    to nested objects — use ``client.movies.get(quote.movie_id)`` to fetch
    the related movie.

    :ivar id: The One API document ID (mapped from ``_id``).
    :vartype id: str
    :ivar dialog: The spoken line of dialogue.
    :vartype dialog: str
    :ivar movie_id: ID of the movie this quote is from (mapped from ``movie``).
    :vartype movie_id: str
    :ivar character_id: ID of the character who spoke this line
        (mapped from ``character``).
    :vartype character_id: str
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: str = Field(alias="_id")
    dialog: str
    movie_id: str = Field(alias="movie")
    character_id: str = Field(alias="character")
