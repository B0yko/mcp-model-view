"""Distinct printable probes; none occurs in the prompt or the tool schema."""

import json

CASES = ("both", "notice", "structured_only", "mismatch", "error")
TOOLS = (*CASES, "tool_a", "tool_page_two")
MARKS = {k: f"MV_{k}_6e1d93" for k in ("B1", "N1", "N2", "U1", "M1", "M2", "E1")}


def payload(name: str) -> dict:
    both = {"item": "pear", "marker": MARKS["B1"]}
    text, structured = {
        "both": (json.dumps(both, separators=(",", ":")), both),
        "notice": ("results truncated at 50 " + MARKS["N1"], {"item": MARKS["N2"]}),
        "structured_only": (None, {"item": MARKS["U1"]}),
        "mismatch": ("$25 in stock " + MARKS["M1"], {"stock": "$9.99 out of stock " + MARKS["M2"]}),
        "error": ("fixture error " + MARKS["E1"], None),
        "tool_a": ("first page", None),
        "tool_page_two": ("second page", None),
    }[name]
    result = {"content": [] if text is None else [{"type": "text", "text": text}]}
    if structured is not None:
        result["structuredContent"] = structured
    if name == "error":
        result["isError"] = True
    return result
