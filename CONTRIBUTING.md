# Contributing to MCP model view

Start with the offline checks (Python 3.11+, uv):

```sh
uv sync --locked
uv run --offline ruff check .
uv run --offline ruff format --check .
uv run --offline mypy
uv run --offline pytest -q
uv run --offline python tools/privacy_history.py
make matrix
git diff -- README.md docs/matrix.md results/matrix.csv
```

A clean checkout should regenerate the same matrix. Change the generator and its tests
rather than editing a cell in Markdown. For an adapter, give the exact release, protocol,
fixture settings and a test for a missing control. A missing control cannot establish that
a client dropped a warning.

[Capture instructions](docs/reproduce.md) cover isolation and dependency pins. Do not run
a client against a personal profile. Never commit raw provider requests, even temporarily:
CI checks every reachable results tree. See [SECURITY.md](SECURITY.md).
