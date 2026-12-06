# Measuring the MCP model view

A fresh client starts an MCP stdio server from this checkout. The client lists its tools and sends a request to a loopback HTTP server acting as the model provider. That server reads the fixture tool names and responds with one no-argument call at a time. The fixture records which tool actually ran. The next provider request supplies the evidence. A failed client, a rejected tool call or a missing control does not produce a negative cell. It aborts the row.

[Payloads](../src/mcp_model_view/cases.py) and [fixture server](../src/mcp_model_view/fixture.py) are the executable definitions. Reproduce the table with `make matrix`; remeasure with the [capture instructions](reproduce.md).

| Cell | Positive evidence |
|---|---|
| copies | Occurrences of T1 (text) plus S1 (structured) in tool-result parts of the request immediately after `both`. The representations share an item but carry different markers. This does **not** test byte-identical fallback deduplication. |
| notice | N1, present only in the truncation warning, survives next to structured data. |
| structured only | U1 survives when the MCP `content` array is empty. |
| page two | The **first** model request offers `tool_page_two`; the nonempty cursor alone is not evidence that the tool reached the model. `tool_a` controls for a missing server. |
| empty cursor | In a fresh invocation the fixture returns `nextCursor: ""`. Following that exact string returns the second page and no further cursor. `followed` means the fixture received it; `stopped` means it did not before the model request. This is a separate measurement from tool visibility. |
| error | E1 from a result with `isError: true` reaches a tool-result part. This does not measure whether the boolean itself survives. |
| mismatch | M1 marks the text price, M2 the conflicting structured price. Values distinguish text, structured, both, neither. |

## What the capture contains

The filter recognizes Chat Completions tool messages, Responses function-call outputs, Anthropic tool-result blocks and Gemini function-response parts. It matches the result envelope to the mock's tool-call ID (Gemini may send just the exact function name; each tool is called once). It counts only the public fixture markers in the matching result and retains only recognized fixture tool names. A request without a matching envelope does not complete the pending call. It does not search arbitrary user or system messages for markers. Unknown vendor fields, argument text, responses, custom instructions, headers, and stdout/stderr are never written to a capture. Fingerprints are byte lengths and SHA-256 digests of canonical UTF-8 JSON (the entire parsed request, and the instruction fields separately); they are not a token or prompt-size benchmark. A fingerprint proves equality for that encoding, not authenticity.

A cell links to one JSON file with its own client, version, UTC date, OS, protocol, MCP event labels and request fingerprint. `make matrix` checks that the records imply the values. The cell state vocabulary is `present`, `absent`, `mixed`, `unknown`; the human-readable value retains distinctions such as `text` versus `structured`. Unknown is reserved for unavailable measurements. GUI clients have no fabricated capture files.

Keep the mock local. Only use these supplied fixtures: the host is not a scanner or a proxy for other people's servers. Local runs use a fresh HOME for each invocation and discard the client's scratch files. The mock never returns real model output. Captures apply to the pinned package, client config, provider path and fixture shape shown, not other releases, thresholds, discovery modes, a GUI or the model's answer.

## Related work

Checked 2026-12-06. [MCP client capabilities](https://github.com/apify/mcp-client-capabilities) and [canimcp](https://github.com/blues/canimcp) index support; see [SEP-1814](https://github.com/modelcontextprotocol/modelcontextprotocol/issues/1814). The [conformance suite](https://github.com/modelcontextprotocol/conformance) tests protocol behavior, [mcp-payload-audit](https://github.com/SiluPanda/mcp-payload-audit) inspects saved tool results, and [mcp-pagination-test](https://github.com/cjellick/mcp-pagination-test) provides a paginated fixture. [Phistory](https://github.com/WEIFENG2333/phistory) tracks prompt snapshots. [What Does a Harness Buy?](https://arxiv.org/abs/2610.04433) studies token costs. [skillxp](https://github.com/agent-ecosystem/skillxp) follows skills through a harness. Here the unit of evidence is a fixture marker in an outbound tool result.
