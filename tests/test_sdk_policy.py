"""Exercise the reference policy without making any network request."""

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

import mcp
import mcp.client.stdio
import pytest
from mcp import types


@pytest.mark.parametrize("repeat", [False, True])
def test_reference_host_cursor_and_serialization(monkeypatch, repeat):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "hosts/python"))
    import view_hosts

    cursors, requests = [], []

    @asynccontextmanager
    async def transport(_params):
        yield (), ()

    @asynccontextmanager
    async def session(*_streams):
        yield Session()

    class Session:
        async def initialize(self):
            pass

        async def list_tools(self, cursor):
            cursors.append(cursor)
            item = types.Tool(name="a" if cursor is None else "b", inputSchema={"type": "object"})
            return types.ListToolsResult(
                tools=[item], nextCursor="" if cursor is None or repeat else None
            )

        async def call_tool(self, name, args):
            assert (name, args) == ("b", {})
            return types.CallToolResult(
                content=[types.TextContent(type="text", text="from text")],
                structuredContent={"key": "from structured"},
            )

    def chat(_cfg, messages, tools):
        assert [t["function"]["name"] for t in tools] == ["a", "b"]
        requests.append(list(messages))
        if len(requests) == 1:
            return {
                "role": "assistant",
                "tool_calls": [{"id": "call1", "function": {"name": "b", "arguments": "{}"}}],
            }
        return {"role": "assistant", "content": "Done."}

    monkeypatch.setattr(mcp.client.stdio, "stdio_client", transport)
    monkeypatch.setattr(mcp, "ClientSession", session)
    monkeypatch.setattr(view_hosts, "_chat", chat)
    config = {"view": {"command": "/fixture"}, "prompt": "probe"}
    if repeat:
        with pytest.raises(RuntimeError, match="repeated cursor"):
            asyncio.run(view_hosts._python(config))
        assert not requests
    else:
        asyncio.run(view_hosts._python(config))
        assert len(requests) == 2
        tool_message = requests[1][-1]
        assert tool_message["role"] == "tool" and tool_message["tool_call_id"] == "call1"
        decoded = json.loads(tool_message["content"])
        assert decoded["content"][0]["text"] == "from text"
        assert decoded["structuredContent"] == {"key": "from structured"}
    assert cursors == [None, ""]
