"""One-way projection. No string from a request is copied to disk."""

import hashlib
import json
from typing import Any

from .cases import MARKS, TOOLS


def digest(value: Any) -> dict:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def offered(body: dict) -> dict[str, str]:
    """Return canonical -> on-wire names. Only canonical names survive capture."""
    names = {}
    for group in body.get("tools", []):
        for item in group.get("functionDeclarations", group.get("function_declarations", [group])):
            name = item.get("function", item).get("name", "")
            for k in TOOLS:
                if name == k or name.endswith(("_" + k, "." + k, "/" + k)):
                    names[k] = name
    return names


def parts(body: dict, expected: tuple[int, str] | None = None) -> list:
    """Match results to our issued call ID, or to the exact Gemini function name."""
    seq, name = expected or (0, "")
    outputs = []
    for msg in body.get("messages", []):
        if msg.get("role") == "tool" and (not expected or msg.get("tool_call_id") == f"call_{seq}"):
            outputs.append(msg.get("content"))
        elif msg.get("role") == "user" and isinstance(msg.get("content"), list):
            outputs.extend(
                p.get("content")
                for p in msg["content"]
                if p.get("type") == "tool_result"
                and (not expected or p.get("tool_use_id") == f"toolu_{seq}")
            )
    for msg in body.get("input", []):
        if isinstance(msg, dict) and msg.get("type") in (
            "function_call_output",
            "custom_tool_call_output",
        ):
            if not expected or msg.get("call_id") == f"call_{seq}":
                outputs.append(msg.get("output"))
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


def project(body: dict, expected: tuple[int, str] | None = None) -> dict:
    outputs = parts(body, expected)
    text = json.dumps(outputs, ensure_ascii=False)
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
        "markers": {k: text.count(v) for k, v in MARKS.items() if v in text},
    }
