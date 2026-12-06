"""Install before isolation; capture inside a loopback-only namespace under a non-root uid."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from mcp_model_view.matrix import HOSTS, read_rows
from mcp_model_view.runner import CLIENTS, COLUMNS, adapter, run

NATIVE = [c for c in CLIENTS if c not in HOSTS and c != "claude-code"]


def install(root: Path, latest: bool) -> None:
    root.mkdir(exist_ok=True, parents=True)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "npm_config_cache": os.environ.get("MODEL_VIEW_NPM_CACHE", str(root / "npm-cache")),
        "CI": "1",
    }
    pins = {}
    for name in NATIVE:
        a = adapter(name)
        pin = (
            subprocess.check_output(
                ["npm", "view", a.PACKAGE, "version"], env=env, text=True
            ).strip()
            if latest
            else a.VERSION
        )
        dest = root / name
        cmd = ["npm", "install", "--no-audit", "--no-fund", "--prefix", str(dest), "-g"]
        if name in ("gemini", "qwen"):
            cmd += ["--omit=optional", "--ignore-scripts"]
        subprocess.run([*cmd, f"{a.PACKAGE}@{pin}"], check=True, env=env)
        pins[name] = [pin, str(dest / "bin" / a.BIN)]
    if not latest:
        ts = root / "ts"
        shutil.copytree("hosts/typescript", ts, ignore=shutil.ignore_patterns("node_modules"))
        subprocess.run(
            ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
            cwd=ts,
            env=env,
            check=True,
        )
        pins["mcp-typescript"] = [adapter("mcp-typescript").VERSION, str(ts / "host.mjs")]
        py = root / "sdk-env"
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
                "./hosts/python[langchain,agents]",
            ],
            check=True,
        )
        for name in ("mcp-python", "openai-agents", "langchain"):
            a = adapter(name)
            pins[name] = [a.VERSION, str(py / "bin" / a.BIN)]
    (root / "manifest.json").write_text(json.dumps(pins))


def measure(root: Path, latest: bool) -> None:
    out = root / "records"
    pins = json.loads((root / "manifest.json").read_text())
    baseline = {(r["client"], r["version"]): r for r in read_rows(Path("results"))}
    problems = []
    for name, (pin, path) in pins.items():
        try:
            row = run(name, path, out, 100, pin)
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
