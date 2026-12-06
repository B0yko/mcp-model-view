"""Native Pi MCP integration, measured with explicit direct exposure."""

from pathlib import Path

from ._sdk import local_endpoint, server, write_json

PACKAGE = "@earendil-works/pi-coding-agent"
VERSION = "1.8.0"
BIN = "pi"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    agent = home / ".pi" / "agent"
    write_json(
        agent / "models.json",
        {
            "providers": {
                "local-mock": {
                    "api": "openai-completions",
                    "baseUrl": local_endpoint(endpoint) + "/v1",
                    "apiKey": "dummy",
                    "models": [{"id": "fixture", "name": "fixture"}],
                }
            }
        },
    )
    write_json(
        agent / "mcp.json", {"mcpServers": {"view": {**server(fixture), "exposure": "direct"}}}
    )
    return [
        "-p",
        "--no-session",
        "--model",
        "local-mock/fixture",
        "--tools",
        "mcp__view__*",
        prompt,
    ], {
        "PI_CODING_AGENT_DIR": str(agent),
        "PI_OFFLINE": "1",
        "PI_TELEMETRY": "0",
        "PI_SKIP_VERSION_CHECK": "1",
    }
