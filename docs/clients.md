# Client configurations

Pins live in the [adapter modules](../src/mcp_model_view/adapters/). Each measured version is checked against the installed executable and recorded in the [matrix](matrix.md). Native pins match npm's `latest` tags when captured, not a promise about later releases. [Registry URLs, versions and publication dates](../src/mcp_model_view/releases.json) are committed with the snapshot.

For example, to measure Qwen Code from the checkout on macOS (Linux: [network namespace](reproduce.md)):

```sh
prefix=$(mktemp -d)
uv run --offline python tools/install_client.py qwen "$prefix"
uv run --offline mcp-model-view run --client qwen --bin "$prefix/node_modules/.bin/qwen"
rm -rf "$prefix"
```

The [installer](../tools/install_client.py) runs `npm ci` against the [per-client lockfile](../clients/) in the supplied empty prefix, with a temporary install HOME. It passes `--omit=optional --ignore-scripts` for Qwen and Gemini. For another native client, change the name in both commands and use the executable path the installer prints. The [CI installer](../tools/ci_clients.py) is the runnable recipe for open clients; [scripted hosts](sdk.md) have separate install steps. Disable vendor and project discovery rather than pointing a client at your own config. No client credentials or networked model are needed.

| Client | Provider/configuration used | License source (checked 2026-12-06) |
|---|---|---|
| Codex | `codex exec`, custom Responses provider, stdio `view` server | [Apache-2.0](https://github.com/openai/codex) |
| Gemini CLI | `GOOGLE_GEMINI_BASE_URL`, Gemini tool declarations | [Apache-2.0](https://github.com/google-gemini/gemini-cli) |
| OpenCode | Bundled OpenAI-compatible provider, only fixture tools permitted | [MIT](https://github.com/anomalyco/opencode) |
| Qwen Code | OpenAI-compatible endpoint, `alwaysLoadTools: true` rather than deferred discovery | [Apache-2.0](https://github.com/QwenLM/qwen-code) |
| Pi | OpenAI-compatible endpoint, direct MCP exposure | [MIT](https://registry.npmjs.org/@earendil-works%2fpi-coding-agent/1.8.0) |
| Claude Code | Local only, dummy key, strict MCP config, no session persistence | [Vendor terms](https://github.com/anthropics/claude-code); never installed by CI |

The fixture server uses the official [MIT-licensed Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk). No third-party client binaries or vendor prompt texts ship with the project.
