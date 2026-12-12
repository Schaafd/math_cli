"""Interaction and recovery checks for the live terminal workspace."""

import os

import pytest
from prompt_toolkit.application import Application
from prompt_toolkit.input import DummyInput
from prompt_toolkit.layout import Layout
from prompt_toolkit.output import DummyOutput

from cli.interactive_app import FullScreenInteractiveApp
from cli.tui_config import TUIConfig


@pytest.fixture
def app(operations):
    return FullScreenInteractiveApp(operations, operations.get_operations_metadata())


def _size(monkeypatch, columns, rows):
    monkeypatch.setattr("shutil.get_terminal_size", lambda *a: os.terminal_size((columns, rows)))


@pytest.mark.parametrize("columns,rows", [(40, 12), (60, 18), (80, 24), (96, 28), (120, 30)])
def test_startup_fits_calculation_pane_and_leaves_room(app, monkeypatch, columns, rows):
    _size(monkeypatch, columns, rows)
    width = columns - (app._side_panel_dimension().preferred + 1 if columns >= 76 else 0) - 1
    assert all(len(line) <= width for line in app._intro_lines())
    assert len(app._title_lines(columns)) == 1
    assert len(app._header_text()) <= columns
    assert "..." not in app._shortcut_help()
    assert app._command_bar_height() <= rows - 6


def test_footer_preference_does_not_remove_the_editor(app):
    app.config.config["show_footer"] = False
    layout = Layout(app._build_layout(), focused_element=app.input)
    assert layout.has_focus(app.input)


def test_footer_never_swallows_small_terminal(app, monkeypatch):
    _size(monkeypatch, 50, 12)
    app.input.text = "/"
    app.input.buffer.cursor_position = 1
    app.toggle_input_help()
    assert app._command_bar_height() <= 7


def test_help_for_operation_includes_its_real_signature(app):
    app.run_command("/help log")
    assert "log <n> [<base>]" in app._side_panel_text()
    assert "natural" in app._side_panel_text()
    assert app._operation_usage("mean") == "mean <values> ..."
    app.input.text = "add 2 3 | multiply 4"
    app.input.buffer.cursor_position = len(app.input.text)
    assert app._input_help_operation() == "multiply"


def test_lone_pipe_does_not_crash_completion(app):
    app.input.text = "|"
    app.input.buffer.cursor_position = 1
    assert not app._show_completion_panel()


def test_failed_input_can_be_corrected_in_place(app):
    app.input.text = "divide 5 0"
    app.submit_input()
    assert app.input.text == "divide 5 0"
    assert app.history.get_all_entries() == []
    app.input.text = "divide 5 2"
    app.submit_input()
    assert app.input.text == ""
    assert "= 2.5" in app.output.text


def test_browse_history_keeps_draft(app):
    app.run_command("12 + 9")
    app.run_command("ans * 2")
    app.input.text = "draft"
    app.recall_input(-1)
    assert app.input.text == "ans * 2"
    app.recall_input(-1)
    assert app.input.text == "12 + 9"
    app.recall_input(1)
    app.recall_input(1)
    assert app.input.text == "draft"


def test_every_history_item_is_visible_and_selectable(app):
    for i in range(40):
        app.history.add_entry(f"add 10 {i}", 10 + i)
    app.history_index = 39
    assert "add 10 0" in app._history_text()
    app.set_view("history")
    app.activate_panel_selection()
    assert app.input.text.strip() == "add 10 0"


def test_session_switch_also_switches_answer_and_transcript(app):
    app.run_command("/session new alpha")
    app.run_command("12 + 9")
    app.run_command("/session new beta")
    assert "12 + 9" not in app.output.text
    app.run_command("8 * 8")
    app.run_command("/session open alpha")
    assert "12 + 9" in app.output.text and "8 * 8" not in app.output.text
    app.run_command("ans * 2")
    assert app.engine.last_result == 42
    app.run_command("/session clear")
    assert app.engine.last_result is None
    assert "12 + 9" not in app.output.text


def test_regular_calculation_is_visible_from_settings(app):
    app.set_view("settings")
    app.run_command("7*6")
    assert app.view != "settings" and "42" in app.output.text


def test_editor_and_browser_are_keyboard_accessible(app):
    keys = {
        str(binding.keys[0].value)
        for binding in app._create_key_bindings().bindings
        if len(binding.keys) == 1 and hasattr(binding.keys[0], "value")
    }
    assert {"c-d", "c-c", "c-f"} <= keys
    app.input.text = "ad"
    app.start_search()
    assert app.view == "operations" and app.focus_area == "search"
    assert app.input.text == "ad"


def test_export_failure_does_not_crash_input(app, tmp_path):
    existing = tmp_path / "file"
    existing.write_text("unchanged")
    app.run_command(f"/export json {existing}/output.json")
    assert "failed" in app.status.lower()
    assert existing.read_text() == "unchanged"


@pytest.mark.parametrize("bad_config", ["{", "[]", '{"footer_height":"tall","themes":"x"}'])
def test_bad_preferences_do_not_destroy_existing_file(tmp_path, bad_config):
    path = tmp_path / "tui.json"
    path.write_text(bad_config)
    config = TUIConfig(path)
    assert config.theme()["text"]
    assert config.get("footer_height") == 5
    assert path.read_text() == bad_config


def test_editor_accepts_application_construction_at_small_sizes(app, monkeypatch):
    _size(monkeypatch, 48, 16)
    application = Application(
        layout=Layout(app._build_layout(), focused_element=app.input),
        key_bindings=app._create_key_bindings(),
        style=app._style(),
        input=DummyInput(),
        output=DummyOutput(),
        full_screen=True,
    )
    assert application.layout.has_focus(app.input)


def test_visual_hierarchy_does_not_require_color(app):
    from prompt_toolkit.document import Document

    app.run_command("1 + 2")
    app.run_command("1 / 0")
    get_line = app.output.lexer.lex_document(Document(app.output.text))
    styles = [get_line(i)[0][0] for i in range(len(app.output.text.splitlines()))]
    assert "class:tape.answer" in styles
    assert "class:tape.error" in styles
    assert any(s.startswith("class:tape.command") for s in styles)
    assert "  ! " in app.output.text
    assert "  = 3" in app.output.text


@pytest.mark.parametrize(
    "invalid",
    [
        '{"themes":{"dark-plus":{"background":"?!?"}}}',
        '{"keybindings":{"new_session":"oops"}}',
        '{"side_panel_min_width": -10}',
    ],
)
def test_invalid_settings_use_defaults_without_rewriting_file(tmp_path, invalid):
    path = tmp_path / "tui.json"
    path.write_text(invalid)
    config = TUIConfig(path)
    assert config.warning
    assert config.get("side_panel_min_width") > 0
    assert path.read_text() == invalid


def test_compact_view_switches_between_browser_and_calculator(app, monkeypatch):
    _size(monkeypatch, 60, 18)
    assert type(app._build_workspace()).__name__ == "HSplit"
    app.start_search()
    layout = Layout(app._build_layout(), focused_element=app.operation_search)
    assert layout.has_focus(app.operation_search)
    app.operation_search.text = "square root"
    app.activate_panel_selection()
    assert app.input.text.strip()
    assert not app._compact_panel
    assert app.focus_area == "input"


def test_completed_word_does_not_inject_another_operation(app):
    app._set_input("add ")
    app.complete_input()
    assert app.input.text == "add "
    app._set_input("sqrt 25|mult")
    app.complete_input()
    assert app.input.text == "sqrt 25|multiply"


def test_search_prefers_exact_operation_name_over_description(app):
    app.operation_search.text = "sin"
    assert app._selected_operation_name() == "sin"


def test_hiding_shortcuts_preserves_calculator(app, monkeypatch):
    _size(monkeypatch, 46, 10)
    app.config.config["show_footer"] = False
    assert app._command_bar_height() <= 3
    assert Layout(app._build_layout(), focused_element=app.input).has_focus(app.input)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("7+5*2", "17"),
        ("sin(pi / 2)", "1"),
        ("sqrt(144) + 5!", "132"),
        ("add 4 5", "9"),
        ("2.5 * ans", "30"),
        ("r = 12/3", "4"),
        ("5/0", ""),
        ("1+", ""),
        ("not_a_command", ""),
        ("2^10000000", ""),
        ("sin pi / 2", "1"),
        ("", ""),
        ("1" * 800, ""),
        ("/history", ""),
        ("set r 100", ""),
        ("def dbl x = multiply $x 2", ""),
        ("2 | add 5", ""),
        ("persist r 99", ""),
    ],
)
def test_inline_preview_is_tentative(app, text, expected):
    from core.variables import get_variable_store

    app.run_command("6 * 2")
    app._set_input(text)
    assert app.preview_text == expected
    assert app.engine.last_result == 12
    assert not get_variable_store().has("r")
    assert len(app.history.get_all_entries()) == 1
    assert len(app.session_manager.get_current_commands()) == 1


def test_preview_never_runs_user_code_or_nested_commands(app, monkeypatch):
    from core.base_operations import NumericOperation

    calls = []

    class Override(NumericOperation):
        name = "sin"
        args = ["angle"]

        @classmethod
        def execute(cls, value):
            calls.append(value)
            return 77

    monkeypatch.setitem(app.plugin_manager.operations, "sin", Override)
    for text in ("sin 1", "sin(1)", "sqrt(sin(1))", "export_session('test.json')"):
        app._set_input(text)
        assert not app.preview_text
    assert not calls
    app.run_command("sin(0)")
    assert calls == [0] and app.engine.last_result == 77


def _render(app, monkeypatch, columns, rows, focus):
    """Exercise prompt_toolkit's real layout allocation, including its minimums."""
    from prompt_toolkit.application.current import set_app
    from prompt_toolkit.data_structures import Size

    class Terminal(DummyOutput):
        def get_size(self):
            return Size(rows=rows, columns=columns)

    _size(monkeypatch, columns, rows)
    application = Application(
        layout=Layout(app._build_layout(), focused_element=focus),
        key_bindings=app._create_key_bindings(),
        style=app._style(),
        input=DummyInput(),
        output=Terminal(),
        full_screen=True,
    )
    import asyncio

    async def draw():
        with set_app(application):
            application.renderer.render(application, application.layout)

    asyncio.run(draw())
    screen = application.renderer.last_rendered_screen
    return "\n".join(
        "".join(screen.data_buffer[y][x].char for x in range(columns)) for y in range(rows)
    )


@pytest.mark.parametrize("columns, rows", [(32, 10), (40, 12), (60, 16), (80, 24), (108, 34)])
def test_real_workspace_after_resize(app, monkeypatch, columns, rows):
    _size(monkeypatch, 112, 30)
    app._append_intro()
    screen = _render(app, monkeypatch, columns, rows, app.input)
    assert "7 + 5 * 2" in screen
    assert "❯" in screen
    assert "…" not in screen.splitlines()[1]
    app._set_input("123456789 + " * 10 + "999")
    assert "999" in _render(app, monkeypatch, columns, rows, app.input)


@pytest.mark.parametrize("columns, rows", [(26, 9), (32, 10), (40, 12), (80, 24)])
@pytest.mark.parametrize("view", ["themes", "layout"])
def test_preferences_fit_when_terminal_is_short(app, monkeypatch, view, columns, rows):
    app.set_settings_section(view)
    screen = _render(app, monkeypatch, columns, rows, app.input)
    assert "Window too small" not in screen
    assert "❯" in screen
    assert ("tide" if view == "themes" else "Width") in screen


def test_preference_save_failure_leaves_active_preferences_intact(app, monkeypatch):
    before = app.config.config.copy()

    def fail(*args):
        raise OSError("Disk full")

    monkeypatch.setattr(app.config, "save", fail)
    for change in (
        lambda: app.apply_theme("nord"),
        app.toggle_operations_grouping,
        lambda: app.update_tui_setting("panel_gap", 2),
    ):
        change()
        assert "Disk full" in app.status
        assert app.config.config == before


def test_operation_search_starts_fresh_and_preserves_chain(app):
    app._set_input("sqrt 25 | mul")
    app.operation_search.text = "sin"
    app.start_search()
    assert app.operation_query == app.operation_search.text == ""
    app.operation_search.text = "multiply"
    app.activate_panel_selection()
    assert app.input.text == "sqrt 25 | multiply "
    assert app.input.buffer.cursor_position == len(app.input.text)


def test_search_preserves_infix_draft_and_places_cursor_in_call(app):
    app._set_input("7 + ")
    app.start_search()
    app.operation_search.text = "sqrt"
    app.activate_panel_selection()
    assert app.input.text == "7 + sqrt()"
    assert app.input.buffer.cursor_position == len("7 + sqrt(")


def test_typed_math_and_chart_have_semantic_styles(app):
    from prompt_toolkit.document import Document

    draft = "price * (1 + 2.5e-2) + sqrt(4)"
    tokens = app.input.lexer.lex_document(Document(draft))(0)
    assert "".join(t[1] for t in tokens) == draft
    assert len({t[0] for t in tokens}) >= 3
    chart = "  1 │   ⠘⠤⠊   "
    tokens = app.output.lexer.lex_document(Document(chart))(0)
    assert "".join(t[1] for t in tokens) == chart
    assert any("curve" in t[0] and "⠘" in t[1] for t in tokens)


def test_theme_override_does_not_replace_saved_preference(app, operations):
    app.apply_theme("dark-plus")
    preview = FullScreenInteractiveApp(operations, app.operations_metadata, theme="tide")
    assert preview.theme["title_text"] != app.theme["title_text"]
    preview.update_tui_setting("panel_gap", 2)
    assert TUIConfig(app.config.config_file).get("theme") == "dark-plus"
    preview.run_command("/themes nord")
    assert TUIConfig(app.config.config_file).get("theme") == "nord"
    assert preview.theme["title_text"] == preview.config.theme()["title_text"]


def test_large_landing_screen_previews_a_real_plot(app, monkeypatch):
    screen = _render(app, monkeypatch, 102, 30, app.input)
    assert "plot sin -6 6" in screen
    assert any("\u2800" <= c <= "\u28ff" for c in screen)
    assert "Try a calculation" in screen
    assert not app.history.get_all_entries()


def test_shortcuts_fit_and_emphasize_keys(app, monkeypatch):
    from prompt_toolkit.utils import get_cwidth

    for width in (26, 40, 80, 120):
        _size(monkeypatch, width, 24)
        fragments = app._shortcut_fragments()
        text = "".join(item[1] for item in fragments)
        assert get_cwidth(text) <= width
        assert "Ctrl+F" in text
        assert any("key" in item[0] for item in fragments)


def test_replacing_a_completed_answer_with_a_command_can_be_undone(app):
    app._set_input("5 * 4")
    app.start_search()
    app.operation_search.text = "sqrt"
    app.activate_panel_selection()
    app.input.buffer.undo()
    assert app.input.text == "5 * 4"


def test_selected_operation_shows_its_uncut_usage_in_browser(app, monkeypatch):
    _size(monkeypatch, 80, 24)
    app.operation_search.text = "derivative"
    text = "".join(f[1] for f in app._operations_fragments())
    assert "<coefficient>" in text and "<exponent>" in text and "<variable>" in text


def test_search_can_load_an_editable_example_without_side_effects(app, monkeypatch):
    _size(monkeypatch, 104, 28)
    app.start_search()
    app.operation_search.text = "derivative"
    assert "Tab example" in app._shortcut_help()
    assert "x^3" in "".join(f[1] for f in app._operations_fragments())
    app.insert_example()
    assert app.focus_area == "input"
    assert "x^3" in app.input.text
    assert not app.history.get_all_entries()
    app.submit_input()
    assert not app.status.startswith("Error")


def test_search_example_never_runs_io_during_selection(app, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app.start_search()
    app.operation_search.text = "export_session"
    app.insert_example()
    assert app.input.text.startswith("export_session ")
    assert not (tmp_path / "session.json").exists()


@pytest.mark.parametrize(
    "command,view",
    [
        ("/history", "history"),
        ("/sessions", "sessions"),
        ("/variables", "variables"),
        ("/operations sin", "operations"),
        ("/help log", "help"),
    ],
)
def test_panel_commands_move_keyboard_to_visible_content(app, command, view):
    app.run_command(command)
    assert app.view == view
    assert app.focus_area in {"panel", "search", "history_search"}
    assert "Ctrl+G" in app._shortcut_help()


def test_find_past_calculations_by_value_or_input(app):
    app.run_command("sqrt(144)")
    app.run_command("add 2 3")
    app.run_command("sqrt(81)")
    app._set_input("unfinished + ")
    app.start_history_search()
    assert app.history_search.text == ""
    app.history_search.text = "sqrt"
    assert "add 2 3" not in app._history_text()
    app.move_panel_selection("down")
    app.activate_panel_selection()
    assert app.input.text.strip() == "sqrt(144)"
    assert len(app.history) == 3
    app.start_history_search()
    app.history_search.text = "12"
    assert "sqrt(144)" in app._history_text() and "sqrt(81)" not in app._history_text()
    app.history_search.text = "not present"
    assert "No matching" in app._history_text()
    app.activate_panel_selection()
    app._show_calculator()
    assert app.input.text.strip() == "sqrt(144)"


def test_session_activation_restores_focus_to_tape(app, monkeypatch):
    _size(monkeypatch, 40, 12)
    app.run_command("/session new Work")
    app.run_command("3+4")
    app.run_command("/session new Home")
    app.run_command("/sessions")
    app.move_panel_selection("down")
    app.activate_panel_selection()
    assert app.engine.last_result == 7
    assert app.focus_area == "input"
    assert "3+4" in _render(app, monkeypatch, 40, 12, app.input)


def test_focus_mode_uses_full_width_until_toggled_back(app, monkeypatch):
    screen = _render(app, monkeypatch, 98, 28, app.input)
    assert "Operations  ·" in screen
    app.run_command("/focus")
    screen = _render(app, monkeypatch, 98, 28, app.input)
    assert "Calculation tape" in screen and "Operations  ·" not in screen
    app.start_search()
    assert "Operations  ·" in _render(app, monkeypatch, 98, 28, app.operation_search)
    app._show_calculator()
    assert "Operations  ·" not in _render(app, monkeypatch, 98, 28, app.input)
    app.run_command("/focus")
    assert "Operations  ·" in _render(app, monkeypatch, 98, 28, app.input)


def test_compact_search_never_displays_a_blank_tape_on_return(app, monkeypatch):
    _size(monkeypatch, 44, 12)
    app.run_command("42")
    app.run_command("/history")
    app._focus_input()
    assert "42" in _render(app, monkeypatch, 44, 12, app.input)
    assert "Calculation tape" in _render(app, monkeypatch, 44, 12, app.input)


@pytest.mark.parametrize(
    "cols,rows,focus", [(79, 19, True), (76, 24, False), (50, 18, True), (112, 34, False)]
)
@pytest.mark.parametrize("expression", ["sin -3 3", "exp 50 65"])
def test_real_chart_does_not_wrap_axis_labels(app, monkeypatch, cols, rows, focus, expression):
    _size(monkeypatch, cols, rows)
    if focus:
        app.toggle_focus_mode()
    app.run_command(f"plot {expression}")
    screen = _render(app, monkeypatch, cols, rows, app.input)
    assert "Plotted" in screen
    assert "└" in screen
    width = cols if app._single_column() else cols - app._side_panel_dimension().preferred - 1
    lines = [row[: width - 1].strip() for row in screen.splitlines()]
    start = next(i for i, s in enumerate(lines) if "Plotted" in s)
    end = next(i for i, s in enumerate(lines) if "└" in s)
    assert all(lines[start : end + 2])


def test_bookmark_shortcut_reports_failure_without_exiting(app, monkeypatch):
    def fail(*args):
        raise OSError("Disk full")

    app.run_command("12+2")
    monkeypatch.setattr(app.history, "bookmark_result", fail)
    app.bookmark_latest()
    assert "Disk full" in app.status
    app.run_command("ans*3")
    assert app.engine.last_result == 42


def test_variables_are_an_editable_picker_for_saved_and_local_values(app, monkeypatch):
    app.run_command("persist rate 0.05")
    app.run_command("cost = 0.1 + 0.2")
    app.run_command("def double n = multiply $n 2")
    app._set_input("10 + ")
    app.set_view("variables")
    screen = _render(app, monkeypatch, 91, 24, app.variables_window)
    assert "cost = 0.3" in screen
    assert "0.30000000000000004" not in screen
    assert "This session" in screen and "Saved" in screen
    assert "double(n)" in screen and "rate = 0.05" in screen
    app.move_panel_selection("down")
    app.activate_panel_selection()
    assert app.input.text == "10 + $cost"
    assert app.focus_area == "input"
    assert app.engine.last_result == pytest.approx(0.3)
    app.submit_input()
    assert app.engine.last_result == pytest.approx(10.3)


def test_variable_picker_inserts_at_cursor_and_handles_functions(app):
    app.run_command("def triple n = multiply $n 3")
    app.run_command("5")
    app._set_input("2 * ( + 10)")
    app.input.buffer.cursor_position = 5
    app.set_view("variables")
    app.activate_panel_selection()
    assert app.input.text == "2 * ($ans + 10)"
    app.set_view("variables")
    app.move_panel_selection("down")
    app._set_input("1 + ")
    app.activate_panel_selection()
    assert app.input.text == "1 + triple()"
    app.input.buffer.insert_text("4", fire_event=False)
    app.submit_input()
    assert app.engine.last_result == 13


def test_settings_keyboard_scrolling_and_direct_links(app):
    app.run_command("/settings keys")
    assert app.settings_section == "shortcuts"
    assert "Ctrl+R" in app._side_panel_text()
    assert "Ctrl+F" in app._side_panel_text()
    app.move_menu_selection("down")
    assert app.side_panel.buffer.cursor_position > 0
    app.run_command("/settings layout")
    assert app.settings_section == "layout" and app.menu_focus == "items"
    app.run_command("/settings")
    assert app._settings_text().count("tui.json") == 1
    assert "operations" in app._settings_text().lower()


def test_operation_search_uses_terms_not_incidental_substrings(app):
    app.operation_search.text = "sin"
    names = app._operation_names_for_view()
    assert names[:2] == ["sin", "sinh"] and "asin" in names
    assert "missing_values" not in names
    assert "area_triangle_heron" not in names
    app.operation_search.text = "square root"
    assert "sqrt" in app._operation_names_for_view()
    app.operation_search.text = "data analysis"
    assert "load_data" in app._operation_names_for_view()
    app.operation_search.text = "matrix mult"
    assert "matrix_multiply" in app._operation_names_for_view()


def test_help_does_not_offer_an_inoperative_enter_hint(app):
    app.run_command("/help")
    assert "scroll" in app._shortcut_help()
    assert "Enter select" not in app._shortcut_help()
    app.run_command("/settings")
    assert "←→" in app._shortcut_help()


@pytest.mark.parametrize(
    "draft,expected",
    [
        ("/settings ke", "/settings keys"),
        ("/help sqr", "/help sqrt"),
        ("/themes tid", "/themes tide"),
        ("sqrt($ra", "sqrt($radius"),
        ("1 + sqr", "1 + sqrt"),
        ("2 * ($ra", "2 * ($radius"),
        ("calc = sqr", "calc = sqrt"),
    ],
)
def test_contextual_tab_completion(app, draft, expected):
    app.run_command("radius = 12")
    app._set_input(draft)
    app.complete_input()
    assert app.input.text == expected


def test_compact_status_uses_full_error_label_and_keeps_details_in_tape(app, monkeypatch):
    _size(monkeypatch, 42, 14)
    app.run_command("add 4")
    assert "Usage: add" in app.output.text
    assert app._header_text().strip().endswith("Error")
    assert "…" not in app._header_text()


@pytest.mark.parametrize(
    "warning",
    [
        "History not saved. Disk full",
        "Session not saved. No permission",
        "Could not load saved variables",
        "Export failed",
        "Theme not found: sea",
    ],
)
def test_file_and_preference_failures_have_error_status_color(app, warning):
    app.status = warning
    assert app._title_fragments(106)[-1][0] == "class:title.error"
