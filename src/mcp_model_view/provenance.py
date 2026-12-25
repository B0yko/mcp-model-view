"""Finite vocabulary for the executable and library environment behind each capture."""

import json
import re
from datetime import date
from pathlib import Path

HOSTS = {"langchain", "openai-agents"}
LIB_RELEASES = {
    "langchain": ("0.3.2", "2026-08-06", "https://pypi.org/pypi/langchain-mcp-adapters/0.3.2/json"),
    "openai-agents": ("0.26.2", "2026-12-01", "https://pypi.org/pypi/openai-agents/0.26.2/json"),
}
APIS = {
    "chat": "OpenAI Chat Completions",
    "responses": "OpenAI Responses",
    "anthropic": "Anthropic Messages",
    "gemini": "Gemini generateContent",
}


def release(name: str) -> tuple[str, str, str]:
    if name in HOSTS:
        return LIB_RELEASES[name]
    rec = json.loads(Path(__file__).with_name("releases.json").read_text())[name]
    return rec["version"], rec["released"], rec["registry"]


def release_date(name: str, version: str, supplied: str | None) -> str:
    pin, day, _ = release(name)
    if version != pin and not supplied:
        raise ValueError(
            "a different client version requires its registry publication date (--released)"
        )
    if version == pin and supplied and supplied != day:
        raise ValueError("publication date disagrees with pinned registry metadata")
    day = supplied or day
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid publication date")
    return day


def dependency_pins() -> dict[str, str]:
    here = Path(__file__).resolve().parent
    constraints = here / "host-constraints.txt"
    if not constraints.is_file():
        constraints = here.parents[1] / "hosts/python/constraints.txt"
    pins = {}
    for line in constraints.read_text().splitlines():
        if "==" in line:
            package, version = line.split("==", 1)
            pins[re.sub("[-_.]+", "-", package.lower())] = version
    return pins


def check_deps(name: str, deps: dict) -> None:
    if not isinstance(deps, dict):
        raise ValueError("invalid dependency metadata")
    if name not in HOSTS:
        if deps:
            raise ValueError("unexpected library metadata for native client")
        return
    names = set(dependency_pins())
    if not set(deps) <= names | {"view-hosts", "pip", "setuptools", "wheel"} or not all(
        isinstance(v, str) and re.fullmatch(r"\d+(?:\.\d+)*(?:(?:a|b|rc|\.post|\.dev)\d+)?", v)
        for v in deps.values()
    ):
        raise ValueError("unexpected dependency metadata")
    required = {
        "openai",
        "mcp",
        *(
            {"langchain-mcp-adapters", "langchain-core", "langchain-openai"}
            if name == "langchain"
            else {"openai-agents"}
        ),
    }
    if not required <= set(deps) or not deps["mcp"].startswith("1."):
        raise ValueError("missing MCP SDK v1 library evidence")
