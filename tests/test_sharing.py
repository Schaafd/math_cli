import xml.etree.ElementTree as ET

import pytest

from cli.notebooks import run, select
from math_cli import main
from utils.equations import format_equation, text_tape
from utils.paper import STYLES, render
from utils.sessions import SessionManager


@pytest.mark.parametrize(
    ("name", "expression"),
    [
        ("implicit", "x^2+y^2=9"),
        ("surface", "sin(x)*cos(y)"),
        ("region", "x^2+y^2<=9; y>x"),
        ("slope_field", "x-y"),
    ],
)
def test_graph_history_keeps_text_drawings_out_of_math_mode(name, expression):
    from core.lab_plot import plot

    output = plot(name, expression, "-4", "4")
    command = f"{name} '{expression}' -4 4"
    saved = [{"command": command, "result": output}]
    for style in ("latex", "markdown"):
        assert text_tape(saved, style) == format_equation(command, style)
    for style in ("plain", "pretty"):
        assert output in text_tape(saved, style)
    # Preserve imported notes, arbitrary text and answers to unrelated commands.
    other = [{"command": command, "result": output.replace("│", "A", 1)}]
    assert "A" in text_tape(other, "latex")
    assert "│" in text_tape([{"command": "label", "result": output}], "latex")
    assert saved[0]["result"] == output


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


def test_assignment_cards_show_the_answer_only_once():
    data = render([{"command": "side = 12", "result": 12}], "napkin")
    assert data.count("= 12") == 1
    computed = render([{"command": "side = 3 * 4", "result": 12}], "blueprint")
    assert "→ 12" in computed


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


@pytest.mark.parametrize(
    ("source", "typeset", "latex"),
    [
        ("x ^ 2", "x²", "x^{2}"),
        ("x^−2", "x⁻²", "x^{-2}"),
        ("x ** − 2", "x⁻²", "x^{-2}"),
        ("x⁻¹²", "x⁻¹²", "x^{-12}"),
        ("a² + b² = c²", "a² + b² = c²", "a^{2} + b^{2} = c^{2}"),
        ('"a²" + x⁴', '"a²" + x⁴', r'\text{"a²"} + x^{4}'),
        ("x ** -3", "x⁻³", "x^{-3}"),
        ("x^-(1+2)", "x^−(1+2)", "x^{-(1+2)}"),
        ("2^3^2", "2^3²", "2^{3^{2}}"),
        ("x^(a+b)^3", "x^(a+b)³", "x^{(a+b)^{3}}"),
        ("x^pi", "x^π", r"x^{\pi }"),
        ("x^sqrt(9)", "x^√(9)", r"x^{\sqrt{9}}"),
        ('"x ^ 2"', '"x ^ 2"', r'\text{"x \textasciicircum{} 2"}'),
        ("sqrt(9) + #", "√(9) + #", r"\sqrt{9} + \#"),
    ],
)
def test_powers_and_literals(source, typeset, latex):
    assert format_equation(source) == typeset
    assert format_equation(source, "latex") == latex
    assert format_equation(source, "markdown") == f"${latex}$"


def test_worksheet_does_not_include_answers_or_change_the_source(tmp_path):
    manager = SessionManager(tmp_path)
    manager.create_session("Garden")
    manager.add_command("15 ** 2", 225)
    manager.add_command("2 ^ 3", 8)
    assert run("share", ["pretty", "history", "--hide-results"], manager) == "15²\n2³"
    assert run("share", ["markdown", "--hide-results"], manager) == "$2^{3}$"
    path = tmp_path / "worksheet.svg"
    run("share", ["receipt", "history", "--original", "--hide-results", str(path)], manager)
    svg = path.read_text()
    assert "15 ** 2" in svg and "2 ^ 3" in svg
    assert "= 225" not in svg and "= 8" not in svg
    assert "DRAFT" in svg and "CHECKED" not in svg
    assert "001 RECORD</text>" in render([{"command": "123"}], "printer")
    assert manager.get_current_commands()[-1]["result"] == 8
    with pytest.raises(ValueError):
        run("share", ["receipt", "--hide-result"], manager)
    with pytest.raises(ValueError):
        run("share", ["pretty", "--original"], manager)


def test_paged_paper_preserves_order_and_rejects_unavailable_conversion(tmp_path, monkeypatch):
    from utils.paper import _sheets

    rows = [{"command": str(n), "result": n} for n in range(1, 43)]
    pages = list(_sheets(rows, "blueprint", "pretty"))
    assert len(pages) >= 2
    joined = "".join(pages)
    assert ">042</text>" in pages[-1]
    for n in range(1, 43):
        assert joined.count(f">= {n}</text>") == 1
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(ValueError, match="rsvg-convert"):
        run("share", ["receipt", "--equation", "3 * 4", str(tmp_path / "card.png")])
    assert not (tmp_path / "card.png").exists()


def test_png_and_pdf_use_local_renderer_without_shell(tmp_path, monkeypatch):
    import subprocess

    from utils.paper import artwork

    tool = str(tmp_path / "rsvg-convert")
    monkeypatch.setattr("shutil.which", lambda name: tool)
    rows = [{"command": "pi * 2^2", "result": 12.56637}] * 12

    def fake_render(args, **options):
        from pathlib import Path

        assert args[:2] == [tool, "--format"]
        assert not options.get("shell")
        if args[2] == "png":
            assert options["input"].startswith(b"<svg")
            return subprocess.CompletedProcess(args, 0, b"\x89PNG\r\n\x1a\nbytes")
        assert args[2] == "pdf" and len(args) > 4
        assert options["input"] is None
        contents = "".join(Path(p).read_text(encoding="utf-8") for p in args[3:])
        assert contents.count("12.56637") == 12
        return subprocess.CompletedProcess(args, 0, b"%PDF-1.7\n")

    monkeypatch.setattr("subprocess.run", fake_render)
    assert artwork(rows, "receipt", "pretty", "png").startswith(b"\x89PNG")
    assert artwork(rows, "receipt", "pretty", "pdf").startswith(b"%PDF")
    monkeypatch.setattr("subprocess.run", lambda *a, **k: subprocess.CompletedProcess([], 0, b""))
    with pytest.raises(ValueError, match="invalid file"):
        artwork(rows, "printer", "plain", "png")


def test_native_export_or_actionable_fallback(tmp_path, capsys):
    import shutil

    for suffix, prefix in [("png", b"\x89PNG"), ("pdf", b"%PDF")]:
        path = tmp_path / ("equation." + suffix)
        code = main(["share", "napkin", "--equation", "pi * 12^2", str(path)])
        output = capsys.readouterr()
        if shutil.which("rsvg-convert"):
            assert code == 0
            assert path.read_bytes().startswith(prefix)
        else:
            assert code == 2
            assert "rsvg-convert" in output.err and ".svg" in output.err
            assert not path.exists()
