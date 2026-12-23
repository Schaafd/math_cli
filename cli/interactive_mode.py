import shlex
import sys
from typing import Dict

from cli.command_engine import MathCommandEngine
from cli.command_parser import suggest_operation_names
from cli.multiline_input import MultilineDetector, collect_multiline_input
from utils.config import get_config
from utils.history import HistoryManager
from utils.results import display_result
from utils.terminal import literal
from rich.text import Text
from utils.sessions import get_session_manager
from utils.visual import (
    print_result,
    print_error,
    print_info,
    print_success,
    print_tip,
    print_history_table,
    console,
    preferences,
)

SPECIAL_NUMBER_ANIMATIONS_CONFIG_KEY = "special_number_animations_enabled"


def should_show_special_number_animations() -> bool:
    """Return whether interactive mode should show special-number/easter-egg panels."""
    try:
        from utils.config import get_config

        return bool(get_config().get(SPECIAL_NUMBER_ANIMATIONS_CONFIG_KEY, False))
    except Exception:
        return False


from cli.help_system import show_help

try:
    from prompt_toolkit import PromptSession
    from prompt_toolkit.history import InMemoryHistory
    from cli.autocompletion import MathOperationCompleter
    from cli.keybindings import create_key_bindings, get_bottom_toolbar_text

    PROMPT_TOOLKIT_AVAILABLE = True
except ImportError:
    PROMPT_TOOLKIT_AVAILABLE = False


def run_interactive_mode(
    plugin_manager,
    operations_metadata: Dict,
    enable_colors=True,
    enable_animations=True,
    accessibility_settings=None,
) -> None:
    """Run the CLI in interactive mode with rich visual enhancements.

    Args:
        plugin_manager: Plugin manager instance
        operations_metadata: Dictionary of operation metadata
        enable_colors: Whether to enable colors
        enable_animations: Whether to enable animations
        accessibility_settings: Optional accessibility settings dictionary
    """
    terminal = sys.stdin.isatty() and sys.stdout.isatty()
    accessibility_settings = accessibility_settings or {}
    config = get_config()
    reader = accessibility_settings.get("screen_reader_mode") or config.get("screen_reader_mode")
    preferences.colors_enabled = (
        terminal and enable_colors and config.get("colors_enabled") and not reader
    )
    preferences.animations_enabled = (
        preferences.colors_enabled
        and enable_animations
        and config.get("animations_enabled")
        and not config.get("reduce_motion")
    )
    from utils.themes import apply_theme_to_visual

    contrast = accessibility_settings.get("high_contrast") or config.get("high_contrast")
    selected_theme = "high-contrast" if contrast else config.get("theme", "default")
    if not apply_theme_to_visual(selected_theme):
        apply_theme_to_visual("default")

    history = HistoryManager(
        max_entries=config.get("history_limit", 1000),
        persistent=config.get("auto_save_history", True),
    )
    session_manager = get_session_manager()
    engine = MathCommandEngine(
        plugin_manager, operations_metadata, history=history, session_manager=session_manager
    )
    from core.variables import get_variable_store

    for warning in (
        config.warning,
        history.warning,
        session_manager.warning,
        get_variable_store().warning,
    ):
        if warning:
            print(literal(warning), file=sys.stderr)
    if terminal:
        print_info("Math Zen  ·  Enter a calculation, help, or quit")
        if config.get("show_tips"):
            print_tip("Try 2^8, then ans / 4. Use ↑ to recall a calculation.")

    def handle_history_command(args):
        """Handle history-related commands."""
        if not args:
            # Display all history
            entries = history.get_all_entries()
            print_history_table(entries)
        elif args[0] == "clear":
            # Clear history
            history.clear()
            print_success("History cleared")
        else:
            # Show specific history entry
            try:
                idx = int(args[0]) - 1  # Convert to 0-based index
                entry = history.get_entry(idx)
                if entry:
                    print_info(f"{args[0]}: {entry['command']} = {display_result(entry['result'])}")
                else:
                    print_error(
                        f"History entry {args[0]} not found",
                        f"Valid range: 1-{len(history.get_all_entries())}",
                    )
            except ValueError:
                print_error(f"Invalid history index: {args[0]}", "Expected a numeric index")

    def handle_config_command(args):
        """Handle configuration commands."""
        from utils.config import get_config

        config = get_config()

        if not args:
            # Show all configuration
            config.show_config()
        elif args[0] == "set" and len(args) >= 3:
            # Set a configuration value
            key = args[1]
            value = args[2]

            # Convert value to appropriate type
            if value.lower() in ("true", "false"):
                value = value.lower() == "true"
            elif value.isdigit():
                value = int(value)

            if config.set(key, value):
                print_success(f"Configuration updated: {key} = {value}")
            else:
                print_error(config.warning or "Failed to save configuration")
        elif args[0] == "get" and len(args) >= 2:
            # Get a configuration value
            key = args[1]
            value = config.get(key)
            if value is not None:
                print_info(f"{key} = {value}")
            else:
                print_error(f"Configuration key not found: {key}")
        elif args[0] == "reset":
            # Reset to defaults
            if config.reset():
                print_success("Configuration reset to defaults")
            else:
                print_error("Failed to reset configuration")
        else:
            print_error(
                "Invalid config command", "Usage: config [set <key> <value> | get <key> | reset]"
            )

    def handle_theme_command(args):
        """Handle theme commands."""
        from utils.themes import get_theme_manager, THEMES
        from utils.config import get_config

        theme_manager = get_theme_manager()
        config = get_config()

        if not args:
            # List all available themes
            themes = theme_manager.list_themes()
            current = config.get("theme", "default")

            if not preferences.colors_enabled:
                for name, description in sorted(themes.items()):
                    print_info(f"{name}: {description}")
                print_info(f"Current theme: {current}")
                return
            console.print("\n[bold]Available Themes:[/bold]\n")
            for name, description in sorted(themes.items()):
                marker = "→" if name == current else " "
                console.print(f"{marker} [cyan]{name:15}[/cyan] {description}")
            console.print(f"\n[dim]Current theme: {current}[/dim]")
        elif args[0] == "set" and len(args) >= 2:
            # Set a theme
            theme_name = args[1]
            if theme_name not in THEMES:
                available = ", ".join(THEMES.keys())
                print_error(f"Theme not found: {theme_name}", f"Available themes: {available}")
            elif not config.set("theme", theme_name):
                print_error(config.warning or "Could not save theme")
            elif contrast:
                print_success(f"Saved {theme_name}. High contrast is active.")
            else:
                apply_theme_to_visual(theme_name)
                print_success(f"Theme changed to: {theme_name}")
        elif args[0] == "preview" and len(args) >= 2:
            # Preview a theme
            theme_name = args[1]
            if preferences.colors_enabled:
                theme_manager.preview_theme(theme_name)
            else:
                print_info(
                    theme_manager.list_themes().get(theme_name, f"Theme not found: {theme_name}")
                )
        else:
            print_error("Invalid theme command", "Usage: theme [set <name> | preview <name>]")

    def handle_export_command(args):
        """Handle history export commands."""
        from pathlib import Path

        if not args or len(args) < 2:
            print_error(
                "Invalid export command",
                "Usage: export <format> <filepath>\nFormats: json, csv, markdown",
            )
            return

        format_type = args[0].lower()
        filepath = Path(" ".join(args[1:])).expanduser()

        try:
            if format_type == "json":
                if history.export_to_json(filepath):
                    print_success(f"History exported to {filepath}")
                else:
                    print_error("Failed to export history")
            elif format_type == "csv":
                if history.export_to_csv(filepath):
                    print_success(f"History exported to {filepath}")
                else:
                    print_error("Failed to export history")
            elif format_type == "markdown" or format_type == "md":
                if history.export_to_markdown(filepath):
                    print_success(f"History exported to {filepath}")
                else:
                    print_error("Failed to export history")
            else:
                print_error(
                    f"Unknown export format: {format_type}",
                    "Supported formats: json, csv, markdown",
                )
        except Exception as e:
            print_error(f"Export failed: {str(e)}")

    def handle_bookmark_command(args):
        """Handle bookmark commands."""
        if not args or args[0] == "list":
            # List all bookmarks
            bookmarks = history.list_bookmarks()
            if not bookmarks:
                print_info("No bookmarks saved")
                return

            if not preferences.colors_enabled:
                for name, item in sorted(bookmarks.items()):
                    print_info(f"{name}: {item['command']} = {display_result(item['result'])}")
                return
            from rich.table import Table
            from rich import box

            table = Table(title="Saved Bookmarks", box=box.ROUNDED, header_style="bold cyan")
            table.add_column("Name", style="yellow bold")
            table.add_column("Command", style="cyan")
            table.add_column("Result", style="green bold")

            for name, bookmark in sorted(bookmarks.items()):
                from utils.visual import format_number

                table.add_row(
                    Text(literal(name)), Text(literal(bookmark["command"])), Text(format_number(bookmark["result"]))
                )

            console.print(table)
        elif args[0] == "save" and len(args) >= 3:
            # Save a bookmark: bookmark save <index> <name>
            try:
                index = int(args[1]) - 1  # Convert to 0-based
                name = " ".join(args[2:])
                history.bookmark_result(index, name)
                print_success(f"Result bookmarked as '{name}'")
            except ValueError:
                print_error("Invalid bookmark index", "Usage: bookmark save <history_index> <name>")
        elif args[0] == "get" and len(args) >= 2:
            # Get a bookmark value
            name = " ".join(args[1:])
            bookmark = history.get_bookmark(name)
            if bookmark:
                from utils.visual import format_number

                print_info(
                    f"Bookmark '{name}': {bookmark['command']} = {format_number(bookmark['result'])}"
                )
            else:
                print_error(f"Bookmark not found: {name}")
        elif args[0] == "delete" and len(args) >= 2:
            # Delete a bookmark
            name = " ".join(args[1:])
            if history.delete_bookmark(name):
                print_success(f"Bookmark deleted: {name}")
            else:
                print_error(f"Bookmark not found: {name}")
        else:
            print_error(
                "Invalid bookmark command",
                "Usage: bookmark [save <index> <name> | get <name> | delete <name>]",
            )

    def handle_perf_command(args):
        """Handle performance monitoring commands."""
        from utils.performance import get_monitor, get_startup_metrics

        monitor = get_monitor()

        if not args:
            # Show performance summary
            monitor.print_summary()
        elif args[0] == "reset":
            # Reset metrics
            monitor.reset()
            print_success("Performance metrics reset")
        elif args[0] == "startup":
            # Show startup metrics
            metrics = get_startup_metrics()
            console.print("\n[cyan]Startup Metrics:[/cyan]")
            console.print(f"  Uptime: {metrics['uptime']:.2f}s")
            console.print(f"  Memory Usage: {metrics['memory_usage']:.2f} MB")
            console.print(f"  Memory Delta: {metrics['memory_delta']:.2f} MB")
        else:
            print_error("Invalid perf command", "Usage: perf [reset | startup]")

    def handle_session_command(args):
        """Handle session management commands."""

        if not args:
            # Show current session info
            session_info = session_manager.get_current_session_info()
            if session_info:
                print_info(f"Current session: {session_info['name']}  ({session_info['id']})")
                print_info(f"  Created: {session_info['created_at']}")
                print_info(f"  Commands: {session_info['command_count']}")
            else:
                print_info("No active session")

        elif args[0] == "current":
            # Show current session info (same as no args)
            handle_session_command([])

        elif args[0] == "new" and len(args) >= 2:
            # Create new session
            session_name = " ".join(args[1:])
            session_id = session_manager.create_session(session_name)
            if session_id:
                print_success(f"Created and switched to new session: '{session_name}'")
            else:
                print_error("Failed to create session")

        elif args[0] == "open" and len(args) >= 2:
            # Open an existing session
            identifier = " ".join(args[1:])
            session_data = session_manager.load_session(identifier)
            if session_data:
                print_success(f"Opened session: '{session_data['name']}'")
                # Show session info
                print_info(f"Commands in this session: {len(session_data.get('commands', []))}")
            else:
                print_error(f"Session not found: {identifier}")

        elif args[0] == "rename" and len(args) >= 2:
            # Rename current session
            new_name = " ".join(args[1:])
            session_info = session_manager.get_current_session_info()
            if session_info:
                if session_manager.rename_session(session_info["id"], new_name):
                    print_success(f"Session renamed to: '{new_name}'")
                else:
                    print_error("Failed to rename session")
            else:
                print_error("No active session to rename")

        elif args[0] == "delete" and len(args) >= 2:
            # Delete a session
            identifier = " ".join(args[1:])
            if session_manager.delete_session(identifier):
                print_success(f"Session deleted: {identifier}")
            else:
                print_error(
                    f"Failed to delete session: {identifier}",
                    "Note: Cannot delete the currently active session",
                )

        elif args[0] == "clear":
            # Clear current session commands
            session_manager.clear_current_session()
            print_success("Current session commands cleared")

        elif args[0] in ["next", "n"]:
            # Switch to next session
            next_id = session_manager.next_session()
            if next_id:
                session_info = session_manager.get_current_session_info()
                print_success(f"Switched to next session: '{session_info['name']}'")
            else:
                print_info("Only one session available or no sessions")

        elif args[0] in ["prev", "previous", "p"]:
            # Switch to previous session
            prev_id = session_manager.previous_session()
            if prev_id:
                session_info = session_manager.get_current_session_info()
                print_success(f"Switched to previous session: '{session_info['name']}'")
            else:
                print_info("Only one session available or no sessions")

        else:
            print_error(
                "Invalid session command",
                "Usage: session [current | new <name> | open <id/name> | rename <name> | delete <id/name> | clear | next | prev]",
            )

    def handle_sessions_command(args):
        """Handle sessions list command."""
        from rich.table import Table
        from rich import box
        from datetime import datetime

        sessions = session_manager.list_sessions()

        if not sessions:
            print_info("No sessions found")
            return

        if not preferences.colors_enabled:
            for item in sessions:
                active = " (current)" if item["is_active"] else ""
                print_info(
                    f"{item['name']}{active}  {item['id']}  {item['command_count']} commands"
                )
            return

        table = Table(
            title=f"[bold]Math Zen Sessions[/bold] ({len(sessions)} total)",
            box=box.ROUNDED,
            header_style="bold cyan",
        )

        table.add_column("Name", style="yellow bold")
        table.add_column("ID", style="dim")
        table.add_column("Commands", justify="right", style="green")
        table.add_column("Updated", style="cyan")
        table.add_column("Status", justify="center")

        for session in sessions:
            # Format timestamp
            try:
                dt = datetime.fromisoformat(session["updated_at"])
                updated = dt.strftime("%b %d, %H:%M")
            except (TypeError, ValueError):
                updated = session["updated_at"]

            # Status indicator
            status = "●" if session["is_active"] else ""
            status_style = "green bold" if session["is_active"] else "dim"

            table.add_row(
                Text(literal(session["name"])),
                Text(literal(session["id"])),
                str(session["command_count"]),
                Text(literal(updated)),
                f"[{status_style}]{status}[/{status_style}]",
            )

        console.print("\n")
        console.print(table)
        console.print("\n[dim]● = Active session[/dim]")
        console.print("[dim]Use 'session open <id or name>' to switch sessions[/dim]\n")

    def handle_s_command(args):
        """Handle shorthand 's' command for quick session switching."""
        if not args:
            # No args, just show current session
            handle_session_command([])
        else:
            # Quick switch to session
            identifier = " ".join(args)
            session_data = session_manager.load_session(identifier)
            if session_data:
                print_success(f"Switched to: '{session_data['name']}'")
            else:
                print_error(f"Session not found: {identifier}")

    def handle_vim_command(args):
        """Handle vim-style session commands."""
        if not args:
            return

        vim_cmd = args[0].lower()

        if vim_cmd == ":s":
            # Switch to session
            if len(args) < 2:
                print_error("Usage: :s <session_name>")
                return

            identifier = " ".join(args[1:])
            session_data = session_manager.load_session(identifier)
            if session_data:
                print_success(f"Switched to: '{session_data['name']}'")
            else:
                print_error(f"Session not found: {identifier}")

        elif vim_cmd == ":sn":
            # Next session
            next_id = session_manager.next_session()
            if next_id:
                session_info = session_manager.get_current_session_info()
                print_success(f"Next session: '{session_info['name']}'")
            else:
                print_info("Only one session available")

        elif vim_cmd == ":sp":
            # Previous session
            prev_id = session_manager.previous_session()
            if prev_id:
                session_info = session_manager.get_current_session_info()
                print_success(f"Previous session: '{session_info['name']}'")
            else:
                print_info("Only one session available")

        elif vim_cmd == ":sl":
            # List sessions
            handle_sessions_command([])

        else:
            print_error(f"Unknown vim command: {vim_cmd}", "Available: :s <name>, :sn, :sp, :sl")

    handlers = {
        "history": handle_history_command,
        "config": handle_config_command,
        "theme": handle_theme_command,
        "export": handle_export_command,
        "bookmark": handle_bookmark_command,
        "perf": handle_perf_command,
        "session": handle_session_command,
        "sessions": handle_sessions_command,
        "s": handle_s_command,
    }
    session = None
    if PROMPT_TOOLKIT_AVAILABLE and terminal and not reader:
        from prompt_toolkit.application import get_app
        from prompt_toolkit.filters import Condition
        from prompt_toolkit.output import ColorDepth
        from prompt_toolkit.styles import Style
        from cli.workspace_style import MathLexer, HIGH_CONTRAST, TIDE

        palette = HIGH_CONTRAST if contrast else TIDE
        style = Style.from_dict(
            {
                "bottom-toolbar": f"noreverse bg:{palette['inactive_panel']} {palette['text']}",
                "prompt": f"bold {palette['input_prompt']}",
                "math.function": "ansicyan bold",
                "math.operator": "ansiyellow",
                "math.variable": "ansigreen",
            }
        )

        detector = MultilineDetector()

        @Condition
        def is_multiline():
            return detector.needs_continuation(get_app().current_buffer.text)[0]

        session = PromptSession(
            history=InMemoryHistory(),
            completer=MathOperationCompleter(operations_metadata, session_manager, classic=True),
            complete_while_typing=config.get("tab_complete_on_type", False),
            key_bindings=create_key_bindings(history),
            bottom_toolbar=(lambda: get_bottom_toolbar_text(engine.last_result))
            if config.get("show_toolbar", True)
            else None,
            style=style,
            lexer=MathLexer(operations_metadata),
            color_depth=None if preferences.colors_enabled else ColorDepth.DEPTH_1_BIT,
            multiline=is_multiline,
            prompt_continuation="... ",
        )

    pending_formula = ""
    while True:
        try:
            if session:
                default, pending_formula = pending_formula, ""
                user_input = session.prompt([("class:prompt", "❯ ")], **({"default": default} if default else {})).replace("\\\n", " ").strip()
            else:
                user_input = collect_multiline_input(
                    "Enter command: " if terminal else "", "... " if terminal else ""
                ).strip()

            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "/exit", "/quit"):
                break
            if user_input.startswith("!") and user_input[1:].isdigit():
                entry = history.get_entry(int(user_input[1:]) - 1)
                if not entry:
                    print_error("History entry not found")
                    continue
                user_input = entry["command"]
                print_info(f"Re-running: {user_input}")
            if user_input.startswith("/"):
                user_input = user_input[1:].strip() or "help"
            parts = user_input.split(maxsplit=1)
            if parts[0].lower() == "help":
                show_help(
                    parts[1] if len(parts) > 1 else "",
                    operations_metadata,
                    color=preferences.colors_enabled,
                )
                continue

            op_name, *arg_parts = shlex.split(user_input)
            if op_name.lower() in {"learn", "/learn"}:
                from cli.learn import learn

                draft_example = learn(arg_parts, edit=bool(session), reader=bool(reader),
                                      colors=bool(preferences.colors_enabled))
                if draft_example and session:
                    pending_formula = draft_example
                continue
            if op_name.lower() == "speak":
                from cli.speech import draft

                try:
                    formula = draft(arg_parts)
                    if session:
                        pending_formula = formula
                    else:
                        print_info("Voice draft · " + formula)
                except ValueError as exc:
                    print_error(str(exc))
                continue
            if op_name.lower() == "guide":
                from cli.field_guide import guide

                print(literal(guide(arg_parts, reader=bool(reader))))
                continue
            if op_name in ("sync", "share", "format"):
                from cli.notebooks import run

                print(literal(run(op_name, arg_parts, session_manager, history)))
                if op_name == "sync":
                    engine.restore_answer()
                continue
            if op_name in handlers or op_name.startswith(":"):
                if op_name.startswith(":"):
                    handle_vim_command([op_name, *arg_parts])
                else:
                    handlers[op_name](arg_parts)
                if op_name in {"session", "s"} or op_name.startswith(":"):
                    engine.restore_answer()
                if op_name in ("session", "s", "bookmark") or op_name.startswith(":"):
                    if warning := engine.sync_if_enabled():
                        print_error(warning)
                continue

            try:
                from utils.performance import measure

                with measure(f"operation_{op_name}"):
                    execution = engine.execute(user_input)
                    result = execution.result
                print_result(result)
                from utils.results import math_details

                for line in math_details(result):
                    print_info(line)
                if execution.warning:
                    print_error(execution.warning)

                # Phase 4: Check for special numbers and easter eggs
                if preferences.animations_enabled and isinstance(result, (int, float)):
                    from utils.animations import (
                        get_milestone_detector,
                        get_special_number_detector,
                        AnimationController,
                    )

                    animation_controller = AnimationController(console, enable_animations)

                    if should_show_special_number_animations():
                        # Check for easter eggs first (takes priority)
                        easter_egg_shown = animation_controller.check_and_show_easter_egg(result)

                        # Check for special numbers (if no easter egg)
                        if not easter_egg_shown:
                            special_detector = get_special_number_detector()
                            special_info = special_detector.check_number(result)
                            if special_info:
                                name, emoji = special_info
                                animation_controller.show_special_number(name, emoji, result)

                    # Check for calculation milestones
                    milestone_detector = get_milestone_detector()
                    milestone = milestone_detector.increment()
                    if milestone:
                        animation_controller.celebrate_milestone(milestone)

            except (ValueError, ArithmeticError, OSError) as exc:
                suggestions = suggest_operation_names(op_name, operations_metadata)
                hint = None
                if str(exc).startswith("Unknown operation") and suggestions:
                    hint = f"Did you mean {', '.join(suggestions)}?"
                print_error(str(exc), hint)
        except KeyboardInterrupt:
            print_info("Calculation cancelled")
        except EOFError:
            break
        except Exception as exc:
            print_error(str(exc))
