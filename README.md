# MCP model view

A tool returns a price in `structuredContent` and a warning in `content`. Does the next model request include both? Reports of [missing text](https://github.com/anthropics/claude-code/issues/79944) and a [missing pagination token](https://github.com/anthropics/claude-code/issues/111999) prompted this test. The table shows what reached a local mock model endpoint, by client version.

## Replay the captures

From the installed checkout: `uv run --offline mcp-model-view demo`.

<!-- DEMO -->
```text
MCP model view | captured 2026-12-06
client@version | copies | notice | structured only | page two | empty cursor | error | mismatch
claude-code@2.1.337 | 1 | no | yes | yes | stopped | yes | structured
codex@0.101.0 | 1 | no | yes | no | stopped | yes | structured
gemini@0.72.0 | 1 | yes | no | no | stopped | yes | text
langchain (host)@0.3.2 | 1 | yes | no | yes | stopped | yes | text
mcp-python (host)@1.30.0 | 2 | yes | yes | yes | followed | yes | both
mcp-typescript (host)@1.32.2 | 2 | yes | yes | yes | followed | yes | both
openai-agents (host)@0.26.2 | 1 | yes | no | yes | followed | yes | text
opencode@1.2.27 | 1 | yes | no | no | stopped | yes | text
pi@1.8.0 | 1 | yes | yes | yes | stopped | yes | text
qwen@0.29.4 | 2 | yes | yes | yes | stopped | yes | both
qwen both: T1=1, S1=1 (qwen/0.29.4/normal-02.json)
```
<!-- /DEMO -->

## Install from source

With [uv](https://docs.astral.sh/uv/) and Git:

```sh
git clone git@github.com:B0yko/mcp-model-view.git
cd mcp-model-view
uv sync --locked
uv run --offline mcp-model-view demo
uv run --offline pytest -q
```

Only dependency installation needs the network. Replay uses the Python standard library: with Python 3.11+ already installed, `PYTHONPATH=src python3 -m mcp_model_view.cli demo` works even without uv or a package cache. Replay needs no client, model, key or login. For a new measurement, [install one pinned client](docs/clients.md) and run `uv run mcp-model-view run --client qwen --bin "$prefix/node_modules/.bin/qwen"`. The command does not install software. It writes redacted records beneath `captures/`.

## Captured model view

<!-- MATRIX -->
As of 2026-12-06. Each linked value is a captured request.

| Client and version | copies | notice | structured only | page two | empty cursor | error | mismatch |
|---|---|---|---|---|---|---|---|
| claude-code 2.1.337 | [1](results/claude-code/2.1.337/normal-02.json) | [no](results/claude-code/2.1.337/normal-03.json) | [yes](results/claude-code/2.1.337/normal-04.json) | [yes](results/claude-code/2.1.337/normal-01.json) | [stopped](results/claude-code/2.1.337/empty-01.json) | [yes](results/claude-code/2.1.337/normal-06.json) | [structured](results/claude-code/2.1.337/normal-05.json) |
| codex 0.101.0 | [1](results/codex/0.101.0/normal-02.json) | [no](results/codex/0.101.0/normal-03.json) | [yes](results/codex/0.101.0/normal-04.json) | [no](results/codex/0.101.0/normal-01.json) | [stopped](results/codex/0.101.0/empty-01.json) | [yes](results/codex/0.101.0/normal-06.json) | [structured](results/codex/0.101.0/normal-05.json) |
| gemini 0.72.0 | [1](results/gemini/0.72.0/normal-02.json) | [yes](results/gemini/0.72.0/normal-03.json) | [no](results/gemini/0.72.0/normal-04.json) | [no](results/gemini/0.72.0/normal-01.json) | [stopped](results/gemini/0.72.0/empty-01.json) | [yes](results/gemini/0.72.0/normal-06.json) | [text](results/gemini/0.72.0/normal-05.json) |
| langchain 0.3.2 (scripted host) | [1](results/langchain/0.3.2/normal-02.json) | [yes](results/langchain/0.3.2/normal-03.json) | [no](results/langchain/0.3.2/normal-04.json) | [yes](results/langchain/0.3.2/normal-01.json) | [stopped](results/langchain/0.3.2/empty-01.json) | [yes](results/langchain/0.3.2/normal-06.json) | [text](results/langchain/0.3.2/normal-05.json) |
| mcp-python 1.30.0 (scripted host) | [2](results/mcp-python/1.30.0/normal-02.json) | [yes](results/mcp-python/1.30.0/normal-03.json) | [yes](results/mcp-python/1.30.0/normal-04.json) | [yes](results/mcp-python/1.30.0/normal-01.json) | [followed](results/mcp-python/1.30.0/empty-01.json) | [yes](results/mcp-python/1.30.0/normal-06.json) | [both](results/mcp-python/1.30.0/normal-05.json) |
| mcp-typescript 1.32.2 (scripted host) | [2](results/mcp-typescript/1.32.2/normal-02.json) | [yes](results/mcp-typescript/1.32.2/normal-03.json) | [yes](results/mcp-typescript/1.32.2/normal-04.json) | [yes](results/mcp-typescript/1.32.2/normal-01.json) | [followed](results/mcp-typescript/1.32.2/empty-01.json) | [yes](results/mcp-typescript/1.32.2/normal-06.json) | [both](results/mcp-typescript/1.32.2/normal-05.json) |
| openai-agents 0.26.2 (scripted host) | [1](results/openai-agents/0.26.2/normal-02.json) | [yes](results/openai-agents/0.26.2/normal-03.json) | [no](results/openai-agents/0.26.2/normal-04.json) | [yes](results/openai-agents/0.26.2/normal-01.json) | [followed](results/openai-agents/0.26.2/empty-01.json) | [yes](results/openai-agents/0.26.2/normal-06.json) | [text](results/openai-agents/0.26.2/normal-05.json) |
| opencode 1.2.27 | [1](results/opencode/1.2.27/normal-02.json) | [yes](results/opencode/1.2.27/normal-03.json) | [no](results/opencode/1.2.27/normal-04.json) | [no](results/opencode/1.2.27/normal-01.json) | [stopped](results/opencode/1.2.27/empty-01.json) | [yes](results/opencode/1.2.27/normal-06.json) | [text](results/opencode/1.2.27/normal-05.json) |
| pi 1.8.0 | [1](results/pi/1.8.0/normal-02.json) | [yes](results/pi/1.8.0/normal-03.json) | [yes](results/pi/1.8.0/normal-04.json) | [yes](results/pi/1.8.0/normal-01.json) | [stopped](results/pi/1.8.0/empty-01.json) | [yes](results/pi/1.8.0/normal-06.json) | [text](results/pi/1.8.0/normal-05.json) |
| qwen 0.29.4 | [2](results/qwen/0.29.4/normal-02.json) | [yes](results/qwen/0.29.4/normal-03.json) | [yes](results/qwen/0.29.4/normal-04.json) | [yes](results/qwen/0.29.4/normal-01.json) | [stopped](results/qwen/0.29.4/empty-01.json) | [yes](results/qwen/0.29.4/normal-06.json) | [both](results/qwen/0.29.4/normal-05.json) |
<!-- /MATRIX -->

`copies` counts the text and structured markers in the `both` fixture. `mismatch` names the representations present in a request, not which price a model would believe. The empty-cursor column reports whether a client sent an empty string back to the fixture. The [method](docs/method.md) defines each cell and the limits of this test.

The page-two column re-measures a question raised in [Codex](https://github.com/openai/codex/issues/28858), [Gemini CLI](https://github.com/google-gemini/gemini-cli/issues/29825) and [Claude Code](https://github.com/anthropics/claude-code/issues/24785) ([second report](https://github.com/anthropics/claude-code/issues/48126)); issue descriptions are not data for this table. References checked 2026-12-06. The date is the measurement date, not the client release date. In particular, the Codex pin predates the version in the linked issue. Qwen and Pi use direct tool declarations. Scripted host rows include the [host's own choices](docs/sdk.md) and are not defaults for all applications using that SDK.

**Not measurable at this boundary:** Cursor, Claude Desktop, claude.ai and VS Code Copilot. None has a measured row here. This probe cannot establish what a remote provider eventually sends to an inference runtime.

Rebuild the linked table and [CSV](results/matrix.csv) with `make matrix`. [Re-run real clients](docs/reproduce.md) to check whether their behavior has changed.

## Related work

[cchadha2/mcp-response-types-lab](https://github.com/cchadha2/mcp-response-types-lab) compares text and structured results by asking the model what it saw. [kascada/mcp-client-compat-probe](https://github.com/kascada/mcp-client-compat-probe) publishes a protocol feature matrix. This project captures the outgoing provider request instead. [Capability indexes, fixtures and related research](docs/method.md#related-work) (checked 2026-12-06).

For the server author's side, see [pgwarden](https://github.com/B0yko/pgwarden).

## Citation and license

Use [CITATION.cff](CITATION.cff) and link the capture behind the cell you cite. [Andrii Boiko](https://boiko.ai) · [Apache-2.0](LICENSE).
