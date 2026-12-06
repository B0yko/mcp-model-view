"""An npm update must keep distribution metadata, adapters and all lockfiles in sync."""

import json
from datetime import date
from importlib.resources import files
from pathlib import Path
from urllib.parse import unquote

from mcp_model_view.runner import adapter


def test_native_release_pins():
    clients = Path(__file__).resolve().parents[1] / "clients"
    releases = json.loads(files("mcp_model_view").joinpath("releases.json").read_text())
    assert set(releases) == {path.parent.name for path in clients.glob("*/package.json")}
    for name, release in releases.items():
        mod = adapter(name)
        assert set(release) == {"version", "released", "registry"}
        assert unquote(release["registry"]) == "https://registry.npmjs.org/" + mod.PACKAGE
        assert date.fromisoformat(release["released"]).isoformat() == release["released"]
        root = clients / name
        deps = json.loads((root / "package.json").read_text())["dependencies"]
        locked = json.loads((root / "package-lock.json").read_text())["packages"]
        assert deps == locked[""]["dependencies"] == {mod.PACKAGE: release["version"]}
        assert locked["node_modules/" + mod.PACKAGE]["version"] == mod.VERSION == release["version"]
