"""
Character model — maps the /character and /character/{id} response shape.

frozen=True: API responses are immutable facts. Frozen models are also
hashable, which is required for cache key construction in v2.

Most biographical fields are nullable in the live API — sampled documents show
``birth``, ``death``, ``hair``, ``height``, ``realm``, and ``spouse`` returned
as JSON ``null`` for the majority of characters, so they are modelled as
Optional rather than required.

populate_by_name=True allows tests to construct Character(id=...) without
the underscore alias.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Character"]


class Character(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: str = Field(alias="_id")
    name: str
    wiki_url: str = Field(alias="wikiUrl")
    race: str
    gender: str
    birth: Optional[str] = None
    death: Optional[str] = None
    hair: Optional[str] = None
    height: Optional[str] = None
    realm: Optional[str] = None
    spouse: Optional[str] = None
