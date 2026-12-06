import json
from copy import deepcopy
from pathlib import Path

from mcp_model_view.matrix import data_path, findings, highlight, read_rows


def test_published_findings_come_from_captures():
    rows = read_rows(data_path())
    for path, prefix in [("README.md", "results/"), ("docs/matrix.md", "../results/")]:
        text = Path(path).read_text()
        block = text.split("<!-- FINDINGS -->\n")[1].split("\n<!-- /FINDINGS -->")[0]
        assert block == findings(rows, prefix)
        assert text.index(block) < text.index("| Client and version |")
        assert all(
            term in block
            for term in ("structuredContent", "content", "tools/list", "nextCursor", "isError")
        )


def test_findings_change_with_evidence_not_client_identity():
    rows = deepcopy(read_rows(data_path()))
    for r in rows:
        r["date"] = "2030-01-02"
        r["cells"]["notice"]["value"] = "yes"
        r["cells"]["page_two"]["value"] = "yes"
    r = next(r for r in rows if r["client"] == "pi")
    r["version"] = "3.2.1"
    r["cells"]["page_two"]["value"] = "no"
    text = findings(rows, "results/")
    assert "2030-01-02" in text and "dropped" not in text
    assert "Pi 3.2.1" in text and "Gemini CLI" not in text
    assert "5 of 6 CLIs offered" in text


def test_demo_cites_a_real_difference_when_copies_are_uniform(tmp_path):
    rows = [r for r in read_rows(data_path()) if r["client"] in {"gemini", "codex"}]
    for r in rows:
        src = tmp_path / r["cells"]["copies"]["source"]
        src.parent.mkdir(parents=True)
        src.write_text(json.dumps({"copy_shapes": {"text": 1, "structured": 0}}))
        r["cells"]["copies"]["value"] = "text×1 + structured×0"
        r["cells"]["notice"]["value"] = "no" if r["client"] == "gemini" else "yes"
    line = highlight(rows, tmp_path)
    assert "notice contrast" in line and "identical fallback" not in line
    for r in rows:
        cell = r["cells"]["notice"]
        assert f"{r['client']}@{r['version']} = {cell['value']} (results/{cell['source']})" in line
