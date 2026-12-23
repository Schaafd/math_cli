"""Shared lesson content, safe previews, local progress and calculator handoff."""

from __future__ import annotations

import json

import pytest

import math_cli
from cli.command_engine import MathCommandEngine
from cli.interactive_app import FullScreenInteractiveApp
from cli.learn import Practice, course, diagram, lesson_topic, practice, printable
from cli.study import LEVELS
from cli.tui_config import TUIConfig


def test_curriculum_and_paths():
    data = course()
    assert len(data["lessons"]) == 14
    assert list(data["paths"]) == list(LEVELS)
    assert [len(ids) for ids in data["paths"].values()] == [6, 4, 2, 0]
    for lesson in data["lessons"]:
        assert lesson["id"] in printable("--list")
        assert all(
            lesson[key]
            for key in ["mac", "phone", "terminal", "chapter", "intro", "method", "caution"]
        )
        assert len({sample["input"] for sample in lesson["examples"]}) == 3
        assert len({item["label"] for item in lesson["choices"]}) == 3
        assert all(item["feedback"] for item in lesson["choices"])


def test_noninteractive_paths_cover_the_full_track_and_never_report_personal_progress():
    assert "checked" not in printable("--list")
    for level in ("student", "grad", "phd"):
        path = printable(level)
        for row in course()["lessons"]:
            assert (row["title"] in path) == (row["id"] in course()["paths"][level])


@pytest.mark.parametrize("row", course()["lessons"], ids=lambda x: x["id"])
def test_examples_work_in_real_engine(row, operations):
    for sample in row["examples"]:
        engine = MathCommandEngine(
            operations, operations.get_operations_metadata(), record_history=False
        )
        result = engine.execute(sample["input"]).result
        if isinstance(result, (int, float)):
            assert result == pytest.approx(float(sample["value"]), abs=1e-12)
        else:
            assert str(result) == sample["value"]


@pytest.mark.parametrize("level", LEVELS)
def test_guidance_and_answer_are_independent(level):
    view = Practice(level=level)
    view.start("graph")
    text = "\n".join(line for _, line in view.lines())
    assert (view.lesson["intro"] in text) == (level == "student")
    assert (view.lesson["method"] in text) == (level == "grad")
    assert (view.lesson["caution"] in text) == (level == "phd")
    assert (view.lesson["terminal"] in text) == (level in {"student", "grad"})
    view.respond("3")
    assert view.sample == 2
    view.respond("a")
    assert not view.completed
    view.respond("B")
    assert view.completed == {"graph"}
    view.respond("d")
    assert view.lesson["intro"] in [line for _, line in view.lines()]
    view.respond("e", edit=True)
    assert view.draft == "3^2 - 4" and view.screen == "exit"


def test_resume_previous_and_replay():
    view = Practice()
    view.respond("1")
    view.respond("b")
    view.respond("q")
    view.start("student")
    assert view.lesson["id"] == "answer"
    view.respond("p")
    assert view.lesson["id"] == "order" and view.selected is None
    for _ in range(6):
        view.respond("n")
    assert view.screen == "finish" and view.completed == {"order"}
    view.respond("r")
    assert view.position == 1
    view.respond("m")
    view.respond("4")
    assert view.screen == "exit" and view.level == "whiz"


def test_shell_is_static_outside_a_tty_and_rejects_unknown_topics(tmp_path, capsys):
    assert math_cli.main(["learn", "--list"]) == 0
    assert "14" in capsys.readouterr().out
    assert math_cli.main(["--plain", "learn", "fractions"]) == 0
    text = capsys.readouterr().out
    assert "3/4" in text and "Answer · A" in text
    assert math_cli.main(["learn", "/private/name"]) == 2
    assert "/private/name" not in capsys.readouterr().err
    assert math_cli.main(["learn", "--notebook", "New"]) == 2
    assert not (tmp_path / "math_cli" / "tui.json").exists()
    assert lesson_topic("Grad Student") == "grad"
    assert lesson_topic("Math Whiz") == "whiz"


def test_progress_only_stores_success_and_never_saves_the_response(tmp_path, capsys):
    path = tmp_path / "progress.json"
    config = TUIConfig(path)
    inputs = iter(["2", "this is private", "a", "b", "n", "1", "e"])
    command = practice("", config, reader=True, edit=True, ask=lambda _: next(inputs))
    assert command == "solve_real 'x^2=9' x"
    data = json.loads(path.read_text())
    assert data["learning_completed"] == ["graph"] and data["study_level"] == "grad"
    assert "this is private" not in path.read_text()
    assert "this is private" not in capsys.readouterr().out
    assert "solve_real" not in path.read_text()


def test_corrupt_settings_cannot_be_replaced_by_practice(tmp_path, capsys):
    f = tmp_path / "tui.json"
    f.write_text('{"learning_completed": "unreadable"}')
    inputs = iter(["3", "q"])
    practice("", TUIConfig(f), reader=True, ask=lambda _: next(inputs))
    assert json.loads(f.read_text()) == {"learning_completed": "unreadable"}
    assert "Could not save" in capsys.readouterr().out


def test_learning_never_records_examples_or_changes_ans(operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("6 * 7")
    app.run_command("/learn fractions")
    app.run_command("/learn --list")
    app.run_command("/learn invalid")
    app.run_command("ans + 1")
    assert [row["result"] for row in app.session_manager.get_current_commands()] == [42, 43]


@pytest.mark.parametrize("topic", ["graph", "slope", "angles", "fractions", "percent"])
def test_changing_examples_moves_the_marker(topic):
    drawings = [diagram(topic, i) for i in range(3)]
    assert len(set(drawings)) == 3
    for drawing in drawings:
        assert max(map(len, drawing.splitlines())) <= 39
        if topic in {"graph", "slope", "angles"}:
            assert drawing.count("●") == 1
    if topic == "percent":
        assert [picture.count("▰") for picture in drawings] == [18, 16, 15]


def test_reading_offline_chapter_does_not_change_lesson_or_progress(tmp_path, capsys):
    path = tmp_path / "local.json"
    config = TUIConfig(path)
    initial = path.read_bytes()
    inputs = iter(["2", "g", "", "e"])
    assert (
        practice("graph", config, reader=True, edit=True, ask=lambda _: next(inputs)) == "0^2 - 4"
    )
    assert path.read_bytes() == initial
    assert "graphs#trace" in capsys.readouterr().out
