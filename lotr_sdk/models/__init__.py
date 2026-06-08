"""
Models package — public surface for the LOTR SDK data layer.

Import from here, not from submodules:
    from lotr_sdk.models import Character, Movie, Quote, ListResponse, FilterOptions
"""

from lotr_sdk.models.character import Character
from lotr_sdk.models.filter_options import FilterOperator, FilterOptions
from lotr_sdk.models.list_response import ListResponse
from lotr_sdk.models.movie import Movie
from lotr_sdk.models.quote import Quote

__all__ = [
    "Character",
    "Movie",
    "Quote",
    "ListResponse",
    "FilterOptions",
    "FilterOperator",
]
