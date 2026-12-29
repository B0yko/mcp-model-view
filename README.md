# MCP model view

An MCP tool returns a truncation warning in `content` and an item in `structuredContent`. Which clients forward the warning? This probe records the next request at a local mock provider. No model runs.

## Findings

<!-- FINDINGS -->
In the 2026-12-06 captures, 4 of 6 CLIs forwarded the warning marker from `content` when the tool also returned `structuredContent`. [Claude Code 2.1.337](results/claude-code/2.1.337/normal-03.json) and [Codex 0.174.0](results/codex/0.174.0/normal-03.json) sent the structured marker without the warning marker. 1 of 6 CLIs forwarded both markers in that result.

When `tools/list` returned a nonempty `nextCursor`, 5 of 6 CLIs offered the page-two tool in the first request with fixture tools, including [Claude Code 2.1.337](results/claude-code/2.1.337/normal-01.json) and [Codex 0.174.0](results/codex/0.174.0/normal-01.json); [Gemini CLI 0.72.0](results/gemini/0.72.0/normal-01.json) did not. 6 of 6 CLIs sent the error marker when the tool returned `isError: true`.
<!-- /FINDINGS -->

The warning replaces the serialized JSON fallback recommended by the [MCP spec](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). A marker shows that part of a result survived, not that the whole message did.

The counts cover [these CLI configurations](docs/clients.md) only. Codex also has an [opt-in mixed-output path](https://github.com/openai/codex/pull/68392); these captures do not use it. The [library hosts](docs/sdk.md) have separate rows. [See the captures](#captured-model-view).

## Replay the captures

<!-- REPLAY -->
From the checkout with Python `>=3.11`, no dependencies or login required:
<!-- /REPLAY -->

```sh
PYTHONPATH=src python3 -m mcp_model_view.cli demo
```

<details>
<summary>Replay output</summary>

<!-- DEMO -->
```text
MCP model view | captured 2026-12-06
client@version | copies | notice | structured only | page two | empty cursor | error | mismatch
claude-code@2.1.337 | text×1 + structured×0 | no | yes | yes | stopped | yes | structured
codex@0.174.0 | text×1 + structured×0 | no | yes | yes | followed | yes | structured
gemini@0.72.0 | text×1 + structured×0 | yes | no | no | stopped | yes | text
langchain@0.3.2 (MCP SDK v1 path) | text×1 + structured×0 | yes | no | yes | stopped | yes | text
openai-agents@0.26.2 (MCP SDK v1 path) | text×1 + structured×0 | yes | no | yes | followed | yes | text
opencode@1.19.6 | text×1 + structured×0 | yes | yes | yes | followed | yes | text
pi@1.8.0 | text×1 + structured×0 | yes | yes | yes | stopped | yes | text
qwen@0.29.5 | text×1 + structured×0 | yes | yes | yes | stopped | yes | both
notice contrast: claude-code@2.1.337 = no (results/claude-code/2.1.337/normal-03.json); gemini@0.72.0 = yes (results/gemini/0.72.0/normal-03.json)
```
<!-- /DEMO -->

</details>

## Install from source

With [uv](https://docs.astral.sh/uv/) and Git:

```sh
git clone https://github.com/B0yko/mcp-model-view.git
cd mcp-model-view
uv sync --locked
uv run --offline mcp-model-view demo
uv run --offline pytest -q
```

After installation, replay and tests work offline. To take a new measurement, follow the [Qwen install and offline capture commands](docs/clients.md). The capture command writes redacted records beneath `captures/`. To measure the same client version again, give `run` a fresh `--out` directory. It will not replace a saved observation.

### Which clients omitted the warning?

From the checkout, replay the saved rows and print the client, version and capture path for
each missing warning. The paths in `cells` are relative to the replay directory.

```sh
uv run --offline mcp-model-view replay results --json > view.json
python3 - <<'PY'
import json
with open("view.json") as source:
    for row in json.load(source)["rows"]:
        notice = row["cells"]["notice"]
        if notice["value"] == "no":
            print(row["client"], row["version"], notice["source"])
PY
```

`demo` requires the entire pinned snapshot. `replay captures` accepts a single client or a
different version. Both recompute cells from the saved evidence without starting a client.
`run --json` makes a new measurement. With `--json`, all three commands emit
[a versioned object](docs/reproduce.md#json-output) containing the validated rows.
A malformed capture exits nonzero, with a diagnostic on stderr and no partial rows.

## Captured model view

<!-- MATRIX -->
As of 2026-12-06. Each linked value is a captured request.

| Client and version | Released (UTC) | copies | notice | structured only | page two | empty cursor | error | mismatch |
|---|---|---|---|---|---|---|---|---|
| claude-code 2.1.337 [¹](src/mcp_model_view/adapters/claude_code.py) | [2026-12-04](https://registry.npmjs.org/@anthropic-ai%2Fclaude-code) | [text×1 + structured×0](results/claude-code/2.1.337/normal-02.json) | [no](results/claude-code/2.1.337/normal-03.json) | [yes](results/claude-code/2.1.337/normal-04.json) | [yes](results/claude-code/2.1.337/normal-01.json) | [stopped](results/claude-code/2.1.337/empty-01.json) | [yes](results/claude-code/2.1.337/normal-06.json) | [structured](results/claude-code/2.1.337/normal-05.json) |
| codex 0.174.0 | [2026-12-04](https://registry.npmjs.org/@openai%2Fcodex) | [text×1 + structured×0](results/codex/0.174.0/normal-02.json) | [no](results/codex/0.174.0/normal-03.json) | [yes](results/codex/0.174.0/normal-04.json) | [yes](results/codex/0.174.0/normal-01.json) | [followed](results/codex/0.174.0/empty-01.json) | [yes](results/codex/0.174.0/normal-06.json) | [structured](results/codex/0.174.0/normal-05.json) |
| gemini 0.72.0 | [2026-12-02](https://registry.npmjs.org/@google%2Fgemini-cli) | [text×1 + structured×0](results/gemini/0.72.0/normal-02.json) | [yes](results/gemini/0.72.0/normal-03.json) | [no](results/gemini/0.72.0/normal-04.json) | [no](results/gemini/0.72.0/normal-01.json) | [stopped](results/gemini/0.72.0/empty-01.json) | [yes](results/gemini/0.72.0/normal-06.json) | [text](results/gemini/0.72.0/normal-05.json) |
| langchain 0.3.2 (MCP SDK v1 path) | [2026-08-06](https://pypi.org/pypi/langchain-mcp-adapters/0.3.2/json) | [text×1 + structured×0](results/langchain/0.3.2/normal-02.json) | [yes](results/langchain/0.3.2/normal-03.json) | [no](results/langchain/0.3.2/normal-04.json) | [yes](results/langchain/0.3.2/normal-01.json) | [stopped](results/langchain/0.3.2/empty-01.json) | [yes](results/langchain/0.3.2/normal-06.json) | [text](results/langchain/0.3.2/normal-05.json) |
| openai-agents 0.26.2 (MCP SDK v1 path) | [2026-12-01](https://pypi.org/pypi/openai-agents/0.26.2/json) | [text×1 + structured×0](results/openai-agents/0.26.2/normal-02.json) | [yes](results/openai-agents/0.26.2/normal-03.json) | [no](results/openai-agents/0.26.2/normal-04.json) | [yes](results/openai-agents/0.26.2/normal-01.json) | [followed](results/openai-agents/0.26.2/empty-01.json) | [yes](results/openai-agents/0.26.2/normal-06.json) | [text](results/openai-agents/0.26.2/normal-05.json) |
| opencode 1.19.6 | [2026-11-17](https://registry.npmjs.org/opencode-ai) | [text×1 + structured×0](results/opencode/1.19.6/normal-02.json) | [yes](results/opencode/1.19.6/normal-03.json) | [yes](results/opencode/1.19.6/normal-04.json) | [yes](results/opencode/1.19.6/normal-01.json) | [followed](results/opencode/1.19.6/empty-01.json) | [yes](results/opencode/1.19.6/normal-06.json) | [text](results/opencode/1.19.6/normal-05.json) |
| pi 1.8.0 [²](src/mcp_model_view/adapters/pi.py) | [2026-12-03](https://registry.npmjs.org/@earendil-works%2Fpi-coding-agent) | [text×1 + structured×0](results/pi/1.8.0/normal-02.json) | [yes](results/pi/1.8.0/normal-03.json) | [yes](results/pi/1.8.0/normal-04.json) | [yes](results/pi/1.8.0/normal-01.json) | [stopped](results/pi/1.8.0/empty-01.json) | [yes](results/pi/1.8.0/normal-06.json) | [text](results/pi/1.8.0/normal-05.json) |
| qwen 0.29.5 [³](src/mcp_model_view/adapters/qwen.py) | [2026-12-06](https://registry.npmjs.org/@qwen-code%2Fqwen-code) | [text×1 + structured×0](results/qwen/0.29.5/normal-02.json) | [yes](results/qwen/0.29.5/normal-03.json) | [yes](results/qwen/0.29.5/normal-04.json) | [yes](results/qwen/0.29.5/normal-01.json) | [stopped](results/qwen/0.29.5/empty-01.json) | [yes](results/qwen/0.29.5/normal-06.json) | [both](results/qwen/0.29.5/normal-05.json) |

1. claude-code: Bare mode, tool search disabled.
2. pi: Direct MCP exposure rather than codemode.
3. qwen: Tools always loaded rather than deferred discovery.
<!-- /MATRIX -->

`copies` uses one result: the text block is the serialized JSON of `structuredContent`. It counts where that result occurs on the provider wire (`text×n + structured×m`). A client can serialize an object as text, so this is not attribution to the original MCP block. `mismatch` uses different prices to distinguish the two source blocks. A missing warning scores `no` only if its structured control survives. The [earlier pagination spec](https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination) left empty cursors unspecified. The [later edition](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination) treats an empty string as a valid cursor. This column reports behavior, not negotiated conformance. The [method](docs/method.md) defines each cell and the limits of this test.

Reports of [missing text](https://github.com/anthropics/claude-code/issues/79944) and a [Gmail result that lost its text fields](https://github.com/anthropics/claude-code/issues/111999) prompted the warning test. The page-two column re-measures a question raised in [Codex](https://github.com/openai/codex/issues/28858), [Gemini CLI](https://github.com/google-gemini/gemini-cli/issues/29825) and [Claude Code](https://github.com/anthropics/claude-code/issues/24785) ([second report](https://github.com/anthropics/claude-code/issues/48126)); issue descriptions are not data for this table.

## Limitations

[Client pins](docs/clients.md) describe the captured versions, not later releases. Library rows cover the [documented SDK path](docs/sdk.md) with Chat Completions; each record includes its installed dependency versions. The official MCP SDKs do not choose how their callers serialize tool results, so they have no standalone rows.

**Not measurable at this boundary:** Cursor, Claude Desktop, claude.ai and VS Code Copilot. None has a measured row here. This probe cannot establish what a remote provider eventually sends to an inference runtime.

Rebuild the linked table and [CSV](results/matrix.csv) with `make matrix`. [Re-run real clients](docs/reproduce.md) to check whether their behavior has changed.

## Related work

[cchadha2/mcp-response-types-lab](https://github.com/cchadha2/mcp-response-types-lab) compares text and structured results by asking the model what it saw. [kascada/mcp-client-compat-probe](https://github.com/kascada/mcp-client-compat-probe) publishes a protocol feature matrix. [MCP Output Probe](https://github.com/remote-controlled-man/mcp-output-probe) and [mcp-client-tests](https://github.com/vriesdemichael/mcp-client-tests) also inspect outgoing requests. Here each cell links to the capture for that fixture and client configuration. [Capability indexes, fixtures and related research](docs/method.md#related-work).

For the server author's side, see [pgwarden](https://github.com/B0yko/pgwarden).

## Citation and license

Use [CITATION.cff](CITATION.cff) and link the capture behind the cell you cite. [Andrii Boiko](https://boiko.ai) · [Apache-2.0](LICENSE).
