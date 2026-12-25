# Measuring the MCP model view

A fresh client starts an MCP stdio server from this checkout. The client lists its tools and sends a request to a loopback HTTP server acting as the model provider. That server reads the fixture tool names and responds with one no-argument call at a time. The fixture records which tool actually ran. The next provider request supplies the evidence. A failed client, a rejected tool call or a missing control does not produce a negative cell. It aborts the row.

[Payloads](../src/mcp_model_view/cases.py) and [fixture server](../src/mcp_model_view/fixture.py) are the executable definitions. Reproduce the table with `make matrix`; remeasure with the [capture instructions](reproduce.md).

| Cell | Positive evidence |
|---|---|
| copies | `both` implements the [MCP backwards-compatibility SHOULD](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): its text is the serialized structured result, with the same B1 marker. In the correlated request, B1 in a string counts as text, including JSON encoded as text. A parsed fixture object counts as structured. The two counts describe the **provider wire shape**, not which MCP source block the client used. |
| notice | N1 is present only in the truncation warning. If N1 is absent, N2 from the structured result must be present to score `no`; otherwise the row aborts. The text is deliberately **not** the serialized structured content recommended by the spec: this tests divergent text, not compliance with the SHOULD. |
| structured only | U1 survives when the MCP `content` array is empty. |
| page two | The **first request offering fixture tools** includes `tool_page_two` and the server recorded the matching cursor fetch. A fetch alone does not count: a client can list a tool without forwarding it. `tool_a` controls for a missing server. |
| empty cursor | In a fresh invocation the fixture returns `nextCursor: ""`. Following that exact string returns the second page and no further cursor. `followed` means the fixture received it; `stopped` means it did not before the model request. The [earlier spec](https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination) did not define empty strings. The [later edition](https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/pagination) says that an empty string is a valid cursor, not the end of results. This is behavior, not conformance or a measure of tool visibility. |
| error | E1 from a result with `isError: true` reaches a tool-result part. This does not measure whether the boolean itself or the full message survives. |
| mismatch | M1 marks the text price, M2 the conflicting structured price. Values distinguish text, structured, both, neither. |

## What the capture contains

Each endpoint accepts only its own result format: Chat Completions tool messages, Responses function-call outputs, Anthropic tool-result blocks or Gemini function-response parts. It matches the result envelope to the mock's tool-call ID (Gemini may send just the exact function name; each tool is called once). It counts only the public fixture markers in the matching result and retains only recognized fixture tool names. A request without a matching envelope does not complete the pending call. It does not search arbitrary user or system messages for markers. Unknown vendor fields, argument text, responses, custom instructions, headers, and stdout/stderr are never written to a capture. Fingerprints are byte lengths and SHA-256 digests of canonical UTF-8 JSON (the entire parsed request, and the instruction fields separately); they are not a token or prompt-size benchmark. A fingerprint proves equality for that encoding, not authenticity.

A cell links to one JSON file with its own client, version, UTC capture and release dates, OS, provider API, Node version on the isolated PATH (not the embedded runtime version of a compiled native executable) or resolved Python dependencies (MCP SDK v1 library paths), MCP event labels and request fingerprint. `make matrix` checks that the records imply the values. The cell state vocabulary is `present`, `absent`, `mixed`, `unknown`; the human-readable value retains distinctions such as `text` versus `structured`. Unknown is reserved for unavailable measurements. GUI clients have no fabricated capture files.

Capture and replay check the same script. Each call must have been offered on the previous turn. The fixture log must preserve earlier events in order, even when a client lists tools again. Each result can contain only markers for the corresponding call. A positive notice cell requires the warning marker, not both markers. The notice and mismatch cases are different fixtures.

The counts describe the pinned native CLI configurations, one per client. They exclude the library hosts. The script does not measure run-to-run variation or estimate how often a behavior occurs across MCP clients.

Keep the mock local. Only use these supplied fixtures: the host is not a scanner or a proxy for other people's servers. Local runs use a fresh HOME for each invocation and discard the client's scratch files. The mock never returns real model output. Captures apply to the pinned package, client config, provider path and fixture shape shown, not other releases, thresholds, discovery modes, a GUI or the model's answer.

The joint count requires both N1 and N2 in the same correlated notice response. It says nothing about a tool
that puts the warning inside its structured result and mirrors the same JSON into the text block. Clients that keep
only one representation can still receive both values in that layout.

## Related work

[Kyle Avery's client comparison](https://www.outflank.nl/blog/2026/09/30/mcp-design/) reports the structured-only
path in Claude Code and a different Codex path through Code Mode. Switching modes or enabling Codex's
[`mcp_direct_call_mixed_output`](https://github.com/openai/codex/pull/68392) changes the experiment. Keep these
comparisons separate from the direct-call captures.

Checked 2026-12-06. [MCP client capabilities](https://github.com/apify/mcp-client-capabilities) and [canimcp](https://github.com/blues/canimcp) index support; see [SEP-1814](https://github.com/modelcontextprotocol/modelcontextprotocol/issues/1814). The [conformance suite](https://github.com/modelcontextprotocol/conformance) tests protocol behavior, [mcp-payload-audit](https://github.com/SiluPanda/mcp-payload-audit) inspects saved tool results, and [mcp-pagination-test](https://github.com/cjellick/mcp-pagination-test) provides a paginated fixture. [Phistory](https://github.com/WEIFENG2333/phistory) tracks prompt snapshots. [What Does a Harness Buy?](https://arxiv.org/abs/2610.04433) studies token costs. [skillxp](https://github.com/agent-ecosystem/skillxp) follows skills through a harness. Here the unit of evidence is a fixture marker in an outbound tool result.
