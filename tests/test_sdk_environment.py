"""The host reports installed name/version pairs, never an installer path or URL."""

import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_host_package_version_tracks_fixture_package():
    root = Path(__file__).resolve().parents[1]

    def version(project):
        return tomllib.loads((project / "pyproject.toml").read_text())["project"]["version"]

    assert version(root / "hosts/python") == version(root)


def dist(name, version):
    return SimpleNamespace(metadata={"Name": name, "Home-page": "private"}, version=version)


@pytest.fixture
def hosts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "hosts/python"))
    import view_hosts

    return view_hosts


@pytest.mark.parametrize("entry", ["langchain", "agents"])
def test_cli_reports_sorted_installed_versions(hosts, monkeypatch, capsys, entry):
    dists = [dist("OpenAI.Agents", "4.9.1"), dist("a__b", "0.1.0rc1")]
    monkeypatch.setattr(hosts, "distributions", lambda: dists)
    monkeypatch.setattr(sys, "argv", ["view-host", "--environment"])
    for _ in range(2):
        getattr(hosts, entry)()
        assert capsys.readouterr().out == '{"a-b":"0.1.0rc1","openai-agents":"4.9.1"}\n'
        dists.reverse()


@pytest.mark.parametrize(
    "bad",
    [
        dist("a.b", "4.2"),
        dist("/tmp/private", "1"),
        dist("private", "1+private"),
        dist("private", "/tmp/private"),
    ],
)
def test_ambiguous_or_non_public_metadata_is_rejected(hosts, monkeypatch, bad):
    monkeypatch.setattr(hosts, "distributions", lambda: [dist("A_B", "4.1"), bad])
    with pytest.raises(ValueError) as err:
        hosts._environment()
    assert "private" not in str(err.value)
