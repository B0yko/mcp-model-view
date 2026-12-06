"""Validate the finite capture format and rebuild the human and machine views."""

import csv
import io
import json
import re
from datetime import date
from pathlib import Path

from .cases import CASES, MARKS, TOOLS
from .runner import CLIENTS, COLUMNS, cell_state, values

LABELS = ("copies", "notice", "structured only", "page two", "empty cursor", "error", "mismatch")
HOSTS = {"mcp-python", "mcp-typescript", "openai-agents", "langchain"}


def data_path() -> Path:
    here = Path(__file__).resolve().parent
    return here / "data" if (here / "data").is_dir() else here.parents[1] / "results"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def load(path: Path) -> dict:
    def strict(pairs: list[tuple]) -> dict:
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    return json.loads(path.read_bytes(), object_pairs_hook=strict)


def identity(obj: dict) -> None:
    require(
        obj["client"] in CLIENTS
        and bool(re.fullmatch(r"\d+(?:\.\d+){2}(?:[-+][\w.-]+)?", obj["version"])),
        "invalid client identity",
    )
    require(date.fromisoformat(obj["date"]).isoformat() == obj["date"], "invalid date")


def validate_record(rec: dict) -> None:
    require(
        set(rec)
        == {
            "client",
            "version",
            "date",
            "request",
            "instructions",
            "offered",
            "tool_result_parts",
            "markers",
            "protocol",
            "after",
            "events",
            "mode",
            "platform",
        },
        "unexpected capture fields",
    )
    identity(rec)
    for key in ("request", "instructions"):
        d = rec[key]
        require(
            set(d) == {"bytes", "sha256"}
            and type(d["bytes"]) is int
            and d["bytes"] >= 0
            and bool(re.fullmatch(r"[a-f0-9]{64}", d["sha256"])),
            "invalid request fingerprint",
        )
    require(
        isinstance(rec["offered"], list)
        and isinstance(rec["markers"], dict)
        and set(rec["offered"]) <= set(TOOLS)
        and set(rec["markers"]) <= set(MARKS),
        "unknown fixture label",
    )
    require(all(type(n) is int and n > 0 for n in rec["markers"].values()), "invalid marker count")
    require(
        type(rec["tool_result_parts"]) is int and rec["tool_result_parts"] >= 0,
        "invalid result count",
    )
    require(
        isinstance(rec["events"], list)
        and set(rec["events"])
        <= {"list:first", "list:empty", "list:second", *("call:" + k for k in TOOLS)},
        "unknown MCP event",
    )
    require(
        rec["protocol"] in ("responses", "chat", "anthropic", "gemini")
        and rec["mode"] in ("normal", "empty")
        and rec["platform"] in ("Darwin", "Linux"),
        "unknown capture mode",
    )
    require(
        rec["after"] is None or rec["after"] in CASES and "call:" + rec["after"] in rec["events"],
        "no matching MCP call",
    )


def read_rows(root: Path) -> list[dict]:
    rows = []
    referenced = set()
    for path in sorted(root.glob("*/*.json")):
        row = load(path)
        identity(row)
        require(
            set(row) == {"client", "version", "date", "source", "cells"}
            and row["source"] == "loopback provider request",
            "unknown row fields",
        )
        require(
            set(row["cells"]) == set(COLUMNS)
            and path == root / row["client"] / (row["version"] + ".json"),
            "incomplete or mislabelled row",
        )
        for col, cell in row["cells"].items():
            require(
                set(cell) == {"source", "date", "version", "state", "value"}
                and cell["state"] in ("absent", "present", "mixed", "unknown"),
                "invalid cell",
            )
            folder = f"{row['client']}/{row['version']}/"
            ref = cell["source"]
            require(
                ref.startswith(folder)
                and bool(re.fullmatch(r"(normal|empty)-\d{2}\.json", ref[len(folder) :])),
                "invalid capture id",
            )
            rec = load(root / ref)
            validate_record(rec)
            require(
                all(row[k] == rec[k] for k in ("client", "version", "date"))
                and cell["date"] == row["date"]
                and cell["version"] == row["version"],
                "identity mismatch",
            )
            mode = "empty" if col == "empty_cursor" else "normal"
            require(
                rec["mode"] == mode and ref[len(folder) :].startswith(mode + "-"),
                "wrong capture mode",
            )
            if col in ("page_two", "empty_cursor"):
                require(
                    ref == folder + mode + "-01.json" and rec["after"] is None,
                    "expected first request",
                )
            else:
                require(rec["tool_result_parts"] > 0, "missing result envelope")
            case = {"page_two": "normal", "empty_cursor": "empty"}.get(col, rec["after"])
            require(
                case is not None
                and (rec["after"] is not None or case == rec["mode"])
                and values(case, rec).get(col) == cell["value"],
                "cell disagrees with capture",
            )
            require(
                cell["state"] == cell_state(col, cell["value"]), "cell state disagrees with value"
            )
            referenced.add(root / ref)
        rows.append(row)
    require(bool(rows), "no capture rows found")
    require(referenced == set(root.glob("*/*/*.json")), "orphan capture")
    return rows


def demo(root: Path) -> str:
    rows = read_rows(root)
    lines = [
        "MCP model view | captured " + ", ".join(sorted({r["date"] for r in rows})),
        "client@version | " + " | ".join(LABELS),
    ]
    for r in rows:
        name = r["client"] + (" (host)" if r["client"] in HOSTS else "")
        lines.append(
            f"{name}@{r['version']} | " + " | ".join(r["cells"][k]["value"] for k in COLUMNS)
        )
    row = next(
        (r for r in rows if r["client"] not in HOSTS and r["cells"]["copies"]["value"] == "2"),
        rows[0],
    )
    ref = row["cells"]["copies"]["source"]
    rec = load(root / ref)
    lines.append(
        f"{row['client']} both: "
        + ", ".join(f"{k}={rec['markers'].get(k, 0)}" for k in ("T1", "S1"))
        + f" ({ref})"
    )
    return "\n".join(lines)


def table(rows: list[dict], prefix: str) -> str:
    lines = [
        "As of " + max(r["date"] for r in rows) + ". Each linked value is a captured request.",
        "",
        "| Client and version | " + " | ".join(LABELS) + " |",
        "|---" * (1 + len(COLUMNS)) + "|",
    ]
    for r in rows:
        cells = r["cells"]
        fields = [f"[{cells[k]['value']}]({prefix}{cells[k]['source']})" for k in COLUMNS]
        label = f"{r['client']} {r['version']}" + (
            " (scripted host)" if r["client"] in HOSTS else ""
        )
        lines.append("| " + " | ".join([label, *fields]) + " |")
    return "\n".join(lines)


def render(project: Path) -> None:
    root = project / "results"
    rows = read_rows(root)
    readme = project / "README.md"
    text = readme.read_text()
    for tag, content in (
        ("DEMO", "```text\n" + demo(root) + "\n```"),
        ("MATRIX", table(rows, "results/")),
    ):
        start, end = f"<!-- {tag} -->", f"<!-- /{tag} -->"
        head, rest = text.split(start)
        _, tail = rest.split(end)
        text = f"{head}{start}\n{content}\n{end}{tail}"
    readme.write_text(text)
    (project / "docs/matrix.md").write_text(
        "# MCP model view\n\n"
        + table(rows, "../results/")
        + "\n\n[Read the fixtures and limitations](method.md).\n"
    )
    (root / "matrix.csv").write_text(csv_output(rows))


def csv_output(rows: list[dict]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["client", "version", "date", *[i for k in COLUMNS for i in (k, k + "_capture")]]
    )
    for r in rows:
        writer.writerow(
            [
                r["client"],
                r["version"],
                r["date"],
                *[r["cells"][k][v] for k in COLUMNS for v in ("value", "source")],
            ]
        )
    return out.getvalue()


if __name__ == "__main__":
    render(Path.cwd())
