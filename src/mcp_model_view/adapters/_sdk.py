"""Configuration shared by the optional scripted and native client adapters."""

import json
import re
from pathlib import Path


def local_endpoint(endpoint: str) -> str:
    match = re.fullmatch(r"http://127\.0\.0\.1:(\d{1,5})", endpoint)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("expected a bare http://127.0.0.1:PORT mock endpoint")
    return endpoint


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def server(fixture: list[str]) -> dict:
    if not fixture or not Path(fixture[0]).is_absolute():
        raise ValueError("fixture must start with an absolute executable path")
    return {"command": fixture[0], "args": fixture[1:]}


def configure(
    home: Path, endpoint: str, fixture: list[str], prompt: str
) -> tuple[list[str], dict[str, str]]:
    config = write_json(
        home / "host.json",
        {
            "endpoint": local_endpoint(endpoint),
            "view": server(fixture),
            "prompt": prompt,
        },
    )
    return [str(config)], {"OPENAI_API_KEY": "dummy", "OPENAI_AGENTS_DISABLE_TRACING": "1"}
