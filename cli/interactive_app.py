"""Canonical full-screen interactive app for Math Zen."""

from __future__ import annotations

from datetime import datetime
from functools import wraps
from pathlib import Path
import re
import shlex
import sys
from typing import Any, Callable, Dict, List

from cli.autocompletion import MathOperationCompleter
from cli.command_engine import MathCommandEngine
from cli.examples import example_for
from cli.command_parser import format_operation_usage, search_operations, suggest_operation_names
from utils.results import display_result
from utils.terminal import literal
from cli.tui_config import DEFAULT_THEME_NAME, RESERVED_EDITING_KEYS, TUIConfig
from cli.workspace_panels import workspace_items
from cli.workspace_style import HIGH_CONTRAST, GuideLexer, MathLexer, TapeLexer, ellipsize, fit_line
from utils.history import HistoryManager
from utils.sessions import get_session_manager


SLASH_COMMANDS: Dict[str, str] = {
    "/help": "Show help and shortcuts",
    "/speak": "Dictate into the editor · Esc V or /speak two plus three",
    "/lab": "Explore advanced math or load an example · /lab solve",
    "/learn": "Learn Math Zen at your level · /learn graph",
    "/level": "Choose student, grad, phd or whiz for guidance",
    "/guide": "Open the Field Guide · e.g. /guide graphs",
    "/operations": "Browse and insert math operations",
    "/history": "Show, clear, or insert history entries",
    "/variables": "Inspect saved values and the last answer",
    "/focus": "Toggle a full-width calculation tape",
    "/settings": "Open settings",
    "/themes": "Browse or save a theme, e.g. /themes tide",
    "/sessions": "Manage saved sessions",
    "/session": "Create, open, rename, delete, or switch sessions",
    "/bookmark": "List, save, insert, or delete bookmarks",
    "/export": "Export history as markdown, json, or csv",
    "/sync": "Connect notebooks and history to iCloud Drive",
    "/share": "Save paper art, text or LaTeX from this notebook",
    "/format": "Typeset an equation or the last result",
    "/clear": "Clear the workspace transcript",
    "/quit": "Exit the app",
    "/exit": "Exit the app",
}

LEGACY_APP_COMMAND_HINTS: Dict[str, str] = {
    "help": "/help",
    "guide": "/guide",
    "learn": "/learn",
    "history": "/history",
    "settings": "/settings",
    "config": "/settings",
    "theme": "/themes",
    "themes": "/themes",
    "sessions": "/sessions",
    "session": "/session",
    "s": "/session",
    ":s": "/session",
    ":sn": "/session next",
    ":sp": "/session prev",
    ":sl": "/sessions",
    "bookmark": "/bookmark",
    "export": "/export",
    "sync": "/sync",
    "format": "/format",
    "share": "/share",
    "clear": "/clear",
    "quit": "/quit",
    "exit": "/exit",
}


def guarded_action(action):
    """Keep failed file actions from aborting keyboard and mouse event handlers."""

    @wraps(action)
    def guarded(self, *args, **kwargs):
        try:
            return action(self, *args, **kwargs)
        except (OSError, ValueError, RuntimeError) as exc:
            self.status = f"Action failed: {exc}"
            self._append_output(f"  ! {self.status}")
            self._refresh()

    return guarded


class TUIButton:
    """Button activated by keyboard or a deliberate click."""

    def __init__(
        self,
        text: str,
        handler: Callable[[], None] | None = None,
        width: int = 12,
        selected: Callable[[], bool] | None = None,
    ) -> None:
        from prompt_toolkit.layout.containers import Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.key_binding import KeyBindings
        from prompt_toolkit.layout.containers import WindowAlign

        self.text = text
        self.handler = handler
        self.width = width
        self.selected = selected or (lambda: False)

        kb = KeyBindings()

        @kb.add(" ")
        @kb.add("enter")
        def _(event: Any) -> None:
            if self.handler is not None:
                self.handler()

        self.control = FormattedTextControl(
            self._get_text_fragments,
            key_bindings=kb,
            focusable=True,
        )

        self.window = Window(
            self.control,
            align=WindowAlign.CENTER,
            height=1,
            width=width,
            style=self._get_style,
            dont_extend_width=False,
            dont_extend_height=True,
        )

    def _get_style(self) -> str:
        try:
            from prompt_toolkit.application import get_app

            if get_app().layout.has_focus(self):
                return "class:button.focused"
        except Exception:
            pass
        try:
            if self.selected():
                return "class:button.selected"
        except Exception:
            pass
        return "class:button"

    def _get_text_fragments(self) -> Any:
        from prompt_toolkit.application import get_app
        from prompt_toolkit.mouse_events import MouseEventType
        from prompt_toolkit.utils import get_cwidth

        width = self.width + len(self.text) - get_cwidth(self.text)
        text = f"{self.text:^{max(0, width)}}"

        def mouse_handler(mouse_event: Any) -> None:
            if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                try:
                    get_app().layout.focus(self)
                except Exception:
                    pass
            if self.handler is not None and mouse_event.event_type == MouseEventType.MOUSE_UP:
                self.handler()

        return [
            ("[SetCursorPosition]", ""),
            ("class:button.text", text, mouse_handler),
        ]

    def __pt_container__(self) -> Any:
        return self.window


class ClickableScrollbarMargin:
    """Scrollbar margin used as the visual model for clickable scrollbars."""

    def __init__(
        self,
        display_arrows: bool = False,
        up_arrow_symbol: str = "^",
        down_arrow_symbol: str = "v",
    ) -> None:
        from prompt_toolkit.filters import to_filter

        self.display_arrows = to_filter(display_arrows)
        self.up_arrow_symbol = up_arrow_symbol
        self.down_arrow_symbol = down_arrow_symbol

    def get_width(self, get_ui_content: Callable[[], Any]) -> int:
        return 1

    def create_margin(self, window_render_info: Any, width: int, height: int) -> Any:
        content_height = window_render_info.content_height
        window_height = window_render_info.window_height
        display_arrows = self.display_arrows()

        if display_arrows:
            window_height -= 2

        try:
            fraction_visible = len(window_render_info.displayed_lines) / float(content_height)
            fraction_above = window_render_info.vertical_scroll / float(content_height)
            scrollbar_height = int(min(window_height, max(1, window_height * fraction_visible)))
            scrollbar_top = int(window_height * fraction_above)
        except ZeroDivisionError:
            return []

        def is_scroll_button(row: int) -> bool:
            return scrollbar_top <= row <= scrollbar_top + scrollbar_height

        result: List[Any] = []
        if display_arrows:
            result.extend(
                [
                    (
                        "class:scrollbar.arrow",
                        self.up_arrow_symbol,
                        self._mouse_handler(window_render_info.window, "up"),
                    ),
                    ("class:scrollbar", "\n"),
                ]
            )

        scrollbar_background = "class:scrollbar.background"
        scrollbar_background_start = "class:scrollbar.background,scrollbar.start"
        scrollbar_button = "class:scrollbar.button"
        scrollbar_button_end = "class:scrollbar.button,scrollbar.end"

        for index in range(window_height):
            if is_scroll_button(index):
                if not is_scroll_button(index + 1):
                    result.append((scrollbar_button_end, " "))
                else:
                    result.append((scrollbar_button, " "))
            else:
                if is_scroll_button(index + 1):
                    result.append((scrollbar_background_start, " "))
                else:
                    result.append((scrollbar_background, " "))
            result.append(("", "\n"))

        if display_arrows:
            result.append(
                (
                    "class:scrollbar.arrow",
                    self.down_arrow_symbol,
                    self._mouse_handler(window_render_info.window, "down"),
                )
            )

        return result

    def _mouse_handler(self, window: Any, direction: str) -> Callable[[Any], None]:
        from prompt_toolkit.mouse_events import MouseEventType

        def handler(mouse_event: Any) -> None:
            if mouse_event.event_type not in {MouseEventType.MOUSE_DOWN, MouseEventType.MOUSE_UP}:
                return
            scroll_method = getattr(
                window, "_scroll_up" if direction == "up" else "_scroll_down", None
            )
            if callable(scroll_method):
                scroll_method()
            try:
                from prompt_toolkit.application import get_app

                get_app().invalidate()
            except Exception:
                pass

        return handler


def run_interactive_app(
    plugin_manager: Any,
    operations_metadata: Dict[str, Dict[str, Any]],
    *,
    colors: bool = True,
    high_contrast: bool = False,
    theme: str | None = None,
) -> None:
    """Launch the canonical clickable full-screen interactive app."""

    try:
        app = FullScreenInteractiveApp(
            plugin_manager,
            operations_metadata,
            colors=colors,
            high_contrast=high_contrast,
            theme=theme,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Full-screen interactive mode requires prompt_toolkit. Install project dependencies first."
        ) from exc

    app.run()


def run_full_screen_tui(
    plugin_manager: Any, operations_metadata: Dict[str, Dict[str, Any]]
) -> None:
    """Compatibility launcher for the old full-screen TUI name."""

    run_interactive_app(plugin_manager, operations_metadata)


class FullScreenInteractiveApp:
    """Prompt-toolkit full-screen command workspace for Math Zen."""

    def __init__(
        self,
        plugin_manager: Any,
        operations_metadata: Dict[str, Dict[str, Any]],
        *,
        colors: bool = True,
        high_contrast: bool = False,
        theme: str | None = None,
    ) -> None:
        from prompt_toolkit.layout.dimension import Dimension
        from prompt_toolkit.layout.containers import Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.widgets import Label, TextArea

        self.Button = TUIButton
        self.Label = Label
        self.TextArea = TextArea

        self.colors = colors
        self.high_contrast = high_contrast
        self.plugin_manager = plugin_manager
        self.operations_metadata = operations_metadata
        self.session_manager = get_session_manager()
        self.config = TUIConfig(self.session_manager.config_dir / "tui.json")
        if theme and theme not in self.config.get("themes"):
            raise ValueError(
                f"Unknown theme {theme!r}. Use /themes in the calculator to browse themes."
            )
        self.theme = self.config.theme(theme)
        self.theme_override = theme
        self.quick_commands = self.config.quick_commands(operations_metadata)
        self.history = HistoryManager(
            max_entries=self.config.get("history_limit", 300),
            history_file=self.session_manager.config_dir / "history.json",
        )
        self.engine = MathCommandEngine(
            plugin_manager,
            operations_metadata,
            history=self.history,
            session_manager=self.session_manager,
        )

        self.view = "operations"
        self.operation_query = ""
        self.settings_section = "about"
        self.settings_tabs = ["themes", "layout", "shortcuts", "behavior", "about"]
        self.menu_items = [
            "operations",
            "history",
            "sessions",
            "variables",
            "settings",
            "help",
            "export",
        ]
        self.menu_index = 0
        self.settings_tab_index = 0
        self.menu_focus = "tabs"
        self.theme_index = 0
        self.layout_index = 0
        self.operation_index = 0
        self._operation_list_key = None
        self._operation_list: List[str] = []
        self._operation_display_key = None
        self._operation_display: List[Any] = []
        self.history_index = 0
        self.session_index = 0
        self.variable_index = 0
        self.export_index = 0
        self.favorite_index = 0
        self.more_operation_index = 0
        self.more_operations_open = False
        self.input_help_visible = False
        self.focus_area = "input"
        self.focus_cycle = self._configured_focus_cycle()
        from core.variables import get_variable_store

        self.status = (
            self.config.warning
            or self.history.warning
            or self.session_manager.warning
            or get_variable_store().warning
            or "Ready"
        )
        self.output_lines: List[str] = []
        self._compact_panel = False
        self.focus_mode = False
        self._recall_offset = 0
        self._input_draft = ""
        self.preview_text = ""
        self.help_query = ""
        self._showing_intro = False

        self.output = TextArea(
            text="",
            read_only=True,
            scrollbar=False,
            focusable=True,
            height=Dimension(weight=1),
            wrap_lines=True,
            lexer=TapeLexer(operations_metadata),
            style="class:output",
        )
        self.input = TextArea(
            height=1,
            multiline=False,
            prompt="  ❯ ",
            completer=MathOperationCompleter(
                operations_metadata, self.session_manager, themes=self.config.get("themes")
            ),
            complete_while_typing=False,
            accept_handler=lambda _: self.submit_input(),
            focus_on_click=True,
            wrap_lines=False,
            lexer=MathLexer(operations_metadata),
            style="class:input",
        )
        self.input.buffer.on_text_changed += self._input_text_changed
        self.input_help_control = FormattedTextControl(
            self._input_help_fragments,
            focusable=False,
        )
        self.input_help_window = Window(
            self.input_help_control,
            height=2,
            style="class:input.help",
            wrap_lines=True,
        )
        self.side_panel = TextArea(
            text="",
            read_only=True,
            scrollbar=False,
            focusable=True,
            height=Dimension(weight=1),
            wrap_lines=True,
            focus_on_click=True,
            style="class:side",
            lexer=GuideLexer(operations_metadata),
        )
        self.variables_window = Window(
            FormattedTextControl(self._variable_fragments, focusable=True),
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.operations_control = FormattedTextControl(
            self._operations_fragments,
            focusable=True,
        )
        self.operations_window = Window(
            self.operations_control,
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.history_control = FormattedTextControl(
            self._history_fragments,
            focusable=True,
        )
        self.history_window = Window(
            self.history_control,
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.sessions_control = FormattedTextControl(
            self._sessions_fragments,
            focusable=True,
        )
        self.sessions_window = Window(
            self.sessions_control,
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.export_control = FormattedTextControl(
            self._export_fragments,
            focusable=True,
        )
        self.export_window = Window(
            self.export_control,
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.operation_search = TextArea(
            height=1,
            multiline=False,
            prompt="  Find  › ",
            focus_on_click=True,
            wrap_lines=False,
            style="class:search",
        )
        self.operation_search.buffer.on_text_changed += self._operation_search_changed
        self.preference_window = Window(
            FormattedTextControl(self._preference_fragments, focusable=True),
            height=Dimension(weight=1),
            style="class:side",
            wrap_lines=False,
        )
        self.history_search = TextArea(
            height=1,
            multiline=False,
            prompt="  Find  › ",
            focus_on_click=True,
            wrap_lines=False,
            style="class:search",
        )
        self.history_search.buffer.on_text_changed += self._history_query_changed
        self.settings_tabs_control = FormattedTextControl(
            self._settings_tab_fragments,
            focusable=True,
        )
        self.settings_tabs_window = Window(
            self.settings_tabs_control,
            height=1,
            style="class:settings.tabs",
        )
        self.nav_control = FormattedTextControl(
            self._nav_fragments,
            focusable=True,
        )
        self.nav_window = Window(self.nav_control, height=1, style=self._nav_style)
        self.favorites_control = FormattedTextControl(
            self._favorite_fragments,
            focusable=True,
        )
        self.favorites_window = Window(
            self.favorites_control,
            height=1,
            style="class:favorites",
        )
        self.more_operations_control = FormattedTextControl(
            self._more_operations_fragments,
            focusable=True,
        )
        self.more_operations_window = Window(
            self.more_operations_control,
            height=Dimension(preferred=8, min=4, max=10),
            style="class:more.popup",
            wrap_lines=False,
        )

        self._restore_workspace()
        self._update_panel_text()

    def run(self) -> None:
        from prompt_toolkit import Application
        from prompt_toolkit.output import ColorDepth
        from prompt_toolkit.layout import Layout

        app = Application(
            layout=Layout(self._build_layout(), focused_element=self.input),
            key_bindings=self._create_key_bindings(),
            style=self._style(),
            full_screen=True,
            before_render=self._sync_focus,
            color_depth=None if self.colors else ColorDepth.DEPTH_1_BIT,
            mouse_support=True,
        )
        self.app = app
        app.run()

    def _sync_focus(self, app: Any) -> None:
        # A direct mouse click can move the toolkit's cursor without a shortcut.
        for field, area in (
            (self.input, "input"),
            (self.operation_search, "search"),
            (self.history_search, "history_search"),
        ):
            if app.layout.has_focus(field):
                self.focus_area = area
                self._compact_panel = area != "input"
                break

    def submit_input(self) -> bool:
        text = self.input.text.strip()
        self.input.text = ""
        self._recall_offset = 0
        if text:
            self.run_command(text)
            if self.status.startswith("Error:"):
                self._set_input(text)
        return True

    def _set_input(self, text: str) -> None:
        self.input.text = literal(text)
        self.input.buffer.cursor_position = len(self.input.text)

    def recall_input(self, direction: int) -> None:
        """Browse the current session without losing an unfinished calculation."""
        commands = self.session_manager.get_current_commands()
        if not self._recall_offset:
            self._input_draft = self.input.text
        self._recall_offset = max(0, min(len(commands), self._recall_offset - direction))
        self._set_input(
            commands[-self._recall_offset]["command"] if self._recall_offset else self._input_draft
        )

    def _restore_workspace(self) -> None:
        self.engine.restore_answer()
        self._show_calculator()
        self._recall_offset = 0
        self._compact_panel = False
        self.output_lines = []
        self.output.text = ""
        entries = self.session_manager.get_current_commands()
        if not entries:
            self._append_intro()
            return
        self._showing_intro = False
        limit = int(self.config.get("history_limit", 300))
        for entry in entries[-limit:]:
            self.output_lines.extend(
                [f"  › {literal(entry['command'])}", f"  = {literal(display_result(entry['result']))}"]
            )
        self._render_transcript()

    def run_command(self, text: str) -> None:
        if text.startswith("/"):
            try:
                self._handle_slash_command(text)
            except (OSError, ValueError, RuntimeError) as exc:
                self.status = f"Action failed: {exc}"
                self._append_output(f"  ! {self.status}")
            self._refresh()
            return

        self._show_calculator()
        self._append_output(f"  › {text}")
        legacy_hint = self._legacy_app_command_hint(text)
        if legacy_hint:
            self.status = legacy_hint
            self._append_output(f"  {legacy_hint}")
            self._refresh()
            return

        tape = self.engine.synced_tape_revision
        try:
            from utils.plotting import plot_area

            # A scrollbar and the cursor cell must stay outside the graph.
            width = self._terminal_columns() - 2
            if not self._single_column():
                width -= self._side_panel_dimension().preferred + min(
                    4, self.config.get("panel_gap")
                )
            height = self._terminal_rows() - self._command_bar_height() - 7
            with plot_area(width, height):
                execution = self.engine.execute(text)
            result = display_result(execution.result)
        except Exception as exc:
            if tape != self.engine.synced_tape_revision:
                self._restore_workspace()
                self._append_output(f"  › {text}")
            message = str(exc)
            if message.startswith("Unknown operation: "):
                matches = suggest_operation_names(
                    message.split(": ", 1)[1], self.operations_metadata
                )
                if matches:
                    message += f". Did you mean {matches[0]}?"
            self.status = f"Error: {message}"
            self._append_output(f"  ! {message}")
        else:
            self.history_index = 0
            refreshed = tape != self.engine.synced_tape_revision
            if execution.kind == "import" or refreshed:
                self._restore_workspace()
                if execution.kind == "info":
                    self._append_output(f"  › {text}")
            self.status = {"import": "Session imported", "info": "Ready"}.get(
                execution.kind,
                f"✓ Saved {execution.kind}" if self._terminal_columns() >= 70 else "✓ Saved",
            )
            if not refreshed or execution.kind in {"import", "info"} or "Session not saved" in execution.warning:
                self._append_output(f"  = {result}")
            from utils.results import math_details
            for line in math_details(execution.result):
                self._append_output(f"  · {line}")
            if execution.kind in {"command", "expression"} and self._study_level != "whiz":
                from cli.study import coaching
                for step in coaching(text, execution.result, self._study_level, self.operations_metadata):
                    self._append_output(f"  · {step}")
            if execution.warning:
                self.status = execution.warning
                self._append_output(f"  ! {execution.warning}")
        self._refresh()

    def _show_calculator(self) -> None:
        self._compact_panel = False
        self.more_operations_open = False
        if self.view == "settings":
            self.view = "operations"
            self.menu_index = 0
        self._focus_input()

    def _single_column(self) -> bool:
        return self.focus_mode or self._terminal_columns() < 76

    def toggle_focus_mode(self) -> None:
        self.focus_mode = not self.focus_mode
        self._show_calculator()
        self.status = "Full-width tape" if self.focus_mode else "Auto layout"
        self._refresh()

    def start_history_search(self) -> None:
        from prompt_toolkit.application import get_app_or_none

        self.view = "history"
        self.menu_index = self.menu_items.index("history")
        self._compact_panel = True
        self.focus_area = "history_search"
        self.history_index = 0
        self.history_search.text = ""
        self.status = "Search history"
        app = get_app_or_none()
        if app is not None:
            app.layout.focus(self.history_search)
        self._refresh()

    def _history_query_changed(self, _: Any) -> None:
        self.history_index = 0
        self._refresh()

    def start_search(self) -> None:
        from prompt_toolkit.application import get_app_or_none

        self.view = "operations"
        self.menu_index = 0
        self._compact_panel = True
        self.focus_area = "search"
        self.operation_search.text = ""
        self.operation_index = 0
        self.status = "Search operations"
        app = get_app_or_none()
        if app is not None:
            app.layout.focus(self.operation_search)
        self._refresh()

    def insert_text(self, text: str) -> None:
        if self.input.text and not self.input.text.endswith(" "):
            self.input.text = f"{self.input.text} "
        self.input.text = f"{self.input.text}{text}"
        self.input.buffer.cursor_position = len(self.input.text)
        self._focus_input()

    def insert_command(self, command: str) -> None:
        """Insert a browser choice into the current pipeline or expression."""
        self._compact_panel = False
        self.input.buffer.save_to_undo_stack()
        draft = self.input.text
        if command in self.operations_metadata and self.view == "operations":
            before, pipe, stage = draft.rpartition("|")
            if pipe and re.fullmatch(r"\s*\w*\s*", stage):
                self._set_input(f"{before.rstrip()} | {command} ")
            elif re.search(r"[-+*/×÷^%=,(]\s*\w*$", draft):
                prefix = re.sub(r"\w*$", "", draft)
                self._set_input(f"{prefix}{command}()")
                self.input.buffer.cursor_left()
            else:
                self._set_input(f"{command} ")
        else:
            self._set_input(f"{command} ")
        self._focus_input()

    def insert_example(self) -> None:
        """Put a concrete example in the editor for review, without running it."""
        name = self._selected_operation_name()
        if not name:
            return
        example = example_for(name, self.operations_metadata[name])
        if not example:
            self.insert_command(name)
            return
        self.input.buffer.save_to_undo_stack()
        self._show_calculator()
        self._set_input(example)
        self.status = "Edit example or press Enter"
        self._refresh()

    def complete_input(self) -> None:
        from prompt_toolkit.completion import CompleteEvent

        completion = None
        if self.input.buffer.complete_state and self.input.buffer.complete_state.current_completion:
            completion = self.input.buffer.complete_state.current_completion
            self.input.buffer.complete_state = None

        completions = (
            []
            if completion is not None
            else list(
                self.input.buffer.completer.get_completions(
                    self.input.document,
                    CompleteEvent(completion_requested=True),
                )
            )
            if self.input.buffer.completer
            else []
        )
        if not completions:
            if completion is None:
                self.status = "No completion available"
                self._refresh()
                return
        else:
            completion = completions[0]
        self._apply_completion(completion)
        self._refresh()

    def _input_text_changed(self, _: Any) -> None:
        preview = self.engine.preview(self.input.text)
        self.preview_text = display_result(preview) if preview is not None else ""
        if self.input.text != "/" or self.input.buffer.cursor_position != 1:
            return
        if self.input.buffer.complete_state:
            return
        try:
            self.input.buffer.start_completion(select_first=False)
        except RuntimeError:
            pass

    def toggle_input_help(self) -> None:
        self.input_help_visible = not self.input_help_visible
        self.status = "Input help shown" if self.input_help_visible else "Input help hidden"
        self._refresh()

    def set_view(self, view: str) -> None:
        self._compact_panel = True
        self.help_query = ""
        self.view = view
        if view == "themes":
            self.settings_section = "themes"
            self.view = "settings"
            self.settings_tab_index = self.settings_tabs.index("themes")
            self.theme_index = self._active_theme_index()
            self.menu_focus = "items"
        elif view == "settings":
            if self.settings_section not in self.settings_tabs:
                self.settings_section = "about"
            self.settings_tab_index = self.settings_tabs.index(self.settings_section)
            self.menu_focus = "tabs"
        elif view == "variables":
            self.variable_index = 0
        elif view == "history":
            self.history_search.text = ""
        elif view == "operations":
            self.operation_query = ""
            self._sync_operation_search()
        if view in self.menu_items:
            self.menu_index = self.menu_items.index(view)
        self.status = f"Showing {view}"
        self._focus_panel()
        self._refresh()

    def set_settings_section(self, section: str) -> None:
        if section == "keys":
            section = "shortcuts"
        if section == "reload":
            self.reload_config()
            return

        self.view = "settings"
        self.settings_section = section
        if section in self.settings_tabs:
            self.settings_tab_index = self.settings_tabs.index(section)
        self.menu_focus = "items" if section in {"themes", "layout"} else "tabs"
        self.status = f"Settings: {section}"
        self._focus_panel()
        self._refresh()

    def _save_preference(self, key: str, value: Any) -> bool:
        candidate = {**self.config.config, key: value}
        try:
            self.config.save(candidate)
        except (OSError, ValueError) as exc:
            self.status = f"Error: {exc}"
            self._refresh()
            return False
        self.config.config = candidate
        return True

    def apply_theme(self, theme_name: str) -> None:
        if theme_name not in self.config.get("themes", {}):
            self.status = f"Theme not found: {theme_name}"
            self._refresh()
            return

        if not self._save_preference("theme", theme_name):
            return
        self.theme_override = None
        self.theme = self.config.theme()
        self.theme_index = self._active_theme_index()
        self._replace_theme_line()
        self.status = f"Theme changed to {theme_name}"
        try:
            self.app.style = self._style()
        except Exception:
            pass
        self._focus_after_settings_change()
        self._refresh()

    def reload_config(self) -> None:
        self.config = TUIConfig(self.config.config_file)
        self.theme_override = None
        self.theme = self.config.theme()
        self.quick_commands = self.config.quick_commands(self.operations_metadata)
        self.input.buffer.completer.themes = self.config.get("themes")
        self.focus_cycle = self._configured_focus_cycle()
        self.theme_index = self._active_theme_index()
        self._replace_theme_line()
        self.status = self.config.warning or "Reloaded TUI config"
        try:
            self.app.style = self._style()
        except Exception:
            pass
        self._focus_after_settings_change()
        self._refresh()

    def update_tui_setting(self, key: str, value: Any) -> None:
        if not self._save_preference(key, value):
            return
        self.status = f"Updated {key} = {value}"
        self._focus_after_settings_change()
        self._refresh()

    def _focus_after_settings_change(self) -> None:
        if self.view == "settings":
            if self.settings_section in {"themes", "layout"}:
                self.menu_focus = "items"
            self._focus_panel()
        else:
            self._focus_input()

    def _sync_notebook_action(self) -> None:
        tape = self.engine.synced_tape_revision
        if warning := self.engine.sync_if_enabled():
            self.status = warning
        if tape != self.engine.synced_tape_revision:
            self._restore_workspace()

    @guarded_action
    def new_session(self) -> None:
        name = f"Session {datetime.now().strftime('%b %d, %H:%M')}"
        self.session_manager.create_session(name)
        self._restore_workspace()
        self.status = f"Created {name}"
        self._sync_notebook_action()
        self._refresh()

    @guarded_action
    def open_session(self, session_id: str) -> None:
        session = self.session_manager.load_session(session_id)
        if session:
            self._restore_workspace()
            self.status = f"Opened {session['name']}"
        else:
            self.status = "Session not found"
        self._refresh()

    @guarded_action
    def next_session(self) -> None:
        session_id = self.session_manager.next_session()
        if session_id:
            self._restore_workspace()
            info = self.session_manager.get_current_session_info()
            self.status = f"Switched to {info['name']}"
        else:
            self.status = "No other session available"
        self._refresh()

    @guarded_action
    def previous_session(self) -> None:
        session_id = self.session_manager.previous_session()
        if session_id:
            self._restore_workspace()
            info = self.session_manager.get_current_session_info()
            self.status = f"Switched to {info['name']}"
        else:
            self.status = "No other session available"
        self._refresh()

    @guarded_action
    def bookmark_latest(self) -> None:
        entries = self.history.get_all_entries()
        if not entries:
            self.status = "Nothing to bookmark yet"
            self._refresh()
            return
        name = f"bookmark_{datetime.now().strftime('%H%M%S')}"
        self.history.bookmark_result(0, name)
        self.status = f"Bookmarked latest result as {name}"
        self._sync_notebook_action()
        self._refresh()

    def export_markdown(self) -> None:
        self.export_history("markdown")

    @guarded_action
    def export_history(self, export_format: str = "markdown", path_text: str | None = None) -> None:
        export_format = export_format.lower()
        extension = {"markdown": "md", "json": "json", "csv": "csv"}.get(export_format)
        if extension is None:
            self.status = "Export format must be markdown, json, or csv"
            self._append_output(f"  ! {self.status}")
            self._refresh()
            return

        if path_text:
            path = Path(path_text).expanduser()
        else:
            configured_base = str(self.config.get("export_directory", "~"))
            base = Path.home() if configured_base == "~" else Path(configured_base).expanduser()
            path = base / f"math_cli_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{extension}"
        path.parent.mkdir(parents=True, exist_ok=True)

        exporters = {
            "markdown": self.history.export_to_markdown,
            "json": self.history.export_to_json,
            "csv": self.history.export_to_csv,
        }
        if exporters[export_format](path):
            self.status = f"Exported history to {path}"
            self._append_output(f"# Exported history to {path}")
        else:
            self.status = "Export failed"
        self._refresh()

    @guarded_action
    def clear_current_session(self) -> None:
        self.session_manager.clear_current_session()
        self._restore_workspace()
        self.status = "Cleared current session"
        self._sync_notebook_action()
        self._append_output("# Current session cleared")
        self._refresh()

    def clear_variables(self) -> None:
        self.run_command("clear_vars")

    def _handle_slash_command(self, text: str) -> None:
        try:
            parts = shlex.split(text)
        except ValueError as exc:
            self.status = f"Slash command error: {exc}"
            self._append_output(f"  ! {self.status}")
            return

        if not parts:
            return

        command = parts[0].lower()
        args = parts[1:]

        if command in {"/sync", "/format", "/share"}:
            self._notebook_action(command[1:], args)
            return
        handlers = {
            "/help": self._slash_help,
            "/guide": self._slash_guide,
            "/learn": self._slash_learn,
            "/speak": self._slash_speak,
            "/lab": self._slash_lab,
            "/level": self._slash_level,
            "/operations": self._slash_operations,
            "/history": self._slash_history,
            "/variables": lambda args: self.set_view("variables"),
            "/focus": lambda args: self.toggle_focus_mode(),
            "/settings": self._slash_settings,
            "/themes": self._slash_themes,
            "/sessions": self._slash_sessions,
            "/session": self._slash_session,
            "/bookmark": self._slash_bookmark,
            "/export": self._slash_export,
            "/clear": self._slash_clear,
            "/quit": self._slash_quit,
            "/exit": self._slash_quit,
        }

        handler = handlers.get(command)
        if handler is None:
            self.status = f"Unknown slash command: {command}"
            self._append_output(f"! {self.status}. Try /help.")
            return
        handler(args)
        if command in ("/session", "/bookmark", "/sessions"):
            self._sync_notebook_action()

    @guarded_action
    def _notebook_action(self, name, args):
        from cli.notebooks import run

        message = run(
            name, args, self.session_manager, self.history, self.config.get("export_directory", "~")
        )
        if name == "sync" and args and args[0] in ("on", "now"):
            self._restore_workspace()
        else:
            self._show_calculator()
        self.status = message.splitlines()[0] if message else "Ready"
        for line in message.splitlines():
            self._append_output("  " + line)

    def _legacy_app_command_hint(self, text: str) -> str | None:
        first = text.split(maxsplit=1)[0].lower() if text.strip() else ""
        slash_command = LEGACY_APP_COMMAND_HINTS.get(first)
        if slash_command:
            return f"Use {slash_command} in interactive mode."
        return None

    @property
    def _study_level(self) -> str:
        return self.config.get("study_level", "student")

    @guarded_action
    def _slash_level(self, args: List[str]) -> None:
        from cli.study import LEVELS, level_key

        if not args:
            self._show_calculator()
            for key, (title, detail) in LEVELS.items():
                marker = "●" if key == self._study_level else " "
                self._append_output(f"  {marker} /level {key:<8} {title} · {detail}")
            return
        level = level_key(" ".join(args))
        if not self._save_preference("study_level", level):
            return
        if level == "whiz":
            self.input_help_visible = False
        if self._showing_intro:
            self._append_intro()
        else:
            self.output_lines = [line for line in self.output_lines if not line.startswith("  · ")]
            self._render_transcript()
        self.status = " · ".join(LEVELS[level])

    @guarded_action
    def _slash_speak(self, args: List[str]) -> None:
        from cli.speech import draft

        formula = draft(args)
        self._show_calculator()
        buffer = self.input.buffer
        if buffer.selection_state is not None:
            buffer.cut_selection()
        buffer.insert_text(formula, fire_event=False)
        self.status = "Voice draft · edit, then press Enter to calculate"
        self._refresh()

    @guarded_action
    def _slash_lab(self, args: List[str]) -> None:
        from cli.study import TOPICS, lab_example, overview, point_readout

        self._show_calculator()
        if args[:1] == ["point"]:
            lines = point_readout(args[1:], self._study_level, interactive=True)
            for i, line in enumerate(lines):
                self._append_output(("  · " if i and len(args) > 1 else "  ") + line)
            return
        query = " ".join(args).lower()
        if query in self.operations_metadata and query not in TOPICS:
            example = lab_example(query, self.operations_metadata[query])
            if example:
                self._set_input(example)
                self.status = "Example ready to edit"
                return
        for line in overview(query, interactive=True):
            self._append_output("  " + line)

    @guarded_action
    def _slash_learn(self, args: List[str]) -> None:
        from cli.learn import lesson_topic, practice, printable

        topic = lesson_topic(" ".join(args))
        app = getattr(self, "app", None)
        if not app or not app.is_running or topic == "--list":
            for line in printable(topic).splitlines():
                self._append_output("  " + line)
            return

        from prompt_toolkit.application import run_in_terminal

        async def open_lessons() -> None:
            try:
                example = await run_in_terminal(
                    lambda: practice(topic, self.config, edit=True, colors=self.colors),
                    in_executor=True,
                )
                if self._study_level == "whiz":
                    self.input_help_visible = False
                if self._showing_intro:
                    self._append_intro()
                self.status = "Practice closed · /learn to return"
                if example and not self.input.text:
                    self._set_input(example)
                    self.status = "Example ready · Enter to calculate"
            except (OSError, ValueError, RuntimeError):
                self.status = "Cannot open practice. Use math learn --plain at a shell."
            finally:
                self._refresh()

        app.create_background_task(open_lessons())

    def _slash_guide(self, args: List[str]) -> None:
        from cli.field_guide import guide

        message = guide(args)
        self.status = message.splitlines()[0]
        for line in message.splitlines():
            self._append_output("  " + line)
        self._refresh()

    def _contextual_guide(self) -> None:
        # Only pass the resolved operation name, never the text in the editor.
        if self.view == "help" and self.help_query in self.operations_metadata:
            topic = self.help_query
        elif self.focus_area in {"search", "panel"} and self.view == "operations":
            topic = self._selected_operation_name()
        else:
            topic = self._input_help_operation()
        self._slash_guide([topic or "terminal"])

    def _slash_help(self, args: List[str]) -> None:
        self.set_view("help")
        query = " ".join(args).strip()
        self.help_query = query
        self.status = f"Help: {query}" if query else "Showing help"
        if query:
            self._append_output(f"# Help search: {query}")

    def _slash_operations(self, args: List[str]) -> None:
        self.set_view("operations")
        self.operation_query = " ".join(args).strip().lower()
        self._sync_operation_search()
        self.operation_index = 0
        self.status = (
            f"Operations matching {self.operation_query}"
            if self.operation_query
            else "Showing operations"
        )

    def _slash_history(self, args: List[str]) -> None:
        if not args:
            self.set_view("history")
            return
        if args[0].lower() == "clear":
            self.history.clear()
            self.status = "History cleared"
            self._append_output("# History cleared")
            return
        if args[0].isdigit():
            entry = self.history.get_entry(int(args[0]) - 1)
            if entry:
                self.insert_command(str(entry["command"]))
                self.status = f"Inserted history entry {args[0]}"
            else:
                self.status = f"History entry not found: {args[0]}"
            return
        self.status = "Usage: /history [clear|<index>]"
        self._append_output(f"  ! {self.status}")

    def _slash_settings(self, args: List[str]) -> None:
        if args:
            section = args[0].casefold()
            if section not in {*self.settings_tabs, "keys", "reload"}:
                raise ValueError("Use /settings themes, layout, keys, behavior, about or reload")
            self.set_settings_section(section)
            return
        self.settings_section = "about"
        self.set_view("settings")

    def _slash_themes(self, args: List[str]) -> None:
        if args:
            self.apply_theme(" ".join(args))
        else:
            self.set_view("themes")

    def _slash_sessions(self, args: List[str]) -> None:
        self.set_view("sessions")

    def _slash_session(self, args: List[str]) -> None:
        if not args or args[0].lower() == "current":
            info = self.session_manager.get_current_session_info()
            if info:
                self.status = f"Current session: {info['name']}"
                self._append_output(
                    f"# Current session: {info['name']} ({info['command_count']} commands)"
                )
            else:
                self.status = "No active session"
            return

        action = args[0].lower()
        rest = args[1:]
        if action == "new":
            name = " ".join(rest).strip() or None
            session_id = self.session_manager.create_session(name)
            info = self.session_manager.get_current_session_info()
            self._restore_workspace()
            self.status = f"Created {info['name']}" if info else f"Created {session_id}"
            return
        if action == "open" and rest:
            self.open_session(" ".join(rest))
            return
        if action == "next":
            self.next_session()
            return
        if action in {"prev", "previous"}:
            self.previous_session()
            return
        if action == "rename" and rest:
            info = self.session_manager.get_current_session_info()
            if info and self.session_manager.rename_session(info["id"], " ".join(rest)):
                self.status = f"Renamed session to {' '.join(rest)}"
                self._append_output(f"# {self.status}")
            else:
                self.status = "Could not rename current session"
            return
        if action == "delete" and rest:
            target = " ".join(rest)
            self.status = (
                f"Deleted session {target}"
                if self.session_manager.delete_session(target)
                else f"Could not delete session {target}"
            )
            self._append_output(f"# {self.status}")
            return
        if action == "clear":
            self.clear_current_session()
            return
        self.status = "Usage: /session current|new <name>|open <name>|next|prev|rename <name>|delete <name>|clear"
        self._append_output(f"  ! {self.status}")

    def _slash_bookmark(self, args: List[str]) -> None:
        action = args[0].lower() if args else "list"
        if action == "list":
            bookmarks = self.history.list_bookmarks()
            self.status = f"{len(bookmarks)} bookmark(s)"
            self._append_output(self._bookmarks_text())
            return
        if action == "save" and len(args) >= 3 and args[1].isdigit():
            index = int(args[1]) - 1
            name = " ".join(args[2:])
            if self.history.get_entry(index):
                self.history.bookmark_result(index, name)
                self.status = f"Saved bookmark {name}"
            else:
                self.status = f"History entry not found: {args[1]}"
            return
        if action == "get" and len(args) >= 2:
            name = " ".join(args[1:])
            bookmark = self.history.get_bookmark(name)
            if bookmark:
                self.insert_command(str(bookmark["command"]))
                self.status = f"Inserted bookmark {name}"
            else:
                self.status = f"Bookmark not found: {name}"
            return
        if action == "delete" and len(args) >= 2:
            name = " ".join(args[1:])
            self.status = (
                f"Deleted bookmark {name}"
                if self.history.delete_bookmark(name)
                else f"Bookmark not found: {name}"
            )
            return
        self.status = "Usage: /bookmark list|save <history_index> <name>|get <name>|delete <name>"
        self._append_output(f"  ! {self.status}")

    def _slash_export(self, args: List[str]) -> None:
        export_format = args[0] if args else "markdown"
        path_text = " ".join(args[1:]) or None
        self.export_history(export_format, path_text)

    def _slash_clear(self, args: List[str]) -> None:
        self.output_lines = []
        self._showing_intro = False
        self.output.text = ""
        self.status = "Workspace cleared"

    def _slash_quit(self, args: List[str]) -> None:
        self.status = "Exiting"
        try:
            self.app.exit()
        except Exception:
            pass

    def _build_layout(self) -> Any:
        from prompt_toolkit.layout.containers import (
            ConditionalContainer,
            DynamicContainer,
            Float,
            FloatContainer,
            HSplit,
        )
        from prompt_toolkit.filters import Condition

        title = DynamicContainer(self._build_title)
        nav = DynamicContainer(self._build_nav)
        workspace = DynamicContainer(self._build_workspace)
        command_bar = DynamicContainer(self._build_command_bar)
        base_layout = HSplit([title, nav, workspace, command_bar], style="class:workspace")
        return FloatContainer(
            content=base_layout,
            floats=[
                Float(
                    content=ConditionalContainer(
                        DynamicContainer(self._build_more_operations_popup),
                        filter=Condition(lambda: self.more_operations_open),
                    ),
                    left=1,
                    right=1,
                    bottom=self._command_bar_height(),
                    height=self._more_popup_height,
                    z_index=20,
                )
            ],
        )

    def _build_title(self) -> Any:
        from prompt_toolkit.layout.containers import HSplit, Window
        from prompt_toolkit.layout.controls import FormattedTextControl

        return HSplit(
            [
                Window(
                    FormattedTextControl(self._title_fragments),
                    height=1,
                    style="class:title",
                    wrap_lines=False,
                )
            ]
        )

    def _build_header(self) -> Any:
        return self.Label(
            self._header_text,
            style="class:header",
        )

    def _build_nav(self) -> Any:
        self.nav_window.height = min(
            max(1, self._terminal_rows() // 12), int(self.config.get("nav_height", 1))
        )
        return self.nav_window

    def _nav_style(self) -> str:
        return "class:nav.focused" if self.focus_area == "nav" else "class:nav"

    def _nav_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        fragments: List[Any] = []
        columns = self._terminal_columns()
        labels = self._nav_labels(columns)
        tab_count = len(self.menu_items)
        base_width = max(1, columns // max(1, tab_count))
        remainder = columns % max(1, tab_count)
        used_width = 0
        for index, view in enumerate(self.menu_items):
            selected = self.view == view or (view == "settings" and self.view == "settings")
            focused = self.focus_area == "nav" and self.menu_index == index
            style = "class:nav.item.selected" if selected or focused else "class:nav.item"
            width = base_width + (1 if index < remainder else 0)
            label = self._nav_tab_text(labels[view], width)
            used_width += len(label)

            def mouse_handler(
                mouse_event: Any, selected_view: str = view, selected_index: int = index
            ) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.menu_index = selected_index
                    self.focus_area = "nav"
                    self._focus_nav()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self.set_view(selected_view)

            fragments.append((style, label, mouse_handler))
        if used_width < columns:
            fragments.append(("class:nav.spacer", " " * (columns - used_width)))
        return fragments

    def _build_workspace(self) -> Any:
        from prompt_toolkit.layout.containers import VSplit, Window

        if self.view == "settings":
            return self._build_settings_panel(full_width=True)
        if self._showing_intro and self.output_lines != self._intro_lines():
            self._append_intro()

        if self._single_column() and self._compact_panel:
            return self._build_side_panel()
        tape = self._panel(
            self._with_scrollbar(self.output, self.output.window, "transcript"),
            "Calculation tape",
            style=self._panel_style("panel.output"),
        )
        if self._single_column():
            return tape
        gap = min(4, max(1, int(self.config.get("panel_gap", 1))))
        return VSplit(
            [tape, Window(width=gap, char=" ", style="class:gutter"), self._build_side_panel()],
            style="class:workspace",
        )

    def _build_body(self) -> Any:
        return self._build_workspace()

    def _build_command_bar(self) -> Any:
        from prompt_toolkit.layout.containers import HSplit, Window

        # Fixed-height rows keep the editor visible even when suggestions and
        # inline help are open in a short terminal.
        children: List[Any] = []
        rows = self._terminal_rows()
        if rows >= 15:
            children.append(Window(height=1, char=" ", style="class:gutter"))
        children.append(self._build_editor())
        if self._show_slash_completion_panel():
            children.append(self._build_slash_completion_panel())
        elif self._show_completion_panel():
            children.append(self._build_completion_panel())
        if self.input_help_visible and rows >= 10:
            children.append(self.input_help_window)
        if self.config.get("show_footer"):
            if rows >= 15:
                children.append(self._build_favorites_bar())
            if self._study_level != "whiz" and self.config.get("show_shortcut_hints") and rows >= 9:
                children.append(
                    self.Label(
                        self._shortcut_fragments, style="class:footer.hint", dont_extend_height=True
                    )
                )
        return HSplit(children, height=self._command_bar_height(), style="class:footer")

    def _build_editor(self) -> Any:
        from prompt_toolkit.layout.containers import VSplit, Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.utils import get_cwidth

        if not self.preview_text or self.input.text.strip() == self.preview_text:
            return self.input
        preview = f"  = {self.preview_text}  "
        if get_cwidth(self.input.text) + len(preview) + 8 > self._terminal_columns():
            return self.input
        return VSplit(
            [
                self.input,
                Window(
                    FormattedTextControl(preview),
                    width=len(preview),
                    height=1,
                    style="class:preview",
                ),
            ],
            height=1,
            style="class:input",
        )

    def _command_bar_height(self) -> int:
        rows = self._terminal_rows()
        height = 1 + int(rows >= 15)
        if self.config.get("show_footer"):
            height += int(rows >= 15) + int(self._study_level != "whiz" and self.config.get("show_shortcut_hints") and rows >= 9)
            if rows >= 20:
                height = max(height, min(int(self.config.get("footer_height")), rows // 4))
        if self._show_slash_completion_panel():
            height += min(6, len(self._slash_completion_matches()))
        elif self._show_completion_panel():
            height += min(6, len(self._completion_matches()))
        if self.input_help_visible and rows >= 10:
            height += 2
        return min(height, max(1, rows - 5))

    def _build_slash_completion_panel(self) -> Any:
        from prompt_toolkit.layout.containers import Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.layout.dimension import Dimension

        return Window(
            FormattedTextControl(self._slash_completion_fragments),
            height=Dimension(
                preferred=min(6, max(1, len(self._slash_completion_matches()))), min=1, max=6
            ),
            style="class:slash.completion",
            wrap_lines=False,
        )

    def _build_completion_panel(self) -> Any:
        from prompt_toolkit.layout.containers import Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.layout.dimension import Dimension

        return Window(
            FormattedTextControl(self._completion_fragments),
            height=Dimension(
                preferred=min(6, max(1, len(self._completion_matches()))), min=1, max=6
            ),
            style="class:completion",
            wrap_lines=False,
        )

    def _build_favorites_bar(self) -> Any:
        self.favorites_window.height = 1
        return self.favorites_window

    def _build_more_operations_popup(self) -> Any:
        from prompt_toolkit.layout.containers import HSplit, VSplit, Window
        from prompt_toolkit.layout.dimension import Dimension

        title = " More Operations "
        columns = self._terminal_columns()
        horizontal = max(1, columns - 4)
        top_border = f"+{title}{'-' * max(0, horizontal - len(title))}+"
        bottom_border = f"+{'-' * horizontal}+"
        bordered_body = VSplit(
            [
                Window(width=1, char="|", style="class:more.border"),
                self._with_scrollbar(
                    self.more_operations_window, self.more_operations_window, "more"
                ),
                Window(width=1, char="|", style="class:more.border"),
            ],
            style="class:panel.more",
        )
        return HSplit(
            [
                self.Label(top_border, style="class:more.border"),
                bordered_body,
                self.Label(bottom_border, style="class:more.border"),
            ],
            height=Dimension.exact(self._more_popup_height()),
            style="class:panel.more",
        )

    def _more_popup_height(self) -> int:
        reserved_rows = (
            self._command_bar_height()
            + int(self.config.get("header_height", 1))
            + int(self.config.get("nav_height", 1))
            + 4
        )
        available_rows = self._terminal_rows() - reserved_rows
        return max(6, min(12, available_rows))

    def _build_footer(self) -> Any:
        return self._build_command_bar()

    def _panel(self, content: Any, title: str, style: str, width: Any | None = None) -> Any:
        from prompt_toolkit.layout.containers import HSplit

        return HSplit(
            [
                self.Label(f"  {title} ", style=f"{style}.title", dont_extend_height=True),
                content,
            ],
            style=style,
            width=width,
        )

    def _panel_style(self, base_style: str) -> str:
        focused = {
            "panel.output": self.focus_area == "transcript",
            "panel.side": self.focus_area in {"panel", "search"},
        }.get(base_style, False)
        class_name = f"{base_style}.focused" if focused else base_style
        return f"class:{class_name}"

    def _build_session_bar(self) -> Any:
        from prompt_toolkit.layout.containers import VSplit, Window
        from prompt_toolkit.layout.dimension import Dimension

        buttons = []
        for session in self.session_manager.list_sessions()[
            : int(self.config.get("session_tab_limit", 5))
        ]:
            label = session["name"][:16]
            if session["is_active"]:
                label = f"* {label}"
            buttons.append(
                self.Button(
                    label,
                    handler=lambda sid=session["id"]: self.open_session(sid),
                    width=18,
                )
            )

        buttons.append(self.Button("+ New", handler=self.new_session, width=8))
        buttons.append(Window(width=Dimension(weight=1)))
        return VSplit(buttons)

    def _build_side_panel(self) -> Any:
        if self.view == "settings":
            return self._build_settings_panel()

        if self.view == "operations":
            return self._panel(
                self._build_operations_browser(),
                f"Operations  ·  {len(self._operation_names_for_view())}",
                style=self._panel_style("panel.side"),
                width=self._side_panel_dimension(),
            )

        if self.view == "history":
            from prompt_toolkit.layout.containers import HSplit

            return self._panel(
                HSplit(
                    [
                        self.history_search,
                        self._with_scrollbar(self.history_window, self.history_window, "panel"),
                    ]
                ),
                f"History  ·  {len(self.history)}",
                style=self._panel_style("panel.side"),
                width=self._side_panel_dimension(),
            )

        if self.view == "variables":
            return self._panel(
                self._with_scrollbar(self.variables_window, self.variables_window, "panel"),
                "Variables",
                style=self._panel_style("panel.side"),
                width=self._side_panel_dimension(),
            )

        if self.view == "sessions":
            return self._panel(
                self._with_scrollbar(self.sessions_window, self.sessions_window, "panel"),
                "Sessions",
                style=self._panel_style("panel.side"),
                width=self._side_panel_dimension(),
            )

        if self.view == "export":
            return self._panel(
                self._with_scrollbar(self.export_window, self.export_window, "panel"),
                "Export",
                style=self._panel_style("panel.side"),
                width=self._side_panel_dimension(),
            )

        title = self.view.title()
        return self._panel(
            self._with_scrollbar(self.side_panel, self.side_panel.window, "panel"),
            title,
            style=self._panel_style("panel.side"),
            width=self._side_panel_dimension(),
        )

    def _build_operations_browser(self) -> Any:
        from prompt_toolkit.layout.containers import HSplit

        return HSplit(
            [
                self.operation_search,
                self._with_scrollbar(self.operations_window, self.operations_window, "panel"),
            ],
            style="class:side",
        )

    def _side_panel_dimension(self) -> Any:
        from prompt_toolkit.layout.dimension import Dimension

        columns = self._terminal_columns()
        if self._single_column() and self._compact_panel:
            return Dimension(weight=1, preferred=columns)
        minimum = int(self.config.get("side_panel_min_width", 36))
        maximum = int(self.config.get("side_panel_max_width", 72))
        width = max(minimum, int(self.config.get("side_panel_width", 44)))
        width = min(width, maximum, int(columns * 0.43))
        return Dimension.exact(max(1, width))

    def _side_panel_text(self) -> str:
        if self.view == "history":
            return self._history_text()
        if self.view == "settings":
            return self._settings_text()
        if self.view == "sessions":
            return self._sessions_text()
        if self.view == "variables":
            return self._variables_text()
        if self.view == "help":
            return self._help_text()
        if self.view == "export":
            return self._export_text()
        return self._operations_text()

    def _side_panel_title(self) -> str:
        if self.view == "settings":
            return f"Settings / {self.settings_section.title()}"
        return self.view.title()

    def _update_panel_text(self) -> None:
        if not hasattr(self, "side_panel") or self.view in {
            "operations",
            "history",
            "sessions",
            "export",
            "variables",
        }:
            return
        text = self._side_panel_text()
        if self.side_panel.text != text:
            self.side_panel.text = text
            self.side_panel.buffer.cursor_position = 0

    def _configured_focus_cycle(self) -> List[str]:
        configured = self.config.get("focus_cycle", ["transcript", "nav", "panel", "input"])
        aliases = {
            "calculation": "transcript",
            "top_menu": "nav",
            "menu": "nav",
            "context": "panel",
            "details": "panel",
            "more_operations": "more",
        }
        valid = {"transcript", "nav", "panel", "input", "favorites", "more"}
        if not isinstance(configured, list):
            return ["transcript", "nav", "panel", "input"]
        focus_cycle = []
        for item in configured:
            normalized = aliases.get(str(item), str(item))
            if normalized in valid:
                focus_cycle.append(normalized)
        return focus_cycle or ["transcript", "nav", "panel", "input"]

    def _build_settings_panel(self, full_width: bool = False) -> Any:
        from prompt_toolkit.layout.containers import HSplit
        from prompt_toolkit.layout.dimension import Dimension

        if self.settings_section in {"themes", "layout"}:
            body = self._with_scrollbar(self.preference_window, self.preference_window, "panel")
        else:
            body = self._with_scrollbar(self.side_panel, self.side_panel.window, "panel")
        children = [self.settings_tabs_window, body]
        width = (
            None
            if full_width
            else Dimension(preferred=max(34, int(self.config.get("side_panel_width", 44))))
        )
        return self._panel(
            HSplit(children),
            f"Settings / {self.settings_section.title()}",
            style="class:panel.side",
            width=width,
        )

    def _read_only_text(self, text: str, width: Any) -> Any:
        from prompt_toolkit.layout.containers import Window
        from prompt_toolkit.layout.controls import FormattedTextControl
        from prompt_toolkit.layout.dimension import Dimension

        return Window(
            FormattedTextControl(text),
            width=width,
            height=Dimension(weight=1),
            wrap_lines=True,
            style="class:side",
        )

    def _scrollbar_margin(self) -> ClickableScrollbarMargin:
        return ClickableScrollbarMargin(display_arrows=True)

    def _with_scrollbar(self, content: Any, target_window: Any, focus_area: str) -> Any:
        from prompt_toolkit.layout.containers import VSplit, Window
        from prompt_toolkit.layout.controls import FormattedTextControl

        return VSplit(
            [
                content,
                Window(
                    FormattedTextControl(
                        lambda: self._scrollbar_fragments(target_window, focus_area)
                    ),
                    width=1,
                    style="class:scrollbar.background",
                ),
            ],
            style="class:scrollbar.container",
        )

    def _scrollbar_fragments(self, target_window: Any, focus_area: str) -> Any:
        render_info = getattr(target_window, "render_info", None)
        if render_info is None:
            return [("class:scrollbar.background", " ")]

        content_height = max(1, int(getattr(render_info, "content_height", 1)))
        window_height = max(1, int(getattr(render_info, "window_height", 1)))
        body_height = max(0, window_height - 2)
        vertical_scroll = max(0, int(getattr(render_info, "vertical_scroll", 0)))
        visible_lines = getattr(render_info, "displayed_lines", []) or []
        visible_count = max(1, len(visible_lines))

        if content_height <= visible_count:
            return [("class:scrollbar.background", " ")]
        if body_height:
            fraction_visible = min(1.0, visible_count / float(content_height))
            thumb_height = max(1, min(body_height, int(body_height * fraction_visible)))
            max_scroll = max(1, content_height - visible_count)
            thumb_top = min(
                body_height - thumb_height,
                int((vertical_scroll / float(max_scroll)) * max(0, body_height - thumb_height)),
            )
        else:
            thumb_height = 0
            thumb_top = 0

        fragments: List[Any] = [
            (
                "class:scrollbar.arrow",
                "^",
                self._scrollbar_mouse_handler(target_window, focus_area, "up", amount=1),
            ),
            ("", "\n"),
        ]
        for row in range(body_height):
            if thumb_top <= row < thumb_top + thumb_height:
                fragments.append(("class:scrollbar.button", " "))
            else:
                direction = "up" if row < thumb_top else "down"
                fragments.append(
                    (
                        "class:scrollbar.background",
                        " ",
                        self._scrollbar_mouse_handler(
                            target_window, focus_area, direction, amount=max(1, visible_count - 1)
                        ),
                    )
                )
            fragments.append(("", "\n"))
        fragments.append(
            (
                "class:scrollbar.arrow",
                "v",
                self._scrollbar_mouse_handler(target_window, focus_area, "down", amount=1),
            )
        )
        return fragments

    def _scrollbar_mouse_handler(
        self, target_window: Any, focus_area: str, direction: str, amount: int = 1
    ) -> Callable[[Any], None]:
        from prompt_toolkit.mouse_events import MouseEventType

        def handler(mouse_event: Any) -> None:
            if mouse_event.event_type not in {
                MouseEventType.MOUSE_DOWN,
                MouseEventType.SCROLL_UP,
                MouseEventType.SCROLL_DOWN,
            }:
                return
            if mouse_event.event_type == MouseEventType.SCROLL_UP:
                scroll_direction = "up"
            elif mouse_event.event_type == MouseEventType.SCROLL_DOWN:
                scroll_direction = "down"
            else:
                scroll_direction = direction
            self.focus_area = focus_area
            for _ in range(max(1, amount)):
                scroll_method = getattr(
                    target_window,
                    "_scroll_up" if scroll_direction == "up" else "_scroll_down",
                    None,
                )
                if callable(scroll_method):
                    scroll_method()
            self.status = f"Scrolled {self._focus_label()}"
            try:
                from prompt_toolkit.application import get_app

                get_app().layout.focus(target_window)
                get_app().invalidate()
            except Exception:
                pass

        return handler

    def _preference_fragments(self) -> List[Any]:
        """Use a scrollable palette list so all settings work on short screens."""
        from prompt_toolkit.mouse_events import MouseEventType
        from prompt_toolkit.utils import get_cwidth

        width = max(1, self._terminal_columns() - 1)
        themes = self.settings_section == "themes"
        actions = self._layout_actions()
        labels = self._menu_theme_names() if themes else [label for label, _, _ in actions]
        index = self.theme_index if themes else self.layout_index
        result = []
        for i, label in enumerate(labels):

            def click(event, item=i):
                if event.event_type == MouseEventType.MOUSE_UP:
                    if themes:
                        self._activate_theme_button(labels[item], item)
                    else:
                        self._activate_layout_button(actions[item][1], item)

            if i == index:
                result.append(("[SetCursorPosition]", ""))
            selected = self.menu_focus == "items" and i == index
            style = "class:button.focused" if selected else "class:operation"
            prefix = "  ✓ " if themes and i == self._active_theme_index() else "    "
            if not themes:
                prefix = "  › " if selected else "    "
            size = min(max(map(len, labels)) + 6, width)
            result.append((style, fit_line(prefix + label, size), click))
            space = width - size
            detail = ""
            if themes:
                theme = self.config.get("themes")[label]
                detail = theme.get("description", "")
                if space >= 8 and self.colors and not self.high_contrast:
                    for field in ("panel_alt", "accent", "accent_alt", "warning"):
                        color = theme.get(field, self.theme[field])
                        result.append((f"{style} {color}", "■ ", click))
                    space -= 8
                    if space < 15:
                        detail = ""
            else:
                key = ("side_panel_width", "panel_gap", "show_footer", "show_shortcut_hints")[
                    i - 2 if i >= 4 else i // 2
                ]
                value = self.config.get(key)
                detail = f"{key.replace('_', ' ').capitalize()}  {value}"
                if get_cwidth(detail) > space:
                    detail = str(value)
            result.append(
                (style if selected else "class:side", fit_line(detail, space) + "\n", click)
            )
        return result

    def _menu_theme_names(self) -> List[str]:
        themes = self.config.get("themes", {})
        return list(themes)

    def _active_theme_index(self) -> int:
        theme_names = self._menu_theme_names()
        active_theme = self.theme_override or str(self.config.get("theme", DEFAULT_THEME_NAME))
        if active_theme in theme_names:
            return theme_names.index(active_theme)
        return 0

    def _activate_theme_button(self, theme_name: str, index: int) -> None:
        self.theme_index = index
        self.menu_focus = "items"
        self.apply_theme(theme_name)

    def _layout_actions(self) -> List[tuple[str, Callable[[], None], int]]:
        width = int(self.config.get("side_panel_width", 44))
        gap = int(self.config.get("panel_gap", 1))
        min_width = int(self.config.get("side_panel_min_width", 36))
        max_width = int(self.config.get("side_panel_max_width", 72))
        return [
            (
                "Width -",
                lambda: self.update_tui_setting("side_panel_width", max(min_width, width - 4)),
                10,
            ),
            (
                "Width +",
                lambda: self.update_tui_setting("side_panel_width", min(max_width, width + 4)),
                10,
            ),
            ("Gap -", lambda: self.update_tui_setting("panel_gap", max(1, gap - 1)), 8),
            ("Gap +", lambda: self.update_tui_setting("panel_gap", min(4, gap + 1)), 8),
            (
                "Footer",
                lambda: self.update_tui_setting(
                    "show_footer", not bool(self.config.get("show_footer", True))
                ),
                9,
            ),
            (
                "Hints",
                lambda: self.update_tui_setting(
                    "show_shortcut_hints", not bool(self.config.get("show_shortcut_hints", True))
                ),
                8,
            ),
        ]

    def _activate_layout_button(self, action: Callable[[], None], index: int) -> None:
        self.layout_index = index
        self.menu_focus = "items"
        action()

    def _settings_tab_selected(self, tab: str) -> bool:
        return (
            self.view == "settings"
            and self.menu_focus == "tabs"
            and self.settings_tabs[self.settings_tab_index] == tab
        )

    def _settings_tab_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        labels = {
            "themes": "Themes",
            "layout": "Layout",
            "shortcuts": "Keys",
            "behavior": "Behavior",
            "about": "About",
        }
        columns = self._terminal_columns()
        if columns < 50:
            labels["behavior"] = "Prefs"
        if columns < 35:
            labels.update(themes="Style", layout="Size", behavior="App", about="Info")
        tab_count = len(self.settings_tabs)
        base_width = max(1, columns // max(1, tab_count))
        remainder = columns % max(1, tab_count)
        fragments: List[Any] = []
        used_width = 0

        for index, tab in enumerate(self.settings_tabs):
            width = base_width + (1 if index < remainder else 0)
            selected = self.settings_section == tab or (
                self.focus_area == "panel"
                and self.menu_focus == "tabs"
                and self.settings_tab_index == index
            )
            style = "class:settings.item.selected" if selected else "class:settings.item"
            text = self._nav_tab_text(labels[tab], width)
            used_width += len(text)

            def mouse_handler(
                mouse_event: Any, selected_tab: str = tab, selected_index: int = index
            ) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.settings_tab_index = selected_index
                    self.menu_focus = "tabs"
                    self.focus_area = "panel"
                    self.status = f"Selected {selected_tab}"
                    self._focus_panel()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self.set_settings_section(selected_tab)

            fragments.append((style, text, mouse_handler))

        if used_width < columns:
            fragments.append(("class:settings.tabs", " " * (columns - used_width)))
        return fragments

    def _theme_selected(self, index: int) -> bool:
        return (
            self.view == "settings"
            and self.settings_section == "themes"
            and self.menu_focus == "items"
            and self.theme_index == index
        )

    def _layout_selected(self, index: int) -> bool:
        return (
            self.view == "settings"
            and self.settings_section == "layout"
            and self.menu_focus == "items"
            and self.layout_index == index
        )

    def _operations_grouping(self) -> str:
        grouping = str(self.config.get("operations_grouping", "category")).lower()
        return grouping if grouping in {"category", "alphabetical"} else "category"

    def toggle_operations_grouping(self) -> None:
        grouping = "alphabetical" if self._operations_grouping() == "category" else "category"
        if not self._save_preference("operations_grouping", grouping):
            return
        self.operation_index = 0
        self.status = f"Operations grouping: {grouping}"
        self._refresh(clear=True)

    def _favorite_commands_for_width(self, columns: int | None = None) -> List[str]:
        columns = columns or self._terminal_columns()
        common = [
            "add",
            "subtract",
            "multiply",
            "divide",
            "power",
            "sqrt",
            "sin",
            "cos",
            "tan",
            "log",
            "ln",
            "mean",
            "median",
            "derivative",
            "integrate",
            "simplify",
        ]
        commands: List[str] = []
        for command in [*self.quick_commands, *common]:
            if command in self.operations_metadata and command not in commands:
                commands.append(command)

        slots = max(3, columns // 12)
        visible_count = max(2, slots - 1)
        return commands[:visible_count]

    def _favorite_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        columns = self._terminal_columns()
        commands = self._favorite_commands_for_width(columns)
        labels = [*commands, "..."]
        base_width = max(1, columns // len(labels))
        remainder = columns % len(labels)
        fragments: List[Any] = []
        used_width = 0

        for index, label in enumerate(labels):
            width = base_width + (1 if index < remainder else 0)
            is_more = label == "..."
            selected = self.focus_area == "favorites" and self.favorite_index == index
            style = (
                "class:favorites.item.selected"
                if selected or (is_more and self.more_operations_open)
                else "class:favorites.item"
            )
            text = self._nav_tab_text(label, width)
            used_width += len(text)

            def mouse_handler(
                mouse_event: Any, selected_index: int = index, command: str = label
            ) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.favorite_index = selected_index
                    if command == "...":
                        self.toggle_more_operations()
                    else:
                        self.insert_command(command)
                        self.status = f"Inserted {command}"
                        self._refresh()

            fragments.append((style, text, mouse_handler))

        if used_width < columns:
            fragments.append(("class:favorites", " " * (columns - used_width)))
        return fragments

    def toggle_more_operations(self) -> None:
        self.more_operations_open = not self.more_operations_open
        if self.more_operations_open:
            self.focus_area = "more"
            self.status = "Focus: More operations"
            self._focus_more_operations()
        else:
            self.status = "Closed more operations"
            self._focus_input()
        self._refresh()

    def _more_operation_names(self) -> List[str]:
        return sorted(name for name in self.operations_metadata if not name.startswith("_"))

    def _move_more_operation_selection(self, direction: str) -> None:
        names = self._more_operation_names()
        if not names:
            return
        delta = -1 if direction in {"up", "left"} else 1
        self.more_operation_index = (self.more_operation_index + delta) % len(names)
        self.status = f"Selected operation {names[self.more_operation_index]}"
        self._refresh()

    def _insert_more_operation(self) -> None:
        names = self._more_operation_names()
        if not names:
            return
        command = names[min(self.more_operation_index, len(names) - 1)]
        self.more_operations_open = False
        self.insert_command(command)
        self.status = f"Inserted {command}"
        self._refresh()

    def _more_operations_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        fragments: List[Any] = []
        names = self._more_operation_names()
        if not names:
            return [("class:more.popup", "No operations available.")]
        self.more_operation_index = min(self.more_operation_index, len(names) - 1)
        for index, name in enumerate(names):
            selected = index == self.more_operation_index
            style = "class:more.item.selected" if selected else "class:more.item"

            def mouse_handler(mouse_event: Any, selected_index: int = index) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.more_operation_index = selected_index
                    self.focus_area = "more"
                    self._focus_more_operations()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self._insert_more_operation()

            if selected:
                fragments.append(("[SetCursorPosition]", ""))
            fragments.append((style, f" {name}\n", mouse_handler))
        return fragments

    def move_menu_selection(self, direction: str) -> None:
        if self.view != "settings":
            return

        if self.menu_focus == "tabs":
            selected = self.settings_tabs[self.settings_tab_index]
            if (
                direction in {"up", "down"}
                and selected == self.settings_section
                and selected not in {"themes", "layout"}
            ):
                body = self.side_panel.buffer
                if direction == "down":
                    body.cursor_down()
                else:
                    body.cursor_up()
                self._refresh()
                return
            if direction == "left":
                self.settings_tab_index = (self.settings_tab_index - 1) % len(self.settings_tabs)
            elif direction == "right":
                self.settings_tab_index = (self.settings_tab_index + 1) % len(self.settings_tabs)
            elif direction == "down":
                self.set_settings_section(self.settings_tabs[self.settings_tab_index])
                return
            self.status = f"Selected {self.settings_tabs[self.settings_tab_index]}"
            self._refresh()
            return

        if self.settings_section == "themes":
            if direction == "up" and self.theme_index == 0:
                self.menu_focus = "tabs"
                self.status = f"Selected {self.settings_tabs[self.settings_tab_index]}"
                self._refresh()
                return
            self.theme_index = self._move_grid_index(
                self.theme_index,
                len(self._menu_theme_names()),
                columns=1,
                direction=direction,
            )
            self.status = f"Selected theme {self._menu_theme_names()[self.theme_index]}"
            self._refresh()
            return

        if self.settings_section == "layout":
            if direction == "up" and self.layout_index == 0:
                self.menu_focus = "tabs"
                self.status = f"Selected {self.settings_tabs[self.settings_tab_index]}"
                self._refresh()
                return
            self.layout_index = self._move_grid_index(
                self.layout_index,
                len(self._layout_actions()),
                columns=1,
                direction=direction,
            )
            self.status = f"Selected layout control {self._layout_actions()[self.layout_index][0]}"
            self._refresh()

    def activate_menu_selection(self) -> None:
        if self.view != "settings":
            self.set_view(self.menu_items[self.menu_index])
            return

        if self.menu_focus == "tabs":
            self.set_settings_section(self.settings_tabs[self.settings_tab_index])
            return

        if self.settings_section == "themes":
            theme_names = self._menu_theme_names()
            if theme_names:
                self.apply_theme(theme_names[self.theme_index])
            return

        if self.settings_section == "layout":
            actions = self._layout_actions()
            if actions:
                actions[self.layout_index][1]()

    def move_top_menu_selection(self, direction: str) -> None:
        if direction in {"left", "up"}:
            self.menu_index = (self.menu_index - 1) % len(self.menu_items)
        elif direction in {"right", "down"}:
            self.menu_index = (self.menu_index + 1) % len(self.menu_items)
        self.status = f"Selected {self.menu_items[self.menu_index]}"
        self._refresh()

    def move_panel_selection(self, direction: str) -> None:
        if self.view == "variables":
            items = workspace_items()
            if items:
                delta = -1 if direction in {"up", "left"} else 1
                self.variable_index = (self.variable_index + delta) % len(items)
                self.status = f"Selected {items[self.variable_index].name}"
                self._refresh()
            return
        if self.view == "operations":
            operations = self._operation_names_for_view()
            if operations:
                delta = -1 if direction in {"up", "left"} else 1
                self.operation_index = (self.operation_index + delta) % len(operations)
                self.status = f"Selected operation {operations[self.operation_index]}"
                self._refresh()
            return

        if self.view == "history":
            entries = self._history_matches()
            if entries:
                delta = -1 if direction in {"up", "left"} else 1
                self.history_index = (self.history_index + delta) % len(entries)
                self.status = f"Selected history entry {entries[self.history_index][0] + 1}"
                self._refresh()
            return

        if self.view == "sessions":
            sessions = self.session_manager.list_sessions()
            if sessions:
                delta = -1 if direction in {"up", "left"} else 1
                self.session_index = (self.session_index + delta) % len(sessions)
                self.status = f"Selected session {sessions[self.session_index]['name']}"
                self._refresh()
            return

        if self.view == "export":
            actions = self._export_actions()
            delta = -1 if direction in {"up", "left"} else 1
            self.export_index = (self.export_index + delta) % len(actions)
            self.status = f"Selected export {actions[self.export_index][0]}"
            self._refresh()

    def activate_panel_selection(self) -> None:
        if self.view == "variables":
            items = workspace_items()
            if not items:
                self._show_calculator()
                return
            item = items[min(self.variable_index, len(items) - 1)]
            self._show_calculator()
            buffer = self.input.buffer
            buffer.save_to_undo_stack()
            if item.function:
                buffer.insert_text(f"{item.name}()", fire_event=False)
                buffer.cursor_left()
            else:
                prefix = "" if buffer.document.text_before_cursor.endswith("$") else "$"
                buffer.insert_text(prefix + item.name, fire_event=False)
            self.status = f"Inserted {item.name}"
            self._refresh()
            return
        if self.view == "operations":
            operation = self._selected_operation_name()
            if operation:
                self.insert_command(operation)
                self.status = f"Inserted {operation}"
            return

        if self.view == "history":
            entries = self._history_matches()
            if entries:
                index, entry = entries[min(self.history_index, len(entries) - 1)]
                self.insert_command(str(entry["command"]))
                self.status = f"Inserted history entry {index + 1}"
                self._refresh()
            return

        if self.view == "sessions":
            sessions = self.session_manager.list_sessions()
            if sessions:
                self.open_session(sessions[self.session_index]["id"])
            return

        if self.view == "export":
            actions = self._export_actions()
            actions[self.export_index][1]()

    def _operation_names_for_view(self) -> List[str]:
        key = (
            self.operation_query,
            self._operations_grouping(),
            id(self.operations_metadata),
            len(self.operations_metadata),
        )
        if self._operation_list_key != key:
            self._operation_list = self._matching_operations()
            self._operation_list_key = key
        return self._operation_list

    def _matching_operations(self) -> List[str]:
        if self.operation_query:
            return search_operations(self.operations_metadata, self.operation_query)
        grouped: Dict[str, List[str]] = {}
        alphabetical_names: List[str] = []
        for name, metadata in sorted(self.operations_metadata.items()):
            if name.startswith("_"):
                continue
            alphabetical_names.append(name)
            category = str(metadata.get("category") or "Other").replace("_", " ").title()
            grouped.setdefault(category, []).append(name)
        if self._operations_grouping() == "alphabetical":
            return alphabetical_names
        names: List[str] = []
        for category in sorted(grouped, key=lambda key: (key != "Arithmetic", key)):
            names.extend(sorted(grouped[category]))
        return names

    def _operation_search_changed(self, _: Any) -> None:
        if not hasattr(self, "operation_search"):
            return
        query = self.operation_search.text.strip().lower()
        if query == self.operation_query:
            return
        self.operation_query = query
        self.operation_index = 0
        self.status = f"Operations matching {query}" if query else "Showing operations"
        self._refresh()

    def _sync_operation_search(self) -> None:
        if not hasattr(self, "operation_search"):
            return
        if self.operation_search.text != self.operation_query:
            self.operation_search.text = self.operation_query

    def _selected_operation_name(self) -> str | None:
        names = self._operation_names_for_view()
        if not names:
            return None
        self.operation_index = min(self.operation_index, len(names) - 1)
        return names[self.operation_index]

    def _move_grid_index(self, index: int, count: int, columns: int, direction: str) -> int:
        if count <= 0:
            return 0
        if direction == "left":
            return (index - 1) % count
        if direction == "right":
            return (index + 1) % count
        if direction == "down":
            return (index + columns) % count
        if direction == "up":
            return (index - columns) % count
        return index

    def _operations_text(self) -> str:
        title = "Operations" + (
            f" matching '{self.operation_query}'" if self.operation_query else ""
        )
        details = f"Grouping: {self._operations_grouping().title()}    Selected: {self._selected_operation_name() or 'none'}"
        return f"{title}\n{details}\n" + "".join(part[1] for part in self._operations_fragments())

    def _operations_fragments(self) -> Any:
        names = self._operation_names_for_view()
        if not names:
            return [("class:side", "  No matching operations.")]
        self.operation_index = min(self.operation_index, len(names) - 1)
        selected = names[self.operation_index]
        grouped = self._operations_grouping() == "category" and not self.operation_query
        current_category = None
        fragments: List[Any] = []
        width = self._side_row_width()
        key = (self._operation_list_key, selected, width, self._study_level)
        if key == self._operation_display_key:
            return self._operation_display
        for name in names:
            category = (
                str(self.operations_metadata[name].get("category") or "Other")
                .replace("_", " ")
                .title()
            )
            if grouped and category != current_category:
                if current_category is not None:
                    fragments.append(("class:side", "\n"))
                current_category = category
                fragments.append(("class:category", f"  ─ {category}\n"))
            fragments.extend(self._operation_row_fragments(name, selected, width))
        self._operation_display_key = key
        self._operation_display = fragments
        return fragments

    def _operation_row_fragments(
        self, name: str, selected_name: str | None, width: int
    ) -> List[Any]:
        from textwrap import wrap
        from prompt_toolkit.mouse_events import MouseEventType

        usage = self._operation_usage(name)
        row_text = fit_line(f"  {usage.partition(' or ')[0]}", width)

        def mouse_handler(mouse_event: Any, selected_name: str = name) -> None:
            if mouse_event.event_type not in {MouseEventType.MOUSE_DOWN, MouseEventType.MOUSE_UP}:
                return
            names = self._operation_names_for_view()
            if selected_name in names:
                self.operation_index = names.index(selected_name)
            self.focus_area = "panel"
            self.status = f"Selected operation {selected_name}"
            self._focus_panel()
            if mouse_event.event_type == MouseEventType.MOUSE_UP:
                self.insert_command(selected_name)
                self.status = f"Inserted {selected_name}"
            self._refresh()

        if name != selected_name:
            split = len(name) + 2
            if len(row_text) <= split or not row_text[split:].strip():
                return [("class:operation", f"{row_text}\n", mouse_handler)]
            return [
                ("class:operation", row_text[:split], mouse_handler),
                ("class:operation.args", f"{row_text[split:]}\n", mouse_handler),
            ]

        fragments: List[Any] = [
            ("[SetCursorPosition]", ""),
            ("class:button.focused", f"{row_text}\n", mouse_handler),
        ]
        for i, signature in enumerate(usage.split(" or ")):
            if i == 0 and "…" not in row_text:
                continue
            for line in wrap(signature, max(8, width - 4), break_long_words=False):
                fragments.append(("class:tape.command", f"    {line}\n"))
        help_text = self.operations_metadata[name].get("help", "")
        if help_text and self._study_level in {"student", "grad"}:
            for line in wrap(help_text, max(8, width - 4), max_lines=3, placeholder="…"):
                fragments.append(("class:side", f"    {line}\n"))
        example = example_for(name, self.operations_metadata[name])
        if example and example != name and self._study_level == "student":
            for line in wrap(example, max(8, width - 4), break_long_words=False):
                fragments.append(("class:tape.example", f"    {line}\n"))
        return fragments

    def _show_slash_completion_panel(self) -> bool:
        if self._study_level == "whiz":
            return False
        text = self.input.document.text_before_cursor.strip().lower()
        return bool(
            text.startswith("/")
            and len(text.split()) == 1
            and text not in SLASH_COMMANDS
            and self._slash_completion_matches()
        )

    def _slash_completion_matches(self) -> List[tuple[str, str]]:
        text = self.input.document.text_before_cursor.strip().lower()
        if not text.startswith("/") or " " in text:
            return []
        return [
            (command, description)
            for command, description in SLASH_COMMANDS.items()
            if command.startswith(text)
        ]

    def _slash_completion_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        fragments: List[Any] = []
        matches = self._slash_completion_matches()
        for index, (command, description) in enumerate(matches[:6]):
            style = "class:slash.completion.selected" if index == 0 else "class:slash.completion"
            text = self._fit_line(f" {command:<14} {description}", self._terminal_columns() - 4)

            def mouse_handler(mouse_event: Any, selected_command: str = command) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.status = f"Selected {selected_command}"
                    self._focus_input()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self.input.text = selected_command
                    self.input.buffer.cursor_position = len(self.input.text)
                    self.status = f"Completed {selected_command}"
                    self._focus_input()
                    self._refresh(clear=True)

            fragments.append((style, f"{text}\n", mouse_handler))
        return fragments

    def _show_completion_panel(self) -> bool:
        if self._study_level == "whiz":
            return False
        text = self.input.document.text_before_cursor
        if not text.strip() or text.lstrip().startswith("/") or text.endswith(" "):
            return False
        current = text.rsplit("|", 1)[-1].strip().lower()
        if not current or " " in current:
            return False
        if current in self.operations_metadata:
            return False
        return bool(self._completion_matches())

    def _completion_matches(self) -> List[Any]:
        from prompt_toolkit.completion import CompleteEvent

        if not self.input.buffer.completer:
            return []
        text = self.input.document.text_before_cursor
        if text.strip().startswith("/"):
            return []
        return list(
            self.input.buffer.completer.get_completions(
                self.input.document,
                CompleteEvent(completion_requested=True),
            )
        )[:6]

    def _completion_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        fragments: List[Any] = []
        for index, completion in enumerate(self._completion_matches()):
            style = "class:completion.selected" if index == 0 else "class:completion"
            meta = self._completion_meta_text(completion)
            row = f" {completion.text:<18} {meta}".rstrip()
            text = self._fit_line(row, self._terminal_columns() - 4)

            def mouse_handler(mouse_event: Any, selected_completion: Any = completion) -> None:
                if mouse_event.event_type == MouseEventType.MOUSE_DOWN:
                    self.status = f"Selected {selected_completion.text}"
                    self._focus_input()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self._apply_completion(selected_completion)
                    self._focus_input()
                    self._refresh(clear=True)

            fragments.append((style, f"{text}\n", mouse_handler))
        return fragments

    def _completion_meta_text(self, completion: Any) -> str:
        meta = getattr(completion, "display_meta_text", None)
        if meta:
            return str(meta)
        display_meta = getattr(completion, "display_meta", "")
        if display_meta:
            return str(display_meta)
        operation = str(getattr(completion, "text", ""))
        if operation in self.operations_metadata:
            return self._operation_usage(operation)
        return ""

    def _apply_completion(self, completion: Any) -> None:
        start_position = int(getattr(completion, "start_position", 0))
        if start_position < 0:
            self.input.buffer.delete_before_cursor(-start_position)
        elif start_position > 0:
            self.input.buffer.delete(count=start_position)
        self.input.buffer.insert_text(str(completion.text), fire_event=False)
        self.status = f"Completed {completion.text}"

    def _input_help_fragments(self) -> Any:
        if self._show_slash_completion_panel():
            return [
                ("class:input.help", " Select a slash command with Tab or click a command above.\n")
            ]
        if self._show_completion_panel():
            return [
                (
                    "class:input.help",
                    " Tab completes the highlighted suggestion, or click a suggestion above.\n",
                )
            ]
        slash_help = self._input_help_slash_command()
        if slash_help is not None:
            command, description = slash_help
            return [
                ("class:input.help.title", f" {command}\n"),
                ("class:input.help", f" {description}\n"),
            ]
        operation = self._input_help_operation()
        if operation is None:
            return [
                (
                    "class:input.help",
                    " Type an operation name for inline help. Examples: add 2 3 | derivative x**2 x\n",
                ),
                ("class:input.help", " Tab completes suggestions. Shift+Tab hides this help.\n"),
            ]
        usage = self._operation_usage(operation)
        help_text = str(self.operations_metadata[operation].get("help", ""))
        return [
            ("class:input.help.title", f" {usage}\n"),
            ("class:input.help", f" {help_text or 'No help text available.'}\n"),
        ]

    def _input_help_slash_command(self) -> tuple[str, str] | None:
        text = self.input.document.text_before_cursor.strip()
        if not text.startswith("/"):
            return None
        command = text.split(maxsplit=1)[0].lower()
        if command in SLASH_COMMANDS:
            return command, SLASH_COMMANDS[command]
        matches = [name for name in SLASH_COMMANDS if name.startswith(command)]
        if len(matches) == 1:
            match = matches[0]
            return match, SLASH_COMMANDS[match]
        return None

    def _input_help_operation(self) -> str | None:
        text = self.input.document.text_before_cursor.strip()
        if not text:
            return None
        tokens = text.rsplit("|", 1)[-1].split()
        if not tokens:
            return None
        candidates = [tokens[-1], tokens[0]]
        for token in candidates:
            if token in self.operations_metadata and not token.startswith("_"):
                return token
        current = tokens[-1].lower()
        matches = [
            name
            for name in self.operations_metadata
            if not name.startswith("_") and name.lower().startswith(current)
        ]
        return matches[0] if len(matches) == 1 else None

    def _operation_usage(self, operation: str) -> str:
        return format_operation_usage(operation, self.operations_metadata[operation])

    def _history_text(self) -> str:
        return "".join(fragment[1] for fragment in self._history_fragments() if len(fragment) >= 2)

    def _history_matches(self):
        query = self.history_search.text.strip().casefold()
        entries = enumerate(self.history.get_all_entries())
        if not query:
            return list(entries)
        return [
            (i, e)
            for i, e in entries
            if query in e["command"].casefold() or query in display_result(e["result"]).casefold()
        ]

    def _history_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        entries = self._history_matches()
        if not entries:
            message = "No matching calculations." if self.history_search.text else "No history yet."
            return [("class:side", f"  {message}")]
        self.history_index = min(self.history_index, len(entries) - 1)
        fragments: List[Any] = []
        width = self._side_row_width()
        for position, (index, entry) in enumerate(entries):
            selected = position == self.history_index
            command = str(entry["command"]).partition("\n")[0]
            result = display_result(entry["result"]).partition("\n")[0]
            row_text = fit_line(f" {index + 1}. {command}", width)
            result_text = fit_line(f"    = {result}", width)

            def select(event: Any, item=position, number=index) -> None:
                if event.event_type not in {MouseEventType.MOUSE_DOWN, MouseEventType.MOUSE_UP}:
                    return
                self.history_index = item
                self.status = f"Selected history entry {number + 1}"
                self._focus_panel()
                if event.event_type == MouseEventType.MOUSE_UP:
                    self.activate_panel_selection()
                self._refresh()

            style = "class:button.focused" if selected else "class:operation"
            if selected:
                fragments.append(("[SetCursorPosition]", ""))
            fragments.append((style, f"{row_text}\n", select))
            fragments.append(("class:tape.example", f"{result_text}\n"))
        return fragments

    def _sessions_text(self) -> str:
        return "".join(fragment[1] for fragment in self._sessions_fragments() if len(fragment) >= 2)

    def _sessions_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        sessions = self.session_manager.list_sessions()
        if not sessions:
            return [
                ("class:side", "No saved sessions yet.\n\nUse /session new <name> to create one.")
            ]
        self.session_index = min(self.session_index, len(sessions) - 1)
        fragments: List[Any] = [
            ("class:side", "  Enter to open a session\n  /sync · iCloud Drive\n\n"),
        ]
        for index, session in enumerate(sessions):
            active_marker = "*" if session["is_active"] else " "
            selected = index == self.session_index
            row_text = self._fit_line(
                f" {active_marker} {session['name']}  ·  {session['command_count']} "
                f"{'entry' if session['command_count'] == 1 else 'entries'}",
                self._side_row_width(),
            )
            id_text = self._fit_line(f"   id: {session['id']}", self._side_row_width())

            def mouse_handler(mouse_event: Any, selected_index: int = index) -> None:
                if mouse_event.event_type not in {
                    MouseEventType.MOUSE_DOWN,
                    MouseEventType.MOUSE_UP,
                }:
                    return
                self.session_index = selected_index
                self.focus_area = "panel"
                self.status = f"Selected session {sessions[selected_index]['name']}"
                self._focus_panel()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    self.open_session(sessions[selected_index]["id"])
                self._refresh()

            style = "class:button.focused" if selected else "class:side"
            if selected:
                fragments.append(("[SetCursorPosition]", ""))
            fragments.append((style, f"{row_text}\n", mouse_handler))
            fragments.append(("class:side", f"{id_text}\n"))
        return fragments

    def _side_row_width(self) -> int:
        return max(8, self._side_panel_dimension().preferred - 1)

    def _variables_text(self) -> str:
        return "Variables\n" + "".join(fragment[1] for fragment in self._variable_fragments())

    def _variable_fragments(self) -> List[Any]:
        from prompt_toolkit.mouse_events import MouseEventType

        items = workspace_items()
        if not items:
            return [
                ("class:side", "  No variables yet.\n\n"),
                ("class:category", "  ─ Save a value\n"),
                ("class:tape.example", "  radius = 12\n  pi * radius ^ 2\n"),
            ]
        self.variable_index = min(self.variable_index, len(items) - 1)
        fragments = []
        group = None
        width = self._side_row_width()
        for index, item in enumerate(items):
            if item.group != group:
                group = item.group
                fragments.append(("class:category", f"  ─ {group}\n"))

            def select(event, number=index):
                if event.event_type == MouseEventType.MOUSE_UP:
                    self.variable_index = number
                    self.activate_panel_selection()

            value = item.display.partition("\n")[0]
            label = value if item.function else f"{item.name} = {value}"
            selected = index == self.variable_index
            if selected:
                fragments.append(("[SetCursorPosition]", ""))
            style = "class:button.focused" if selected else "class:tape.example"
            fragments.append((style, fit_line(f"  {label}", width) + "\n", select))
        return fragments

    def _help_text(self) -> str:
        if self.help_query:
            name = self.help_query.lower()
            if name in self.operations_metadata:
                info = self.operations_metadata[name]
                example = example_for(name, info)
                sample = f"\n\nTry  {example}" if example and example != name else ""
                return f"{self._operation_usage(name)}\n\n{info['help']}{sample}\n\nEsc G or /guide {name} for the Field Guide"
            missing = self.plugin_manager.unavailable_operation(name)
            if missing:
                info, hint = missing
                return f"{format_operation_usage(name, info)}\n\n{info['help']}\n\n{hint}"
            if name in SLASH_COMMANDS:
                return f"{name}\n\n{SLASH_COMMANDS[name]}"
            matches = [
                self._operation_usage(op)
                for op in search_operations(self.operations_metadata, name)
            ]
            if matches:
                return "\n".join(matches)
            return f"No matching operations for {name}. Try /operations."
        lines = [
            "",
            "  ─ Start here",
            "  › 2π + sqrt(16)",
            "  › radius = 12",
            "  › pi * radius ^ 2",
            "  › ans / 2",
            "  › add 2 3 | multiply 4",
            "",
            "  ─ Find and reuse",
            "  Esc G       Field Guide for this command",
            "  Esc V       Dictate into the formula at the cursor",
            "  /learn      Practice with worked examples",
            "  /guide      All illustrated guides",
            "  /lab        Advanced tools and editable examples",
            "  /level      Student, Grad Student, PhD or Math Whiz",
            "  Ctrl+F      Search operations",
            "  Ctrl+R      Search calculations",
            "  Ctrl+G      Return to your draft",
            "  ↑↓          Recall input",
            "  Tab         Complete a command",
            "  Shift+Tab   Toggle hints",
            "",
            "  ─ Workspace",
            "  Esc M       Full-width tape",
            "  Ctrl+C      Clear input",
            "  Ctrl+D      Quit",
            "",
            "  ─ Commands",
        ]
        for command, description in SLASH_COMMANDS.items():
            lines.extend([f"  {command}  ", f"    {description}"])
        return "\n".join(lines)

    def _bookmarks_text(self) -> str:
        bookmarks = self.history.list_bookmarks()
        if not bookmarks:
            return "Bookmarks\n\nNo bookmarks saved."
        lines = ["Bookmarks", ""]
        for name, bookmark in sorted(bookmarks.items()):
            lines.append(f"{name}: {bookmark['command']} = {bookmark['result']}")
        return "\n".join(lines)

    def _export_text(self) -> str:
        return "".join(fragment[1] for fragment in self._export_fragments() if len(fragment) >= 2)

    def _export_actions(self) -> List[tuple[str, Callable[[], None], str]]:
        actions = [
            ("Markdown", lambda: self.export_history("markdown"), "Readable .md history report"),
            ("JSON", lambda: self.export_history("json"), "Structured .json data for tools"),
            ("CSV", lambda: self.export_history("csv"), "Spreadsheet-friendly .csv table"),
            ("Napkin", lambda: self._notebook_action("share", ["napkin"]), "Last · pen & coffee"),
            (
                "Receipt",
                lambda: self._notebook_action("share", ["receipt", "history"]),
                "Notebook · till roll",
            ),
            (
                "Printer",
                lambda: self._notebook_action("share", ["printer", "history"]),
                "Notebook · green bar",
            ),
            (
                "Blueprint",
                lambda: self._notebook_action("share", ["blueprint"]),
                "Last · drafting grid",
            ),
        ]
        if sys.platform == "darwin":
            actions.extend(
                [
                    (
                        "Ivory",
                        lambda: self._notebook_action("share", ["ivory"]),
                        "Last · LaTeX PDF",
                    ),
                    (
                        "Midnight",
                        lambda: self._notebook_action("share", ["midnight", "history"]),
                        "Notebook · LaTeX PDF",
                    ),
                    (
                        "Clear",
                        lambda: self._notebook_action("share", ["clear"]),
                        "Last · transparent PNG",
                    ),
                ]
            )
        return actions

    def _export_fragments(self) -> Any:
        from prompt_toolkit.mouse_events import MouseEventType

        actions = self._export_actions()
        self.export_index = min(self.export_index, len(actions) - 1)
        fragments: List[Any] = [
            ("class:side", "Export\n\n"),
            ("class:side", "Click a format or use arrows and Enter.\n"),
            (
                "class:side",
                "Reports include all recent history. Paper uses the current notebook.\n\n",
            ),
            ("class:side", f"Default directory: {self.config.get('export_directory', '~')}\n\n"),
        ]

        for index, (label, action, description) in enumerate(actions):
            selected = index == self.export_index
            row_text = self._fit_line(f" {label:<10} {description}", self._side_row_width())

            def mouse_handler(mouse_event: Any, selected_index: int = index) -> None:
                if mouse_event.event_type not in {
                    MouseEventType.MOUSE_DOWN,
                    MouseEventType.MOUSE_UP,
                }:
                    return
                self.export_index = selected_index
                self.focus_area = "panel"
                self.status = f"Selected export {actions[selected_index][0]}"
                self._focus_panel()
                if mouse_event.event_type == MouseEventType.MOUSE_UP:
                    actions[selected_index][1]()
                self._refresh()

            if selected:
                fragments.append(("[SetCursorPosition]", ""))
            fragments.append(
                (
                    "class:button.focused" if selected else "class:side",
                    f"{row_text}\n",
                    mouse_handler,
                )
            )

        fragments.extend(
            [
                ("class:side", "\nSlash commands still work:\n"),
                ("class:side", "/export markdown [path]\n"),
                ("class:side", "/export json [path]\n"),
                ("class:side", "/export csv [path]\n"),
                ("class:side", "/share napkin 1-3\n"),
                ("class:side", "/format latex\n"),
            ]
        )
        return fragments

    def _settings_text(self) -> str:
        info = self.session_manager.get_current_session_info() or {}
        if self.settings_section == "themes":
            themes = {
                name: self.config.get("themes", {})[name]
                for name in self._menu_theme_names()
                if name in self.config.get("themes", {})
            }
            lines = [
                "Themes",
                "",
                f"Active: {self.config.get('theme', DEFAULT_THEME_NAME)}",
                "",
                "Select a theme above, or edit tui.json to add a custom palette.",
                f"{len(themes)} available themes.",
                "",
            ]
            for name, theme in sorted(themes.items()):
                marker = "*" if name == self.config.get("theme") else " "
                lines.append(f"{marker} {name}: {theme.get('description', '')}")
            return "\n".join(lines)

        if self.settings_section == "layout":
            return "\n".join(
                [
                    "Layout",
                    "",
                    f"side_panel_width: {self.config.get('side_panel_width')}",
                    f"side_panel_min_width: {self.config.get('side_panel_min_width')}",
                    f"side_panel_max_width: {self.config.get('side_panel_max_width')}",
                    f"panel_gap: {self.config.get('panel_gap')}",
                    f"header_height: {self.config.get('header_height')}",
                    f"nav_height: {self.config.get('nav_height')}",
                    f"footer_height: {self.config.get('footer_height')}",
                    f"session_tab_limit: {self.config.get('session_tab_limit')}",
                    f"show_footer: {self.config.get('show_footer')}",
                    "",
                    "Use the controls above to adjust layout.",
                    "Changes are written to tui.json immediately.",
                ]
            )

        if self.settings_section == "shortcuts":
            lines = [
                "",
                "  ─ Keyboard Shortcuts",
                "  Ctrl+F         Find an operation",
                "  Ctrl+R         Search calculations",
                "  Ctrl+G         Back to the tape",
                "  Ctrl+C         Clear the editor",
                "  Ctrl+D         Quit",
                "  Shift+Tab      Toggle argument hints",
                "  Esc M          Toggle the sidebar",
                "",
                "  ─ Editable keys",
            ]
            for action, key in sorted(self.config.get("keybindings", {}).items()):
                label = key.title().replace("Escape", "Esc")
                lines.append(f"  {label:<15}{action.replace('_', ' ').capitalize()}")
            lines.extend(
                [
                    "",
                    "  Edit tui.json to change these keys.",
                    "  Keep Ctrl+H, Backspace and Delete free for editing.",
                ]
            )
            return "\n".join(lines)

        if self.settings_section == "behavior":
            return "\n".join(
                [
                    "",
                    "  ─ Workspace preferences",
                    f"  history_limit          {self.config.get('history_limit')}",
                    f"  export_directory       {self.config.get('export_directory')}",
                    f"  show_footer            {self.config.get('show_footer')}",
                    f"  show_shortcut_hints    {self.config.get('show_shortcut_hints')}",
                    f"  focus_cycle            {' → '.join(self.focus_cycle)}",
                    f"  operations_grouping    {self._operations_grouping()}",
                    "",
                    "  ─ Edit preferences",
                    f"  {self.config.config_file}",
                    "  /settings reload   Read changes from disk",
                ]
            )

        theme = self.theme_override or self.config.get("theme", DEFAULT_THEME_NAME)
        count = sum(not key.startswith("_") for key in self.operations_metadata)
        return "\n".join(
            [
                "",
                "  ─ Math Zen",
                f"  Session       {info.get('name', 'none')}",
                f"  Library       {count} operations",
                f"  Theme         {theme}" + ("  ·  preview" if self.theme_override else ""),
                f"  Quick picks   {'  ·  '.join(self.quick_commands)}",
                "",
                "  ─ Settings",
                "  Themes        Choose a palette",
                "  Layout        Size the sidebar and adjust hints",
                "  Keys          Review shortcuts",
                "  Behavior      Check history and export preferences",
                "",
                "  ─ Configuration",
                f"  {self.config.config_file}",
                "  /settings reload   Read changes from disk",
            ]
        )

    def _create_key_bindings(self) -> Any:
        from prompt_toolkit.filters import Condition, has_focus
        from prompt_toolkit.key_binding import KeyBindings

        kb = KeyBindings()
        settings_menu = Condition(lambda: self.view == "settings" and self.focus_area == "panel")
        input_focus = has_focus(self.input)
        operations_search = has_focus(self.operation_search)
        history_search = has_focus(self.history_search)
        search_focus = operations_search | history_search
        non_input_focus = ~input_focus
        nav_focus = has_focus(self.nav_window)
        panel_focus = Condition(lambda: self.focus_area == "panel") & ~input_focus & ~search_focus
        selectable = panel_focus & Condition(
            lambda: (
                self.view
                in {"operations", "sessions", "history", "export", "settings", "variables"}
            )
        )
        more_focus = Condition(lambda: self.more_operations_open and self.focus_area == "more")

        self._bind(kb, "quit", lambda event: event.app.exit())
        self._bind(kb, "clear_screen", lambda event: event.app.renderer.clear())
        self._bind(kb, "new_session", lambda event: self.new_session())
        self._bind(kb, "previous_session", lambda event: self.previous_session())
        self._bind(kb, "next_session", lambda event: self.next_session())
        self._bind(kb, "operations", lambda event: self.set_view("operations"))
        self._bind(kb, "history", lambda event: self.set_view("history"))
        self._bind(kb, "settings", lambda event: self.set_view("settings"))
        self._bind(kb, "themes", lambda event: self.set_view("themes"))
        self._bind(kb, "bookmark", lambda event: self.bookmark_latest())
        self._bind(kb, "export", lambda event: self.export_markdown())
        self._bind(kb, "run", lambda event: self.submit_input())
        self._bind(kb, "clear_input", lambda event: self._clear_input())
        self._bind(kb, "focus_input", lambda event: self._show_calculator())

        self._bind(kb, "guide", lambda event: self._contextual_guide())
        self._bind(kb, "speak", lambda event: self._slash_speak([]))

        @kb.add("c-r", eager=True)
        def _(event: Any) -> None:
            self.start_history_search()

        @kb.add("escape", "m")
        def _(event: Any) -> None:
            self.toggle_focus_mode()

        @kb.add("c-f", eager=True)
        def _(event: Any) -> None:
            self.start_search()

        @kb.add("c-g", eager=True)
        def _(event: Any) -> None:
            self._show_calculator()
            self.status = "Ready"
            self._refresh()

        @kb.add("c-c", eager=True)
        def _(event: Any) -> None:
            self._show_calculator()
            self._clear_input()

        @kb.add("c-d", eager=True)
        def _(event: Any) -> None:
            event.app.exit()

        @kb.add("up", filter=input_focus, eager=True)
        def _(event: Any) -> None:
            self.recall_input(-1)

        @kb.add("down", filter=input_focus, eager=True)
        def _(event: Any) -> None:
            self.recall_input(1)

        @kb.add("tab", filter=input_focus, eager=True)
        def _(event: Any) -> None:
            if self.input.text.strip():
                self.complete_input()
            elif self.view == "settings":
                self._focus_panel()
            else:
                self.focus_next_area()

        @kb.add("tab", filter=history_search, eager=True)
        def _(event: Any) -> None:
            self._focus_panel()

        @kb.add("tab", filter=operations_search, eager=True)
        def _(event: Any) -> None:
            self.insert_example()

        @kb.add("tab", filter=non_input_focus & ~search_focus, eager=True)
        def _(event: Any) -> None:
            self.focus_next_area()

        @kb.add("s-tab", eager=True)
        def _(event: Any) -> None:
            self.toggle_input_help()

        @kb.add("left", filter=nav_focus, eager=True)
        def _(event: Any) -> None:
            self.move_top_menu_selection("left")

        @kb.add("right", filter=nav_focus, eager=True)
        def _(event: Any) -> None:
            self.move_top_menu_selection("right")

        @kb.add("enter", filter=nav_focus, eager=True)
        def _(event: Any) -> None:
            self.activate_menu_selection()

        @kb.add("left", filter=settings_menu, eager=True)
        def _(event: Any) -> None:
            self.move_menu_selection("left")

        @kb.add("right", filter=settings_menu, eager=True)
        def _(event: Any) -> None:
            self.move_menu_selection("right")

        @kb.add("up", filter=selectable | search_focus, eager=True)
        def _(event: Any) -> None:
            if self.view == "settings":
                self.move_menu_selection("up")
            else:
                self.move_panel_selection("up")

        @kb.add("down", filter=selectable | search_focus, eager=True)
        def _(event: Any) -> None:
            if self.view == "settings":
                self.move_menu_selection("down")
            else:
                self.move_panel_selection("down")

        @kb.add("up", filter=more_focus, eager=True)
        def _(event: Any) -> None:
            self._move_more_operation_selection("up")

        @kb.add("down", filter=more_focus, eager=True)
        def _(event: Any) -> None:
            self._move_more_operation_selection("down")

        @kb.add("enter", filter=selectable | search_focus, eager=True)
        def _(event: Any) -> None:
            if self.view == "settings":
                self.activate_menu_selection()
            else:
                self.activate_panel_selection()

        @kb.add("g", filter=panel_focus, eager=True)
        def _(event: Any) -> None:
            if self.view == "operations":
                self.toggle_operations_grouping()

        @kb.add("enter", filter=more_focus, eager=True)
        def _(event: Any) -> None:
            self._insert_more_operation()

        @kb.add("escape", filter=more_focus, eager=True)
        def _(event: Any) -> None:
            self.more_operations_open = False
            self._focus_input()
            self.status = "Closed more operations"
            self._refresh()

        return kb

    def _bind(self, key_bindings: Any, action: str, handler: Callable[[Any], None]) -> None:
        key_sequence = self.config.keybinding(action)
        keys = tuple(part for part in key_sequence.split() if part)
        if not keys or any(key in RESERVED_EDITING_KEYS for key in keys):
            return

        @key_bindings.add(*keys)
        def _(event: Any) -> None:
            handler(event)

    def _style(self) -> Any:
        from prompt_toolkit.styles import Style

        theme = HIGH_CONTRAST if self.high_contrast else self.theme
        selected = "" if self.colors else " reverse"

        return Style.from_dict(
            {
                "": f"bg:{theme['background']} {theme['text']}",
                "title": f"bg:{theme['title_bg']} {theme['text']}",
                "title.brand": f"{theme['title_text']} bold",
                "title.info": f"{theme['muted']}",
                "title.status": f"{theme['accent_alt']}",
                "title.error": f"{theme['error']} bold",
                "tape.command": f"{theme['text']}",
                "tape.command.prompt": f"{theme['accent']}",
                "tape.answer": f"{theme['accent_alt']} bold",
                "tape.error": f"{theme['error']} bold",
                "tape.hint": f"{theme['muted']}",
                "footer.key": f"{theme['accent']} bold",
                "operation.args": theme["muted"],
                "tape.example": theme["accent_alt"],
                "tape.curve": f"{theme['accent_alt']} bold",
                "math.number": theme["text"],
                "math.operator": theme["warning"],
                "math.function": f"{theme['accent']} bold",
                "math.string": theme["accent_alt"],
                "math.variable": theme["accent_alt"],
                "tape.heading": f"{theme['warning']} bold",
                "category": f"{theme['accent']} bold",
                "operation": f"{theme['text']}",
                "title.subtitle": f"bg:{theme['title_bg']} {theme['muted']}",
                "header": f"bg:{theme['panel_alt']} {theme['text']} bold",
                "footer": f"bg:{theme['background']} {theme['muted']}",
                "footer.hint": f"bg:{theme['background']} {theme['muted']}",
                "favorites": f"bg:{theme['button']} {theme['text']}",
                "favorites.item": f"bg:{theme['button']} {theme['text']}",
                "favorites.item.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "toolbar": f"bg:{theme['panel']} {theme['text']}",
                "workspace": f"bg:{theme['workspace']} {theme['text']}",
                "gutter": f"bg:{theme['gutter']} {theme['muted']}",
                "nav": f"bg:{theme['nav']} {theme['text']}",
                "nav.focused": f"bg:{theme['nav']} {theme['accent']} bold",
                "nav.item": f"bg:{theme['nav']} {theme['text']}",
                "nav.item.selected": f"bg:{theme['nav_selected']} {theme['text']} bold{selected}",
                "nav.spacer": f"bg:{theme['nav']} {theme['muted']}",
                "panel.output": f"bg:{theme['active_panel']} {theme['text']}",
                "panel.output.focused": f"bg:{theme['active_panel']} {theme['text']}",
                "panel.output.title": f"bg:{theme['active_panel']} {theme['accent']} bold",
                "panel.output.focused.title": f"bg:{theme['active_panel']} {theme['accent']} bold",
                "panel.side": f"bg:{theme['inactive_panel']} {theme['text']}",
                "panel.side.focused": f"bg:{theme['active_panel']} {theme['text']}",
                "panel.side.title": f"bg:{theme['inactive_panel']} {theme['accent']} bold",
                "panel.side.focused.title": f"bg:{theme['active_panel']} {theme['accent']} bold",
                "panel.input": f"bg:{theme['input_panel']} {theme['input_text']}",
                "panel.input.title": f"bg:{theme['input_panel']} {theme['input_prompt']} bold",
                "input.help": f"bg:{theme['panel_alt']} {theme['muted']}",
                "input.help.title": f"bg:{theme['panel_alt']} {theme['accent']} bold",
                "slash.completion": f"bg:{theme['panel_alt']} {theme['text']}",
                "slash.completion.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "completion": f"bg:{theme['panel_alt']} {theme['text']}",
                "completion.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "search": f"bg:{theme['panel']} {theme['text']}",
                "search.label": f"bg:{theme['inactive_panel']} {theme['accent']} bold",
                "search.border": f"bg:{theme['inactive_panel']} {theme['accent']} bold",
                "panel.more": f"bg:{theme['active_panel']} {theme['text']}",
                "panel.more.title": f"bg:{theme['active_panel']} {theme['accent']} bold",
                "more.border": f"bg:{theme['active_panel']} {theme['accent']} bold",
                "more.popup": f"bg:{theme['active_panel']} {theme['text']}",
                "more.item": f"bg:{theme['active_panel']} {theme['text']}",
                "more.item.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "settings.tabs": f"bg:{theme['panel_alt']} {theme['text']}",
                "settings.item": f"bg:{theme['panel_alt']} {theme['text']}",
                "settings.item.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "output": f"bg:{theme['active_panel']} {theme['text']}",
                "preview": f"bg:{theme['nav_selected']} {theme['accent_alt']} bold",
                "input": f"bg:{theme['input_panel']} {theme['input_text']}",
                "side": f"bg:{theme['inactive_panel']} {theme['muted']}",
                "button": f"bg:{theme['button']} {theme['text']}",
                "button.focused": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "button.selected": f"bg:{theme['button_focus']} {theme['text']} bold{selected}",
                "text-area": f"bg:{theme['panel']} {theme['text']}",
                "text-area.prompt": f"{theme['input_prompt']} bold",
                "scrollbar.background": f"bg:{theme['panel_alt']}",
                "scrollbar.button": f"bg:{theme['border']}",
                "scrollbar.arrow": f"bg:{theme['button']} {theme['accent']} bold",
                "scrollbar.container": f"bg:{theme['panel_alt']}",
            }
        )

    def _render_transcript(self) -> None:
        limit = 2 * int(self.config.get("history_limit", 300))
        self.output_lines = self.output_lines[-limit:]
        self.output.text = "\n".join(self.output_lines)
        self.output.buffer.cursor_position = len(self.output.text)

    def _append_output(self, line: str) -> None:
        if self._showing_intro:
            self._showing_intro = False
            self.output_lines.clear()
        self.output_lines.append(literal(line))
        self._render_transcript()

    def _append_intro(self) -> None:
        self._showing_intro = True
        self.output_lines = self._intro_lines()
        self._render_transcript()

    def _intro_lines(self) -> List[str]:
        if self._study_level == "whiz":
            return []
        if self._study_level in {"grad", "phd"}:
            return ["  ─ Math Zen", "", "  /learn · /lab · /guide · /level"] if self._study_level == "grad" else ["  ─ Math Zen"]
        columns = self._terminal_columns()
        if columns < 36 or self._terminal_rows() < 15:
            return ["  7 + 5 * 2", "  ans / 2", "  /learn · /help"]
        lines = [
            "",
            "  ─ Try a calculation  ·  /learn",
            "",
            "  7 + 5 * 2       Expression",
            "  mean 2 4 6      Operation",
            "  ans / 2         Last answer",
            "",
            "  ─ Keep working",
            "",
            "  r = 12          Save a value",
            "  pi * r ^ 2      Use it",
            "",
            "  /learn · /guide · /lab · /help",
        ]
        if self._terminal_rows() < 22:
            return [*lines[1:6], "", lines[-1]]
        if self._terminal_rows() - self._command_bar_height() >= 22:
            from cli.workspace_style import intro_curve

            lines[-1:-1] = ["  plot sin -6 6   Plot a curve", *intro_curve(), ""]
        return lines

    def _replace_theme_line(self) -> None:
        if self._showing_intro:
            self._append_intro()

    def _current_session_label(self) -> str:
        info = self.session_manager.get_current_session_info()
        if not info:
            return "No session"
        count = int(info["command_count"])
        suffix = "calculation" if count == 1 else "calculations"
        name = (
            str(info["name"]).removeprefix("Session ")
            if self._terminal_columns() < 76
            else info["name"]
        )
        return f"{name}  ·  {count} {suffix}" if self._terminal_columns() >= 76 else name

    def _title_fragments(self, columns: int | None = None) -> List[tuple[str, str]]:
        from prompt_toolkit.utils import get_cwidth

        columns = columns or self._terminal_columns()
        brand = "  ∑  Math Zen" if columns >= 40 else "  ∑"
        gap = "   " if columns >= 52 else "  "
        available = max(0, columns - get_cwidth(brand) - 2 * len(gap) - 2)
        status = self.status.splitlines()[0] if self.status else ""
        if columns < 60 and status.startswith(("Error:", "Action failed:")):
            # Details already appear on the tape. Leave space for the session name.
            status = "Error"
        status = ellipsize(status, available // 2)
        session = fit_line(self._current_session_label(), available - get_cwidth(status))
        alert = self.status.startswith(
            (
                "Error",
                "Check",
                "Action failed",
                "Unknown",
                "Could not",
                "Export failed",
                "Session not saved",
                "History not saved",
                "Theme not found",
                "Session not found",
                "Slash command error",
                "Invalid",
                "Usage:",
            )
        )
        return [
            ("class:title.brand", brand),
            ("class:title.info", gap + session + gap),
            ("class:title.error" if alert else "class:title.status", status + "  "),
        ]

    def _header_text(self) -> str:
        return self._title_lines(self._terminal_columns())[0]

    def _title_lines(self, columns: int) -> List[str]:
        return ["".join(text for _, text in self._title_fragments(columns))]

    def _terminal_columns(self) -> int:
        import shutil

        return max(12, shutil.get_terminal_size((120, 30)).columns)

    def _terminal_rows(self) -> int:
        import shutil

        return max(6, shutil.get_terminal_size((120, 30)).lines)

    _fit_line = staticmethod(fit_line)
    _ellipsize = staticmethod(ellipsize)

    def _nav_labels(self, columns: int) -> Dict[str, str]:
        if columns < 35:
            return dict(zip(self.menu_items, ["Ops", "Log", "Ses", "Var", "Set", "?", "Out"]))
        if columns < 84:
            return {
                "operations": "Ops",
                "history": "Hist",
                "sessions": "Sess",
                "variables": "Vars",
                "settings": "Set",
                "help": "Help",
                "export": "Save" if columns < 49 else "Export",
            }
        return {view: view.title() for view in self.menu_items}

    def _nav_tab_text(self, label: str, width: int) -> str:
        if width <= 0:
            return ""
        return self._ellipsize(label, width).center(width)

    def focus_next_area(self, reverse: bool = False) -> None:
        if self.focus_area not in self.focus_cycle:
            self.focus_area = self.focus_cycle[-1]
        current_index = self.focus_cycle.index(self.focus_area)
        next_index = current_index - 1 if reverse else current_index + 1
        self.focus_area = self.focus_cycle[next_index % len(self.focus_cycle)]
        self._apply_focus_area()

    def _apply_focus_area(self) -> None:
        if self.focus_area == "transcript":
            self._focus_transcript()
        elif self.focus_area == "nav":
            self._focus_nav()
        elif self.focus_area == "panel":
            self._focus_panel()
        elif self.focus_area == "favorites":
            self._focus_favorites()
        elif self.focus_area == "more":
            self._focus_more_operations()
        else:
            self._focus_input()
        self.status = f"Focus: {self._focus_label()}"
        self._refresh()

    def _focus_label(self) -> str:
        labels = {
            "transcript": "Calculation panel",
            "nav": "Top menu",
            "input": "Input",
            "favorites": "Favorites bar",
            "more": "More operations",
        }
        if self.focus_area == "panel":
            return f"{self._side_panel_title()} panel"
        return labels.get(self.focus_area, self.focus_area.replace("_", " ").title())

    def _focus_transcript(self) -> None:
        self._compact_panel = False
        self.focus_area = "transcript"
        try:
            from prompt_toolkit.application import get_app

            get_app().layout.focus(self.output)
        except Exception:
            pass

    def _focus_panel(self) -> None:
        self._compact_panel = True
        self.focus_area = "panel"
        try:
            from prompt_toolkit.application import get_app

            panel_targets = {
                "operations": self.operations_window,
                "history": self.history_window,
                "sessions": self.sessions_window,
                "variables": self.variables_window,
                "export": self.export_window,
            }
            if self.settings_section in {"themes", "layout"}:
                panel_targets["settings"] = self.preference_window
            target = panel_targets.get(self.view, self.side_panel)
            get_app().layout.focus(target)
        except Exception:
            pass

    def _focus_nav(self) -> None:
        self.focus_area = "nav"
        try:
            from prompt_toolkit.application import get_app

            get_app().layout.focus(self.nav_window)
        except Exception:
            pass

    def _focus_favorites(self) -> None:
        self.focus_area = "favorites"
        try:
            from prompt_toolkit.application import get_app

            get_app().layout.focus(self.favorites_window)
        except Exception:
            pass

    def _focus_more_operations(self) -> None:
        self.focus_area = "more"
        try:
            from prompt_toolkit.application import get_app

            get_app().layout.focus(self.more_operations_window)
        except Exception:
            pass

    def _focus_input(self) -> None:
        self._compact_panel = False
        self.focus_area = "input"
        try:
            from prompt_toolkit.application import get_app

            get_app().layout.focus(self.input)
        except Exception:
            pass

    def _refresh(self, clear: bool = False) -> None:
        self._update_panel_text()
        try:
            from prompt_toolkit.application import get_app

            if clear:
                get_app().renderer.clear()
            get_app().invalidate()
        except Exception:
            pass

    def _clear_input(self) -> None:
        self.input.text = ""
        self._recall_offset = 0
        self.status = "Input cleared"
        self._refresh()

    def _shortcut_help(self) -> str:
        return "".join(text for _, text in self._shortcut_fragments())

    def _shortcut_fragments(self) -> List[tuple[str, str]]:
        columns = self._terminal_columns()
        if self.focus_area == "history_search":
            hints = ["↑↓ choose", "Enter insert", "Ctrl+G back"]
        elif self.focus_area == "search":
            hints = ["↑↓ choose", "Enter insert", "Tab example", "Ctrl+G back"]
            if columns < 54:
                hints = ["Tab example", "Enter insert", "Ctrl+G back"]
        elif self.focus_area == "panel" and self.view == "settings":
            hints = ["←→ tabs", "Ctrl+G back", "↑↓ move", "Enter select"]
        elif self.focus_area == "panel" and self.view == "help":
            hints = ["↑↓ scroll", "Ctrl+G back", "Ctrl+F find"]
        elif self.focus_area == "panel" and self.view == "variables":
            hints = ["↑↓ choose", "Ctrl+G back", "Enter insert"]
        elif (
            self.focus_area != "input"
            or self.view == "settings"
            or (columns < 76 and self._compact_panel)
        ):
            hints = ["Ctrl+G back", "Tab focus", "↑↓ move", "Enter select", "Ctrl+D exit"]
        elif columns < 42:
            hints = ["Ctrl+F find", "Ctrl+D exit", "↑↓ recall"]
        elif columns < 58:
            hints = ["Ctrl+F find", "↑↓ recall", "Ctrl+D exit"]
        else:
            hints = [
                "Tab complete",
                "↑↓ recall",
                "Ctrl+F find",
                "/help",
                f"{self._key_label('quit')} exit",
            ]
            if columns >= 86:
                hints.insert(1, "Shift+Tab hints")
            if columns >= 98:
                hints.insert(-2, "Ctrl+R history")
            if columns >= 112:
                hints.insert(-2, "Esc G guide")
        parts = []
        remaining = columns
        for hint in hints:
            gap = "   " if parts else "  "
            if len(hint) + len(gap) > remaining:
                continue
            remaining -= len(hint) + len(gap)
            key, _, label = hint.rpartition(" ")
            parts.extend(
                [
                    ("class:footer.key", gap + (key or label)),
                    ("class:footer.hint", f" {label}" if key else ""),
                ]
            )
        return [*parts, ("class:footer.hint", " " * remaining)]

    def _key_label(self, action: str) -> str:
        return self.config.keybinding(action).replace("escape", "esc")


FullScreenMathTUI = FullScreenInteractiveApp
