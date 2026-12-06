# What an SDK row measures

An MCP client library can decode a tool result without ever sending it to a model. A model-view row needs a host. Do not read the two **reference host** rows as defaults of the MCP protocol, or as predictions about another application built with the same SDK.

| Row (links to local capture) | Policy selected here | Behavior delegated to the library or client |
|---|---|---|
| [mcp-python](../results/mcp-python/1.30.0.json), [mcp-typescript](../results/mcp-typescript/1.32.2.json) | Reference host: follow each supplied cursor, including `""`; reject repeats. Offer the returned tools. Serialize the entire decoded result to JSON in one Chat Completions tool message. | Official SDK stdio transport, `tools/list`, `tools/call` and decoding. The host chooses **both pagination and what reaches the model**. Two canaries can be in one tool message. |
| [langchain](../results/langchain/0.3.2.json) | One persistent MCP session; bind `load_mcp_tools` output to `ChatOpenAI` (Chat Completions). Invoke the requested tool with the full tool call, then pass the returned `ToolMessage` through unchanged. | Tool discovery, pagination, conversion to tool messages (including error handling), and model request serialization. Artifacts available to application code are not necessarily model-visible. |
| [openai-agents](../results/openai-agents/0.26.2.json) | `Agent` with `MCPServerStdio`, `Runner.run`, explicit `OpenAIChatCompletionsModel`. No tracing. | Agent run loop, discovery, pagination, tool execution, result conversion. The bridge's `use_structured_content` option is **left at the installed default**. Changing it is a different experiment. |
| [pi](../results/pi/1.8.0.json) | Native MCP server `view` with explicit `direct` exposure; custom local Chat Completions provider. No extensions added or personal profile used. | Native discovery and MCP result mapping. This does **not** measure the default codemode exposure or a third-party Pi bridge. |
| [claude-code](../results/claude-code/2.1.337.json) | **Local only, never CI**. Bare print mode, explicit MCP config and allowed fixture tools, tool search disabled, dummy API key and local Anthropic Messages endpoint. | Native discovery and result mapping. A release that demands sign-in is **not measured**; do not log in. |

Each link points to a row with per-cell capture references and the UTC capture date. See [`hosts/python`](../hosts/python) and [`hosts/typescript`](../hosts/typescript) for the actual host implementations. All use the runner's fixture and mock; none asks a model what it saw.

## Replay the four scripted hosts from a clone

Requires the core project (`uv sync --frozen`), Python 3.12 and Node 22.19+ with npm. Run from the repository root in a disposable shell. Install before restricting networking; for capture, use macOS or the loopback-only Linux environment described in [reproduce.md](reproduce.md). No client binary is downloaded by `mcp-model-view`.

```sh
root=$PWD
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
mkdir -p "$t/home"
uv venv --python 3.12 "$t/venv"
uv pip install --python "$t/venv/bin/python" -c hosts/python/constraints.txt './hosts/python[langchain,agents]'
cp -R hosts/typescript "$t/ts"
(cd "$t/home" && env -i HOME="$t/home" PATH="$PATH" npm ci --prefix "$t/ts" --ignore-scripts --no-audit --no-fund)
run_view() { "$root/.venv/bin/mcp-model-view" run --client "$1" --bin "$2" --out "$root/captures"; }
run_view mcp-python "$t/venv/bin/view-host-python"
run_view mcp-typescript "$t/ts/host.mjs"
run_view langchain "$t/venv/bin/view-host-langchain"
run_view openai-agents "$t/venv/bin/view-host-agents"
```

The host executables report the **installed SDK distribution's version**, not the host package's version. [`constraints.txt`](../hosts/python/constraints.txt) records Python dependency versions from the local capture. [`package-lock.json`](../hosts/typescript/package-lock.json) pins the TypeScript SDK host installation. The installed TS SDK runs in Node via a JavaScript entry point; no compiler is needed.

## Native client replay (local machine)

Use the same temporary directory and `run_view` function. Check free disk before each install. Install one client at a time; no global installation, `npx`, vendor credentials or interactive setup. The runner checks the installed version, creates a **new HOME per fixture mode**, and runs both `--version` and the session inside its network boundary. Leave the host machine's personal config untouched.

```sh
(cd "$t/home" && env -i HOME="$t/home" PATH="$PATH" npm install --prefix "$t/pi" --ignore-scripts --no-audit --no-fund @earendil-works/pi-coding-agent@1.8.0)
run_view pi "$t/pi/node_modules/.bin/pi"

# Optional local-only run. Never install or invoke Claude Code in CI.
(cd "$t/home" && env -i HOME="$t/home" PATH="$PATH" npm install --prefix "$t/claude" --no-audit --no-fund @anthropic-ai/claude-code@2.1.337)
run_view claude-code "$t/claude/node_modules/.bin/claude"
```

Registry metadata checked 2026-12-06: [MCP Python](https://pypi.org/pypi/mcp/1.30.0/json), [MCP TypeScript](https://registry.npmjs.org/@modelcontextprotocol%2fsdk/1.32.2), [LangChain MCP Adapters](https://pypi.org/pypi/langchain-mcp-adapters/0.3.2/json), [OpenAI Agents](https://pypi.org/pypi/openai-agents/0.26.2/json) and [Pi](https://registry.npmjs.org/@earendil-works%2fpi-coding-agent/1.8.0) declare MIT. [Claude Code](https://registry.npmjs.org/@anthropic-ai%2fclaude-code/2.1.337) declares `SEE LICENSE IN README.md`; its binary is not distributed here.
