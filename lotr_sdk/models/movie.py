"""
Movie model — maps the /movie and /movie/{id} response shape.

frozen=True: API responses are immutable facts. Frozen models are also
hashable, which is required for cache key construction in v2.

All numeric fields are typed float to allow Pydantic's int→float coercion
(e.g. budgetInMillions can be 958.4). If the API omits a field in a future
response, Pydantic raises ValidationError → lotr_sdk.ValidationError.

populate_by_name=True allows tests to construct Movie(id=...) without
the underscore alias.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["Movie"]


class Movie(BaseModel):
    """Immutable snapshot of a single movie record from the API.

    Fields use Python snake_case names; the SDK maps them from the API's
    camelCase aliases (e.g. ``runtimeInMinutes`` → ``runtime_in_minutes``).
    All fields are required — a missing field raises ``ValidationError``.

    :ivar id: The One API document ID (mapped from ``_id``).
    :vartype id: str
    :ivar name: Full movie title.
    :vartype name: str
    :ivar runtime_in_minutes: Runtime in minutes (mapped from ``runtimeInMinutes``).
    :vartype runtime_in_minutes: float
    :ivar budget_in_millions: Production budget in millions USD
        (mapped from ``budgetInMillions``).
    :vartype budget_in_millions: float
    :ivar box_office_revenue_in_millions: Box office gross in millions USD
        (mapped from ``boxOfficeRevenueInMillions``).
    :vartype box_office_revenue_in_millions: float
    :ivar academy_award_nominations: Number of Academy Award nominations
        (mapped from ``academyAwardNominations``).
    :vartype academy_award_nominations: int
    :ivar academy_award_wins: Number of Academy Award wins
        (mapped from ``academyAwardWins``).
    :vartype academy_award_wins: int
    :ivar rotten_tomatoes_score: Rotten Tomatoes score
        (mapped from ``rottenTomatoesScore``).
    :vartype rotten_tomatoes_score: float
    """

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    id: str = Field(alias="_id")
    name: str
    runtime_in_minutes: float = Field(alias="runtimeInMinutes")
    budget_in_millions: float = Field(alias="budgetInMillions")
    box_office_revenue_in_millions: float = Field(alias="boxOfficeRevenueInMillions")
    academy_award_nominations: int = Field(alias="academyAwardNominations")
    academy_award_wins: int = Field(alias="academyAwardWins")
    rotten_tomatoes_score: float = Field(alias="rottenTomatoesScore")
