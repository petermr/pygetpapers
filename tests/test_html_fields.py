import json
import sys
from configparser import ConfigParser
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from lxml import html

from pygetpapers.download_tools import DownloadTools
from pygetpapers.pygetpapers import main


@pytest.fixture
def epmc_response(monkeypatch):
    response = SimpleNamespace(
        content=(
            b"<responseWrapper><hitCount>1</hitCount><resultList><result>"
            b"<pmcid>PMC12345</pmcid><title>Example title</title>"
            b"<abstractText>Example abstract</abstractText>"
            b"<authorString>Example author</authorString>"
            b"</result></resultList></responseWrapper>"
        )
    )
    monkeypatch.setattr(
        "pygetpapers.download_tools.requests.post", Mock(return_value=response)
    )
    monkeypatch.setattr(
        DownloadTools, "get_request_endpoint_for_xml", Mock(return_value=b"")
    )


def _table_fields(path):
    headers = html.parse(str(path)).xpath("//table/thead/tr/th/text()")
    return [header.strip() for header in headers if header.strip()]


@pytest.mark.usefixtures("epmc_response")
def test_cli_html_field_selection_only_changes_html(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "pygetpapers",
            "-q",
            "example",
            "-o",
            ".",
            "-k",
            "1",
            "-c",
            "--makehtml",
            "abstractText",
            "title",
            "absentField",
            "--save_query",
        ],
    )

    main()

    for path in (
        tmp_path / "eupmc_result.html",
        tmp_path / "PMC12345/eupmc_result.html",
    ):
        assert _table_fields(path) == ["abstractText", "title"]
    results = json.loads((tmp_path / "eupmc_results.json").read_text(encoding="utf-8"))
    assert results["papers"]["PMC12345"]["authorString"] == "Example author"
    assert "authorString" in (tmp_path / "europe_pmc.csv").read_text(encoding="utf-8")
    config = ConfigParser()
    config.read(tmp_path / "saved_config.ini", encoding="utf-8")
    assert json.loads(config["SAVED"]["makehtml"]) == [
        "abstractText",
        "title",
        "absentField",
    ]


@pytest.mark.usefixtures("epmc_response")
@pytest.mark.parametrize(
    "makehtml", ["--makehtml", "true", "off", "[title, abstractText]"]
)
def test_cli_and_config_html_option_values(monkeypatch, tmp_path, makehtml):
    monkeypatch.chdir(tmp_path)
    args = ["pygetpapers", "-q", "example", "-o", ".", "-k", "1"]
    if makehtml == "--makehtml":
        args.append(makehtml)
    else:
        config = tmp_path / "query.ini"
        config.write_text(f"makehtml = {makehtml}\n", encoding="utf-8")
        args.extend(["--config", str(config)])
    monkeypatch.setattr(sys, "argv", args)

    main()

    path = tmp_path / "eupmc_result.html"
    if makehtml == "off":
        assert not path.exists()
    elif makehtml.startswith("["):
        assert _table_fields(path) == ["title", "abstractText"]
    else:
        assert "authorString" in _table_fields(path)


@pytest.mark.usefixtures("epmc_response")
def test_restart_updates_existing_html_field_selection(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    args = ["pygetpapers", "-q", "example", "-o", ".", "-k", "1"]
    monkeypatch.setattr(sys, "argv", [*args, "--makehtml"])
    main()

    paper_html = tmp_path / "PMC12345/eupmc_result.html"
    assert "authorString" in _table_fields(paper_html)

    monkeypatch.setattr(sys, "argv", [*args, "--restart", "--makehtml", "title"])
    main()

    assert _table_fields(paper_html) == ["title"]
    assert _table_fields(tmp_path / "eupmc_result.html") == ["title"]


def test_shared_html_writer_selects_fields_in_all_tables(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    download_tools = DownloadTools("crossref")
    records = download_tools._make_initial_columns_for_paper_dict("paper", {})
    records["paper"].update(
        title="Example title", abstract="Example abstract", author="Example author"
    )

    download_tools.handle_creation_of_csv_html_xml(
        False, ["abstract", "title"], False, records, "result"
    )

    assert _table_fields(tmp_path / "results.html") == ["abstract", "title"]
    assert _table_fields(tmp_path / "paper/result.html") == ["abstract", "title"]
