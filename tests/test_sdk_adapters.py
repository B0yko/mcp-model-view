"""Configuration checks run offline without any optional client or login."""

import json
from importlib import import_module
from pathlib import Path

import pytest

from mcp_model_view.adapters import _sdk, claude_code, pi

HOSTS = ("mcp_python", "mcp_typescript", "langchain", "openai_agents")
ENDPOINT = "http://127.0.0.1:12345"
FIXTURE = ["/test/fixture python", "-m", "test_fixture", "argument with spaces"]


@pytest.mark.parametrize("name", HOSTS)
def test_host_config_does_not_inherit_credentials(name, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "not-for-the-host")
    module = import_module("mcp_model_view.adapters." + name)
    argv, env = module.configure(tmp_path, ENDPOINT, FIXTURE, "probe")
    assert env["OPENAI_API_KEY"] == "dummy"
    assert env["OPENAI_AGENTS_DISABLE_TRACING"] == "1"
    assert Path(argv[0]).is_relative_to(tmp_path)
    assert json.loads(Path(argv[0]).read_text()) == {
        "endpoint": ENDPOINT,
        "view": {"command": FIXTURE[0], "args": FIXTURE[1:]},
        "prompt": "probe",
    }


@pytest.mark.parametrize(
    "bad",
    [
        "https://example.org",
        "http://0.0.0.0:80",
        "http://127.0.0.1:0",
        "http://127.0.0.1:65536",
        "http://127.0.0.1:80@other:80",
        "http://127.0.0.1:80/v1",
    ],
)
def test_no_off_loopback_endpoints(bad):
    with pytest.raises(ValueError, match="mock endpoint"):
        _sdk.local_endpoint(bad)


def test_fixture_requires_an_absolute_binary():
    with pytest.raises(ValueError, match="absolute executable"):
        _sdk.server(["npx", "thing"])


def test_pi_direct_tools_and_isolated_local_provider(tmp_path):
    argv, env = pi.configure(tmp_path, ENDPOINT, FIXTURE, "fixture prompt")
    agent = Path(env["PI_CODING_AGENT_DIR"])
    assert agent.is_relative_to(tmp_path)
    assert env["PI_OFFLINE"] == "1" and env["PI_TELEMETRY"] == "0"
    assert "--no-session" in argv
    assert argv[argv.index("--model") + 1] == "local-mock/fixture"
    provider = json.loads((agent / "models.json").read_text())["providers"]["local-mock"]
    assert provider["baseUrl"] == ENDPOINT + "/v1"
    assert provider["apiKey"] == "dummy"
    assert json.loads((agent / "mcp.json").read_text())["mcpServers"] == {
        "view": {"command": FIXTURE[0], "args": FIXTURE[1:], "exposure": "direct"},
    }


def test_claude_config_only_unit_test(tmp_path, monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    argv, env = claude_code.configure(tmp_path, ENDPOINT, FIXTURE, "probe")
    assert env["ANTHROPIC_API_KEY"] == "dummy" and env["ANTHROPIC_BASE_URL"] == ENDPOINT
    assert Path(env["CLAUDE_CONFIG_DIR"]).is_relative_to(tmp_path)
    assert "--strict-mcp-config" in argv and "--bare" in argv
    assert json.loads((tmp_path / "mcp.json").read_text())["mcpServers"] == {
        "view": {"command": FIXTURE[0], "args": FIXTURE[1:]},
    }


def test_claude_code_must_never_launch_in_ci(tmp_path, monkeypatch):
    monkeypatch.setenv("CI", "true")
    with pytest.raises(ValueError, match="local only"):
        claude_code.configure(tmp_path, ENDPOINT, FIXTURE, "probe")
    assert not list(tmp_path.iterdir())
