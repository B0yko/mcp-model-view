"""Exercise the two CI stages without downloading or running a client."""

import io
import json
from pathlib import Path

import pytest


@pytest.fixture
def ci(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "tools"))
    import ci_clients

    return ci_clients


def test_pinned_release_uses_only_recorded_metadata(ci, monkeypatch):
    monkeypatch.setattr(ci, "urlopen", lambda *a, **kw: pytest.fail("unexpected registry request"))
    pin, day, _ = ci.release("langchain")
    assert ci.published("langchain", pin) == day


def test_latest_capture_uses_publication_date_of_installed_version(ci, monkeypatch, tmp_path):
    monkeypatch.setattr(ci, "NATIVE", ["pi"])
    monkeypatch.setattr(ci, "install_native", lambda *a: ("22.0.0", "/test/bin/pi"))

    def registry(url, *, timeout):
        assert url == ci.release("pi")[2]
        return io.BytesIO(b'{"time":{"22.0.0":"2026-11-25T01:02:03.456Z"}}')

    monkeypatch.setattr(ci, "urlopen", registry)
    ci.install(tmp_path, latest=True)
    assert json.loads((tmp_path / "manifest.json").read_text()) == {
        "pi": ["22.0.0", "/test/bin/pi", "2026-11-25"]
    }
    monkeypatch.setattr(ci, "urlopen", lambda *a, **kw: pytest.fail("offline measure stage"))
    monkeypatch.setattr(ci, "read_rows", lambda *a: [])
    calls = []
    monkeypatch.setattr(ci, "run", lambda *args, **kwargs: calls.append((args, kwargs)))
    ci.measure(tmp_path, latest=True)
    assert calls == [
        (("pi", "/test/bin/pi", tmp_path / "records", 100, "22.0.0"), {"released": "2026-11-25"})
    ]
