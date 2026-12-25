# MCP model view

## Findings

<!-- FINDINGS -->
In the 2026-12-06 captures, 4 of 6 CLIs forwarded the warning marker from `content` when the tool also returned `structuredContent`. [Claude Code 2.1.337](../results/claude-code/2.1.337/normal-03.json) and [Codex 0.174.0](../results/codex/0.174.0/normal-03.json) sent the structured marker without the warning marker. 1 of 6 CLIs forwarded both markers in that result.

When `tools/list` returned a nonempty `nextCursor`, 5 of 6 CLIs offered the page-two tool in the first request with fixture tools, including [Claude Code 2.1.337](../results/claude-code/2.1.337/normal-01.json) and [Codex 0.174.0](../results/codex/0.174.0/normal-01.json); [Gemini CLI 0.72.0](../results/gemini/0.72.0/normal-01.json) did not. 6 of 6 CLIs sent the error marker when the tool returned `isError: true`.
<!-- /FINDINGS -->

## Captured model view

As of 2026-12-06. Each linked value is a captured request.

| Client and version | Released (UTC) | copies | notice | structured only | page two | empty cursor | error | mismatch |
|---|---|---|---|---|---|---|---|---|
| claude-code 2.1.337 [¹](../src/mcp_model_view/adapters/claude_code.py) | [2026-12-04](https://registry.npmjs.org/@anthropic-ai%2Fclaude-code) | [text×1 + structured×0](../results/claude-code/2.1.337/normal-02.json) | [no](../results/claude-code/2.1.337/normal-03.json) | [yes](../results/claude-code/2.1.337/normal-04.json) | [yes](../results/claude-code/2.1.337/normal-01.json) | [stopped](../results/claude-code/2.1.337/empty-01.json) | [yes](../results/claude-code/2.1.337/normal-06.json) | [structured](../results/claude-code/2.1.337/normal-05.json) |
| codex 0.174.0 | [2026-12-04](https://registry.npmjs.org/@openai%2Fcodex) | [text×1 + structured×0](../results/codex/0.174.0/normal-02.json) | [no](../results/codex/0.174.0/normal-03.json) | [yes](../results/codex/0.174.0/normal-04.json) | [yes](../results/codex/0.174.0/normal-01.json) | [followed](../results/codex/0.174.0/empty-01.json) | [yes](../results/codex/0.174.0/normal-06.json) | [structured](../results/codex/0.174.0/normal-05.json) |
| gemini 0.72.0 | [2026-12-02](https://registry.npmjs.org/@google%2Fgemini-cli) | [text×1 + structured×0](../results/gemini/0.72.0/normal-02.json) | [yes](../results/gemini/0.72.0/normal-03.json) | [no](../results/gemini/0.72.0/normal-04.json) | [no](../results/gemini/0.72.0/normal-01.json) | [stopped](../results/gemini/0.72.0/empty-01.json) | [yes](../results/gemini/0.72.0/normal-06.json) | [text](../results/gemini/0.72.0/normal-05.json) |
| langchain 0.3.2 (MCP SDK v1 path) | [2026-08-06](https://pypi.org/pypi/langchain-mcp-adapters/0.3.2/json) | [text×1 + structured×0](../results/langchain/0.3.2/normal-02.json) | [yes](../results/langchain/0.3.2/normal-03.json) | [no](../results/langchain/0.3.2/normal-04.json) | [yes](../results/langchain/0.3.2/normal-01.json) | [stopped](../results/langchain/0.3.2/empty-01.json) | [yes](../results/langchain/0.3.2/normal-06.json) | [text](../results/langchain/0.3.2/normal-05.json) |
| openai-agents 0.26.2 (MCP SDK v1 path) | [2026-12-01](https://pypi.org/pypi/openai-agents/0.26.2/json) | [text×1 + structured×0](../results/openai-agents/0.26.2/normal-02.json) | [yes](../results/openai-agents/0.26.2/normal-03.json) | [no](../results/openai-agents/0.26.2/normal-04.json) | [yes](../results/openai-agents/0.26.2/normal-01.json) | [followed](../results/openai-agents/0.26.2/empty-01.json) | [yes](../results/openai-agents/0.26.2/normal-06.json) | [text](../results/openai-agents/0.26.2/normal-05.json) |
| opencode 1.19.6 | [2026-11-17](https://registry.npmjs.org/opencode-ai) | [text×1 + structured×0](../results/opencode/1.19.6/normal-02.json) | [yes](../results/opencode/1.19.6/normal-03.json) | [yes](../results/opencode/1.19.6/normal-04.json) | [yes](../results/opencode/1.19.6/normal-01.json) | [followed](../results/opencode/1.19.6/empty-01.json) | [yes](../results/opencode/1.19.6/normal-06.json) | [text](../results/opencode/1.19.6/normal-05.json) |
| pi 1.8.0 [²](../src/mcp_model_view/adapters/pi.py) | [2026-12-03](https://registry.npmjs.org/@earendil-works%2Fpi-coding-agent) | [text×1 + structured×0](../results/pi/1.8.0/normal-02.json) | [yes](../results/pi/1.8.0/normal-03.json) | [yes](../results/pi/1.8.0/normal-04.json) | [yes](../results/pi/1.8.0/normal-01.json) | [stopped](../results/pi/1.8.0/empty-01.json) | [yes](../results/pi/1.8.0/normal-06.json) | [text](../results/pi/1.8.0/normal-05.json) |
| qwen 0.29.5 [³](../src/mcp_model_view/adapters/qwen.py) | [2026-12-06](https://registry.npmjs.org/@qwen-code%2Fqwen-code) | [text×1 + structured×0](../results/qwen/0.29.5/normal-02.json) | [yes](../results/qwen/0.29.5/normal-03.json) | [yes](../results/qwen/0.29.5/normal-04.json) | [yes](../results/qwen/0.29.5/normal-01.json) | [stopped](../results/qwen/0.29.5/empty-01.json) | [yes](../results/qwen/0.29.5/normal-06.json) | [both](../results/qwen/0.29.5/normal-05.json) |

1. claude-code: Bare mode, tool search disabled.
2. pi: Direct MCP exposure rather than codemode.
3. qwen: Tools always loaded rather than deferred discovery.

[Read the fixtures and limitations](method.md).
