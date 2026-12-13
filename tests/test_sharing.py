import xml.etree.ElementTree as ET

import pytest

from cli.notebooks import run, select
from math_cli import main
from utils.equations import format_equation
from utils.paper import STYLES, render
from utils.sessions import SessionManager


@pytest.mark.parametrize(
    ("source", "pretty", "latex"),
    [
        ("pi * r^2", "π × r²", r"\pi  \times  r^{2}"),
        ("sqrt(16) + 2**3", "√(16) + 2³", r"\sqrt{16} + 2^{3}"),
        ("sqrt((x+2)^2)", "√((x+2)²)", r"\sqrt{(x+2)^{2}}"),
        ("x^-3", "x⁻³", "x^{-3}"),
        ("speed_m / seconds", "speed_m ÷ seconds", r"speed\_m \div  seconds"),
        ("spin + pirate", "spin + pirate", "spin + pirate"),
        ("pi2 + x^1.2", "pi2 + x^1.2", "pi2 + x^{1.2}"),
        ('"pi * x"', '"pi * x"', r'\text{"pi * x"}'),
    ],
)
def test_formatters(source, pretty, latex):
    assert format_equation(source, "plain") == source
    assert format_equation(source) == pretty
    assert format_equation(source, "latex") == latex
    assert format_equation(source, "markdown") == "$" + latex + "$"


def test_format_never_runs_commands(tmp_path):
    file = tmp_path / "nothing.json"
    command = f'export_session "{file}"'
    assert format_equation(command) == command
    assert not file.exists()
    assert r"\input{" not in format_equation(r"\input{secret}", "latex")


@pytest.mark.parametrize("style", list(STYLES))
def test_share_is_safe_scalable_and_scoped(style, tmp_path):
    manager = SessionManager(tmp_path)
    manager.create_session("Private name", workspace={"variables": {"private": 123456}})
    manager.add_command("notshared", 23487)
    manager.add_command("pi * 2^2", "</text><script>alert(1)</script>\x1b&")
    path = tmp_path / "paper.svg"
    run("share", [style, str(path)], manager)
    data = path.read_text()
    root = ET.fromstring(data)
    assert root.tag.endswith("svg")
    assert STYLES[style] in data and "π × 2²" in data
    assert "<script>" not in data and "Private name" not in data and "notshared" not in data
    assert "123456" not in data and "23487" not in data
    with pytest.raises(ValueError, match="already exists"):
        run("share", [style, str(path)], manager)


def test_ranges_keep_execution_order():
    rows = [{"command": str(n), "result": n, "bookmarked": n % 2} for n in range(5)]
    assert select(rows, "1-3") == rows[2:]
    assert select(rows, "2") == [rows[3]]
    assert select(rows, "bookmarks") == rows[1::2]
    for spec in ("0", "0-2", "2-1", "1-9", "oops"):
        with pytest.raises(ValueError):
            select(rows, spec)
    listing = render(rows, "printer")
    assert listing.index("= 0") < listing.index("= 4")


def test_shell_and_interactive_formats(tmp_path, capsys):
    assert main(["format", "pretty", "sqrt(4)"]) == 0
    assert "√(4)" in capsys.readouterr().out
    assert main(["share", "napkin", "--equation", "2^2", str(tmp_path / "sample.svg")]) == 0
    assert "2²" in (tmp_path / "sample.svg").read_text()
    assert main(["--notebook", "Garden", "2^2"]) == 0
    assert main(["--notebook", "Other", "23"]) == 0
    assert (
        main(["--notebook", "Garden", "share", "markdown", "history", str(tmp_path / "calc.md")])
        == 0
    )
    assert (tmp_path / "calc.md").read_text() == "$2^{2} = 4$\n"
    assert main(["share", "plain", "history", str(tmp_path / "danger.json")]) == 2
    assert not (tmp_path / "danger.json").exists()
