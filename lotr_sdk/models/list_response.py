"""
Generic pagination envelope returned by every list endpoint.

All pagination fields (total, limit, offset, page, pages) are always
present in API responses. If the API ever omits one, Pydantic raises
ValidationError → lotr_sdk.ValidationError.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

__all__ = ["ListResponse"]

T = TypeVar("T")


class ListResponse(BaseModel, Generic[T]):
    """Generic pagination envelope returned by all list endpoints.

    Every list endpoint returns this envelope regardless of resource type.
    ``docs`` contains the page results; the remaining fields carry metadata.

    :ivar docs: Resource objects for the current page.
    :vartype docs: list[T]
    :ivar total: Total matching documents across all pages.
    :vartype total: int
    :ivar limit: Maximum documents per page (mirrors the ``limit`` query param).
    :vartype limit: int
    :ivar offset: Documents skipped (mirrors the ``offset`` query param).
    :vartype offset: int
    :ivar page: Current 1-based page number.
    :vartype page: int
    :ivar pages: Total pages at the current ``limit``.
    :vartype pages: int
    """

    model_config = ConfigDict(frozen=True)

    docs: list[T]
    total: int
    limit: int
    offset: int
    page: int
    pages: int
