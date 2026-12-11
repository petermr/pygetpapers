import json
import sys

from pygetpapers.download_tools import DownloadTools
from pygetpapers.pygetpapers import Pygetpapers


def test_restart_restores_a_missing_xml_from_saved_metadata(tmp_path, monkeypatch):
    corpus = tmp_path / "corpus"
    existing = corpus / "PMC1001"
    existing.mkdir(parents=True)
    (existing / "fulltext.xml").write_bytes(b"<article>existing</article>")
    existing_json = existing / "eupmc_result.json"
    existing_json.write_text('{"title": "local metadata"}', encoding="utf-8")
    downloaded = {
        "downloaded": True,
        "pdfdownloaded": False,
        "jsondownloaded": True,
        "csvmade": False,
        "htmlmade": False,
    }
    metadata_path = corpus / "eupmc_results.json"
    metadata_path.write_text(
        json.dumps(
            {
                "papers": {
                    "PMC1001": dict(downloaded, pmcid="PMC1001"),
                    "PMC1002": dict(downloaded, pmcid="PMC1002"),
                },
            }
        ),
        encoding="utf-8",
    )
    requested = []

    def fetch_xml(self, identifier):
        requested.append(identifier)
        return b"<article>restored</article>"

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(DownloadTools, "get_request_endpoint_for_xml", fetch_xml)
    monkeypatch.setattr(Pygetpapers, "generate_logger", lambda self, params: None)
    monkeypatch.setattr(
        sys, "argv", ["pygetpapers", "--restart", "-x", "-o", str(corpus)]
    )
    Pygetpapers().create_argparser()

    assert (
        corpus / "PMC1002" / "fulltext.xml"
    ).read_bytes() == b"<article>restored</article>"
    assert (existing / "fulltext.xml").read_bytes() == b"<article>existing</article>"
    assert json.loads(existing_json.read_text(encoding="utf-8")) == {
        "title": "local metadata"
    }
    restored_json = corpus / "PMC1002" / "eupmc_result.json"
    assert json.loads(restored_json.read_text(encoding="utf-8"))["pmcid"] == "PMC1002"

    Pygetpapers().create_argparser()
    assert requested == ["PMC1002"]
    assert json.loads(metadata_path.read_text(encoding="utf-8"))["papers"]["PMC1002"][
        "downloaded"
    ]
