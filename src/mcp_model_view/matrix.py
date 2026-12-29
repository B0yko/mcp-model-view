"""Validate the finite capture format and rebuild the human and machine views."""

import csv
import io
import json
import re
import tomllib
from datetime import date
from pathlib import Path

from .cases import CASES, MARKS, TOOLS
from .provenance import APIS, HOSTS, check_deps, dependency_pins, release, release_date
from .runner import CLIENTS, COLUMNS, cell_state, validate_phase, values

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

    # Redacted captures contain only the finite fixture vocabulary. Do not
    # read a raw transcript of arbitrary size into memory by mistake.
    require(path.is_file() and not path.is_symlink(), "expected a regular capture file")
    with path.open("rb") as stream:
        raw = stream.read(1_048_577)
    require(len(raw) <= 1_048_576, "capture exceeds 1 MiB")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=strict)
    except RecursionError:
        raise ValueError("capture nesting too deep") from None
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def identity(obj: dict) -> None:
    require(
        isinstance(obj["client"], str)
        and obj["client"] in CLIENTS
        and isinstance(obj["version"], str)
        and bool(re.fullmatch(r"\d+(?:\.\d+){2}(?:[-+][\w.-]+)?", obj["version"])),
        "invalid client identity",
    )
    require(
        isinstance(obj["date"], str) and date.fromisoformat(obj["date"]).isoformat() == obj["date"],
        "invalid date",
    )
    require(
        isinstance(obj["released"], str)
        and obj["released"] <= obj["date"]
        and release_date(obj["client"], obj["version"], obj["released"]) == obj["released"],
        "invalid publication date",
    )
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
            isinstance(d, dict)
            and set(d) == {"bytes", "sha256"}
            and isinstance(d["sha256"], str)
            and type(d["bytes"]) is int
            and d["bytes"] >= 0
            and bool(re.fullmatch(r"[a-f0-9]{64}", d["sha256"])),
            "invalid request fingerprint",
        )
    require(
        isinstance(rec["offered"], list)
        and isinstance(rec["markers"], dict)
        and all(tool in TOOLS for tool in rec["offered"])
        and rec["offered"] == sorted(set(rec["offered"]))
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
        isinstance(rec["protocol"], str) and APIS.get(rec["protocol"]) == rec["provider_api"],
        "provider API disagrees with wire format",
    )
    require(
        type(rec["tool_result_parts"]) is int and rec["tool_result_parts"] >= 0,
        "invalid result count",
    )
    require(
        isinstance(rec["events"], list)
        and all(isinstance(e, str) for e in rec["events"])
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
        rec["after"] is None
        or isinstance(rec["after"], str)
        and rec["after"] in CASES
        and "call:" + rec["after"] in rec["events"],
        "no matching MCP call",
    )


def read_rows(root: Path) -> list[dict]:
    rows = []
    referenced = set()
    for path in sorted(root.glob("*/*.json")):
        require(not path.parent.is_symlink(), "linked client directory")
        row = load(path)
        require(
            set(row) == {"client", "version", "date", "source", "cells", *META}
            and row["source"] == "loopback provider request",
            "unknown row fields",
        )
        identity(row)
        require(
            isinstance(row["cells"], dict)
            and set(row["cells"]) == set(COLUMNS)
            and path == root / row["client"] / (row["version"] + ".json"),
            "incomplete or mislabelled row",
        )
        phases: dict[str, dict[str, dict]] = {"normal": {}, "empty": {}}
        platforms = set()
        folder = f"{row['client']}/{row['version']}/"
        for col, cell in row["cells"].items():
            require(
                isinstance(cell, dict)
                and set(cell) == {"source", "date", "version", "state", "value"}
                and isinstance(cell["value"], str)
                and isinstance(cell["source"], str)
                and cell["state"] in ("absent", "present", "mixed", "unknown"),
                "invalid cell",
            )
            ref = cell["source"]
            require(
                ref.startswith(folder)
                and bool(re.fullmatch(r"(normal|empty)-\d{2}\.json", ref[len(folder) :])),
                "invalid capture id",
            )
            require(not (root / ref).parent.is_symlink(), "linked capture directory")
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
            phases[mode][ref] = rec
            platforms.add(rec["platform"])
        require(len(platforms) == 1, "capture platform changed between requests")
        for mode, turns in phases.items():
            ordered = sorted(turns)
            require(
                ordered == [f"{folder}{mode}-{i + 1:02d}.json" for i in range(len(turns))],
                "nonconsecutive capture IDs",
            )
            validate_phase(row["client"], mode, [turns[ref] for ref in ordered])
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


def findings(rows: list[dict], prefix: str, root: Path | None = None) -> str:
    """Describe native CLI captures only; an SDK bridge is not a standalone client."""
    native = [r for r in rows if r["client"] not in HOSTS]
    require(
        bool(native) and len({r["client"] for r in native}) == len(native),
        "findings require one row per native CLI",
    )
    dates = sorted({r["date"] for r in native})
    period = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"

    def missing(col: str) -> list[dict]:
        require(
            all(r["cells"][col]["value"] in ("yes", "no") for r in native),
            f"cannot count incomplete {col} observations",
        )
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
    notice = (
        f"In the {period} captures, {n - len(dropped)} of {n} CLIs forwarded the warning marker "
        "from `content` when the tool also returned `structuredContent`."
    )
    if dropped:
        notice += (
            f" {names(dropped, 'notice')} sent the structured marker without the warning marker."
        )
    # Both markers must occur in this same result, not in two separate test cases.
    root = root or data_path()
    joint = sum(
        {"N1", "N2"} <= set(load(root / row["cells"]["notice"]["source"])["markers"])
        for row in native
    )
    notice += f" {joint} of {n} CLIs forwarded both markers in that result."
    absent = missing("page_two")
    pages = (
        f"When `tools/list` returned a nonempty `nextCursor`, {n - len(absent)} of {n} CLIs offered "
        "the page-two tool in the first request with fixture tools"
    )
    also_paged = [r for r in dropped if r["cells"]["page_two"]["value"] == "yes"]
    if 0 < len(also_paged) < n - len(absent):
        pages += f", including {names(also_paged, 'page_two')}"
    if absent and len(absent) != n:
        pages += f"; {names(absent, 'page_two')} did not"
    errors = n - len(missing("error"))
    return (
        f"{notice}\n\n{pages}. "
        f"{errors} of {n} CLIs sent the error marker when the tool returned `isError: true`."
    )


def highlight(rows: list[dict], root: Path, prefix: str = "results/") -> str:
    for r in rows:
        cell = r["cells"]["copies"]
        if (
            r["client"] not in HOSTS
            and sum(load(root / cell["source"])["copy_shapes"].values()) > 1
        ):
            return f"{r['client']}@{r['version']} identical fallback: {cell['value']} ({prefix}{cell['source']})"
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
                return f"{r['client']}@{r['version']} = {c['value']} ({prefix}{c['source']})"

            return f"{col} contrast: {cite(a)}; {cite(b)}"
    return "No difference across these captured rows."


def pinned_rows(root: Path) -> list[dict]:
    """The shipped dataset is complete; historical and local captures may be subsets."""
    rows = read_rows(root)
    require(
        {(r["client"], r["version"]) for r in rows} == {(k, release(k)[0]) for k in CLIENTS},
        "expected exactly the current pinned rows",
    )
    # The constraints are the union of both bridge environments, not the
    # dependencies of either host in isolation. Keep conflicting versions visible.
    pins = dependency_pins()
    observed = {(k, v) for row in rows for k, v in row["deps"].items() if k in pins}
    require(observed == pins.items(), "library environments disagree with pinned constraints")
    return rows


def demo(root: Path) -> str:
    return format_demo(pinned_rows(root), root)


def format_demo(rows: list[dict], root: Path, prefix: str = "results/") -> str:
    lines = [
        "MCP model view | captured " + ", ".join(sorted({r["date"] for r in rows})),
        "client@version | " + " | ".join(LABELS),
    ]
    for r in rows:
        name = f"{r['client']}@{r['version']}" + (
            " (MCP SDK v1 path)" if r["client"] in HOSTS else ""
        )
        lines.append(f"{name} | " + " | ".join(r["cells"][k]["value"] for k in COLUMNS))
    lines.append(highlight(rows, root, prefix))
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
    rows = pinned_rows(root)
    readme = project / "README.md"
    text = readme.read_text()
    python = tomllib.loads((project / "pyproject.toml").read_text())["project"]["requires-python"]
    for tag, content in (
        ("FINDINGS", findings(rows, "results/", root)),
        ("REPLAY", f"From the checkout with Python `{python}`, no dependencies or login required:"),
        ("DEMO", "```text\n" + format_demo(rows, root) + "\n```"),
        ("MATRIX", table(rows, "results/")),
    ):
        start, end = f"<!-- {tag} -->", f"<!-- /{tag} -->"
        head, rest = text.split(start)
        _, tail = rest.split(end)
        text = f"{head}{start}\n{content}\n{end}{tail}"
    readme.write_text(text)
    (project / "docs/matrix.md").write_text(
        "# MCP model view\n\n## Findings\n\n<!-- FINDINGS -->\n"
        + findings(rows, "../results/", root)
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
