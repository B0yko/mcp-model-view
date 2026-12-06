"""Pin the isolation-relevant settings independently of a native client install."""

import json
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp_model_view.adapters import codex, opencode

ENDPOINT = "http://127.0.0.1:23456"
FIXTURE = ["/tmp/synthetic space/py", "-m", "fixture", 'arg="quoted"', "unicode-🧪"]


def test_codex_config_round_trip(tmp_path: Path):
    cmd, env = codex.configure(tmp_path, ENDPOINT, FIXTURE, "probe")
    conf = tomllib.loads((Path(env["CODEX_HOME"]) / "config.toml").read_text())
    provider = conf["model_providers"][conf["model_provider"]]
    assert provider["base_url"] == ENDPOINT + "/v1"
    assert provider["requires_openai_auth"] is False
    assert provider["env_key"] in env
    server = conf["mcp_servers"]["view"]
    assert [server["command"], *server["args"]] == FIXTURE
    assert server["default_tools_approval_mode"] == "approve"
    assert conf["analytics"]["enabled"] is False
    assert env["HOME"] == str(tmp_path)
    assert cmd[0] == codex.BIN and cmd[-1] == "probe"


def test_opencode_uses_only_fixture_and_bundled_provider():
    with TemporaryDirectory() as temp:
        home = Path(temp)
        cmd, env = opencode.configure(home, ENDPOINT, FIXTURE, "probe")
        path = Path(env["XDG_CONFIG_HOME"]) / "opencode" / "opencode.json"
        conf = json.loads(path.read_text())
        assert path.is_relative_to(home)
        assert conf["enabled_providers"] == ["model-view"]
        assert conf["provider"]["model-view"]["options"]["baseURL"] == ENDPOINT + "/v1"
        assert conf["mcp"] == {"view": {"type": "local", "command": FIXTURE}}
        assert conf["permission"] == {"*": "deny", "view_*": "allow"}
        assert (
            env["OPENCODE_DISABLE_MODELS_FETCH"] == env["OPENCODE_DISABLE_DEFAULT_PLUGINS"] == "1"
        )
        assert env["HOME"] == temp
        assert cmd[0] == opencode.BIN and cmd[-1] == "probe"
