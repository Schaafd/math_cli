"""Plain-text help for shell use, including narrow and redirected terminals."""

import shutil
import textwrap

from cli.command_parser import CATEGORY_NAMES, format_operation_usage, search_operations


def format_quick_start(prog: str) -> str:
    width = max(26, min(90, shutil.get_terminal_size().columns))
    lines = ["Math Zen   ·   Terminal calculator"]
    for command in ("<operation> [arguments...]", "'<expression>'"):
        label = "Usage: " if command[0] == "<" else "       "
        lines.append(
            textwrap.fill(f"{label}{prog} [options] {command}", width, subsequent_indent="       ")
        )
    lines.extend(["", "Try a calculation"])
    examples = [("add 2 3", "5"), ("'sqrt(16) + 2^3'", "12"), ("'add 7 2 | multiply 4'", "36")]
    for expression, answer in examples:
        command = f"  {prog} {expression}"
        row = f"{command:<{min(width - 5, 38)}} → {answer}"
        lines.append(textwrap.fill(row, width, subsequent_indent="    "))

    def option(flag: str, description: str):
        if width >= 56:
            lines.append(
                textwrap.fill(f"  {flag:<24} {description}", width, subsequent_indent=" " * 27)
            )
        else:
            lines.extend(
                [
                    f"  {flag}",
                    textwrap.fill(
                        description, width, initial_indent="    ", subsequent_indent="    "
                    ),
                ]
            )

    lines.extend(["", "Explore"])
    option("-i, --interactive", "Open the calculator (--tui, --full-screen-tui)")
    option("--classic-interactive", "Start a line-by-line session")
    option("learn [lesson]", "Take a guided tour or try a lesson (learn --list)")
    option("speak [phrase]", "Speak a calculation or use a transcript")
    option("--exact  --digits N", "Exact math or 1–250 significant digits")
    option("lab  guide [topic]", "Math Lab examples and the Field Guide (guide --list)")
    option("--list-plugins [query]", "Find operations by name or topic")
    option("<operation> --help", f"See arguments, e.g. {prog} log --help")
    option("--notebook NAME", "Save a calculation and continue from ans")
    option("sync  share  format  mcp", "iCloud Drive, cards, equations and local tools")
    option("--plain", "Print just the result for a pipeline")
    option("--plugin-dir PATH", "Load trusted plugins from a directory")
    option("--theme NAME", "Try a palette, e.g. " + prog + " -i --theme tide")
    lines.append(
        textwrap.fill(
            "--no-color  --no-animations  --screen-reader  --high-contrast  --version",
            width,
            initial_indent="  ",
            subsequent_indent="  ",
            break_on_hyphens=False,
        )
    )
    return "\n".join(lines)


def format_operation_help(prog: str, name: str, info: dict) -> str:
    import shlex
    from cli.examples import example_for

    example = example_for(name, info)
    sample = (
        f"\n\n  {prog} {shlex.join(shlex.split(example))}" if example and example != name else ""
    )
    return f"Usage: {prog} {format_operation_usage(name, info)}\n\n{info['help']}{sample}\n\nField Guide  ·  {prog} guide {name}"


def format_plugin_list(operations_metadata, query=""):
    """Show full signatures and descriptions, grouped by declared category."""
    groups = {}
    names = (
        search_operations(operations_metadata, query)
        if query.strip()
        else sorted(operations_metadata)
    )
    for name in names:
        info = operations_metadata[name]
        if name.startswith("_"):
            continue
        category = info.get("category", "general")
        title = CATEGORY_NAMES.get(category, category.replace("_", " ").title())
        groups.setdefault(title, []).append((name, info))
    if not groups:
        return f"No operations match '{query}'." if query else "No operations available."

    width = max(25, min(100, shutil.get_terminal_size().columns))
    count = sum(len(items) for items in groups.values())
    lines = [
        "MATH ZEN - AVAILABLE OPERATIONS",
        f"Total: {count} operation{'s' if count != 1 else ''} across "
        f"{len(groups)} {'category' if len(groups) == 1 else 'categories'}",
        "Use math <operation> --help for details.",
    ]
    for title in sorted(groups, key=lambda title: (title != "Basic Arithmetic", title)):
        lines.extend(["", f"{title} ({len(groups[title])})"])
        for name, info in groups[title]:
            lines.append(
                textwrap.fill(
                    format_operation_usage(name, info),
                    width,
                    initial_indent="  ",
                    subsequent_indent="    ",
                )
            )
            lines.append(
                textwrap.fill(info["help"], width, initial_indent="    ", subsequent_indent="    ")
            )
    return "\n".join(lines)
