"""Bounded fixture interaction. No ambient model configuration."""

import asyncio
import json
import re
import sys
from collections.abc import Callable, Coroutine
from importlib.metadata import distributions, version
from pathlib import Path
from typing import Any

from packaging.utils import InvalidName, canonicalize_name
from packaging.version import InvalidVersion, Version


def _environment() -> dict[str, str]:
    """Installed wheel metadata only; never export locations, direct URLs or local build labels."""
    result: dict[str, str] = {}
    for dist in distributions():
        try:
            name = canonicalize_name(dist.metadata["Name"], validate=True)
            ver = dist.version
            parsed = Version(ver)
        except (InvalidName, InvalidVersion, TypeError, KeyError):
            raise ValueError("invalid distribution metadata in host environment") from None
        if parsed.local is not None or name in result:
            raise ValueError("local build label or duplicate distribution in host environment")
        result[name] = str(parsed)
    return result


def _main(distribution: str, run: Callable[[dict], Coroutine[Any, Any, None]]) -> None:
    if sys.argv[1:] == ["--version"]:
        print(version(distribution))
        return
    if sys.argv[1:] == ["--environment"]:
        print(json.dumps(_environment(), sort_keys=True, separators=(",", ":")))
        return
    if len(sys.argv) != 2:
        raise SystemExit("expected a generated local host configuration")
    cfg = json.loads(Path(sys.argv[1]).read_text())
    if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", cfg["endpoint"]):
        raise SystemExit("expected a loopback mock endpoint")
    asyncio.run(run(cfg))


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


def langchain() -> None:
    _main("langchain-mcp-adapters", _langchain)


def agents() -> None:
    _main("openai-agents", _agents)
