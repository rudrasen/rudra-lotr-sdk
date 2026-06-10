"""
Unit tests for the async client stack (AsyncHTTPClient + async resources).

Uses respx to intercept httpx.AsyncClient — zero real network calls. Fixture
JSON is shared with the sync suite via tests/unit/conftest.py.

asyncio_mode = "auto" (pyproject) means coroutine tests need no marker.

Retry tests monkeypatch asyncio.sleep in lotr_sdk._async.http so backoff
completes instantly, and patch the shared jitter source so sleep durations are
deterministic.
"""

from __future__ import annotations

import asyncio

import httpx
import pytest
import respx

import lotr_sdk._async.http as async_http
import lotr_sdk._http_core as http_core
from lotr_sdk._async.http import AsyncHTTPClient
from lotr_sdk._async.resources.movies import AsyncMoviesResource
from lotr_sdk._async.resources.quotes import AsyncQuotesResource
from lotr_sdk.cache import CacheConfig, InMemoryCache
from lotr_sdk.exceptions import (
    APIError,
    AuthError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from lotr_sdk.http import RetryConfig
from lotr_sdk.models import ListResponse, Movie, Quote

BASE_URL = "https://the-one-api.dev/v2"
MOVIES_URL = f"{BASE_URL}/movie"
MOVIE_ID = "5cd95395de30eff6ebccde5d"
MOVIE_GET_URL = f"{MOVIES_URL}/{MOVIE_ID}"
DUMMY_KEY = "unit-test-dummy-key"


def _http(**kwargs) -> AsyncHTTPClient:
    return AsyncHTTPClient(api_key=DUMMY_KEY, base_url=BASE_URL, **kwargs)


# ---------------------------------------------------------------------------
# Resource success paths
# ---------------------------------------------------------------------------


class TestAsyncResourceSuccess:
    @respx.mock
    async def test_list_returns_movie_list_response(self, movies_list_data: dict) -> None:
        respx.get(MOVIES_URL).mock(return_value=httpx.Response(200, json=movies_list_data))
        http = _http()
        try:
            result = await AsyncMoviesResource(http).list()
            assert isinstance(result, ListResponse)
            assert result.total == 8
            assert all(isinstance(d, Movie) for d in result.docs)
        finally:
            await http.aclose()

    @respx.mock
    async def test_get_returns_single_movie(self, movie_single_data: dict) -> None:
        respx.get(MOVIE_GET_URL).mock(return_value=httpx.Response(200, json=movie_single_data))
        http = _http()
        try:
            movie = await AsyncMoviesResource(http).get(MOVIE_ID)
            assert isinstance(movie, Movie)
            assert movie.id == MOVIE_ID
        finally:
            await http.aclose()

    @respx.mock
    async def test_quotes_list_response(self, movie_quotes_data: dict) -> None:
        respx.get(f"{MOVIE_GET_URL}/quote").mock(
            return_value=httpx.Response(200, json=movie_quotes_data)
        )
        http = _http()
        try:
            result = await AsyncMoviesResource(http).quotes(MOVIE_ID)
            assert all(isinstance(d, Quote) for d in result.docs)
        finally:
            await http.aclose()

    @respx.mock
    async def test_list_sends_query_params(self, movies_list_data: dict) -> None:
        route = respx.get(MOVIES_URL).mock(
            return_value=httpx.Response(200, json=movies_list_data)
        )
        from lotr_sdk.models import FilterOptions

        http = _http()
        try:
            await AsyncMoviesResource(http).list(FilterOptions(limit=5, page=2))
            sent = route.calls[0].request
            assert sent.url.params["limit"] == "5"
            assert sent.url.params["page"] == "2"
        finally:
            await http.aclose()


class TestAsyncQuotesResource:
    @respx.mock
    async def test_quotes_list(self, quotes_list_data: dict) -> None:
        respx.get(f"{BASE_URL}/quote").mock(
            return_value=httpx.Response(200, json=quotes_list_data)
        )
        http = _http()
        try:
            result = await AsyncQuotesResource(http).list()
            assert isinstance(result, ListResponse)
            assert all(isinstance(d, Quote) for d in result.docs)
        finally:
            await http.aclose()

    @respx.mock
    async def test_quotes_get(self, quote_single_data: dict) -> None:
        quote_id = "5cd96e05de30eff6ebcce7e9"
        respx.get(f"{BASE_URL}/quote/{quote_id}").mock(
            return_value=httpx.Response(200, json=quote_single_data)
        )
        http = _http()
        try:
            quote = await AsyncQuotesResource(http).get(quote_id)
            assert isinstance(quote, Quote)
        finally:
            await http.aclose()

    @respx.mock
    async def test_quotes_get_empty_raises_not_found(self) -> None:
        quote_id = "missing"
        empty = {"docs": [], "total": 0, "limit": 1000, "offset": 0, "page": 1, "pages": 0}
        respx.get(f"{BASE_URL}/quote/{quote_id}").mock(
            return_value=httpx.Response(200, json=empty)
        )
        http = _http()
        try:
            with pytest.raises(NotFoundError) as exc_info:
                await AsyncQuotesResource(http).get(quote_id)
            assert exc_info.value.resource_id == quote_id
        finally:
            await http.aclose()


# ---------------------------------------------------------------------------
# Status → exception mapping (shared core)
# ---------------------------------------------------------------------------


class TestAsyncErrorMapping:
    @respx.mock
    async def test_401_raises_auth_error(self) -> None:
        respx.get(MOVIES_URL).mock(return_value=httpx.Response(401))
        http = _http()
        try:
            with pytest.raises(AuthError):
                await AsyncMoviesResource(http).list()
        finally:
            await http.aclose()

    @respx.mock
    async def test_404_raises_not_found_with_resource_id(self) -> None:
        respx.get(MOVIE_GET_URL).mock(return_value=httpx.Response(404))
        http = _http()
        try:
            with pytest.raises(NotFoundError) as exc_info:
                await AsyncMoviesResource(http).get(MOVIE_ID)
            assert exc_info.value.resource_id == MOVIE_ID
        finally:
            await http.aclose()

    @respx.mock
    async def test_malformed_body_raises_validation_error(self) -> None:
        respx.get(MOVIES_URL).mock(return_value=httpx.Response(200, json={"bad": "shape"}))
        http = _http()
        try:
            with pytest.raises(ValidationError):
                await AsyncMoviesResource(http).list()
        finally:
            await http.aclose()

    @respx.mock
    async def test_network_error_raises_api_error_status_zero(self) -> None:
        respx.get(MOVIES_URL).mock(side_effect=httpx.ConnectError("boom"))
        http = _http()
        try:
            with pytest.raises(APIError) as exc_info:
                await AsyncMoviesResource(http).list()
            assert exc_info.value.status_code == 0
        finally:
            await http.aclose()


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------


class TestAsyncRetry:
    @respx.mock
    async def test_429_then_success_honors_retry_after(
        self, monkeypatch: pytest.MonkeyPatch, movies_list_data: dict
    ) -> None:
        sleeps: list[float] = []

        async def fake_sleep(s: float) -> None:
            sleeps.append(s)

        monkeypatch.setattr(async_http.asyncio, "sleep", fake_sleep)
        respx.get(MOVIES_URL).mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": "7"}),
                httpx.Response(200, json=movies_list_data),
            ]
        )
        http = _http(retry_config=RetryConfig(max_attempts=3, backoff_factor=1.0))
        try:
            result = await AsyncMoviesResource(http).list()
            assert result.total == 8
            assert sleeps == [7.0]  # honoured Retry-After
        finally:
            await http.aclose()

    @respx.mock
    async def test_5xx_retries_with_backoff_then_raises(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sleeps: list[float] = []

        async def fake_sleep(s: float) -> None:
            sleeps.append(s)

        monkeypatch.setattr(async_http.asyncio, "sleep", fake_sleep)
        monkeypatch.setattr(http_core.random, "uniform", lambda lo, hi: 1.0)
        respx.get(MOVIES_URL).mock(return_value=httpx.Response(503))
        http = _http(retry_config=RetryConfig(max_attempts=3, backoff_factor=1.0))
        try:
            with pytest.raises(APIError):
                await AsyncMoviesResource(http).list()
            # backoff base: attempt1 → 1s, attempt2 → 2s (jitter forced to 1.0)
            assert sleeps == [1.0, 2.0]
        finally:
            await http.aclose()

    @respx.mock
    async def test_404_never_retried(self, monkeypatch: pytest.MonkeyPatch) -> None:
        calls = {"n": 0}

        def counting(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(404)

        respx.get(MOVIE_GET_URL).mock(side_effect=counting)
        http = _http(retry_config=RetryConfig(max_attempts=3))
        try:
            with pytest.raises(NotFoundError):
                await AsyncMoviesResource(http).get(MOVIE_ID)
            assert calls["n"] == 1
        finally:
            await http.aclose()


# ---------------------------------------------------------------------------
# Cache integration + dog-pile + event-loop safety
# ---------------------------------------------------------------------------


class TestAsyncCache:
    @respx.mock
    async def test_cache_hit_avoids_second_request(self, movies_list_data: dict) -> None:
        route = respx.get(MOVIES_URL).mock(
            return_value=httpx.Response(200, json=movies_list_data)
        )
        cache = InMemoryCache(CacheConfig(ttl=600))
        http = _http(cache=cache, cache_config=CacheConfig(ttl=600))
        try:
            res = AsyncMoviesResource(http)
            await res.list()
            await res.list()
            assert route.call_count == 1
        finally:
            await http.aclose()

    @respx.mock
    async def test_concurrent_dogpile_single_network_hit(
        self, movies_list_data: dict
    ) -> None:
        route = respx.get(MOVIES_URL).mock(
            return_value=httpx.Response(200, json=movies_list_data)
        )
        cache = InMemoryCache(CacheConfig(ttl=600))
        http = _http(cache=cache, cache_config=CacheConfig(ttl=600))
        try:
            res = AsyncMoviesResource(http)
            results = await asyncio.gather(res.list(), res.list(), res.list())
            assert all(r.total == 8 for r in results)
            assert route.call_count == 1  # dog-pile lock collapsed 3 → 1
        finally:
            await http.aclose()

    @respx.mock
    async def test_retry_backoff_does_not_block_event_loop(
        self, monkeypatch: pytest.MonkeyPatch, movies_list_data: dict
    ) -> None:
        """A coroutine sleeping on retry backoff must yield to other tasks."""
        order: list[str] = []

        real_sleep = asyncio.sleep

        async def tracking_sleep(s: float) -> None:
            order.append("retry-sleep-start")
            await real_sleep(0)  # yield to the loop without real delay

        monkeypatch.setattr(async_http.asyncio, "sleep", tracking_sleep)
        respx.get(MOVIES_URL).mock(
            side_effect=[
                httpx.Response(503),
                httpx.Response(200, json=movies_list_data),
            ]
        )
        http = _http(retry_config=RetryConfig(max_attempts=2, backoff_factor=1.0))

        async def other_task() -> None:
            order.append("other-task-ran")

        try:
            res = AsyncMoviesResource(http)
            result, _ = await asyncio.gather(res.list(), other_task())
            assert result.total == 8
            # other-task ran during the retry backoff window, proving the loop
            # was not blocked.
            assert "other-task-ran" in order
        finally:
            await http.aclose()


# ---------------------------------------------------------------------------
# Client wiring
# ---------------------------------------------------------------------------


class TestAsyncClient:
    async def test_missing_key_raises_auth_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from lotr_sdk import AsyncLotRClient

        monkeypatch.delenv("LOTR_API_KEY", raising=False)
        with pytest.raises(AuthError):
            AsyncLotRClient()

    @respx.mock
    async def test_context_manager_and_namespaces(self, movies_list_data: dict) -> None:
        from lotr_sdk import AsyncLotRClient

        respx.get(MOVIES_URL).mock(return_value=httpx.Response(200, json=movies_list_data))
        async with AsyncLotRClient(api_key=DUMMY_KEY) as client:
            assert isinstance(client.movies, AsyncMoviesResource)
            assert isinstance(client.quotes, AsyncQuotesResource)
            result = await client.movies.list()
            assert result.total == 8

    def test_repr_excludes_api_key(self) -> None:
        from lotr_sdk import AsyncLotRClient

        client = AsyncLotRClient(api_key="super-secret")
        assert "super-secret" not in repr(client)
        assert "AsyncLotRClient" in repr(client)
