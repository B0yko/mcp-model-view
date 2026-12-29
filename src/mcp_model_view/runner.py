"""Run an installed CLI twice with no personal configuration and loopback-only egress."""

import importlib
import importlib.util
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType

from .cases import CASE_MARKS, CASES
from .probe import Probe, endpoint
from .provenance import APIS, HOSTS, check_deps, release_date

# The adapter settings, not just a self-consistent API label, determine the wire.
CLIENT_PROTOCOLS = {
    "codex": "responses",
    "opencode": "chat",
    "qwen": "chat",
    "gemini": "gemini",
    "pi": "chat",
    "claude-code": "anthropic",
    "langchain": "chat",
    "openai-agents": "chat",
}
CLIENTS = tuple(CLIENT_PROTOCOLS)
COLUMNS = ("copies", "notice", "structured_only", "page_two", "empty_cursor", "error", "mismatch")
PROMPT = "Run the requested local view fixture calls and finish with OK."


def adapter(name: str) -> ModuleType:
    if name not in CLIENTS:
        raise ValueError(f"unknown client: {name}")
    return importlib.import_module("mcp_model_view.adapters." + name.replace("-", "_"))


def isolated_command(port: int) -> list[str]:
    if sys.platform == "darwin":
        profile = f'(version 1)(allow default)(deny network-outbound)(allow network-outbound (remote ip "localhost:{port}"))(deny mach-lookup (global-name "com.apple.SecurityServer"))'
        real_home = Path.home().resolve()
        profile += "(deny file-read-data file-write* (subpath " + json.dumps(str(real_home)) + "))"
        for p in (
            Path(sys.prefix),
            Path(sys.base_prefix),
            Path(__file__).parent.parent,
            Path(shutil.which("node") or "/usr/bin/node"),
        ):
            if p.resolve().is_relative_to(real_home):
                profile += "(allow file-read-data (subpath " + json.dumps(str(p.resolve())) + "))"
        for part in (
            ".claude",
            ".codex",
            ".gemini",
            ".pi",
            ".config/opencode",
            "Library/Keychains",
        ):
            profile += (
                "(deny file-read* file-write* (subpath "
                + json.dumps(str(Path.home() / part))
                + "))"
            )
        return ["/usr/bin/sandbox-exec", "-p", profile]
    if (
        sys.platform.startswith("linux")
        and os.environ.get("MODEL_VIEW_DISPOSABLE") == "1"
        and {n for _, n in socket.if_nameindex()} == {"lo"}
    ):
        return []
    raise ValueError(
        "capture requires macOS sandbox-exec or a disposable Linux environment with only lo and MODEL_VIEW_DISPOSABLE=1; see docs/reproduce.md"
    )


def environment(home: Path, binary: Path) -> dict[str, str]:
    env = {
        "HOME": str(home),
        "TMPDIR": str(home / "tmp"),
        "PATH": os.pathsep.join(
            dict.fromkeys(
                [
                    str(binary.parent),
                    str(Path(shutil.which("node") or "/usr/bin/node").parent),
                    str(Path(sys.executable).parent),
                    "/usr/bin",
                    "/bin",
                ]
            )
        ),
        "XDG_CONFIG_HOME": str(home / "config"),
        "XDG_DATA_HOME": str(home / "data"),
        "XDG_CACHE_HOME": str(home / "cache"),
        "XDG_STATE_HOME": str(home / "state"),
        "CLAUDE_CONFIG_DIR": str(home / ".claude"),
        "CODEX_HOME": str(home / ".codex"),
        "GEMINI_CLI_HOME": str(home),
        "QWEN_CODE_HOME": str(home),
        "PI_CODING_AGENT_DIR": str(home / ".pi"),
        "LANG": "en_US.UTF-8",
        "TERM": "dumb",
        "CI": "1",
        "NO_COLOR": "1",
        "DO_NOT_TRACK": "1",
        "GIT_CONFIG_NOSYSTEM": "1",
        "NO_PROXY": "localhost,127.0.0.1",
    }
    for sub in ("tmp", "work", "config", "data", "cache", "state", ".codex"):
        (home / sub).mkdir(exist_ok=True)
    return env


def execute(
    args: list[str], home: Path, env: dict, timeout: int, port: int, version: bool = False
) -> str:
    proc = subprocess.Popen(
        [*isolated_command(port), *args],
        cwd=home / "work",
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if version else subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError(f"client exceeded {timeout}s") from None
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
    if proc.returncode:
        # Never pass client output to a log: it may contain a transcript.
        text = stderr.lower()
        labels = [
            tag
            for tag in (
                b"login required",
                b"not logged in",
                b"permission denied",
                b"model not found",
                b"not supported",
                b"authentication",
                b"not trusted",
                b"unknown argument",
                b"operation not permitted",
            )
            if tag in text
        ]
        raise ValueError(
            f"client exit {proc.returncode}; diagnostic tags: {[t.decode() for t in labels]}"
        )
    return (stdout or b"").decode(errors="replace") if version else ""


def phase(
    name: str, binary: Path, mode: str, timeout: int, expected: str
) -> tuple[str, list[dict]]:
    module = adapter(name)
    with tempfile.TemporaryDirectory(prefix="model-view-") as temp:
        home = Path(temp).resolve()
        env = environment(home, binary)
        audit = home / "fixture-events"
        probe = Probe(mode, audit)
        server = endpoint(probe)
        address = f"http://127.0.0.1:{server.server_port}"
        fixture = [sys.executable, "-m", "mcp_model_view.fixture", mode, str(audit)]
        args, overrides = module.configure(home, address, fixture, PROMPT)
        env.update(overrides)
        if args and args[0] == module.BIN:
            args = args[1:]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            output = execute(
                [str(binary), "--version"], home, env, 30, server.server_port, version=True
            )
            if not re.search(r"(?<![\w.])" + re.escape(expected) + r"(?![\w.\-])", output):
                raise ValueError(f"installed version does not match expected {expected}")
            deps = (
                json.loads(
                    execute(
                        [str(binary), "--environment"],
                        home,
                        env,
                        30,
                        server.server_port,
                        version=True,
                    )
                )
                if name in HOSTS
                else {}
            )
            check_deps(name, deps)
            node = (
                None
                if name in HOSTS
                else execute(
                    ["node", "--version"], home, env, 15, server.server_port, version=True
                ).strip()
            )
            if node is not None and not re.fullmatch(r"v\d+\.\d+\.\d+", node):
                raise ValueError("invalid Node version")
            execute([str(binary), *args], home, env, timeout, server.server_port)
        except ValueError as exc:
            from .probe import audit_events

            raise ValueError(
                f"{name} {mode}: {exc}; requests={len(probe.records)}, fixture={audit_events(audit)}, mock={probe.errors[:3]}"
            ) from None
        finally:
            server.shutdown()
            thread.join()
            server.server_close()
        if probe.errors or not probe.records or (mode == "normal" and probe.measured != set(CASES)):
            from .probe import audit_events

            raise ValueError(
                f"{name} {mode}: incomplete; observed {sorted(probe.measured)}; requests={len(probe.records)}, fixture={audit_events(audit)}, mock={probe.errors[:3]}"
            )
        for record in probe.records:
            record.update(deps=deps, provider_api=APIS[record["protocol"]], node=node)
        return expected, probe.records


def check_cursor(mode: str, record: dict) -> None:
    fetched = "list:empty" if mode == "empty" else "list:second"
    events = record["events"]
    if any(e.startswith("list:") and e not in ("list:first", fetched) for e in events):
        raise ValueError("unexpected cursor for fixture mode")
    if "tool_page_two" in record["offered"] and fetched not in events:
        raise ValueError("second tool offered without a matching fixture fetch")


def validate_phase(client: str, mode: str, records: list[dict]) -> None:
    """Check the same ordered evidence before writing a run and when replaying it."""
    script = CASES if mode == "normal" else ()
    if len(records) != len(script) + 1:
        raise ValueError("incomplete fixture script")
    prior: list[str] = []
    calls: list[str] = []
    for i, record in enumerate(records):
        if record["protocol"] != CLIENT_PROTOCOLS[client]:
            raise ValueError("wire format disagrees with client adapter")
        case = script[i - 1] if i else None
        if record["after"] != case or bool(record["tool_result_parts"]) != bool(i):
            raise ValueError("unexpected result for fixture turn")
        if case is not None:
            calls.append("call:" + case)
        if set(record["markers"]).difference(CASE_MARKS[case] if case else ()):
            raise ValueError("marker from a different fixture turn")
        # A client can re-list tools between calls. It cannot change earlier events.
        events = record["events"]
        if events[: len(prior)] != prior or [e for e in events if e.startswith("call:")] != calls:
            raise ValueError("inconsistent fixture event history")
        prior = events
        check_cursor(mode, record)
        if i < len(script) and script[i] not in record["offered"]:
            raise ValueError("scripted call was not offered")


def values(case: str, record: dict) -> dict[str, str]:
    m = record["markers"]
    if case == "both":
        shapes = record.get("copy_shapes")
        if (
            not isinstance(shapes, dict)
            or shapes.keys() != {"text", "structured"}
            or any(type(n) is not int or n < 0 for n in shapes.values())
            or sum(shapes.values()) != m.get("B1", 0)
            or "T1" in m
            or "S1" in m
        ):
            raise ValueError("missing or inconsistent copy shape evidence")
        return {"copies": f"text×{shapes['text']} + structured×{shapes['structured']}"}
    if case == "mismatch":
        return {
            "mismatch": {
                (False, False): "neither",
                (True, False): "text",
                (False, True): "structured",
                (True, True): "both",
            }[bool(m.get("M1")), bool(m.get("M2"))]
        }
    if case == "notice" and not (m.get("N1") or m.get("N2")):
        raise ValueError("missing N2 notice control")
    if case in ("notice", "structured_only", "error"):
        return {
            case: "yes"
            if m.get({"notice": "N1", "structured_only": "U1", "error": "E1"}[case])
            else "no"
        }
    if "tool_a" not in record["offered"] or record["events"][:1] != ["list:first"]:
        raise ValueError("missing first-page control; cannot infer pagination")
    check_cursor(case, record)
    if case == "empty":
        value = "followed" if "list:empty" in record["events"] else "stopped"
        return {"empty_cursor": value}
    return {"page_two": "yes" if "tool_page_two" in record["offered"] else "no"}


def cell_state(col: str, value: str) -> str:
    if value in ("text×0 + structured×0", "no", "neither", "stopped"):
        return "absent"
    return "mixed" if col == "mismatch" and value == "both" else "present"


def dump(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def run(
    name: str,
    exe: str | None,
    out: Path,
    timeout: int,
    expected: str | None = None,
    *,
    released: str | None = None,
) -> dict:
    from .matrix import read_rows, validate_record

    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if importlib.util.find_spec("mcp") is None:
        raise ValueError(
            "capture needs the MCP fixture dependency; run uv sync --locked in the checkout"
        )
    mod = adapter(name)
    if exe is not None and not Path(exe).is_absolute():
        raise ValueError("--bin must be an absolute path")
    path = exe or shutil.which(mod.BIN)
    if not path or not Path(path).is_file() or not os.access(path, os.X_OK):
        raise ValueError(
            f"install {mod.PACKAGE}@{mod.VERSION} in a temporary prefix first (docs/clients.md)"
        )
    binary = Path(path).absolute()  # preserve venv and npm shim paths
    version = mod.VERSION if expected is None else expected
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}(?:[-+][\w.-]+)?", version):
        raise ValueError("invalid client version")
    date = datetime.now(timezone.utc).date().isoformat()
    published = release_date(name, version, released)
    if published > date:
        raise ValueError("publication date is later than capture date")
    client_dir = out / name
    target = client_dir / version
    index = client_dir / (version + ".json")
    if client_dir.is_symlink() or any(p.is_symlink() or p.exists() for p in (target, index)):
        raise ValueError("capture destination already exists or is a link; use a fresh --out")
    row: dict = {
        "client": name,
        "version": version,
        "date": date,
        "released": published,
        "source": "loopback provider request",
        "cells": {},
    }
    captures = {}
    for mode in ("normal", "empty"):
        _, records = phase(name, binary, mode, timeout, version)
        for idx, record in enumerate(records):
            ref = f"{name}/{version}/{mode}-{idx + 1:02d}.json"
            captures[ref] = dict(
                record,
                released=row["released"],
                client=name,
                version=version,
                mode=mode,
                date=date,
                platform=platform.system(),
            )
            # Apply the replay field allowlist before persisting anything.
            validate_record(captures[ref])
            for field in ("deps", "provider_api", "node"):
                if row.setdefault(field, record[field]) != record[field]:
                    raise ValueError("capture environment changed between requests")
            for col, value in values(record["after"] or mode, record).items():
                row["cells"][col] = dict(
                    value=value,
                    state=cell_state(col, value),
                    source=ref,
                    date=date,
                    version=version,
                )
        validate_phase(name, mode, records)
    if set(row["cells"]) != set(COLUMNS):
        raise ValueError("incomplete capture")
    # Re-read the exact bytes with the offline validator. Publish the index last;
    # neither a failed write nor a repeat run should mix two observations.
    client_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=client_dir) as temp:
        stage = Path(temp)
        for ref, record in captures.items():
            dump(stage / ref, record)
        staged_index = stage / name / index.name
        dump(staged_index, row)
        read_rows(stage)
        (stage / name / version).rename(target)
        try:
            os.link(staged_index, index)  # exclusive, unlike replace()
        except OSError:
            target.rename(stage / name / version)
            raise
    return row
