"""Bounded fixture interaction. No ambient model configuration."""

import asyncio
import json
import re
import sys
from collections.abc import Awaitable, Callable
from http.client import HTTPConnection
from importlib.metadata import version
from pathlib import Path


def _main(distribution: str, run: Callable[[dict], Awaitable[None]]) -> None:
    if sys.argv[1:] == ["--version"]:
        print(version(distribution))
        return
    if len(sys.argv) != 2:
        raise SystemExit("expected a generated local host configuration")
    cfg = json.loads(Path(sys.argv[1]).read_text())
    if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", cfg["endpoint"]):
        raise SystemExit("expected a loopback mock endpoint")
    asyncio.run(run(cfg))


def _chat(cfg: dict, messages: list[dict], tools: list[dict]) -> dict:
    # HTTPConnection neither uses proxies nor follows redirects.
    client = HTTPConnection("127.0.0.1", int(cfg["endpoint"].rsplit(":", 1)[1]), timeout=10)
    try:
        client.request(
            "POST",
            "/v1/chat/completions",
            json.dumps(
                {
                    "model": "fixture",
                    "messages": messages,
                    "tools": tools,
                }
            ),
            {"Content-Type": "application/json", "Authorization": "Bearer dummy"},
        )
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"mock returned HTTP {response.status}")
        return json.load(response)["choices"][0]["message"]
    finally:
        client.close()


async def _python(cfg: dict) -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async with (
        stdio_client(StdioServerParameters(**cfg["view"])) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        tools, seen, cursor = [], set(), None
        while True:
            page = await session.list_tools(cursor=cursor)
            for tool in page.tools:
                tools.append(
                    {
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description or "",
                            "parameters": tool.inputSchema,
                        },
                    }
                )
            cursor = page.nextCursor
            if cursor is None:
                break
            if cursor in seen or len(seen) >= 8:
                raise RuntimeError("repeated cursor or fixture pagination budget exceeded")
            seen.add(cursor)
        messages = [{"role": "user", "content": cfg["prompt"]}]
        for _ in range(8):
            reply = _chat(cfg, messages, tools)
            if not reply.get("tool_calls"):
                return
            (call,) = reply["tool_calls"]
            function = call["function"]
            if function["name"] not in {t["function"]["name"] for t in tools}:
                raise ValueError("mock requested an unlisted tool")
            result = await session.call_tool(function["name"], json.loads(function["arguments"]))
            messages.extend(
                [
                    reply,
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": result.model_dump_json(by_alias=True, exclude_none=True),
                    },
                ]
            )
        raise RuntimeError("fixture turn budget exceeded")


async def _langchain(cfg: dict) -> None:
    from langchain_core.messages import HumanMessage
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_mcp_adapters.tools import load_mcp_tools
    from langchain_openai import ChatOpenAI

    client = MultiServerMCPClient({"view": {"transport": "stdio", **cfg["view"]}})
    async with client.session("view") as session:
        tools = await load_mcp_tools(session, server_name="view")
        by_name = {tool.name: tool for tool in tools}
        model = ChatOpenAI(
            model="fixture",
            base_url=cfg["endpoint"] + "/v1",
            api_key="dummy",
            max_retries=0,
            use_responses_api=False,
        ).bind_tools(tools)
        messages = [HumanMessage(content=cfg["prompt"])]
        for _ in range(8):
            reply = await model.ainvoke(messages)
            if not reply.tool_calls:
                return
            (call,) = reply.tool_calls
            message = await by_name[call["name"]].ainvoke(call)
            messages.extend([reply, message])
        raise RuntimeError("fixture turn budget exceeded")


async def _agents(cfg: dict) -> None:
    from agents import Agent, OpenAIChatCompletionsModel, RunConfig, Runner
    from agents.mcp import MCPServerStdio
    from openai import AsyncOpenAI

    async with (
        AsyncOpenAI(base_url=cfg["endpoint"] + "/v1", api_key="dummy", max_retries=0) as api,
        MCPServerStdio(params=cfg["view"], name="view") as server,
    ):
        agent = Agent(
            name="view", model=OpenAIChatCompletionsModel("fixture", api), mcp_servers=[server]
        )
        await Runner.run(
            agent, cfg["prompt"], max_turns=8, run_config=RunConfig(tracing_disabled=True)
        )


def python_sdk() -> None:
    _main("mcp", _python)


def langchain() -> None:
    _main("langchain-mcp-adapters", _langchain)


def agents() -> None:
    _main("openai-agents", _agents)
