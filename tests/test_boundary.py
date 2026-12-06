import asyncio
import json
import sys
import threading
from pathlib import Path
from urllib.request import Request, urlopen

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_model_view.cases import CASES, MARKS, TOOLS, payload
from mcp_model_view.filter import project
from mcp_model_view.probe import Probe, endpoint
from mcp_model_view.runner import values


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
    for other in ([], [{"role": "tool", "tool_call_id": "another_call", "content": MARKS["T1"]}]):
        assert probe.turn(dict(request, messages=other), "chat") == (None, 90)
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
                    MARKS["T1"] * 2
                    if case == "both"
                    else ""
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
        assert values("both", probe.records[1]) == {"copies": "2"}
        assert values("notice", probe.records[2]) == {"notice": "no"}
        assert values("normal", probe.records[0]) == {"page_two": "no"}
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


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
