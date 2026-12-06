# Client configurations

Pins live in the [adapter modules](../src/mcp_model_view/adapters/). Each measured version is checked against the installed executable and recorded in the [matrix](matrix.md). A pin is a measured release, not a claim about the newest release or every configuration of the product.

For example, to measure Qwen Code from the checkout on macOS (Linux: [network namespace](reproduce.md)):

```sh
prefix=$(mktemp -d)
mkdir -p "$prefix/install-home"
pin=$(.venv/bin/python -c 'from mcp_model_view.adapters.qwen import PACKAGE,VERSION; print(f"{PACKAGE}@{VERSION}")')
env -i HOME="$prefix/install-home" PATH="$PATH" npm install -g --prefix "$prefix" --ignore-scripts --omit=optional --no-audit --no-fund "$pin"
uv run --offline mcp-model-view run --client qwen --bin "$prefix/bin/qwen"
rm -rf "$prefix"
```

For other native clients, change the adapter import, `--client` and executable to match the adapter. Codex, OpenCode, Pi and Claude Code need platform components: do not omit optional dependencies for them. The [CI installer](../tools/ci_clients.py) is the runnable recipe for open clients; [scripted hosts](sdk.md) have separate install steps. Disable vendor and project discovery rather than pointing a client at your own config. No client credentials or networked model are needed.

| Client | Provider/configuration used | License source (checked 2026-12-06) |
|---|---|---|
| Codex | `codex exec`, custom Responses provider, stdio `view` server | [Apache-2.0](https://github.com/openai/codex) |
| Gemini CLI | `GOOGLE_GEMINI_BASE_URL`, Gemini tool declarations | [Apache-2.0](https://github.com/google-gemini/gemini-cli) |
| OpenCode | Bundled OpenAI-compatible provider, only fixture tools permitted | [MIT](https://github.com/anomalyco/opencode) |
| Qwen Code | OpenAI-compatible endpoint, `alwaysLoadTools: true` rather than deferred discovery | [Apache-2.0](https://github.com/QwenLM/qwen-code) |
| Pi | OpenAI-compatible endpoint, direct MCP exposure | [MIT](https://registry.npmjs.org/@earendil-works%2fpi-coding-agent/1.8.0) |
| Claude Code | Local only, dummy key, strict MCP config, no session persistence | [Vendor terms](https://github.com/anthropics/claude-code); never installed by CI |

The fixture server uses the official [MIT-licensed Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk). No third-party client binaries or vendor prompt texts ship with the project.
