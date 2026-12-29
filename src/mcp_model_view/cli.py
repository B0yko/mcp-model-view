"""Replay is offline. Only the run command starts a client and a listener."""

import argparse
import json
import sys
import tomllib
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .provenance import HOSTS
from .runner import CLIENTS, run


def _version() -> str:
    try:
        return version("mcp-model-view")
    except PackageNotFoundError:
        # The README's PYTHONPATH invocation needs no installed distribution.
        project = Path(__file__).resolve().parents[2] / "pyproject.toml"
        return str(tomllib.loads(project.read_text())["project"]["version"])


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="mcp-model-view",
        description="Check which MCP tool results and paginated tools reach a provider request.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {_version()}")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="verify and replay the complete bundled snapshot offline")
    replay = sub.add_parser("replay", help="validate and replay a local capture directory offline")
    replay.add_argument("directory", type=Path, help="root passed to run --out")
    measure = sub.add_parser("run", help="measure an installed client on loopback")
    for command in (demo, replay, measure):
        command.add_argument("--json", action="store_true", help="print validated rows as JSON")
    measure.add_argument(
        "--client",
        choices=CLIENTS,
        required=True,
        help=f"library hosts ({', '.join(sorted(HOSTS))}) are separate from native CLI counts",
    )
    measure.add_argument("--bin", help="absolute path to an isolated client installation")
    measure.add_argument("--out", type=Path, default=Path("captures"))
    measure.add_argument("--timeout", type=int, default=90, help="per-invocation seconds")
    measure.add_argument("--expect-version", help="verify a different pin (manual drift run)")
    measure.add_argument("--released", help="UTC registry publication date for a different version")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            row = run(
                args.client,
                args.bin,
                args.out,
                args.timeout,
                args.expect_version,
                released=args.released,
            )
            rows = [row]
            if not args.json:
                print(
                    f"{row['client']} {row['version']}  "
                    + "  ".join(f"{k}={c['value']}" for k, c in row["cells"].items())
                )
                print(args.out / row["client"] / (row["version"] + ".json"))
        else:
            from .matrix import data_path, format_demo, pinned_rows, read_rows

            bundled = args.command == "demo"
            root = data_path() if bundled else args.directory
            rows = pinned_rows(root) if bundled else read_rows(root)
            if not args.json:
                print(format_demo(rows, root, "results/" if bundled else ""))
        if args.json:
            print(json.dumps({"schema": "mcp-model-view/v1", "rows": rows}, sort_keys=True))
    except (ValueError, OSError, ModuleNotFoundError) as exc:
        print(f"mcp-model-view: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
