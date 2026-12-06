"""Configuration must not read host credentials or lose stdio argument boundaries."""

import json
from pathlib import Path

import pytest

from mcp_model_view.adapters import gemini, qwen


@pytest.mark.parametrize(
    "adapter,config_name,key,url,suffix",
    [
        (gemini, ".gemini", "GEMINI_API_KEY", "GOOGLE_GEMINI_BASE_URL", ""),
        (qwen, ".qwen", "OPENAI_API_KEY", "OPENAI_BASE_URL", "/v1"),
    ],
)
def test_isolated_settings(tmp_path: Path, monkeypatch, adapter, config_name, key, url, suffix):
    monkeypatch.setenv(key, "host-key-must-not-be-inherited")
    fixture = ["/path with spaces/python", "-m", "test_fixture", "audit file"]
    prompt = "Only use the fixture."
    endpoint = "http://127.0.0.1:12345"
    argv, env = adapter.configure(tmp_path, endpoint, fixture, prompt)
    settings = json.loads((tmp_path / config_name / "settings.json").read_text())
    server = settings["mcpServers"]["view"]
    assert [server["command"], *server["args"]] == fixture
    assert settings["privacy"]["usageStatisticsEnabled"] is False
    assert settings["general"]["enableAutoUpdate"] is False
    assert argv[0] == adapter.BIN and prompt in argv
    assert env[key] == "dummy-local-only" and env[url] == endpoint + suffix
    assert env["OTEL_SDK_DISABLED"] == "true"
    if adapter is qwen:
        assert server["alwaysLoadTools"] is True
