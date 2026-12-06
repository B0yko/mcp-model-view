"""Gemini CLI in API-key mode, with the Google API origin replaced by the mock."""

import json
from pathlib import Path

PACKAGE = "@google/gemini-cli"
VERSION = "0.72.0"
BIN = "gemini"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    config = home / ".gemini"
    config.mkdir(exist_ok=True)
    settings = {
        "security": {"auth": {"selectedType": "gemini-api-key"}},
        "privacy": {"usageStatisticsEnabled": False},
        "general": {"enableAutoUpdate": False, "enableAutoUpdateNotification": False},
        "mcpServers": {"view": {"command": fixture[0], "args": fixture[1:], "trust": True}},
    }
    (config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    return [BIN, "--model", "gemini-2.5-flash", "--prompt", prompt], {
        "GEMINI_CLI_HOME": str(home),
        "GEMINI_CLI_SYSTEM_SETTINGS_PATH": str(config / "no-system-settings.json"),
        "GEMINI_CLI_SYSTEM_DEFAULTS_PATH": str(config / "no-system-defaults.json"),
        "GEMINI_CLI_TRUST_WORKSPACE": "true",  # Only the runner's empty home/work.
        "GEMINI_API_KEY": "dummy-local-only",
        "GOOGLE_GEMINI_BASE_URL": endpoint,
        "GEMINI_TELEMETRY_ENABLED": "false",
        "OTEL_SDK_DISABLED": "true",
    }
