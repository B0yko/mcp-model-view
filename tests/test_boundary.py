import asyncio
import json
import sys
import threading
from http.client import HTTPConnection
from pathlib import Path
from urllib.request import Request, urlopen

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_model_view.cases import CASES, MARKS, TOOLS, payload
from mcp_model_view.filter import offered, project
from mcp_model_view.probe import Probe, endpoint
from mcp_model_view.runner import cell_state, values


def test_adversarial_decoys_are_not_results():
    private = "private text " + MARKS["N1"]
    body = {
        "instructions": private,
        "messages": [
            {"role": "user", "content": private},
            {"role": "assistant", "content": private},
        ],
        "tools": [{"name": "custom name", "description": private}],
        "metadata": {"notes": private},
    }
    provisional = project(body)
    assert provisional["markers"] == {} and provisional["offered"] == []
    assert "private text" not in json.dumps(provisional)
    assert len(provisional["instructions"]["sha256"]) == 64
    assert provisional["instructions"]["bytes"] > len(private)


def test_uncorrelated_continuation_does_not_consume_a_call(tmp_path):
    audit = tmp_path / "events"
    audit.write_text("list:first\n")
    probe = Probe("normal", audit)
    request = {"tools": [{"name": k} for k in TOOLS]}
    assert probe.turn(request, "chat") == ("both", 1)
    audit.write_text("list:first\ncall:both\n")
    for other in ([], [{"role": "tool", "tool_call_id": "another_call", "content": MARKS["B1"]}]):
        assert probe.turn(dict(request, messages=other), "chat") == (None, 90)
    assert probe.pending == "both" and not probe.measured


@pytest.mark.parametrize("wire", ["chat", "responses", "anthropic", "gemini"])
def test_foreign_envelope_cannot_consume_a_pending_call(wire, tmp_path):
    audit = tmp_path / "events"
    audit.write_text("list:first\n")
    probe = Probe("normal", audit)
    body = {"tools": [{"name": k} for k in TOOLS[:-1]]}
    assert probe.turn(body, wire) == ("both", 1)
    audit.write_text("list:first\ncall:both\n")
    if wire == "chat":
        body["input"] = [
            {"type": "function_call_output", "call_id": "call_1", "output": MARKS["B1"]}
        ]
    else:
        body["messages"] = [{"role": "tool", "tool_call_id": "call_1", "content": MARKS["B1"]}]
    assert probe.turn(body, wire) == (None, 90)
    assert probe.pending == "both" and not probe.measured


@pytest.mark.parametrize("wire", ["chat", "responses", "anthropic", "gemini"])
def test_fake_client_reaches_boundary(wire, tmp_path):
    audit = tmp_path / "events"
    audit.write_text("list:first\n")
    probe = Probe("normal", audit)
    server = endpoint(probe)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    offered = [{"name": k} for k in TOOLS[:-1]]
    path = dict(
        chat="/v1/chat/completions",
        responses="/v1/responses",
        anthropic="/v1/messages",
        gemini="/v1beta/models/mock:generateContent",
    )[wire]
    try:
        for idx in range(len(CASES) + 1):
            val = ""
            if idx:
                case = CASES[idx - 1]
                with audit.open("a") as f:
                    f.write("call:" + case + "\n")
                # This fake emits two identical copies, drops N1, never fetches page two.
                val = (
                    payload("both")["content"][0]["text"] * 2
                    if case == "both"
                    else MARKS["N2"]
                    if case == "notice"
                    else json.dumps(payload(case))
                )
            body = {"model": "local", "tools": offered}
            if wire == "chat":
                body["messages"] = (
                    [{"role": "tool", "tool_call_id": f"call_{idx}", "content": val}] if idx else []
                )
            elif wire == "responses":
                body["input"] = (
                    [{"type": "function_call_output", "call_id": f"call_{idx}", "output": val}]
                    if idx
                    else []
                )
            elif wire == "gemini":
                body["tools"] = [{"functionDeclarations": offered}]
                body["contents"] = (
                    [
                        {
                            "parts": [
                                {
                                    "functionResponse": {
                                        "name": CASES[idx - 1],
                                        "response": {"value": val},
                                    }
                                }
                            ]
                        }
                    ]
                    if idx
                    else []
                )
            else:
                body["messages"] = (
                    [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": f"toolu_{idx}",
                                    "content": val,
                                }
                            ],
                        }
                    ]
                    if idx
                    else []
                )
            req = Request(
                f"http://127.0.0.1:{server.server_port}" + path,
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=5) as response:
                output = response.read().decode()
                assert (CASES[idx] if idx < len(CASES) else "Done.") in output
        assert all("copy_shapes" in record for record in probe.records)
        assert values("both", probe.records[1]) == {"copies": "text×2 + structured×0"}
        assert values("notice", probe.records[2]) == {"notice": "no"}
        assert values("normal", probe.records[0]) == {"page_two": "no"}
        assert probe.turn(body, wire) == (None, 90)
        assert len(probe.records) == len(CASES) + 1
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_both_is_a_literal_serialized_fallback():
    result = payload("both")
    data = result["structuredContent"]
    assert data["marker"] == MARKS["B1"]
    assert result["content"] == [{"type": "text", "text": json.dumps(data, separators=(",", ":"))}]


def test_copy_shapes_measure_the_wire_not_the_mcp_source():
    both = payload("both")
    for value, text, structured in (
        (both, 1, 1),
        (json.dumps(both), 2, 0),  # Whole MCP result serialized by a host.
        ([both["structuredContent"]] * 2, 0, 2),
        ({"response": {"output": [both["content"]]}}, 1, 0),
        ("", 0, 0),
    ):
        body = {
            "messages": [
                {"role": "tool", "tool_call_id": "call_1", "content": "private" + MARKS["B1"]},
                {"role": "tool", "tool_call_id": "call_2", "content": value},
            ]
        }
        record = project(body, (2, "both"))
        assert record["copy_shapes"] == {"text": text, "structured": structured}
        assert record["markers"].get("B1", 0) == text + structured
        assert "private" not in json.dumps(record) and MARKS["B1"] not in json.dumps(record)
        cell = values("both", record)["copies"]
        assert cell == f"text×{text} + structured×{structured}"
        assert cell_state("copies", cell) == ("present" if text + structured else "absent")


@pytest.mark.parametrize(
    "shapes",
    [
        None,
        {},
        {"text": 1},
        {"text": 0, "structured": 0},
        {"text": True, "structured": 0},
        {"text": -1, "structured": 2},
    ],
)
def test_partial_copy_evidence_cannot_be_scored(shapes):
    with pytest.raises(ValueError, match="copy shape evidence"):
        values("both", {"markers": {"B1": 1}, "copy_shapes": shapes})


def test_invalid_result_envelopes_do_not_score():
    with pytest.raises(ValueError, match="unclassified copy marker"):
        project({"messages": [{"role": "tool", "content": {MARKS["B1"]: "private"}}]})
    with pytest.raises(ValueError, match="missing tool result payload"):
        project({"messages": [{"role": "tool", "tool_call_id": "call_2"}]}, (2, "both"))


def test_notice_requires_control_only_for_negative():
    with pytest.raises(ValueError, match="missing N2 notice control"):
        values("notice", {"markers": {"E1": 1}})
    assert values("notice", {"markers": {"N1": 1}}) == {"notice": "yes"}
    assert values("notice", {"markers": {"N2": 1}}) == {"notice": "no"}


def test_qualified_names_precede_plain_and_unrelated_suffixes():
    names = ["mcp__view__error", "error", "read_error", "other.view/error", "mcp__other__notice"]
    for seq in (names, reversed(names)):
        assert offered({"tools": [{"name": n} for n in seq]}) == {"error": "mcp__view__error"}
    assert offered({"tools": [{"type": "custom", "name": "view_error"}]}) == {}


@pytest.mark.parametrize("names", [("view_error", "mcp__view__error"), ("error", "error")])
def test_ambiguous_offers_abort_without_call_or_capture(names, tmp_path):
    probe = Probe("normal", tmp_path / "audit")
    with pytest.raises(ValueError, match="ambiguous fixture tool"):
        probe.turn({"tools": [{"name": n} for n in ("both", *names)]}, "chat")
    assert probe.pending is None and not probe.records


def test_probe_does_not_call_suffix_match(tmp_path):
    probe = Probe("normal", tmp_path / "audit")
    with pytest.raises(ValueError, match="fixture tool not offered: both"):
        probe.turn({"tools": [{"name": "unrelated_both"}, {"name": "tool_a"}]}, "chat")
    assert not probe.records and probe.pending is None


@pytest.mark.parametrize("chunked", [True, False])
def test_invalid_framing_or_duplicate_key_aborts_with_fixed_diagnostic(tmp_path, chunked):
    probe = Probe("normal", tmp_path / "audit")
    with endpoint(probe) as server:
        thread = threading.Thread(target=server.handle_request, daemon=True)
        thread.start()
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            if chunked:
                # Reject on headers, before the client streams any chunks.
                conn.putrequest("POST", "/v1/messages")
                conn.putheader("Transfer-Encoding", "chunked")
                conn.endheaders()
            else:
                conn.request("POST", "/v1/messages", body=b'{"private":1,"private":2}')
            with conn.getresponse() as resp:
                assert resp.status == 400 and b"private" not in resp.read()
        finally:
            conn.close()
            thread.join(5)
    assert probe.errors == ["chunked body unsupported" if chunked else "duplicate request key"]
    assert not probe.records


@pytest.mark.parametrize(("mode", "cursor"), [("normal", "second"), ("empty", "")])
def test_fixture_stdio(mode: str, cursor: str, tmp_path: Path):
    async def verify():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_model_view.fixture", mode, str(tmp_path / "audit")],
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            first = await session.list_tools()
            assert first.nextCursor == cursor
            assert "tool_page_two" not in {t.name for t in first.tools}
            second = await session.list_tools(cursor=cursor)
            assert [t.name for t in second.tools] == ["tool_page_two"] and second.nextCursor is None
            for name in CASES:
                res = await session.call_tool(name, {})
                assert res.isError == (name == "error")
                assert [c.text for c in res.content] == [
                    c["text"] for c in payload(name)["content"]
                ]
                assert res.structuredContent == payload(name).get("structuredContent")

    asyncio.run(verify())
