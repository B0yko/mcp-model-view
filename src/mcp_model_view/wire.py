"""Encode a scripted model turn; no networking, clocks, randomness, or request logging."""

import json
from typing import Any

Obj = dict[str, Any]
Reply = tuple[str, bytes]
_TEXT = "Done."


def _json(value: Obj) -> bytes:
    return json.dumps(value, separators=(",", ":")).encode("ascii")


def _frame(value: Obj, *, named: bool = False) -> bytes:
    event = b"event: " + value["type"].encode("ascii") + b"\n" if named else b""
    return event + b"data: " + _json(value) + b"\n\n"


def _responses(model: str, stream: bool, tool: str | None, seq: int) -> Reply:
    part = {"type": "output_text", "text": _TEXT, "annotations": []}
    item: Obj
    if tool is not None:
        item = {
            "type": "function_call",
            "id": f"fc_{seq}",
            "call_id": f"call_{seq}",
            "name": tool,
            "arguments": "{}",
            "status": "completed",
        }
        if tool.startswith("mcp__view::"):
            item["namespace"], item["name"] = tool.split("::", 1)
    else:
        item = {
            "type": "message",
            "role": "assistant",
            "id": f"msg_{seq}",
            "content": [part],
            "status": "completed",
        }
    response = {
        "object": "response",
        "id": f"resp_{seq}",
        "model": model,
        "created_at": 0,
        "status": "completed",
        "output": [item],
        "error": None,
        "incomplete_details": None,
        "instructions": None,
        "metadata": {},
        "parallel_tool_calls": False,
        "temperature": 1.0,
        "top_p": 1.0,
        "tools": [],
        "tool_choice": "auto",
        "usage": {
            "input_tokens": 1,
            "output_tokens": 1,
            "total_tokens": 2,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }
    if not stream:
        return "application/json", _json(response)

    events: list[Obj] = []

    def emit(kind: str, **fields: Any) -> None:
        events.append({"type": f"response.{kind}", "sequence_number": len(events), **fields})

    pending = dict(response, status="in_progress", output=[], usage=None)
    emit("created", response=pending)
    emit("in_progress", response=pending)
    initial = dict(item, status="in_progress")
    if tool is not None:
        initial["arguments"] = ""
    else:
        initial["content"] = []
    emit("output_item.added", output_index=0, item=initial)
    ref = {"output_index": 0, "item_id": item["id"]}
    if tool is not None:
        emit("function_call_arguments.delta", **ref, delta="{}")
        emit("function_call_arguments.done", **ref, arguments="{}")
    else:
        ref["content_index"] = 0
        emit("content_part.added", **ref, part=dict(part, text=""))
        emit("output_text.delta", **ref, delta=_TEXT, logprobs=[])
        emit("output_text.done", **ref, text=_TEXT, logprobs=[])
        emit("content_part.done", **ref, part=part)
    emit("output_item.done", output_index=0, item=item)
    emit("completed", response=response)
    return "text/event-stream", b"".join(_frame(e, named=True) for e in events)


def _chat(model: str, stream: bool, tool: str | None, seq: int) -> Reply:
    base = {"object": "chat.completion", "id": f"chatcmpl-{seq}", "created": 0, "model": model}
    usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
    call = {"id": f"call_{seq}", "type": "function", "function": {"name": tool, "arguments": "{}"}}
    finish = "stop" if tool is None else "tool_calls"
    if not stream:
        message: Obj = {"role": "assistant", "content": _TEXT if tool is None else None}
        if tool is not None:
            message["tool_calls"] = [call]
        choice = {"index": 0, "message": message, "finish_reason": finish}
        return "application/json", _json(dict(base, choices=[choice], usage=usage))

    def chunk(delta: Obj, end: str | None = None) -> bytes:
        choice = {"index": 0, "delta": delta, "finish_reason": end}
        obj = dict(base, object="chat.completion.chunk", choices=[choice])
        if end:
            obj["usage"] = usage
        return _frame(obj)

    data = chunk({"role": "assistant"})
    if tool is None:
        data += chunk({"content": _TEXT})
    else:
        data += chunk(
            {"tool_calls": [dict(call, index=0, function={"name": tool, "arguments": ""})]}
        )
        data += chunk({"tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]})
    return "text/event-stream", data + chunk({}, finish) + b"data: [DONE]\n\n"


def _gemini(model: str, stream: bool, tool: str | None, seq: int) -> Reply:
    part: Obj = (
        {"text": _TEXT}
        if tool is None
        else {"functionCall": {"id": f"call_{seq}", "name": tool, "args": {}}}
    )
    candidate = {"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}
    obj = {
        "candidates": [candidate],
        "modelVersion": model,
        "responseId": f"mock{seq}",
        "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2},
    }
    # Gemini streams complete candidates as data-only SSE; EOF, not [DONE], ends it.
    return ("text/event-stream", _frame(obj)) if stream else ("application/json", _json(obj))


def _anthropic(model: str, stream: bool, tool: str | None, seq: int) -> Reply:
    block: Obj
    if tool is None:
        block = {"type": "text", "text": _TEXT}
        start = dict(block, text="")
        delta = {"type": "text_delta", "text": _TEXT}
        stop = "end_turn"
    else:
        block = {"type": "tool_use", "id": f"toolu_{seq}", "name": tool, "input": {}}
        start = block
        delta = {"type": "input_json_delta", "partial_json": "{}"}
        stop = "tool_use"
    message = {
        "id": f"msg_{seq}",
        "type": "message",
        "role": "assistant",
        "model": model,
        "stop_reason": stop,
        "stop_sequence": None,
        "content": [block],
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    if not stream:
        return "application/json", _json(message)
    events: list[Obj] = [
        {
            "type": "message_start",
            "message": dict(
                message, content=[], stop_reason=None, usage={"input_tokens": 1, "output_tokens": 0}
            ),
        },
        {"type": "content_block_start", "index": 0, "content_block": start},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop, "stop_sequence": None},
            "usage": {"output_tokens": 1},
        },
        {"type": "message_stop"},
    ]
    return "text/event-stream", b"".join(_frame(e, named=True) for e in events)


_ENCODERS = {"responses": _responses, "chat": _chat, "gemini": _gemini, "anthropic": _anthropic}


def reply(protocol: str, model: str, stream: bool, tool: str | None, seq: int) -> tuple[str, bytes]:
    """Return (Content-Type, body) for one no-argument tool call or final text turn.

    Pass the advertised tool name unchanged and a distinct sequence number per turn.
    Token counts are synthetic; they are not measurements of the client's prompt.
    """
    if protocol not in _ENCODERS:
        raise ValueError(f"unsupported model protocol: {protocol!r}")
    return _ENCODERS[protocol](model, stream, tool, seq)
