from itertools import chain, repeat
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from requests.exceptions import Timeout

from pygetpapers.pgexceptions import PygetpapersError
from pygetpapers.repository.europe_pmc import EuropePmc


EMPTY_RESPONSE = SimpleNamespace(
    content=b"<responseWrapper><hitCount>0</hitCount><resultList/></responseWrapper>"
)


@pytest.mark.parametrize("count_only", [False, True])
@pytest.mark.parametrize(
    "content",
    [
        b"<html><body>Europe PMC is temporarily unavailable</body></html>",
        b"<responseWrapper><hitCount>unknown</hitCount></responseWrapper>",
        b"",
    ],
)
def test_invalid_search_response(monkeypatch, count_only, content):
    post = Mock(
        side_effect=chain([SimpleNamespace(content=content)], repeat(EMPTY_RESPONSE))
    )
    monkeypatch.setattr("pygetpapers.download_tools.requests.post", post)
    repository = EuropePmc()

    with pytest.raises(PygetpapersError, match="Europe PMC"):
        if count_only:
            repository.noexecute({"query": "any query", "synonym": False})
        else:
            repository.query("any query", cutoff_size=10)

    post.assert_called_once()


def test_search_transport_error_stops_query(monkeypatch):
    request = Mock(
        side_effect=chain([Timeout("request timed out")], repeat(EMPTY_RESPONSE))
    )
    monkeypatch.setattr("pygetpapers.download_tools.requests.post", request)

    with pytest.raises(PygetpapersError, match="search request failed") as error:
        EuropePmc().query("any query", cutoff_size=10)

    assert isinstance(error.value.__cause__, Timeout)
    request.assert_called_once()


def test_search_returns_empty_metadata_for_zero_hits(monkeypatch):
    post = Mock(return_value=EMPTY_RESPONSE)
    monkeypatch.setattr("pygetpapers.download_tools.requests.post", post)

    assert EuropePmc().query("no matching papers", cutoff_size=10) == {
        "nextCursorMark": "*",
        "papers": {},
    }
    post.assert_called_once()


def test_search_keeps_results_below_the_cutoff(monkeypatch):
    content = (
        b"<responseWrapper><hitCount>1</hitCount><resultList>"
        b"<result><pmcid>PMC12345</pmcid></result></resultList></responseWrapper>"
    )
    post = Mock(return_value=SimpleNamespace(content=content))
    monkeypatch.setattr("pygetpapers.download_tools.requests.post", post)

    result = EuropePmc().query("one matching paper", cutoff_size=10)

    assert list(result["papers"]) == ["PMC12345"]
    post.assert_called_once()
