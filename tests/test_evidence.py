"""Contradictions a per-cell comparison cannot detect."""

import json
import shutil
import sys
from pathlib import Path

import pytest

from mcp_model_view import cli, matrix, runner
from mcp_model_view.matrix import data_path, demo, read_rows


@pytest.fixture
def snapshot(tmp_path):
    root = tmp_path / "results"
    shutil.copytree(data_path() / "codex", root / "codex")
    (row,) = read_rows(root)
    return root, row


def rewrite(path, **fields):
    path.write_text(json.dumps({**json.loads(path.read_text()), **fields}))


@pytest.mark.parametrize(
    ("col", "fields"),
    [
        ("page_two", {"tool_result_parts": 1, "markers": {"N1": 1}}),
        ("empty_cursor", {"events": ["list:first", "list:second", "list:empty"]}),
        ("notice", {"events": ["list:first", "list:second", "call:notice"]}),
        ("notice", {"markers": {"N2": 1, "E1": 1}}),
        ("notice", {"platform": "Linux"}),
        ("copies", {"offered": ["tool_a"]}),  # The next call was never offered.
        ("error", {"events": ["list:first", "call:error"]}),
    ],
    ids=[
        "pre-call-result",
        "wrong-cursor",
        "lost-call",
        "foreign-marker",
        "mixed-platform",
        "unoffered-call",
        "lost-prefix",
    ],
)
def test_inconsistent_script_rejected(snapshot, col, fields):
    root, row = snapshot
    path = root / row["cells"][col]["source"]
    if "platform" in fields and json.loads(path.read_text())["platform"] == "Linux":
        fields = {"platform": "Darwin"}
    rewrite(path, **fields)
    with pytest.raises(ValueError):
        read_rows(root)


def test_wrong_turn_number_rejected(snapshot):
    root, row = snapshot
    cell = row["cells"]["notice"]
    path = root / cell["source"]
    cell["source"] = str(Path(cell["source"]).with_name("normal-99.json"))
    path.rename(root / cell["source"])
    rewrite(next(root.glob("*/*.json")), cells=row["cells"])
    with pytest.raises(ValueError):
        read_rows(root)


def test_wrong_case_cannot_validate_a_null_cell(snapshot):
    root, row = snapshot
    cell = row["cells"]["notice"]
    cell.update(value=None, state="present")
    rewrite(root / cell["source"], after="both")
    rewrite(next(root.glob("*/*.json")), cells=row["cells"])
    with pytest.raises(ValueError):
        read_rows(root)


@pytest.mark.parametrize("bad", ["empty-date", "wrong-wire"])
def test_consistently_wrong_provenance_rejected(snapshot, bad):
    root, _ = snapshot
    for path in root.rglob("*.json"):
        if bad == "empty-date":
            rewrite(path, released="")
        elif path.parent.name == "codex":
            rewrite(path, provider_api="OpenAI Chat Completions")
        else:
            rewrite(path, provider_api="OpenAI Chat Completions", protocol="chat")
    with pytest.raises(ValueError):
        read_rows(root)


@pytest.mark.parametrize("case", ["normal", "empty"])
def test_offered_second_tool_requires_actual_fetch(case):
    record = {"markers": {}, "offered": ["tool_a", "tool_page_two"], "events": ["list:first"]}
    with pytest.raises(ValueError):
        runner.values(case, record)


def test_fetched_but_not_offered_is_still_absent():
    record = {"markers": {}, "offered": ["tool_a"], "events": ["list:first", "list:second"]}
    assert runner.values("normal", record) == {"page_two": "no"}


def test_pinned_library_versions_match_constraints(tmp_path):
    root = tmp_path / "results"
    shutil.copytree(data_path(), root)
    for path in (root / "langchain").rglob("*.json"):
        deps = json.loads(path.read_text())["deps"]
        rewrite(path, deps={**deps, "mcp": "1.0.0"})
    with pytest.raises(ValueError):
        demo(root)


def test_pinned_snapshot_cannot_omit_a_constrained_dependency(tmp_path):
    root = tmp_path / "results"
    shutil.copytree(data_path(), root)
    for client in ("langchain", "openai-agents"):
        for path in (root / client).rglob("*.json"):
            deps = json.loads(path.read_text())["deps"]
            deps.pop("anyio")
            rewrite(path, deps=deps)
    with pytest.raises(ValueError):
        demo(root)


def test_inconsistent_measurement_never_written(snapshot, tmp_path, monkeypatch):
    root, row = snapshot
    out = tmp_path / "out"

    def fake_phase(name, binary, mode, timeout, version):
        records = [
            json.loads(p.read_text())
            for p in sorted((root / name / version).glob(mode + "-*.json"))
        ]
        if mode == "normal":
            records[-1]["events"] = ["list:first", "call:error"]
        return version, records

    monkeypatch.setattr(runner, "phase", fake_phase)
    with pytest.raises(ValueError):
        runner.run(row["client"], sys.executable, out, 1)
    assert not out.exists()


def test_bundled_demo_requires_whole_pinned_snapshot(snapshot):
    root, _ = snapshot
    # read_rows also handles a single capture for audits. The shipped demo cannot.
    assert len(read_rows(root)) == 1
    with pytest.raises(ValueError):
        demo(root)


@pytest.mark.parametrize("bad", [{}, {"version": None}, {"date": 123}, {"cells": 123}])
def test_corrupt_row_is_a_cli_data_error(snapshot, monkeypatch, capsys, bad):
    root, _ = snapshot
    path = next(root.glob("*/*.json"))
    if bad:
        rewrite(path, **bad)
    else:
        path.write_text("{}")
    monkeypatch.setattr(matrix, "data_path", lambda: root)
    monkeypatch.setattr(sys, "argv", ["mcp-model-view", "demo"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    printed = capsys.readouterr()
    assert exc.value.code == 2 and printed.err.startswith("mcp-model-view: ") and not printed.out


@pytest.mark.parametrize("bad", ["timeout", "executable", "future-release"])
def test_invalid_capture_options_fail_before_launch(tmp_path, bad, monkeypatch, capsys):
    def no_launch(*args):
        pytest.fail("invalid options reached the client")

    monkeypatch.setattr(runner, "phase", no_launch)
    exe = tmp_path / "not-executable"
    exe.write_text("")
    args = ["--bin", str(exe) if bad == "executable" else sys.executable]
    if bad == "timeout":
        args += ["--timeout", "0"]
    if bad == "future-release":
        args += ["--expect-version", "98.7.6", "--released", "9999-12-31"]
    monkeypatch.setattr(sys, "argv", ["mcp-model-view", "run", "--client", "pi", *args])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2 and capsys.readouterr().err.startswith("mcp-model-view: ")
