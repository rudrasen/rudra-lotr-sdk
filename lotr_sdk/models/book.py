"""
Book model — maps the /book and /book/{id} response shape.

frozen=True: API responses are immutable facts. Frozen models are also
hashable, which is required for cache key construction in v2.

populate_by_name=True allows tests to construct Book(id=...) without
the underscore alias.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Book"]


class Book(BaseModel):
    """Immutable snapshot of a single book record from the API.

    The API returns only two fields for book documents. All fields are
    required — a missing field raises ``ValidationError``.

    :ivar id: The One API document ID (mapped from ``_id``).
    :vartype id: str
    :ivar name: Full book title.
    :vartype name: str
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: str = Field(alias="_id")
    name: str
