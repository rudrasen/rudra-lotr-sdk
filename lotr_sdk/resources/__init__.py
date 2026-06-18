"""
Resources package — namespaced wrappers around the API endpoints.

Import from here:
    from lotr_sdk.resources import CharactersResource, MoviesResource, QuotesResource
"""

from lotr_sdk.resources.characters import CharactersResource
from lotr_sdk.resources.movies import MoviesResource
from lotr_sdk.resources.quotes import QuotesResource

__all__ = ["CharactersResource", "MoviesResource", "QuotesResource"]
