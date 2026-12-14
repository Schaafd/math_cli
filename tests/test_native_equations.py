import json
import plistlib
import subprocess

import pytest

from cli.notebooks import run
from utils.sessions import SessionManager


def test_typeset_work_only_sends_the_chosen_rows_to_math_zen(tmp_path, monkeypatch):
    from utils import typesetting

    manager = SessionManager(tmp_path)
    manager.create_session("Unshared notebook")
    manager.add_command("1", 12345)
    manager.add_command("sqrt(9)", 3)
    manager.add_command("1 / 7", 1 / 7)
    monkeypatch.setattr(typesetting, "renderer", lambda: tmp_path / "Math Zen")

    def render(command, **settings):
        assert command == [str(tmp_path / "Math Zen"), "--render-equations"]
        assert not settings.get("shell")
        request = json.loads(settings["input"])
        assert request == {
            "style": "midnight",
            "format": "pdf",
            "rows": [{"expression": "sqrt(9)"}, {"expression": "1 / 7"}],
        }
        return subprocess.CompletedProcess(command, 0, b"%PDF-1.4\nmock\n%%EOF\n", b"")

    monkeypatch.setattr(subprocess, "run", render)
    path = tmp_path / "My work.pdf"
    message = run("share", ["midnight", "1-2", "--hide-results", str(path)], manager)
    assert "2 calculations" in message and path.read_bytes().startswith(b"%PDF-")
    assert manager.get_current_commands()[-1]["result"] == 1 / 7
    with pytest.raises(ValueError, match="already exists"):
        run("share", ["midnight", "1-2", "--hide-results", str(path)], manager)


def test_native_draft_and_document_preserve_literal_input_and_precision(tmp_path, monkeypatch):
    from utils import typesetting

    monkeypatch.setattr(typesetting, "renderer", lambda: tmp_path / "Math Zen")
    sent = []

    def render(command, **settings):
        sent.append(json.loads(settings["input"]))
        return subprocess.CompletedProcess(
            command, 0, b"\\documentclass{article}\n\\end{document}\n", b""
        )

    monkeypatch.setattr(subprocess, "run", render)
    path = tmp_path / "Equation.tex"
    source = r"\frac{1+\sqrt{5}}{2}"
    run("share", ["ivory", "--equation", source, str(path)])
    assert sent[-1]["rows"] == [{"expression": source}]
    assert path.read_text().startswith(r"\documentclass")
    typesetting.render(
        [{"command": "1/7", "result": 1 / 7, "variables": {"private": 9}}], "ivory", "tex"
    )
    assert sent[-1]["rows"] == [{"expression": "1/7", "answer": "0.14285714285714285"}]


def test_native_export_rejects_unexpected_bytes_no_partial_files(tmp_path, monkeypatch):
    from utils import typesetting

    monkeypatch.setattr(typesetting, "renderer", lambda: tmp_path / "Math Zen")
    path = tmp_path / "Plot.png"
    for code, output in [(0, b"not an image"), (3, b""), (1, b"")]:
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda cmd, code=code, output=output, **kw: subprocess.CompletedProcess(
                cmd, code, output, b""
            ),
        )
        with pytest.raises(ValueError):
            run("share", ["clear", "--equation", "x", str(path)])
        assert not path.exists()
    with pytest.raises(ValueError):
        run("share", ["clear", "--equation", "x", str(tmp_path / "test.html")])
    with pytest.raises(ValueError):
        run("share", ["ivory", "--original", "--equation", "x", str(path)])
    with pytest.raises(ValueError):
        typesetting.render([{"command": "x"}] * 501, "clear", "png")


def test_no_implicit_renderer_launch_on_incompatible_hosts(tmp_path, monkeypatch):
    from utils import typesetting

    monkeypatch.setattr(typesetting, "_mac", False)
    with pytest.raises(ValueError, match="Mac"):
        run("share", ["clear", "--equation", "7 / 2", str(tmp_path / "render.png")])
    assert run("share", ["latex", "--equation", "7 / 2"]).startswith("7 ")
    assert not (tmp_path / "render.png").exists()


def test_unrecognized_or_old_mac_companions_are_never_launched(tmp_path, monkeypatch):
    from utils import typesetting

    monkeypatch.setattr(typesetting, "_mac", True)
    monkeypatch.setattr(typesetting, "_directories", (tmp_path,))
    contents = tmp_path / "Math Zen.app/Contents"
    binary = contents / "MacOS/Math Zen"
    binary.parent.mkdir(parents=True)
    binary.touch(mode=0o700)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kw: pytest.fail("Unexpected launch"))
    for identifier, schema in [("com.codingzen.MathCLI.Quick", 0), ("wrong-app", 1)]:
        (contents / "Info.plist").write_bytes(
            plistlib.dumps(
                {
                    "CFBundleIdentifier": identifier,
                    "CFBundleExecutable": binary.name,
                    "MathZenEquationRenderer": schema,
                }
            )
        )
        with pytest.raises(ValueError, match="Math Zen"):
            typesetting.renderer()


def test_native_renderer_receives_the_full_matrix_without_numpy_print_rounding(
    tmp_path, monkeypatch
):
    np = pytest.importorskip("numpy")
    from utils import typesetting

    monkeypatch.setattr(typesetting, "renderer", lambda: tmp_path / "Math Zen")
    rows = []

    def capture(command, **settings):
        rows.extend(json.loads(settings["input"])["rows"])
        return subprocess.CompletedProcess(command, 0, b"%PDF-1", b"")

    monkeypatch.setattr(subprocess, "run", capture)
    values = np.array([[1 / 7, 2], [3, 4]])
    with np.printoptions(precision=1, threshold=1, edgeitems=1):
        typesetting.render([{"command": "transpose $A", "result": values}], "ivory", "pdf")
    assert rows == [
        {"expression": "transpose $A", "answer": "[[0.14285714285714285, 2.0], [3.0, 4.0]]"}
    ]
    with pytest.raises(ValueError, match="matrix|array"):
        typesetting.render(
            [{"command": "ones 200 200", "result": np.ones((200, 200))}], "ivory", "pdf"
        )
    assert len(rows) == 1
