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
    assert {"gemini", "qwen", "opencode"} <= {r["client"] for r in rows}


def test_project_refuses_unsafe_record():
    root = data_path()
    row = read_rows(root)[0]
    rec = json.loads((root / row["cells"]["notice"]["source"]).read_text())
    rec["free_text"] = "private string"
    with pytest.raises(ValueError, match="unexpected capture fields"):
        validate_record(rec)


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
