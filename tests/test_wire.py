"""Decode replies as clients would: SSE framing first, then the provider's lifecycle."""

import json

import pytest

from mcp_model_view.wire import reply

MODEL = "local-fixture-model"
TOOL = "mcp__fixture__tool_a"


def unpack(protocol, tool):
    mime, body = reply(protocol, MODEL, False, tool, 7)
    assert mime == "application/json"
    obj = json.loads(body)
    mime, stream = reply(protocol, MODEL, True, tool, 7)
    assert mime == "text/event-stream"
    frames = stream.decode("utf-8").split("\n\n")
    assert frames.pop() == "", "last event must have a terminating blank line"
    if protocol == "chat":
        assert frames.pop() == "data: [DONE]"
    events = []
    for frame in frames:
        lines = frame.splitlines()
        assert lines[-1].startswith("data: ")
        event = json.loads(lines[-1][6:])
        expected = ["event: " + event["type"]] if protocol in {"responses", "anthropic"} else []
        assert lines[:-1] == expected
        events.append(event)
    return obj, events


@pytest.mark.parametrize("tool", [TOOL, None])
def test_responses_lifecycle(tool):
    obj, events = unpack("responses", tool)
    assert obj["object"] == "response" and obj["id"].startswith("resp_") and obj["model"] == MODEL
    assert [e["sequence_number"] for e in events] == list(range(len(events)))
    inner = (
        ["function_call_arguments.delta", "function_call_arguments.done"]
        if tool
        else ["content_part.added", "output_text.delta", "output_text.done", "content_part.done"]
    )
    assert [e["type"].removeprefix("response.") for e in events] == [
        "created",
        "in_progress",
        "output_item.added",
        *inner,
        "output_item.done",
        "completed",
    ]
    assert events[0]["response"]["id"] == obj["id"]
    assert (
        events[0]["response"]["output"] == [] and events[0]["response"]["status"] == "in_progress"
    )
    assert events[-1]["response"] == obj and obj["status"] == "completed"
    (item,) = obj["output"]
    assert events[2]["item"]["id"] == item["id"] and events[2]["item"]["status"] == "in_progress"
    assert events[-2]["item"] == item and item["status"] == "completed"
    assert all(e["item_id"] == item["id"] and e["output_index"] == 0 for e in events[3:-2])
    if tool:
        assert item["type"] == "function_call" and item["name"] == tool
        assert item["id"].startswith("fc_") and item["call_id"].startswith("call_")
        assert json.loads(events[2]["item"]["arguments"] + events[3]["delta"]) == {}
        assert events[4]["arguments"] == item["arguments"] == "{}"
    else:
        assert (
            item["type"] == "message"
            and item["role"] == "assistant"
            and item["id"].startswith("msg_")
        )
        (part,) = item["content"]
        assert part["type"] == "output_text" and events[3]["part"]["text"] == ""
        assert events[4]["delta"] == events[5]["text"] == part["text"] and part["text"]
        assert events[6]["part"] == part


@pytest.mark.parametrize("tool", [TOOL, None])
def test_chat_stream_reassembles_choice(tool):
    obj, chunks = unpack("chat", tool)
    assert obj["object"] == "chat.completion" and obj["id"].startswith("chatcmpl-")
    assert all(c["object"] == "chat.completion.chunk" and c["id"] == obj["id"] for c in chunks)
    assert all(c["model"] == obj["model"] == MODEL for c in chunks)
    (choice,) = obj["choices"]
    choices = [c["choices"][0] for c in chunks]
    assert all(c["finish_reason"] is None for c in choices[:-1])
    assert all(c["index"] == choice["index"] == 0 for c in choices)
    assert (
        choices[-1]["finish_reason"]
        == choice["finish_reason"]
        == ("tool_calls" if tool else "stop")
    )
    deltas = [c["delta"] for c in choices]
    assert deltas[0]["role"] == choice["message"]["role"] == "assistant"
    if tool:
        (call,) = choice["message"]["tool_calls"]
        parts = [p for d in deltas for p in d.get("tool_calls", [])]
        assert parts[0]["type"] == call["type"] == "function"
        assert parts[0]["id"] == call["id"] and call["id"].startswith("call_")
        assert parts[0]["function"]["name"] == call["function"]["name"] == tool
        assert {p["index"] for p in parts} == {0}
        assert (
            json.loads("".join(p["function"]["arguments"] for p in parts))
            == json.loads(call["function"]["arguments"])
            == {}
        )
    else:
        assert "".join(d.get("content", "") for d in deltas) == choice["message"]["content"]
        assert choice["message"]["content"] and "tool_calls" not in choice["message"]


@pytest.mark.parametrize("tool", [TOOL, None])
def test_gemini_complete_candidate(tool):
    obj, events = unpack("gemini", tool)
    assert events == [obj] and obj["modelVersion"] == MODEL
    (candidate,) = obj["candidates"]
    assert candidate["finishReason"] == "STOP" and candidate["content"]["role"] == "model"
    (part,) = candidate["content"]["parts"]
    if tool:
        call = part["functionCall"]
        assert call["name"] == tool and call["args"] == {} and call["id"]
    else:
        assert part["text"] and "functionCall" not in part


@pytest.mark.parametrize("tool", [TOOL, None])
def test_anthropic_content_block_lifecycle(tool):
    obj, events = unpack("anthropic", tool)
    assert [e["type"] for e in events] == [
        "message_start",
        "content_block_start",
        "content_block_delta",
        "content_block_stop",
        "message_delta",
        "message_stop",
    ]
    assert obj["role"] == "assistant" and obj["type"] == "message" and obj["id"].startswith("msg_")
    start = events[0]["message"]
    assert start["id"] == obj["id"] and start["model"] == obj["model"] == MODEL
    assert start["content"] == [] and start["stop_reason"] is None
    assert all(e["index"] == 0 for e in events[1:4])
    assert (
        events[4]["delta"]["stop_reason"]
        == obj["stop_reason"]
        == ("tool_use" if tool else "end_turn")
    )
    assert events[4]["usage"]["output_tokens"] == obj["usage"]["output_tokens"]
    initial = events[1]["content_block"]
    delta = events[2]["delta"]
    (block,) = obj["content"]
    if tool:
        assert initial["id"] == block["id"] and block["id"].startswith("toolu_")
        assert initial["name"] == block["name"] == tool and block["type"] == "tool_use"
        assert (
            delta["type"] == "input_json_delta"
            and json.loads(delta["partial_json"]) == block["input"] == {}
        )
    else:
        assert block["type"] == "text" and delta["type"] == "text_delta"
        assert initial["text"] + delta["text"] == block["text"] and block["text"]


@pytest.mark.parametrize("protocol", ["responses", "chat", "gemini", "anthropic"])
def test_deterministic_with_per_turn_ids(protocol):
    first = reply(protocol, MODEL, True, TOOL, 7)
    assert first == reply(protocol, MODEL, True, TOOL, 7)
    assert first != reply(protocol, MODEL, True, TOOL, 8)


def test_responses_view_namespace_survives_sse():
    from mcp_model_view.filter import offered

    group = {
        "type": "namespace",
        "name": "mcp__view",
        "tools": [{"name": "both", "type": "function"}],
    }
    tools = offered({"tools": [dict(group, name="other"), group]})
    obj, events = unpack("responses", tools["both"])
    for item in (obj["output"][0], events[2]["item"], events[-2]["item"]):
        assert (item["namespace"], item["name"]) == ("mcp__view", "both")
    with pytest.raises(ValueError, match="ambiguous"):
        offered({"tools": [group, group]})


def test_unknown_protocol_is_not_silently_served_as_chat():
    with pytest.raises(ValueError, match="unsupported model protocol"):
        reply("unknown", MODEL, False, None, 1)
