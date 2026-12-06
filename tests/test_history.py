"""A results snapshot on a merged side branch must not escape the history audit."""

import os
import subprocess
import sys
from pathlib import Path


def test_history_checks_tree_hidden_by_first_parent(tmp_path):
    checker = Path("tools/privacy_history.py").resolve()
    name, address = subprocess.check_output(
        ["git", "show", "-s", "--format=%an%n%ae", "HEAD"], text=True
    ).splitlines()
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": name,
        "GIT_COMMITTER_NAME": name,
        "GIT_AUTHOR_EMAIL": address,
        "GIT_COMMITTER_EMAIL": address,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    }

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, env=env, check=True, capture_output=True)

    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "Initial tree")
    git("switch", "-c", "side")
    results = tmp_path / "results"
    results.mkdir()
    (results / "unexpected.txt").write_text("Synthetic negative control.")
    git("add", "results")
    git("commit", "-m", "Disallowed capture object")
    git("switch", "main")
    git("merge", "--no-ff", "-s", "ours", "side", "-m", "Keep main snapshot")
    git("branch", "-D", "side")
    assert not results.exists()
    checked = subprocess.run(
        [sys.executable, str(checker)], cwd=tmp_path, env=env, capture_output=True, text=True
    )
    assert checked.returncode != 0 and "non-capture object" in checked.stderr
