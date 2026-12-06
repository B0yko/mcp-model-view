"""OpenCode run using the bundled OpenAI-compatible provider (chat completions)."""

import json
from pathlib import Path

PACKAGE = "opencode-ai"
VERSION = "1.2.27"
BIN = "opencode"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    xdg = home / ".config"
    config_dir = xdg / "opencode"
    config_dir.mkdir(parents=True, exist_ok=True)
    config = {
        "model": "model-view/mock",
        "small_model": "model-view/mock",
        "enabled_providers": ["model-view"],
        "provider": {
            "model-view": {
                "npm": "@ai-sdk/openai-compatible",
                "options": {"baseURL": endpoint + "/v1", "apiKey": "local-fixture-only"},
                "models": {"mock": {"name": "Local model view"}},
            }
        },
        "mcp": {"view": {"type": "local", "command": fixture}},
        "permission": {"*": "deny", "view_*": "allow"},
        "share": "disabled",
        "autoupdate": False,
        "snapshot": False,
    }
    (config_dir / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
    # At this pin an empty, writable global config dir triggers a Bun plugin install
    # even with default plugins disabled. Use its supported read-only config path.
    config_dir.chmod(0o555)
    return [BIN, "run", "--title", "model-view", prompt], {
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(xdg),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "XDG_STATE_HOME": str(home / ".local" / "state"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "OPENCODE_TEST_MANAGED_CONFIG_DIR": str(home / "empty-managed-config"),
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
        "OPENCODE_DISABLE_DEFAULT_PLUGINS": "1",
        "OPENCODE_DISABLE_MODELS_FETCH": "1",
        "OPENCODE_DISABLE_LSP_DOWNLOAD": "1",
        "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
        "OPENCODE_DISABLE_EXTERNAL_SKILLS": "1",
        "OPENCODE_DISABLE_CLAUDE_CODE": "1",
        "OPENCODE_EXPERIMENTAL_DISABLE_FILEWATCHER": "1",
        "DO_NOT_TRACK": "1",
        "OTEL_SDK_DISABLED": "true",
        "BUN_CONFIG_REGISTRY": endpoint,
        "npm_config_registry": endpoint,
    }
