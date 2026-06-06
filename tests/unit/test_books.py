"""
Unit tests for BooksResource.

Uses the `responses` library to intercept requests.Session — zero real
network calls. All response data is loaded from tests/fixtures/.

Assumption: BASE_URL matches the constant in lotr_sdk/client.py.
"""

from urllib.parse import parse_qs, urlparse

import pytest
import responses as resp

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.models import Book, FilterOperator, FilterOptions, ListResponse
from lotr_sdk.resources.books import BooksResource

BASE_URL = "https://the-one-api.dev/v2"
BOOKS_URL = f"{BASE_URL}/book"
BOOK_ID = "5cf5805fb53e011a64671582"  # The Fellowship Of The Ring — from fixture
BOOK_GET_URL = f"{BOOKS_URL}/{BOOK_ID}"


class TestBooksResourceList:
    @resp.activate
    def test_list_success_returns_list_response(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        result = books_resource.list()
        assert isinstance(result, ListResponse)
        assert result.total == 3
        assert result.limit == 1000
        assert len(result.docs) == 3

    @resp.activate
    def test_list_docs_are_book_instances(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        result = books_resource.list()
        for doc in result.docs:
            assert isinstance(doc, Book)

    @resp.activate
    def test_list_first_doc_fields(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        result = books_resource.list()
        first = result.docs[0]
        assert first.id == "5cf5805fb53e011a64671582"
        assert first.name == "The Fellowship Of The Ring"

    @resp.activate
    def test_list_with_filters_sends_query_params(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        filters = FilterOptions(limit=2, page=1)
        books_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["limit"] == ["2"]
        assert params["page"] == ["1"]

    @resp.activate
    def test_list_empty_docs_returns_valid_response(
        self, books_resource: BooksResource
    ) -> None:
        empty_payload = {
            "docs": [],
            "total": 0,
            "limit": 1000,
            "offset": 0,
            "page": 1,
            "pages": 0,
        }
        resp.add(resp.GET, BOOKS_URL, json=empty_payload, status=200)
        result = books_resource.list()
        assert result.docs == []
        assert result.total == 0


class TestBooksResourceValidation:
    @resp.activate
    def test_malformed_response_raises_validation_error(
        self, books_resource: BooksResource
    ) -> None:
        from lotr_sdk.exceptions import ValidationError

        resp.add(resp.GET, BOOKS_URL, json={"unexpected": "shape"}, status=200)
        with pytest.raises(ValidationError):
            books_resource.list()

    @resp.activate
    def test_get_empty_docs_raises_not_found_error(
        self, books_resource: BooksResource
    ) -> None:
        empty = {"docs": [], "total": 0, "limit": 1000, "offset": 0, "page": 1, "pages": 0}
        resp.add(resp.GET, BOOK_GET_URL, json=empty, status=200)
        with pytest.raises(NotFoundError) as exc_info:
            books_resource.get(BOOK_ID)
        assert exc_info.value.resource_id == BOOK_ID


class TestBooksResourceGet:
    @resp.activate
    def test_get_success_returns_book(
        self, books_resource: BooksResource, book_single_data: dict
    ) -> None:
        resp.add(resp.GET, BOOK_GET_URL, json=book_single_data, status=200)
        book = books_resource.get(BOOK_ID)
        assert isinstance(book, Book)

    @resp.activate
    def test_get_success_correct_fields(
        self, books_resource: BooksResource, book_single_data: dict
    ) -> None:
        resp.add(resp.GET, BOOK_GET_URL, json=book_single_data, status=200)
        book = books_resource.get(BOOK_ID)
        assert book.id == BOOK_ID
        assert book.name == "The Fellowship Of The Ring"

    @resp.activate
    def test_get_404_raises_not_found_error(
        self, books_resource: BooksResource
    ) -> None:
        resp.add(resp.GET, BOOK_GET_URL, status=404)
        with pytest.raises(NotFoundError) as exc_info:
            books_resource.get(BOOK_ID)
        assert exc_info.value.resource_id == BOOK_ID

    @resp.activate
    def test_get_404_resource_id_is_the_requested_id(
        self, books_resource: BooksResource
    ) -> None:
        bad_id = "nonexistent-book-id"
        resp.add(resp.GET, f"{BOOKS_URL}/{bad_id}", status=404)
        with pytest.raises(NotFoundError) as exc_info:
            books_resource.get(bad_id)
        assert exc_info.value.resource_id == bad_id


class TestBooksFilterOperatorIntegration:
    """Mock-HTTP integration: FilterOptions operators → correct URL wire format."""

    @resp.activate
    def test_eq_operator_sends_plain_key(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        filters = FilterOptions(filter_field="name", filter_value="The Two Towers")
        books_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["name"] == ["The Two Towers"]

    @resp.activate
    def test_negation_operator_sends_bang_key(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        filters = FilterOptions(
            filter_field="name",
            filter_operator=FilterOperator.NEQ,
            filter_value="The Two Towers",
        )
        books_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["name!"] == ["The Two Towers"]

    @resp.activate
    def test_exists_operator_sends_field_with_empty_value(
        self, books_resource: BooksResource, books_list_data: dict
    ) -> None:
        resp.add(resp.GET, BOOKS_URL, json=books_list_data, status=200)
        filters = FilterOptions(
            filter_field="name",
            filter_operator=FilterOperator.EXISTS,
        )
        books_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query, keep_blank_values=True)
        assert "name" in params
        assert params["name"] == [""]
