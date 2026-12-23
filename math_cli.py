#!/usr/bin/env python3
"""Console entry point for Math Zen."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path
from typing import Sequence

from cli.command_parser import (
    create_global_argument_parser,
    format_unknown_operation_error,
    parse_global_args,
)
from core.plugin_manager import PluginManager
from utils.results import display_result, math_details
from utils.terminal import Terminal, literal
from utils.helpers import format_operation_help, format_plugin_list, format_quick_start


def main(argv: Sequence[str] | None = None) -> int:
    """Report command errors on stderr without exiting an embedding application."""
    args = list(sys.argv[1:] if argv is None else argv)
    errors = Terminal(args, sys.stderr)
    try:
        return _run(args, errors)
    except BrokenPipeError:
        return 0
    except (ArithmeticError, TypeError, ValueError, FileNotFoundError, KeyError) as exc:
        errors.error(f"Error: {exc}")
        return 2
    except (OSError, RuntimeError) as exc:
        errors.error(f"Error: {exc}")
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        errors.error(f"Error: operation failed: {exc}")
        return 1


def _run(argv: list[str], errors: Terminal) -> int:
    output = Terminal(argv)
    parser = create_global_argument_parser()
    options, args = parse_global_args(parser, argv)
    if options.version:
        from importlib.metadata import PackageNotFoundError, version

        try:
            release = version("math-cli")
        except PackageNotFoundError:
            # Running this file from a fresh, uninstalled checkout.
            import tomllib

            with Path(__file__).with_name("pyproject.toml").open("rb") as project:
                release = tomllib.load(project)["project"]["version"]
        print(f"Math Zen {release}")
        return 0
    # Python 3.14's argparse can infer the embedding process as the program.
    invoked_as = Path(sys.argv[0]).name if sys.argv else ""
    prog = invoked_as if invoked_as in {"math", "math-zen", "math-cli", "math_cli.py"} else "math"
    if args[:1] == ["--"]:
        args = args[1:]
    help_requested = any(arg in ("-h", "--help") for arg in args) or args[:1] == ["help"]
    interactive = options.interactive or options.full_screen_tui or options.classic_interactive
    if options.theme and (not interactive or options.classic_interactive or options.screen_reader):
        raise ValueError("Use --theme with the full-screen interactive mode (-i)")
    if help_requested:
        args = [arg for arg in args if arg not in ("-h", "--help", "help")]
    if not args and (help_requested or not (options.list_plugins or interactive)):
        output.help(format_quick_start(prog))
        return 0

    if not interactive and not options.list_plugins and args[:1] == ["learn"]:
        from cli.learn import USAGE, learn

        if help_requested:
            output.help(USAGE)
        elif options.notebook:
            raise ValueError("Practice stays outside notebooks. Run math learn.")
        else:
            learn(args[1:], plain=options.plain, reader=options.screen_reader,
                  colors=output.color and not output.contrast)
        return 0

    if not interactive and not options.list_plugins and args and args[0] in ("guide", "--guide"):
        from cli.field_guide import USAGE, guide

        if help_requested:
            output.help(USAGE)
        else:
            print(literal(guide(args[1:], plain=options.plain, reader=options.screen_reader)))
        return 0

    if not interactive and not options.list_plugins and args[:1] == ["speak"]:
        from cli.speech import USAGE, preview

        if help_requested:
            output.help(USAGE)
        elif options.notebook:
            raise ValueError("Use /speak inside the calculator to review before saving.")
        else:
            print(literal(preview(args[1:], plain=options.plain)))
        return 0

    if not interactive and not options.list_plugins and args[:1] == ["mcp"]:
        from cli.mcp_server import GUIDE, run

        if help_requested:
            output.help(GUIDE)
            return 0
        if options.notebook:
            raise ValueError("Pass a notebook to a tool call, not to the MCP server")
        return run(args[1:], options.plugin_dir or [])

    if (
        not interactive
        and not options.list_plugins
        and args
        and args[0] in ("sync", "share", "format")
    ):
        from cli.notebooks import GUIDE, shell

        if help_requested:
            output.help(GUIDE[args[0]])
        else:
            print(literal(shell(args[0], args[1:], options.notebook)))
        return 0

    manager = _initialize_plugin_manager(options.plugin_dir or [])
    metadata = {
        name: spec
        for name, spec in manager.get_operations_metadata().items()
        if not name.startswith("_")
    }
    if not metadata:
        raise RuntimeError("No math operations found")
    if options.list_plugins:
        output.help(format_plugin_list(metadata, " ".join(args)))
        return 0
    if not interactive and args[:1] == ["lab"] and "lab" not in metadata:
        from cli.study import TOPICS, lab_example, overview, point_readout

        if args[1:2] == ["point"]:
            print("\n".join(point_readout(args[2:])))
            return 0
        topic = " ".join(args[1:]).lower()
        if topic in metadata and topic not in TOPICS:
            print(lab_example(topic, metadata[topic]) or format_operation_help(prog, topic, metadata[topic]))
        else:
            print("\n".join(overview(topic)))
        return 0
    if help_requested:
        if args[0] not in metadata:
            missing = manager.unavailable_operation(args[0])
            if missing:
                info, hint = missing
                output.help(f"{format_operation_help(prog, args[0], info)}\n\n{hint}")
                return 0
            return _unknown(args[0], metadata, prog, errors)
        output.help(format_operation_help(prog, args[0], metadata[args[0]]))
        return 0
    if interactive:
        if options.notebook:
            raise ValueError("Use /session open in the interactive calculator")
        if args:
            raise ValueError(f"Unexpected argument {args[0]!r} in interactive mode. See --help")
        return _interactive(manager, metadata, options)

    from cli.command_engine import MathCommandEngine

    if args[0] in ("--exact", "--digits"):
        if args[0] == "--exact" and len(args) >= 2:
            args = ["exact", " ".join(args[1:])]
        elif args[0] == "--digits" and len(args) >= 3:
            args = ["precision", " ".join(args[2:]), args[1]]
        else:
            raise ValueError("Use --exact <expression> or --digits <count> <expression>")
    first = args[0]
    if first.startswith("--"):
        raise ValueError(f"Unknown option {first!r}. See --help")
    text = _shell_input(args, metadata)
    if options.notebook:
        from utils.drive import automatic
        from utils.history import HistoryManager
        from utils.sessions import SessionManager

        sessions, recent = SessionManager(), HistoryManager(max_entries=1000)
        if warning := automatic(sessions, recent):
            errors.error(warning)
        if not sessions.load_session(options.notebook):
            if sessions.warning:
                raise ValueError(sessions.warning)
            sessions.create_session(options.notebook)
        engine = MathCommandEngine(manager, metadata, session_manager=sessions, history=recent)
    else:
        engine = MathCommandEngine(manager, metadata, record_history=False)
    try:
        execution = engine.execute(text)
        if execution.warning:
            errors.error(execution.warning)
        result = execution.result
    except ValueError as exc:
        if str(exc).startswith("Unknown operation: "):
            return _unknown(str(exc).removeprefix("Unknown operation: "), metadata, prog, errors)
        raise
    if options.plain:
        print(literal(result))
    else:
        output.result(display_result(result))
        for line in math_details(result):
            print(output.paint("    " + line, "hint"))
    return 0


def _unknown(name: str, metadata: dict, prog: str, errors: Terminal) -> int:
    errors.error(format_unknown_operation_error(name, metadata, prog=prog))
    return 2


def _shell_input(args: list[str], metadata: dict) -> str:
    """Preserve shell argument boundaries for file names and quoted formulae."""
    if len(args) == 1:
        return args[0]
    if args[0] in metadata:
        return " ".join(
            shlex.quote(argument)
            if any(ch.isspace() or ch in "'\"\\|" for ch in argument) and argument != "|"
            else argument
            for argument in args
        )
    return " ".join(args)


def _interactive(manager: PluginManager, metadata: dict, options) -> int:
    colors = not (
        options.no_color or os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb"
    )
    if options.classic_interactive or options.screen_reader:
        from cli.interactive_mode import run_interactive_mode

        run_interactive_mode(
            manager,
            metadata,
            colors,
            not options.no_animations,
            {"screen_reader_mode": options.screen_reader, "high_contrast": options.high_contrast},
        )
        return 0

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError(
            "Full-screen interactive mode requires an interactive terminal. "
            "Use --classic-interactive for the prompt-loop mode."
        )
    from cli.interactive_app import run_interactive_app

    appearance = {}
    if not colors:
        appearance["colors"] = False
    if options.theme:
        appearance["theme"] = options.theme
    if options.high_contrast:
        appearance["high_contrast"] = True
    run_interactive_app(manager, metadata, **appearance)
    return 0


def _initialize_plugin_manager(extra_directories: Sequence[str]) -> PluginManager:
    manager = PluginManager()
    for directory in extra_directories:
        path = Path(directory).expanduser()
        if not path.is_dir():
            raise ValueError(f"Plugin directory not found: {path}")
        manager.add_plugin_directory(str(path.resolve()))
    manager.discover_plugins()
    return manager


if __name__ == "__main__":
    sys.exit(main())
