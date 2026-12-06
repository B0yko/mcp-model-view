"""Validate the finite capture format and rebuild the human and machine views."""

import csv
import io
import json
import re
from datetime import date
from pathlib import Path

from .cases import CASES, MARKS, TOOLS
from .provenance import APIS, HOSTS, check_deps, release, release_date
from .runner import CLIENTS, COLUMNS, cell_state, values

LABELS = ("copies", "notice", "structured only", "page two", "empty cursor", "error", "mismatch")
META = {"released", "node", "deps", "provider_api"}
FOOTNOTES = {
    "claude-code": ("1", "Bare mode, tool search disabled."),
    "pi": ("2", "Direct MCP exposure rather than codemode."),
    "qwen": ("3", "Tools always loaded rather than deferred discovery."),
}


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
    require(
        isinstance(obj["released"], str) and obj["released"] <= obj["date"],
        "invalid publication date",
    )
    release_date(obj["client"], obj["version"], obj["released"])
    check_deps(obj["client"], obj["deps"])
    require(obj["provider_api"] in APIS.values(), "invalid provider API")
    if obj["client"] in HOSTS:
        package = "langchain-mcp-adapters" if obj["client"] == "langchain" else "openai-agents"
        require(
            obj["deps"].get(package) == obj["version"]
            and obj["node"] is None
            and obj["provider_api"] == APIS["chat"],
            "invalid library environment",
        )
    else:
        require(
            isinstance(obj["node"], str) and bool(re.fullmatch(r"v\d+\.\d+\.\d+", obj["node"])),
            "invalid Node version",
        )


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
            "copy_shapes",
            *META,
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
    shapes = rec["copy_shapes"]
    require(
        isinstance(shapes, dict)
        and set(shapes) == {"text", "structured"}
        and all(type(n) is int and n >= 0 for n in shapes.values())
        and sum(shapes.values()) == rec["markers"].get("B1", 0),
        "invalid copy-shape evidence",
    )
    require(
        APIS.get(rec["protocol"]) == rec["provider_api"], "provider API disagrees with wire format"
    )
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
            set(row) == {"client", "version", "date", "source", "cells", *META}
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
                all(row[k] == rec[k] for k in ("client", "version", "date", *META))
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


NATIVE_NAMES = {
    "claude-code": "Claude Code",
    "codex": "Codex",
    "gemini": "Gemini CLI",
    "opencode": "OpenCode",
    "pi": "Pi",
    "qwen": "Qwen Code",
}


def findings(rows: list[dict], prefix: str) -> str:
    """Describe native CLI captures only; an SDK bridge is not a standalone client."""
    native = [r for r in rows if r["client"] not in HOSTS]
    dates = sorted({r["date"] for r in native})
    period = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"

    def missing(col: str) -> list[dict]:
        return [r for r in native if r["cells"][col]["value"] == "no"]

    def names(group: list[dict], col: str) -> str:
        links = [
            f"[{NATIVE_NAMES[r['client']]} {r['version']}]({prefix}{r['cells'][col]['source']})"
            for r in group
        ]
        if len(links) <= 2:
            return " and ".join(links)
        return ", ".join(links[:-1]) + ", and " + links[-1]

    dropped = missing("notice")
    n = len(native)
    if dropped:
        notice = f"{names(dropped, 'notice')} dropped the `content` text block's notice but sent the value from `structuredContent`"
        if len(dropped) < n:
            notice += f"; {n - len(dropped)} of {n} CLIs kept the notice"
    else:
        notice = f"all {n} CLIs kept the `content` text block's notice when the tool also returned `structuredContent`"
    absent = missing("page_two")
    pages = f"When `tools/list` returned a nonempty `nextCursor`, {n - len(absent)} of {n} CLIs offered the page-two tool to the model"
    also_paged = [r for r in dropped if r["cells"]["page_two"]["value"] == "yes"]
    if 0 < len(also_paged) < n - len(absent):
        pages += f", including {names(also_paged, 'page_two')}"
    if absent and len(absent) != n:
        pages += f"; {names(absent, 'page_two')} did not"
    errors = n - len(missing("error"))
    return f"In the {period} captures, {notice}. {pages}. The error message reached the model in {errors} of {n} CLIs when the tool returned `isError: true`."


def highlight(rows: list[dict], root: Path) -> str:
    for r in rows:
        cell = r["cells"]["copies"]
        if (
            r["client"] not in HOSTS
            and sum(load(root / cell["source"])["copy_shapes"].values()) > 1
        ):
            return f"{r['client']}@{r['version']} identical fallback: {cell['value']} (results/{cell['source']})"
    # Prefer a real contrast over spotlighting a uniform copies column.
    for col in (
        "notice",
        "page_two",
        "mismatch",
        "structured_only",
        "empty_cursor",
        "error",
        "copies",
    ):
        a = rows[0]
        b = next((r for r in rows if r["cells"][col]["value"] != a["cells"][col]["value"]), None)
        if b is not None:

            def cite(r: dict) -> str:
                c = r["cells"][col]
                return f"{r['client']}@{r['version']} = {c['value']} (results/{c['source']})"

            return f"{col} contrast: {cite(a)}; {cite(b)}"
    return "No difference across these captured rows."


def demo(root: Path) -> str:
    rows = read_rows(root)
    lines = [
        "MCP model view | captured " + ", ".join(sorted({r["date"] for r in rows})),
        "client@version | " + " | ".join(LABELS),
    ]
    for r in rows:
        name = f"{r['client']}@{r['version']}" + (
            " (MCP SDK v1 path)" if r["client"] in HOSTS else ""
        )
        lines.append(f"{name} | " + " | ".join(r["cells"][k]["value"] for k in COLUMNS))
    lines.append(highlight(rows, root))
    return "\n".join(lines)


def table(rows: list[dict], prefix: str) -> str:
    lines = [
        "As of " + max(r["date"] for r in rows) + ". Each linked value is a captured request.",
        "",
        "| Client and version | Released (UTC) | " + " | ".join(LABELS) + " |",
        "|---" * (2 + len(COLUMNS)) + "|",
    ]
    for r in rows:
        cells = r["cells"]
        fields = [f"[{cells[k]['value']}]({prefix}{cells[k]['source']})" for k in COLUMNS]
        label = f"{r['client']} {r['version']}" + (
            " (MCP SDK v1 path)" if r["client"] in HOSTS else ""
        )
        if r["client"] in FOOTNOTES:
            mark = FOOTNOTES[r["client"]][0]
            slug = r["client"].replace("-", "_")
            target = (
                "../" if prefix.startswith("../") else ""
            ) + f"src/mcp_model_view/adapters/{slug}.py"
            label += f" [{mark.translate(str.maketrans('123', '¹²³'))}]({target})"
        released = f"[{r['released']}]({release(r['client'])[2]})"
        lines.append("| " + " | ".join([label, released, *fields]) + " |")
    lines.extend(["", *[f"{mark}. {name}: {detail}" for name, (mark, detail) in FOOTNOTES.items()]])
    return "\n".join(lines)


def render(project: Path) -> None:
    root = project / "results"
    rows = read_rows(root)
    require(
        {(r["client"], r["version"]) for r in rows} == {(k, release(k)[0]) for k in CLIENTS},
        "missing current pinned row",
    )
    readme = project / "README.md"
    text = readme.read_text()
    for tag, content in (
        ("FINDINGS", findings(rows, "results/")),
        ("DEMO", "```text\n" + demo(root) + "\n```"),
        ("MATRIX", table(rows, "results/")),
    ):
        start, end = f"<!-- {tag} -->", f"<!-- /{tag} -->"
        head, rest = text.split(start)
        _, tail = rest.split(end)
        text = f"{head}{start}\n{content}\n{end}{tail}"
    readme.write_text(text)
    (project / "docs/matrix.md").write_text(
        "# MCP model view\n\n## Findings\n\n<!-- FINDINGS -->\n"
        + findings(rows, "../results/")
        + "\n<!-- /FINDINGS -->\n\n## Captured model view\n\n"
        + table(rows, "../results/")
        + "\n\n[Read the fixtures and limitations](method.md).\n"
    )
    (root / "matrix.csv").write_text(csv_output(rows))


def csv_output(rows: list[dict]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        [
            "client",
            "version",
            "released",
            "date",
            "path",
            "provider_api",
            "node",
            *[i for k in COLUMNS for i in (k, k + "_capture")],
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r["client"],
                r["version"],
                r["released"],
                r["date"],
                "MCP SDK v1 path" if r["client"] in HOSTS else "native CLI",
                r["provider_api"],
                r["node"],
                *[r["cells"][k][v] for k in COLUMNS for v in ("value", "source")],
            ]
        )
    return out.getvalue()


if __name__ == "__main__":
    render(Path.cwd())
