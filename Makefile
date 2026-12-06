.PHONY: matrix test
matrix:
	uv run --offline python -m mcp_model_view.matrix

test:
	uv run --offline ruff check .
	uv run --offline pytest -q
