# What a library host measures

An MCP SDK decodes tool results. It does not choose how an application sends them to a model. The two library rows below measure the named bridge and provider configuration, not the official MCP SDK in isolation.

| Row | Host configuration | Behavior delegated to the library |
|---|---|---|
| [LangChain MCP Adapters 0.3.2](../results/langchain/0.3.2.json), **MCP SDK v1**, Chat Completions | One persistent MCP session; bind `load_mcp_tools` output to `ChatOpenAI` with `use_responses_api=False`. Invoke the requested tool with the full tool call, then pass the returned `ToolMessage` through unchanged. | Discovery, pagination, conversion to tool messages (including error handling), and model request serialization. Artifacts available to application code are not necessarily model-visible. |
| [OpenAI Agents 0.26.2](../results/openai-agents/0.26.2.json), **MCP SDK v1**, Chat Completions | `Agent` with `MCPServerStdio`, `Runner.run`, explicit `OpenAIChatCompletionsModel`. No tracing. | Agent run loop, discovery, pagination, tool execution, result conversion. The bridge's `use_structured_content` option is **left at the installed default**. |

Both hosts use [`mcp==1.30.0`](https://pypi.org/project/mcp/1.30.0/). Neither row measures the MCP SDK v2 path, the Responses API or a different result-conversion setting. The [host code](../hosts/python/view_hosts/__init__.py) contains no custom result serializer. The runner captures requests to its loopback provider, not model answers.

## Replay the library rows

From the repository root, run `uv sync --frozen`. Use Python 3.12 and a fresh, separate virtual environment for each host; install before restricting networking. For capture, use macOS or the loopback-only Linux environment described in [reproduce.md](reproduce.md).

```sh
root=$PWD
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
for extra in langchain agents; do
  uv venv --python 3.12 "$t/$extra"
  uv pip install --python "$t/$extra/bin/python" -c hosts/python/constraints.txt "./hosts/python[$extra]"
done
run_view() { "$root/.venv/bin/mcp-model-view" run --client "$1" --bin "$2" --out "$root/captures"; }
run_view langchain "$t/langchain/bin/view-host-langchain"
run_view openai-agents "$t/agents/bin/view-host-agents"
```

`--version` reports the installed bridge distribution's version. `--environment` reads installed distributions from the host interpreter, **not** from [`constraints.txt`](../hosts/python/constraints.txt). It prints a sorted JSON object with normalized package names and public versions only: no install paths, wheel URLs or environment variables. Run it in the dedicated host environment, not a personal Python installation. To fingerprint the same mapping, hash compact, key-sorted UTF-8 JSON (without the trailing newline):

```sh
"$t/langchain/bin/view-host-langchain" --environment | python3 -c 'import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read().rstrip(b"\n")).hexdigest())'
```

## Non-default native client configurations

[Pi](../results/pi/1.8.0.json) uses the `view` server with explicit `direct` exposure and a local Chat Completions provider. Its row does **not** measure the default codemode exposure or a third-party bridge. [Claude Code](../results/claude-code/2.1.337.json) uses bare print mode, explicit MCP config and allowed fixture tools, tool search disabled, and a local Anthropic Messages endpoint. It runs locally only, never in CI. A release that demands sign-in is not measured; do not log in.

See [client pins and install commands](clients.md) for native client replay.
