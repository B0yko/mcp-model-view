"""Install before isolation; capture inside a loopback-only namespace under a non-root uid."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from install_client import install as install_native

from mcp_model_view.matrix import read_rows
from mcp_model_view.provenance import release
from mcp_model_view.runner import CLIENTS, COLUMNS, adapter, run

EXTRAS = {"langchain": "langchain", "openai-agents": "agents"}
NATIVE = [c for c in CLIENTS if c not in EXTRAS and c != "claude-code"]


def published(name: str, pin: str) -> str:
    version, day, registry = release(name)
    if pin == version:
        return day
    # Manual drift runs resolve this before the network namespace is closed.
    with urlopen(registry, timeout=30) as resp:
        stamp = json.load(resp)["time"][pin]
    return datetime.fromisoformat(stamp).astimezone(timezone.utc).date().isoformat()


def install(root: Path, latest: bool) -> None:
    root.mkdir(exist_ok=True, parents=True)
    pins = {}
    for name in NATIVE:
        pin, path = install_native(name, root / name, latest)
        pins[name] = (pin, path, published(name, pin))
    for name, extra in () if latest else EXTRAS.items():
        py = root / name
        subprocess.run(["uv", "venv", "--python", sys.executable, str(py)], check=True)
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--python",
                str(py / "bin/python"),
                "-c",
                "hosts/python/constraints.txt",
                f"./hosts/python[{extra}]",
            ],
            check=True,
        )
        a = adapter(name)
        pins[name] = (a.VERSION, str(py / "bin" / a.BIN), published(name, a.VERSION))
    (root / "manifest.json").write_text(json.dumps(pins))


def measure(root: Path, latest: bool) -> None:
    out = root / "records"
    pins = json.loads((root / "manifest.json").read_text())
    expected = set(NATIVE) if latest else set(NATIVE) | set(EXTRAS)
    if not isinstance(pins, dict) or set(pins) != expected:
        raise SystemExit("manifest does not match the requested client set")
    baseline = {(r["client"], r["version"]): r for r in read_rows(Path("results"))}
    problems = []
    for name, (pin, path, released) in pins.items():
        try:
            row = run(name, path, out, 100, pin, released=released)
            if not latest:
                before = baseline[name, pin]
                for col in COLUMNS:
                    if row["cells"][col]["value"] != before["cells"][col]["value"]:
                        problems.append(
                            f"{name} {pin}: {col} changed to {row['cells'][col]['value']}"
                        )
            print(f"captured {name} {pin}", flush=True)
        except (ValueError, KeyError) as exc:
            problems.append(f"{name}: {exc}")
            print(problems[-1], flush=True)
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("install", "measure"))
    parser.add_argument("root", type=Path)
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    (install if args.stage == "install" else measure)(args.root.resolve(), args.latest)
