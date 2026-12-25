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


def test_pinned_ci_covers_open_clis_plus_hosts_but_latest_only_open_clis(ci):
    from mcp_model_view.provenance import HOSTS

    cli_names = {p.parent.name for p in Path("clients").glob("*/package.json")}
    assert set(ci.NATIVE) == cli_names - {"claude-code"}
    assert set(ci.EXTRAS) == HOSTS
    assert set(ci.CLIENTS) == cli_names | HOSTS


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


@pytest.mark.parametrize("latest", [True, False])
def test_measure_requires_full_manifest_before_running_one_client(
    ci, monkeypatch, tmp_path, latest
):
    def no_run(*args, **kwargs):
        pytest.fail("incomplete or out-of-scope manifest reached the runner")

    monkeypatch.setattr(ci, "run", no_run)
    expected = set(ci.NATIVE) if latest else set(ci.NATIVE) | set(ci.EXTRAS)
    for names in (set(), expected - {"pi"}, expected | {"claude-code"}):
        pins = {k: [ci.release(k)[0], "unused", ci.release(k)[1]] for k in names}
        (tmp_path / "manifest.json").write_text(json.dumps(pins))
        with pytest.raises(SystemExit, match="manifest"):
            ci.measure(tmp_path, latest=latest)
