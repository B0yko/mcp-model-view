"""Local-only Claude Code. Do not log in if the dummy-key path is unavailable."""

import os
from pathlib import Path

from ._sdk import local_endpoint, server, write_json

PACKAGE = "@anthropic-ai/claude-code"
VERSION = "2.1.337"
BIN = "claude"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    if os.environ.get("CI"):
        raise ValueError("Claude Code is local only; it must not run in CI")
    endpoint = local_endpoint(endpoint)
    mcp = write_json(home / "mcp.json", {"mcpServers": {"view": server(fixture)}})
    return [
        "-p",
        "--bare",
        "--no-session-persistence",
        "--strict-mcp-config",
        "--mcp-config",
        str(mcp),
        "--tools",
        "",
        "--allowedTools",
        "mcp__view__*",
        "--permission-mode",
        "dontAsk",
        "--model",
        "claude-sonnet-4-6",
        "--",
        prompt,
    ], {
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "ANTHROPIC_API_KEY": "dummy",
        "ANTHROPIC_BASE_URL": endpoint,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
        "ENABLE_TOOL_SEARCH": "false",
    }
