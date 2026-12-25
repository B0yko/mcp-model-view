import json
import re
import shutil
from copy import deepcopy
from pathlib import Path

import pytest

from mcp_model_view.matrix import data_path, findings, highlight, read_rows, render
from mcp_model_view.provenance import HOSTS


def test_every_generated_artifact_matches_the_checkout(tmp_path):
    shutil.copytree(data_path(), tmp_path / "results")
    (tmp_path / "docs").mkdir()
    for path in ("README.md", "pyproject.toml"):
        shutil.copy(path, tmp_path)
    render(tmp_path)
    for path in ("README.md", "docs/matrix.md", "results/matrix.csv"):
        assert (tmp_path / path).read_bytes() == Path(path).read_bytes()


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


def test_headline_limits_and_counts_from_native_records_only():
    rows = read_rows(data_path())
    clients = {p.parent.name for p in Path("clients").glob("*/package.json")}
    native = [r for r in rows if r["client"] in clients]
    assert {r["client"] for r in native} == clients

    def record(row, col):
        return json.loads((data_path() / row["cells"][col]["source"]).read_text())

    warning = sum("N1" in record(r, "notice")["markers"] for r in native)
    paged = sum("tool_page_two" in record(r, "page_two")["offered"] for r in native)
    error = sum("E1" in record(r, "error")["markers"] for r in native)
    block = findings(rows, "results/")
    assert block == findings(native, "results/")
    assert f"{warning} of {len(native)} CLIs" in block
    assert f"{paged} of {len(native)} CLIs offered" in block
    assert f"{error} of {len(native)} CLIs" in block
    assert "warning marker" in block and "error marker" in block
    assert "reached the model" not in block
    for row in rows:
        if row["client"] in HOSTS:
            assert f"results/{row['client']}/" not in block


@pytest.mark.parametrize("column", ["notice", "page_two", "error"])
def test_unknown_is_not_a_positive_observation(column):
    rows = read_rows(data_path())
    row = next(r for r in rows if r["client"] == "pi")
    row["cells"][column].update(value="unknown", state="unknown")
    with pytest.raises(ValueError):
        findings(rows, "results/")


def test_headline_does_not_double_count_versions_as_clients():
    rows = read_rows(data_path())
    extra = deepcopy(next(r for r in rows if r["client"] == "pi"))
    extra["version"] = "9.9.9"
    with pytest.raises(ValueError):
        findings([*rows, extra], "results/")


def test_opening_describes_the_notice_fixture_not_the_price_mismatch():
    opening = Path("README.md").read_text().split("## Findings")[0]
    assert "truncation" in opening and "price" not in opening


def test_joint_survival_uses_the_notice_turn_not_a_different_fixture():
    rows = read_rows(data_path())
    native = [r for r in rows if r["client"] not in HOSTS]
    recorded = [
        json.loads((data_path() / r["cells"]["notice"]["source"]).read_text())["markers"]
        for r in native
    ]
    joint = sum(bool(m.get("N1") and m.get("N2")) for m in recorded)
    assert f"{joint} of {len(native)} CLIs forwarded both markers" in findings(rows, "results/")


def test_pagination_caveat_acknowledges_changed_specification():
    for path in ("README.md", "docs/method.md"):
        assert "/2026-07-28/server/utilities/pagination" in Path(path).read_text()


def test_readme_has_no_unchecked_numbers_in_prose():
    text = Path("README.md").read_text()
    for tag in ("FINDINGS", "REPLAY", "DEMO", "MATRIX"):
        text = re.sub(rf"<!-- {tag} -->.*?<!-- /{tag} -->", "", text, flags=re.S)
    prose = re.sub(r"https?://\S+", "", text)  # URLs contain issue and spec IDs.
    for identifier in ("cchadha2/", "Apache-2.0", "python3"):
        prose = prose.replace(identifier, "")
    assert not re.findall(r"\S*\d\S*", prose)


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
