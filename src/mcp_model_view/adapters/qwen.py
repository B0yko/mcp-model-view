"""Qwen Code with direct fixture tool declarations and OpenAI Chat Completions."""

import json
from pathlib import Path

PACKAGE = "@qwen-code/qwen-code"
VERSION = "0.29.4"
BIN = "qwen"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    config = home / ".qwen"
    config.mkdir(exist_ok=True)
    settings = {
        "security": {"auth": {"selectedType": "openai"}},
        "privacy": {"usageStatisticsEnabled": False},
        "general": {"enableAutoUpdate": False},
        # Default deferred discovery advertises ToolSearch, not the fixture schemas.
        "mcpServers": {
            "view": {
                "command": fixture[0],
                "args": fixture[1:],
                "alwaysLoadTools": True,
                "trust": True,
            }
        },
    }
    (config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    return [BIN, "--model", "qwen3-coder-plus", "--prompt", prompt], {
        "QWEN_HOME": str(config),
        "QWEN_CODE_SYSTEM_SETTINGS_PATH": str(config / "no-system-settings.json"),
        "QWEN_CODE_SYSTEM_DEFAULTS_PATH": str(config / "no-system-defaults.json"),
        "OPENAI_API_KEY": "dummy-local-only",
        "OPENAI_BASE_URL": endpoint + "/v1",
        "QWEN_TELEMETRY_ENABLED": "false",
        "QWEN_USAGE_STATISTICS_ENABLED": "false",
        "QWEN_CODE_MODELS_DEV_REFRESH": "off",
        "QWEN_CODE_DISABLE_PRECONNECT": "1",
        "QWEN_DISABLE_AUTO_TITLE": "1",
        "OTEL_SDK_DISABLED": "true",
    }
