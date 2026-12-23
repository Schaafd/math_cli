"""A browser is optional, and no draft text should ever become a URL."""

import pytest

import math_cli
from cli import field_guide as manual
from cli.interactive_app import FullScreenInteractiveApp
from cli.interactive_mode import run_interactive_mode


@pytest.mark.parametrize(
    ("args", "suffix"),
    [
        (["--guide"], ""),
        (["guide", "MEAN", "--url"], "commands.html#mean"),
        (["guide", "action", "button"], "shortcuts.html#action-button"),
        (["--plain", "guide", "widgets"], "widgets.html"),
        (["guide", "latex"], "sharing.html#latex"),
        (["guide", "mcp"], "automation.html#mcp"),
    ],
)
def test_guide_cli(capsys, args, suffix):
    assert math_cli.main(args) == 0
    assert capsys.readouterr().out.strip() == manual.ROOT + suffix


def test_guide_index_and_help(capsys):
    assert math_cli.main(["guide", "--list"]) == 0
    output = capsys.readouterr().out
    assert all(chapter in output for chapter in manual.CHAPTERS)
    assert math_cli.main(["guide", "--help"]) == 0
    assert "guide --list" in capsys.readouterr().out


def test_fallback_is_copyable(monkeypatch):
    calls = []
    monkeypatch.setattr(manual.webbrowser, "open_new_tab", calls.append)
    monkeypatch.setattr(manual.sys.stdout, "isatty", lambda: True)
    monkeypatch.delenv("SSH_TTY", raising=False)
    monkeypatch.setenv("SSH_CONNECTION", "remote")
    url = manual.url("memory")
    assert manual.guide(["memory"]) == url
    monkeypatch.delenv("SSH_CONNECTION")
    assert manual.guide(["memory"], reader=True) == url
    assert manual.guide(["memory"], plain=True) == url
    assert manual.guide(["--url", "memory"]) == url
    assert not calls
    assert manual.guide(["memory"]).endswith(url)
    assert calls == [url]
    monkeypatch.setattr(manual.webbrowser, "open_new_tab", lambda target: True)
    assert manual.guide(["graphs", "--open"]).startswith("Opened")


@pytest.mark.parametrize(
    "topic", ["https://example.org/", "../a", "mean?x", "payroll", "4 + 2", "--open --url"]
)
def test_unknown_topic_stays_local(monkeypatch, topic):
    monkeypatch.setattr(manual.webbrowser, "open_new_tab", lambda target: pytest.fail(target))
    with pytest.raises(ValueError):
        manual.guide(topic.split())


def test_context_preserves_tape_and_draft(operations, monkeypatch):
    monkeypatch.setenv("SSH_TTY", "/dev/tty")
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("2 * 3")
    before = app.history.get_all_entries()
    draft = "add 100 13 | multiply 5"
    app._set_input(draft)
    app._contextual_guide()
    assert app.input.text == draft
    assert manual.url("multiply") in app.output.text
    assert draft not in app.output.text
    app.run_command("/guide graphs")
    assert manual.url("graphs") in app.output.text
    assert before == app.history.get_all_entries()
    app._set_input("/guide widg")
    app.complete_input()
    assert app.input.text == "/guide widgets"


def test_classic_guide_without_browser(operations, monkeypatch, capsys):
    values = iter(["guide graphs", "/guide sqrt", "exit"])
    monkeypatch.setattr("builtins.input", lambda *args: next(values))
    run_interactive_mode(
        operations,
        operations.get_operations_metadata(),
        accessibility_settings={"screen_reader_mode": True},
    )
    output = capsys.readouterr().out
    assert manual.url("graphs") in output and manual.url("sqrt") in output


def test_offline_reader_opens_every_lesson_without_a_browser(monkeypatch, capsys):
    from cli.learn import course

    monkeypatch.setattr(manual.webbrowser, "open_new_tab", lambda url: pytest.fail(url))
    for lesson in course()["lessons"]:
        chapter = lesson["chapter"]
        text = manual.guide(["--offline", chapter])
        assert chapter in text
        assert "::demo" not in text and "~~~" not in text and "::screens" not in text
    assert math_cli.main(["guide", "--offline", "mean"]) == 0
    assert "mean 2 4" in capsys.readouterr().out
    assert math_cli.main(["guide", "--find", "slope"]) == 0
    assert "graphs#trace" in capsys.readouterr().out
    assert "start#lessons" in manual.guide(["--offline", "learn"])
    assert "Offline search" in manual.guide(["--find", "tangent"])
    assert "No matching" in manual.guide(["--find", "123private123"])
    assert "math guide --offline" in manual.guide(["--offline"])
    assert "mean" in manual.guide(["--offline", "commands"])
    for chapter in manual.CHAPTERS:
        assert len(manual.guide(["--offline", chapter])) > 50


@pytest.mark.parametrize(
    "topic", ["../top", "sync#hidden", "https://example.com", "file:///etc", "_name", "--open"]
)
def test_offline_reader_rejects_unsafe_or_unknown_sections(topic, monkeypatch):
    monkeypatch.setattr(manual.webbrowser, "open_new_tab", lambda url: pytest.fail(url))
    with pytest.raises(ValueError):
        manual.guide(["--offline", topic])
