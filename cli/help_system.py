"""Compact, accessible help for the line-oriented calculator."""

from cli.examples import example_for
from cli.command_parser import format_operation_usage, suggest_operation_names
from utils.helpers import format_plugin_list
from utils.terminal import Terminal

REFERENCE = """Math Zen   ·   Type a calculation and press Enter

Try a calculation
  2 + 3 * 4                 Use standard precedence
  radius = 12               Save a value
  pi * radius ^ 2           Use it in an expression
  ans / 2                   Reuse the last result
  add 2 3 | multiply 4      Chain operations

Working with results
  history    !1    bookmark    export
  format     share napkin       sync status
  vars       funcs    config    theme

Sessions
  sessions    session new <name>    session open <name>
  help log    help search:angle     help category:statistics
  learn       learn graph           learn --list
  guide       guide graphs          guide mean
  quit        Ctrl+D exits          Ctrl+C clears input"""


def show_help(topic: str, operations: dict, *, color: bool = True) -> None:
    """Use the same command metadata as the shell and full-screen browser."""
    output = Terminal([] if color else ["--no-color"])
    topic = topic.strip()
    if topic in {"learn", "/learn"}:
        from cli.learn import USAGE

        output.help(USAGE)
    elif topic in {"guide", "/guide"}:
        from cli.field_guide import USAGE

        output.help(USAGE)
    elif not topic:
        output.help(REFERENCE)
    elif topic in {"share", "sync", "format"}:
        from cli.notebooks import GUIDE
        output.help(GUIDE[topic])
    elif topic.startswith("search:"):
        output.help(format_plugin_list(operations, topic.partition(":")[2].strip()))
    elif topic.startswith("category:"):
        category = topic.partition(":")[2].strip().casefold().replace(" ", "_")
        matches = {
            name: info
            for name, info in operations.items()
            if category in info.get("category", "").casefold()
        }
        output.help(format_plugin_list(matches))
    elif topic in operations and not topic.startswith("_"):
        info = operations[topic]
        example = example_for(topic, info)
        sample = f"\n  {example}" if example and example != topic else ""
        output.help(f"Usage: {format_operation_usage(topic, info)}\n{info['help']}{sample}")
    else:
        matches = suggest_operation_names(topic, operations)
        hint = f" Try 'help {matches[0]}'." if matches else f" Try 'help search:{topic}'."
        output.error(f"Unknown operation: {topic}.{hint}")
