"""Codex exec using its Responses provider and a single stdio MCP server."""

import json
from pathlib import Path

PACKAGE = "@openai/codex"
VERSION = "0.174.0"
BIN = "codex"


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    codex = home / ".codex"
    codex.mkdir(parents=True, exist_ok=True)

    # JSON's quoted strings and arrays of strings are also TOML basic strings/arrays.
    # Keep Unicode literal: TOML does not accept JSON surrogate-pair escapes.
    def quote(value: str | list[str]) -> str:
        return json.dumps(value, ensure_ascii=False)

    (codex / "config.toml").write_text(
        f"""model = "gpt-5.3-codex"
model_provider = "model-view"
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "disabled"
check_for_update_on_startup = false
cli_auth_credentials_store = "file"
mcp_oauth_credentials_store = "file"
[model_providers.model-view]
name = "Local model view"
wire_api = "responses"
base_url = {quote(endpoint + "/v1")}
env_key = "MODEL_VIEW_DUMMY_KEY"
requires_openai_auth = false
request_max_retries = 0
stream_max_retries = 0
[mcp_servers.view]
command = {quote(fixture[0])}
args = {quote(fixture[1:])}
required = true
# exec cannot prompt; approve calls only to this synthetic, local server.
default_tools_approval_mode = "approve"
[projects.{quote(str((home / "work").resolve()))}]
trust_level = "trusted"
[features]
remote_models = false
apps = false
shell_snapshot = false
[analytics]
enabled = false
[feedback]
enabled = false
[otel]
exporter = "none"
metrics_exporter = "none"
trace_exporter = "none"
[history]
persistence = "none"
""",
        encoding="utf-8",
    )
    return [BIN, "exec", "--ephemeral", "--skip-git-repo-check", prompt], {
        "HOME": str(home),
        "CODEX_HOME": str(codex),
        "MODEL_VIEW_DUMMY_KEY": "local-fixture-only",
    }
