import json
import subprocess
from pathlib import Path

import pytest

from cli.interactive_app import FullScreenInteractiveApp
from cli.speech import draft, listen, preview
from core.spoken import EXAMPLES, formula
from utils import typesetting


@pytest.mark.parametrize("phrase, expected", EXAMPLES)
def test_speech_is_repeatable_data(phrase, expected):
    assert formula(phrase) == expected
    if expected:
        assert formula(expected) == expected


def test_preview_and_insert_never_change_the_workspace(operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app._set_input("/speak one third plus two fifths")
    app.submit_input()
    assert app.input.text == "(1/3)+(2/5)"
    assert preview(["one third plus two fifths"], plain=True) == "11/15"
    assert preview(["one third plus one sixth"]).endswith("= 1/2\n= 0.5")
    assert preview(["--insert", "two", "times", "eight"]) == "2*8"
    assert preview(["x equals two"]) == "x=2"
    assert preview(["square root of two"]).startswith("sqrt(2)\n= sqrt(2)\n≈ 1.41")
    assert not app.session_manager.get_current_commands()
    assert app.engine.last_result is None
    with pytest.raises(ValueError):
        draft(["remove all notebooks"])


def test_mac_panel_is_explicit_and_inserts_without_replacing(monkeypatch, operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app._set_input("sin()+5")
    app.input.buffer.cursor_position = 4
    monkeypatch.setattr(
        typesetting, "renderer", lambda *, voice: Path("/Math Zen") if voice else None
    )

    def approved(command, **kwargs):
        assert command == ["/Math Zen", "--speak-input"]
        assert kwargs["stdin"] == subprocess.DEVNULL and "shell" not in kwargs
        return subprocess.CompletedProcess(command, 0, b'{"formula":"pi/2"}')

    monkeypatch.setattr(subprocess, "run", approved)
    app._slash_speak([])
    assert app.input.text == "sin(pi/2)+5"
    assert app.input.buffer.cursor_position == 8
    assert not app.session_manager.get_current_commands()
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 2))
    app._slash_speak([])
    assert app.input.text == "sin(pi/2)+5"
    assert "cancelled" in app.status


@pytest.mark.parametrize("bad", ["run foo", "1|clear", "1\nrun", "exit", "2" * 513, [[]], None, ""])
def test_rejects_unexpected_panel_output(bad, monkeypatch):
    monkeypatch.setattr(typesetting, "renderer", lambda *, voice: Path("/Math Zen"))
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps({"formula": bad}).encode()),
    )
    with pytest.raises(ValueError):
        listen()


def test_non_mac_voice_is_explicit(monkeypatch):
    monkeypatch.setattr(typesetting, "_mac", False)
    with pytest.raises(ValueError, match="transcript"):
        draft([])
    assert draft(["two times seven"]) == "2*7"
