"""Bounded HTTP responder: accept local provider calls, never forward requests."""

import gzip
import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse

from .cases import CASES, TOOLS
from .filter import offered, project


def audit_events(path: Path) -> list[str]:
    allowed = {"list:first", "list:empty", "list:second", *("call:" + n for n in TOOLS)}
    return [s for s in path.read_text().splitlines() if s in allowed][:32] if path.exists() else []


def _finite_number(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("invalid number")
    return value


def _unique_object(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate request key")
    return obj


class Probe:
    def __init__(self, mode: str, audit: Path):
        self.mode = mode
        self.audit = audit
        self.records: list[dict] = []
        self.pending: str | None = None
        self.expected: tuple[int, str] | None = None
        self.measured: set[str] = set()
        self.lock = Lock()
        self.errors: list[str] = []

    def turn(self, body: dict, protocol: str) -> tuple[str | None, int]:
        if self.records and self.pending is None:
            # This phase has ended; never persist an unrelated or repeated final request.
            return None, 90
        names = offered(body)
        record = project(body, self.expected, protocol=protocol)
        events = audit_events(self.audit)
        # Some clients make unrelated title/summary requests in the same process.
        if self.pending and not record["tool_result_parts"]:
            # Never score an unrelated second request as a dropped tool result.
            return None, 90
        if not (names or self.pending and record["tool_result_parts"]):
            return None, 90
        if self.pending and "call:" + self.pending not in events:
            raise ValueError(f"fixture did not execute {self.pending}")
        following = (
            next((k for k in CASES if k != self.pending and k not in self.measured), None)
            if self.mode == "normal"
            else None
        )
        if following and following not in names:
            raise ValueError(f"fixture tool not offered: {following}")
        if len(self.records) >= 16:
            raise ValueError("request budget reached")
        record.update(protocol=protocol, events=events, after=self.pending)
        self.records.append(record)
        if self.pending:
            self.measured.add(self.pending)
        self.pending = following
        tool = names[following] if following is not None else None
        self.expected = (len(self.records), tool) if tool else None
        return tool, len(self.records)


def endpoint(probe: Probe) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            pass  # The default logger includes caller-controlled text.

        def send_bytes(self, status: int, kind: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self.send_bytes(200, "application/json", b'{"object":"list","data":[],"models":[]}')

        def do_POST(self) -> None:
            from .wire import reply

            path = urlparse(self.path).path
            protocol = (
                "responses"
                if path.endswith("/responses")
                else "chat"
                if path.endswith("/chat/completions")
                else "anthropic"
                if path.endswith("/messages")
                else "gemini"
                if path.endswith((":streamGenerateContent", ":generateContent"))
                else None
            )
            if protocol is None:
                self.send_bytes(404, "application/json", b"{}")
                return
            try:
                encodings = ",".join(self.headers.get_all("Transfer-Encoding", []))
                if "chunked" in {e.strip().lower() for e in encodings.split(",")}:
                    raise ValueError("chunked body unsupported")
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 8_388_608:
                    raise ValueError("body size")
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ValueError("incomplete request body")
                if self.headers.get("Content-Encoding") == "gzip":
                    import io

                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as file:
                        raw = file.read(8_388_609)
                    if len(raw) > 8_388_608:
                        raise ValueError("expanded size")
                body = json.loads(
                    raw,
                    object_pairs_hook=_unique_object,
                    parse_constant=_finite_number,
                    parse_float=_finite_number,
                )
                if not isinstance(body, dict):
                    raise ValueError("expected object")
                with probe.lock:
                    tool, seq = probe.turn(body, protocol)
                stream = bool(body.get("stream")) or path.endswith(":streamGenerateContent")
                model = body.get("model", path.split("/")[-1].split(":")[0])
                mime, data = reply(protocol, model, stream, tool, seq)
                self.send_bytes(200, mime, data)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:
                # Only expose fixed local diagnostic strings; parser errors may contain input.
                msg = str(exc)
                if msg in {
                    "chunked body unsupported",
                    "duplicate request key",
                    "incomplete request body",
                    "ambiguous fixture tool",
                    "missing tool result payload",
                    "unclassified copy marker",
                    *(f"fixture did not execute {n}" for n in CASES),
                    *(f"fixture tool not offered: {n}" for n in CASES),
                }:
                    probe.errors.append(msg)
                else:
                    probe.errors.append(type(exc).__name__)
                self.send_bytes(
                    400, "application/json", b'{"error":{"message":"invalid probe request"}}'
                )

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)
