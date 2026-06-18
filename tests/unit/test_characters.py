"""
Unit tests for CharactersResource.

Uses the `responses` library to intercept requests.Session — zero real
network calls. All response data is loaded from tests/fixtures/.

Assumption: BASE_URL matches the constant in lotr_sdk/client.py.
"""

from urllib.parse import parse_qs, urlparse

import pytest
import responses as resp

from lotr_sdk.exceptions import NotFoundError
from lotr_sdk.models import Character, FilterOptions, ListResponse, Quote
from lotr_sdk.resources.characters import CharactersResource

BASE_URL = "https://the-one-api.dev/v2"
CHARACTERS_URL = f"{BASE_URL}/character"
CHARACTER_ID = "5cd99d4bde30eff6ebccfbe6"  # Aragorn II Elessar — from fixture
CHARACTER_GET_URL = f"{CHARACTERS_URL}/{CHARACTER_ID}"
CHARACTER_QUOTES_URL = f"{CHARACTER_GET_URL}/quote"

SPARSE_ID = "5cd99d4bde30eff6ebccfbbe"  # Adanel — mostly-null fields
SPARSE_QUOTES_URL = f"{CHARACTERS_URL}/{SPARSE_ID}/quote"


class TestCharactersResourceList:
    @resp.activate
    def test_list_success_returns_list_response(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        result = characters_resource.list()
        assert isinstance(result, ListResponse)
        assert result.total == 933
        assert result.limit == 8
        assert len(result.docs) == 8

    @resp.activate
    def test_list_docs_are_character_instances(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        result = characters_resource.list()
        for doc in result.docs:
            assert isinstance(doc, Character)

    @resp.activate
    def test_list_first_doc_fields(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        result = characters_resource.list()
        first = result.docs[0]
        assert first.id == "5cd99d4bde30eff6ebccfbbe"
        assert first.name == "Adanel"
        assert first.race == "Human"
        assert first.gender == "Female"
        assert first.spouse == "Belemir"

    @resp.activate
    def test_list_doc_with_null_fields_parses_as_none(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        result = characters_resource.list()
        first = result.docs[0]
        assert first.birth is None
        assert first.death is None
        assert first.hair is None
        assert first.height is None
        assert first.realm is None

    @resp.activate
    def test_list_with_filters_sends_query_params(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        filters = FilterOptions(limit=5, page=2)
        characters_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["limit"] == ["5"]
        assert params["page"] == ["2"]
        assert "sort" not in params

    @resp.activate
    def test_list_with_field_filter_sends_field_param(
        self, characters_resource: CharactersResource, characters_list_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTERS_URL, json=characters_list_data, status=200)
        filters = FilterOptions(filter_field="race", filter_value="Human")
        characters_resource.list(filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["race"] == ["Human"]

    @resp.activate
    def test_list_empty_docs_returns_valid_response(
        self, characters_resource: CharactersResource
    ) -> None:
        empty_payload = {
            "docs": [],
            "total": 0,
            "limit": 1000,
            "offset": 0,
            "page": 1,
            "pages": 0,
        }
        resp.add(resp.GET, CHARACTERS_URL, json=empty_payload, status=200)
        result = characters_resource.list()
        assert result.docs == []
        assert result.total == 0


class TestCharactersResourceValidation:
    @resp.activate
    def test_malformed_response_raises_validation_error(
        self, characters_resource: CharactersResource
    ) -> None:
        from lotr_sdk.exceptions import ValidationError

        resp.add(resp.GET, CHARACTERS_URL, json={"unexpected": "shape"}, status=200)
        with pytest.raises(ValidationError):
            characters_resource.list()

    @resp.activate
    def test_get_empty_docs_raises_not_found_error(
        self, characters_resource: CharactersResource
    ) -> None:
        empty = {"docs": [], "total": 0, "limit": 1000, "offset": 0, "page": 1, "pages": 0}
        resp.add(resp.GET, CHARACTER_GET_URL, json=empty, status=200)
        with pytest.raises(NotFoundError) as exc_info:
            characters_resource.get(CHARACTER_ID)
        assert exc_info.value.resource_id == CHARACTER_ID


class TestCharactersResourceGet:
    @resp.activate
    def test_get_success_returns_character(
        self, characters_resource: CharactersResource, character_single_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_GET_URL, json=character_single_data, status=200)
        character = characters_resource.get(CHARACTER_ID)
        assert isinstance(character, Character)

    @resp.activate
    def test_get_success_correct_fields(
        self, characters_resource: CharactersResource, character_single_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_GET_URL, json=character_single_data, status=200)
        character = characters_resource.get(CHARACTER_ID)
        assert character.id == CHARACTER_ID
        assert character.name == "Aragorn II Elessar"
        assert character.race == "Human"
        assert character.gender == "Male"
        assert character.hair == "Dark"
        assert character.height == "198cm (6'6\")"
        assert character.realm == "Reunited Kingdom,Arnor,Gondor"
        assert character.spouse == "Arwen"

    @resp.activate
    def test_get_sparse_character_optional_fields_are_none(
        self, characters_resource: CharactersResource, character_sparse_data: dict
    ) -> None:
        resp.add(
            resp.GET,
            f"{CHARACTERS_URL}/{SPARSE_ID}",
            json=character_sparse_data,
            status=200,
        )
        character = characters_resource.get(SPARSE_ID)
        assert character.name == "Adanel"
        assert character.birth is None
        assert character.death is None
        assert character.hair is None
        assert character.height is None
        assert character.realm is None
        assert character.spouse == "Belemir"

    @resp.activate
    def test_get_404_raises_not_found_error(
        self, characters_resource: CharactersResource
    ) -> None:
        resp.add(resp.GET, CHARACTER_GET_URL, status=404)
        with pytest.raises(NotFoundError) as exc_info:
            characters_resource.get(CHARACTER_ID)
        # resource_id is extracted from the second path segment in http.py
        assert exc_info.value.resource_id == CHARACTER_ID

    @resp.activate
    def test_get_404_resource_id_is_the_requested_id(
        self, characters_resource: CharactersResource
    ) -> None:
        bad_id = "nonexistent-character-id"
        resp.add(resp.GET, f"{CHARACTERS_URL}/{bad_id}", status=404)
        with pytest.raises(NotFoundError) as exc_info:
            characters_resource.get(bad_id)
        assert exc_info.value.resource_id == bad_id


class TestCharactersResourceQuotes:
    @resp.activate
    def test_quotes_success_returns_list_response(
        self, characters_resource: CharactersResource, character_quotes_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_QUOTES_URL, json=character_quotes_data, status=200)
        result = characters_resource.quotes(CHARACTER_ID)
        assert isinstance(result, ListResponse)
        assert result.total == 213
        assert result.limit == 3
        assert len(result.docs) == 3

    @resp.activate
    def test_quotes_docs_are_quote_instances(
        self, characters_resource: CharactersResource, character_quotes_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_QUOTES_URL, json=character_quotes_data, status=200)
        result = characters_resource.quotes(CHARACTER_ID)
        for doc in result.docs:
            assert isinstance(doc, Quote)

    @resp.activate
    def test_quotes_first_doc_fields(
        self, characters_resource: CharactersResource, character_quotes_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_QUOTES_URL, json=character_quotes_data, status=200)
        result = characters_resource.quotes(CHARACTER_ID)
        first = result.docs[0]
        assert first.id == "5cd96e05de30eff6ebcce80c"
        assert first.character_id == CHARACTER_ID

    @resp.activate
    def test_quotes_with_filters_sends_query_params(
        self, characters_resource: CharactersResource, character_quotes_data: dict
    ) -> None:
        resp.add(resp.GET, CHARACTER_QUOTES_URL, json=character_quotes_data, status=200)
        filters = FilterOptions(limit=3, page=1)
        characters_resource.quotes(CHARACTER_ID, filters=filters)

        parsed = urlparse(resp.calls[0].request.url)
        params = parse_qs(parsed.query)
        assert params["limit"] == ["3"]
        assert params["page"] == ["1"]

    @resp.activate
    def test_quotes_empty_for_character_with_no_quote_data(
        self,
        characters_resource: CharactersResource,
        character_quotes_empty_data: dict,
    ) -> None:
        resp.add(resp.GET, SPARSE_QUOTES_URL, json=character_quotes_empty_data, status=200)
        result = characters_resource.quotes(SPARSE_ID)
        assert result.docs == []
        assert result.total == 0
