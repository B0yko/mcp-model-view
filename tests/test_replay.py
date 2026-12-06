import json
import shutil
import subprocess
from pathlib import Path

import pytest

from mcp_model_view.matrix import data_path, demo, read_rows, validate_record
from mcp_model_view.runner import environment


def test_cli_replays_exact_readme():
    text = subprocess.check_output(["mcp-model-view", "demo"], text=True).rstrip("\n")
    assert text == demo(data_path())
    assert f"<!-- DEMO -->\n```text\n{text}\n```\n<!-- /DEMO -->" in Path("README.md").read_text()


def test_all_cells_resolve_and_reproduce():
    rows = read_rows(data_path())
    assert {r["client"] for r in rows} == {
        "codex",
        "opencode",
        "claude-code",
        "gemini",
        "pi",
        "qwen",
        "langchain",
        "openai-agents",
    }


def test_library_evidence_carries_resolved_dependencies_and_provider():
    root = data_path()
    row = next(r for r in read_rows(root) if r["client"] == "langchain")
    rec = json.loads((root / row["cells"]["notice"]["source"]).read_text())
    assert rec["deps"] == row["deps"] and {
        "mcp",
        "openai",
        "langchain-openai",
        "langchain-core",
    } <= set(rec["deps"])
    assert rec["provider_api"] == "OpenAI Chat Completions" and rec["released"] <= rec["date"]
    rec["deps"]["arbitrary-free-text"] = "0.1.0"
    with pytest.raises(ValueError, match="dependency metadata"):
        validate_record(rec)


def test_project_refuses_unsafe_record():
    root = data_path()
    row = read_rows(root)[0]
    rec = json.loads((root / row["cells"]["notice"]["source"]).read_text())
    rec["free_text"] = "private string"
    with pytest.raises(ValueError, match="unexpected capture fields"):
        validate_record(rec)


@pytest.mark.parametrize("field,item", [("offered", "tool_a"), ("events", "list:first")])
def test_covert_free_text_under_valid_label_is_rejected(field, item):
    root = data_path()
    row = read_rows(root)[0]
    rec = json.loads((root / row["cells"]["notice"]["source"]).read_text())
    rec[field] = {item: "private string"}
    with pytest.raises(ValueError):
        validate_record(rec)


def test_duplicate_keys_rejected(tmp_path):
    from mcp_model_view.matrix import load

    path = tmp_path / "record.json"
    path.write_text('{"nested":{"name":"hidden","name":"allowed"}}')
    with pytest.raises(ValueError, match="duplicate JSON key"):
        load(path)


def test_pagination_must_use_first_request(tmp_path):
    root = tmp_path / "results"
    shutil.copytree(data_path(), root)
    path = next(root.glob("*/*.json"))
    row = json.loads(path.read_text())
    row["cells"]["page_two"]["source"] = row["cells"]["copies"]["source"]
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="expected first request"):
        read_rows(root)


def test_tampered_cell_fails(tmp_path):
    root = tmp_path / "results"
    shutil.copytree(data_path(), root)
    path = next(root.glob("*/*.json"))
    row = json.loads(path.read_text())
    row["cells"]["notice"]["value"] = "tampered"
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="disagrees"):
        read_rows(root)


def test_environment_drops_auth_and_uses_temp_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "DO-NOT-INHERIT")
    env = environment(tmp_path, Path("/usr/bin/true"))
    assert "OPENAI_API_KEY" not in env
    assert all(v.startswith(str(tmp_path)) for k, v in env.items() if k.endswith(("HOME", "DIR")))
