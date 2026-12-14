"""The published reference and comparison data must stay reproducible."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_command_guide_matches_operations():
    from scripts.command_reference import render

    assert (ROOT / "docs/Core_Plugins.md").read_text() == render()


@pytest.mark.parametrize(
    "value,expected,match",
    [
        (1, True, False),
        ([1, 2.3], [1, 2.3000000000004], True),
        ({"real": 1}, {"real": 1, "imaginary": 0}, False),
        (4e-33, 0.0, False),
        (None, "None", False),
        ("1", 1, False),
        ({"points": [[1.5]]}, {"points": [[1.5]]}, True),
    ],
)
def test_swift_comparison_preserves_types_and_precision(value, expected, match):
    from scripts.check_swift_samples import same

    assert same(value, expected) is match


def test_swift_sample_coverage():
    samples = json.loads((ROOT / "tests/fixtures/swift_samples.json").read_text())["samples"]
    assert len(samples) == len({s["input"].split()[0] for s in samples}) == 199
    assert sum("difference" in s for s in samples) == 9


def test_walkthroughs_work_in_the_real_engine(operations, monkeypatch, tmp_path):
    import re
    from cli.command_engine import MathCommandEngine

    monkeypatch.chdir(tmp_path)
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    guide = (ROOT / "docs/user-interaction.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```text\n([\s\S]*?)```", guide)
    assert len(blocks) == 9
    results = []
    for block in blocks:
        answers = [
            engine.execute(line).result
            for line in block.splitlines()
            if line.strip() and not line.startswith("#")
        ]
        results.append(answers)
    assert results[0][-1] == pytest.approx(33.6)
    assert results[1][-2:] == [28, 30]
    assert results[2] == [24, 8, 3]
    assert results[4][1] == -2
    # SciPy's numerical integral can differ by one ULP across platforms.
    assert results[5] == ["6*x + 2", pytest.approx(9.0, abs=1e-13), 30]
    assert results[6][1] == 1
    assert results[8][-1] == pytest.approx(129.6)


def test_readme_quick_commands(operations, monkeypatch, tmp_path, capsys):
    import re
    import shlex
    from math_cli import main
    from utils import typesetting

    # CI runs on Linux. Validate what each Mac-only example sends to the
    # companion. Its actual vector/image output is tested inside the Mac app.
    jobs = []

    def render(rows, style, extension):
        assert rows and all(row.get("command") for row in rows)
        jobs.append((style, extension, len(rows), "result" in rows[0]))
        return b"example"

    monkeypatch.setattr(typesetting, "render", render)
    monkeypatch.chdir(tmp_path)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    commands = re.findall(r"^math (.+)$", readme, re.MULTILINE)
    assert len(commands) >= 8
    for command in commands:
        if command == "-i":
            continue
        assert main(shlex.split(command)) == 0, command
        assert capsys.readouterr().out
    assert jobs == [
        ("ivory", "pdf", 1, False),
        ("clear", "png", 1, False),
        ("midnight", "pdf", 2, False),
        ("ivory", "tex", 1, True),
    ]


def test_local_document_links_exist():
    import re
    from urllib.parse import unquote

    for path in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        if path.name.startswith("PRD"):
            continue
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" not in link and not link.startswith("#"):
                target = unquote(link.partition("#")[0])
                assert (path.parent / target).exists(), f"Broken link in {path.name} to {target}"


def test_plugin_guide_example(tmp_path, capsys):
    import re
    from math_cli import main

    text = (ROOT / "docs/plugin-system.md").read_text(encoding="utf-8")
    example = re.search(r"```python\n([\s\S]*?)```", text)[1]
    (tmp_path / "triangle_plugin.py").write_text(example)
    assert main(["--plugin-dir", str(tmp_path), "diagonal_length", "3", "4"]) == 0
    assert capsys.readouterr().out == "Result: 5\n"
