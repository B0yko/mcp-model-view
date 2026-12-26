"""A stdio fixture; the audit file carries only finite, locally defined event labels."""

import argparse
import asyncio
from pathlib import Path

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from mcp_model_view.cases import TOOLS, payload


def make_server(mode: str, audit: Path) -> Server:
    server = Server("model-view", version="0.1.3")
    listings = 0

    def note(event: str) -> None:
        with audit.open("a", encoding="ascii") as f:
            f.write(event + "\n")

    @server.list_tools()
    async def tools(req: types.ListToolsRequest) -> types.ListToolsResult:
        nonlocal listings
        listings += 1
        if listings > 12:
            raise ValueError("listing budget reached")
        cursor = req.params.cursor if req.params else None
        next_cursor = "" if mode == "empty" else "second"
        if cursor is None:
            names, following = TOOLS[:-1], next_cursor
            note("list:first")
        elif cursor == next_cursor:
            names, following = TOOLS[-1:], None
            note("list:empty" if cursor == "" else "list:second")
        else:
            raise ValueError("unexpected cursor")
        return types.ListToolsResult(
            nextCursor=following,
            tools=[
                types.Tool(
                    name=n,
                    description=f"Local synthetic fixture: {n}.",
                    inputSchema={"type": "object", "properties": {}},
                )
                for n in names
            ],
        )

    @server.call_tool()
    async def call(name: str, arguments: dict) -> types.CallToolResult:
        result = payload(name)
        note("call:" + name)
        return types.CallToolResult.model_validate(result)

    return server


async def serve(mode: str, audit: Path) -> None:
    server = make_server(mode, audit)
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("normal", "empty"))
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    asyncio.run(serve(args.mode, args.audit))
