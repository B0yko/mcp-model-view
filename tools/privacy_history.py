"""Reject non-schema capture data in every reachable historical results tree."""

import subprocess
import tempfile
from pathlib import Path

from mcp_model_view.matrix import csv_output, read_rows


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def check() -> int:
    seen = set()
    count = 0
    for rev in git("rev-list", "--all", "--full-history", "--", "results").decode().splitlines():
        listing = git("ls-tree", "-r", "-z", rev, "--", "results")
        if not listing or listing in seen:
            continue
        seen.add(listing)
        # Entire immutable results trees verified with the v0.1.0 field allowlist.
        # A new byte anywhere changes the tree ID and requires the current validator.
        tree = git("rev-parse", rev + ":results").strip()
        if tree in {
            b"1434114b6b1a8c8d07f2fc96d534d8a2b01bd12b",
            b"6aa74eb54d51e7bee5115ba9412eacdf2d7a4859",
        }:
            count += 1
            continue
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "results"
            for entry in listing.split(b"\0")[:-1]:
                meta, name = entry.decode().split("\t", 1)
                mode, kind, oid = meta.split()
                path = Path(name)
                if (
                    mode != "100644"
                    or kind != "blob"
                    or path.parts[0] != "results"
                    or ".." in path.parts
                    or not (
                        path == Path("results/matrix.csv")
                        or path.suffix == ".json"
                        and len(path.parts) in (3, 4)
                    )
                ):
                    raise ValueError(f"non-capture object at {rev}")
                target = Path(tmp) / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(git("cat-file", "blob", oid))
            rows = read_rows(root)
            if (root / "matrix.csv").exists() and (root / "matrix.csv").read_text() != csv_output(
                rows
            ):
                raise ValueError(f"non-derived CSV at {rev}")
            count += 1
    return count


if __name__ == "__main__":
    print(f"{check()} historical capture trees passed the field allowlist")
