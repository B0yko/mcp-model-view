"""One-way projection. No string from a request is copied to disk."""

import hashlib
import json
from typing import Any

from .cases import MARKS, TOOLS


def digest(value: Any) -> dict:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


# Whole names only: a built-in like read_error is not view's error tool.
_VIEW_PREFIXES = ("mcp__view__", "mcp_view_", "view__", "view_", "view.", "view/")
_ALIASES = {prefix + k: k for k in TOOLS for prefix in ("", *_VIEW_PREFIXES)}


def offered(body: dict) -> dict[str, str]:
    """Choose a single view-qualified declaration, falling back to an exact bare name."""
    matches: dict[str, list[str]] = {}
    for group in body.get("tools", []):
        if group.get("type") == "namespace":
            if group.get("name") == "mcp__view":
                for item in group.get("tools", []):
                    name = item.get("name")
                    if item.get("type") == "function" and name in TOOLS:
                        # Internal descriptor, never persisted. Preserve Responses' namespace.
                        matches.setdefault(name, []).append("mcp__view::" + name)
            continue
        for item in group.get("functionDeclarations", group.get("function_declarations", [group])):
            if item.get("type", "function") != "function":
                continue
            name = item.get("function", item).get("name")
            if name in _ALIASES:
                matches.setdefault(_ALIASES[name], []).append(name)
    names = {}
    for k, options in matches.items():
        preferred = [name for name in options if name != k] or options
        if len(preferred) != 1:
            raise ValueError("ambiguous fixture tool")
        names[k] = preferred[0]
    return names


def parts(
    body: dict, expected: tuple[int, str] | None = None, *, protocol: str | None = None
) -> list:
    """The probe specifies its endpoint; standalone inspection can read any format."""
    seq, name = expected or (0, "")
    outputs: list[Any] = []
    if protocol in (None, "chat"):
        outputs.extend(
            msg.get("content")
            for msg in body.get("messages", [])
            if msg.get("role") == "tool"
            and (not expected or msg.get("tool_call_id") == f"call_{seq}")
        )
    if protocol in (None, "anthropic"):
        outputs.extend(
            p.get("content")
            for msg in body.get("messages", [])
            if msg.get("role") == "user" and isinstance(msg.get("content"), list)
            for p in msg["content"]
            if p.get("type") == "tool_result"
            and (not expected or p.get("tool_use_id") == f"toolu_{seq}")
        )
    if protocol in (None, "responses"):
        outputs.extend(
            msg.get("output")
            for msg in body.get("input", [])
            if isinstance(msg, dict)
            and msg.get("type") in ("function_call_output", "custom_tool_call_output")
            and (not expected or msg.get("call_id") == f"call_{seq}")
        )
    if protocol in (None, "gemini"):
        for msg in body.get("contents", []):
            for p in msg.get("parts", []):
                fr = p.get("functionResponse", p.get("function_response"))
                if fr and (
                    not expected
                    or fr.get("name") == name
                    and fr.get("id", f"call_{seq}") == f"call_{seq}"
                ):
                    outputs.append(fr.get("response"))
    return outputs


def _copy_shapes(outputs: list, total: int) -> dict[str, int]:
    """Classify B1 at the provider boundary. Never decode JSON embedded in a string."""
    marker = MARKS["B1"]
    text = structured = 0
    stack = list(outputs)
    while stack:
        part = stack.pop()
        if isinstance(part, dict):
            for key, value in part.items():
                if key == "marker" and value == marker:
                    structured += 1
                else:
                    stack.append(value)
        elif isinstance(part, list):
            stack.extend(part)
        elif isinstance(part, str):
            text += part.count(marker)
    if text + structured != total:
        # For example, a marker used as a property name is neither measured shape.
        raise ValueError("unclassified copy marker")
    return {"text": text, "structured": structured}


def project(
    body: dict, expected: tuple[int, str] | None = None, *, protocol: str | None = None
) -> dict:
    outputs = parts(body, expected, protocol=protocol)
    if any(part is None for part in outputs):
        raise ValueError("missing tool result payload")
    text = json.dumps(outputs, ensure_ascii=False)
    markers = {k: text.count(v) for k, v in MARKS.items() if v in text}
    sys_fields = [
        body[k]
        for k in ("system", "instructions", "systemInstruction", "system_instruction")
        if k in body
    ]
    for field in ("messages", "input"):
        sys_fields.extend(
            m
            for m in body.get(field, [])
            if isinstance(m, dict) and m.get("role") in ("system", "developer")
        )
    return {
        "request": digest(body),
        "instructions": digest(sys_fields),
        "offered": sorted(offered(body)),
        "tool_result_parts": len(outputs),
        "markers": markers,
        "copy_shapes": _copy_shapes(outputs, markers.get("B1", 0)),
    }
