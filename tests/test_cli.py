"""Only validated, redacted observations may reach files or JSON stdout."""

import json
import shutil
import sys
import threading
from http.client import HTTPConnection

import pytest

from mcp_model_view import cli, matrix, runner
from mcp_model_view.probe import Probe, endpoint


@pytest.fixture
def local(tmp_path):
    root = tmp_path / "captures"
    shutil.copytree(matrix.data_path() / "codex", root / "codex")
    return root


def test_replay_preserves_sources_and_supports_subsets(local, capsys, monkeypatch):
    monkeypatch.setattr(cli, "run", lambda *a: pytest.fail("launched a client"))
    cli.main(["demo", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data == {"schema": "mcp-model-view/v1", "rows": matrix.pinned_rows(matrix.data_path())}
    cli.main(["replay", str(local), "--json"])
    (row,) = json.loads(capsys.readouterr().out)["rows"]
    assert row == next(r for r in data["rows"] if r["client"] == "codex")
    assert all((local / cell["source"]).is_file() for cell in row["cells"].values())
    cli.main(["replay", str(local)])
    assert "codex@" in capsys.readouterr().out


@pytest.mark.parametrize("bad", [b"{}", b'{"a":1,"a":2}', b"[" * 2000, b" " * 1048577, b"\xff"])
def test_failed_replay_never_prints_a_partial_result(local, bad, capsys):
    next(local.glob("*/*/normal-06.json")).write_bytes(bad)
    with pytest.raises(SystemExit) as exc:
        cli.main(["replay", str(local), "--json"])
    output = capsys.readouterr()
    assert exc.value.code == 2 and not output.out
    assert output.err.startswith("mcp-model-view:")


@pytest.mark.parametrize("extra", [False, True])
def test_capture_passes_replay_allowlist_before_writing(
    local, tmp_path, monkeypatch, capsys, extra
):
    def phase(name, binary, mode, timeout, version):
        records = [matrix.load(p) for p in sorted((local / name / version).glob(mode + "-*.json"))]
        if mode == "empty" and extra:
            records[-1]["raw_body"] = "private"
        return version, records

    monkeypatch.setattr(runner, "phase", phase)
    out = tmp_path / "out"
    argv = ["run", "--client", "codex", "--bin", sys.executable, "--out", str(out), "--json"]
    if extra:
        with pytest.raises(SystemExit):
            cli.main(argv)
        assert not out.exists()
        printed = capsys.readouterr()
        assert not printed.out and "private" not in printed.err
    else:
        cli.main(argv)
        assert json.loads(capsys.readouterr().out)["rows"] == matrix.read_rows(out)


@pytest.mark.parametrize("body", [b"[]", b'{"private": NaN}', b'{"private": 1e500}'])
def test_non_json_request_does_not_mutate_probe(tmp_path, body):
    probe = Probe("normal", tmp_path / "audit")
    with endpoint(probe) as server:
        thread = threading.Thread(target=server.handle_request, daemon=True)
        thread.start()
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            conn.request("POST", "/v1/messages", body=body)
            with conn.getresponse() as response:
                assert response.status == 400
                assert b"private" not in response.read()
        finally:
            conn.close()
            thread.join(5)
    assert not probe.records and probe.errors == ["ValueError"]


def test_repeat_capture_refused_before_launch(local, monkeypatch):
    monkeypatch.setattr(runner, "phase", lambda *args: pytest.fail("launched a client"))
    with pytest.raises(ValueError, match="fresh --out"):
        runner.run("codex", sys.executable, local, 1)


def test_failed_capture_write_leaves_no_partial_row(local, tmp_path, monkeypatch):
    def phase(name, binary, mode, timeout, version):
        records = [matrix.load(p) for p in sorted((local / name / version).glob(mode + "-*.json"))]
        return version, records

    def fail_link(*args):
        raise OSError("cannot publish")

    monkeypatch.setattr(runner, "phase", phase)
    monkeypatch.setattr(runner.os, "link", fail_link)
    out = tmp_path / "out"
    with pytest.raises(OSError, match="cannot publish"):
        runner.run("codex", sys.executable, out, 1)
    assert not list(out.rglob("*.json"))


def test_replay_never_reads_linked_capture(local):
    path = next(local.glob("*/*/normal-02.json"))
    copy = path.with_suffix(".source")
    path.rename(copy)
    path.symlink_to(copy)
    with pytest.raises(ValueError, match="regular capture"):
        matrix.read_rows(local)
