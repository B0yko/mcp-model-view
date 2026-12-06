"""Install one pinned npm CLI under an empty scratch prefix, never in the user profile."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from mcp_model_view.runner import adapter


def install(name: str, dest: Path, latest: bool = False) -> tuple[str, str]:
    a = adapter(name)
    dest = dest.resolve()
    dest.mkdir(exist_ok=True, parents=True)
    if list(dest.iterdir()):
        raise ValueError("installation prefix must be empty")
    # Use cwd, not only --prefix: npm can otherwise interpret the checkout as a local package.
    loc = Path(__file__).resolve().parents[1] / "clients" / name
    shutil.copy(loc / "package.json", dest)
    shutil.copy(loc / "package-lock.json", dest)
    with tempfile.TemporaryDirectory(prefix="model-view-npm-") as home:
        env = {
            "PATH": os.environ["PATH"],
            "HOME": home,
            "CI": "1",
            "npm_config_cache": os.environ.get("MODEL_VIEW_NPM_CACHE", str(Path(home) / "cache")),
        }
        pin = (
            subprocess.check_output(
                ["npm", "view", a.PACKAGE, "version"], cwd=dest, env=env, text=True
            ).strip()
            if latest
            else a.VERSION
        )
        cmd = ["npm", "install", f"{a.PACKAGE}@{pin}"] if latest else ["npm", "ci"]
        if name in ("gemini", "qwen"):
            cmd += ["--omit=optional", "--ignore-scripts"]
        subprocess.run([*cmd, "--no-audit", "--no-fund"], cwd=dest, env=env, check=True)
    return pin, str(dest / "node_modules/.bin" / a.BIN)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "client", choices=("codex", "gemini", "qwen", "opencode", "pi", "claude-code")
    )
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    if os.environ.get("CI") and args.client == "claude-code":
        raise SystemExit("Claude Code is local only")
    print(install(args.client, args.prefix)[1])
