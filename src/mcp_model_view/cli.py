"""The offline replay command never starts a client or a network listener."""

import argparse
import sys
from pathlib import Path

from .provenance import HOSTS
from .runner import CLIENTS, run


def main() -> None:
    parser = argparse.ArgumentParser(prog="mcp-model-view")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="replay bundled records offline")
    measure = sub.add_parser("run", help="measure an installed client on loopback")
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
    args = parser.parse_args()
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
            print(
                f"{row['client']} {row['version']}  "
                + "  ".join(f"{k}={c['value']}" for k, c in row["cells"].items())
            )
            print(args.out / row["client"] / (row["version"] + ".json"))
        else:
            from .matrix import data_path, demo

            print(demo(data_path()))
    except (ValueError, OSError, ModuleNotFoundError) as exc:
        print(f"mcp-model-view: {exc}", file=sys.stderr)
        raise SystemExit(2) from None


if __name__ == "__main__":
    main()
