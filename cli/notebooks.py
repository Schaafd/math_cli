"""Notebook actions shared by the shell, prompt loop and full-screen app."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

from utils import drive, typesetting
from utils.terminal import literal
from utils.equations import format_equation, text_tape
from utils.paper import STYLES, artwork

TEXT = {"plain": "txt", "pretty": "txt", "latex": "tex", "markdown": "md"}
GUIDE = {
    "sync": """math sync login | on [folder] | now | status | off
Login checks the Mac’s Apple Account and opens System Settings if needed.
Local work does not need an account. Changing iCloud accounts pauses sync.
On connects all notebooks and history, including local variables and functions.
On a Mac, the default is iCloud Drive → Math Zen. Use the folder shown by sync status
after Sign in with Apple in Notebooks → iCloud Drive on iPhone.
Changes and deletions sync both ways.
Off keeps both local and Drive copies. Use now to refresh an open workspace.""",
    "format": """math format [pretty|plain|latex|markdown] 'pi * 12^2'
Format an expression without evaluating it. In the calculator, omit the
expression to format the latest calculation and its answer.""",
    "share": """math [--notebook NAME] share STYLE [last|history|bookmarks|N|N-M] [file]
Paper styles   napkin · receipt · printer · blueprint   (SVG, PNG or PDF)
Math Zen Mac   ivory · midnight · clear   (typeset PDF, PNG or complete .tex)
Text styles    pretty · plain · latex · markdown
Only the selected rows are included. 1 is newest. Add --hide-results for\na worksheet, or --original on paper for literal input. SVG is built in.\nPaper PNG and PDF use rsvg-convert. Typeset math uses the Mac companion.
Examples
  math share napkin
  math share receipt history kitchen.svg
  math share printer 1-5 --hide-results worksheet.pdf
  math share latex bookmarks
  math share midnight 1-5 work.pdf
  math share clear --equation '(1+sqrt(5))/2' ratio.png
  math share blueprint --equation 'a^2 + b^2 = c^2'""",
}


def select(rows, spec):
    if spec == "history":
        result = rows
    elif spec == "bookmarks":
        result = [row for row in rows if row.get("bookmarked")]
    else:
        match = re.fullmatch(r"([1-9][0-9]*)(?:-([1-9][0-9]*))?", "1" if spec == "last" else spec)
        if not match:
            raise ValueError("Choose last, history, bookmarks, a number or a range like 1-5")
        first, last = int(match[1]), int(match[2] or match[1])
        if first > last or last > len(rows):
            raise ValueError(f"This notebook has {len(rows)} calculations. 1 is the newest.")
        result = rows[len(rows) - last : len(rows) - first + 1]
    if not result:
        raise ValueError("No matching calculations in this notebook")
    return result


def run(name: str, args: list[str], manager=None, history=None, directory=".") -> str:
    if args[:1] in (["help"], ["--help"], ["-h"]):
        return GUIDE[name]
    if name == "sync":
        return drive.action(manager, history, args)
    if name == "format":
        form = args[0] if args and args[0] in TEXT else "pretty"
        if args and args[0] in TEXT:
            args = args[1:]
        if args:
            return format_equation(" ".join(args), form)
        if manager and manager.get_current_commands():
            return text_tape(manager.get_current_commands()[-1:], form)
        return GUIDE[name]
    if not args:
        return GUIDE[name]
    style, *args = args
    if style not in STYLES and style not in TEXT and style not in typesetting.STYLES:
        raise ValueError(GUIDE[name])
    flags = set()
    remaining = []
    for i, arg in enumerate(args):
        if arg == "--equation":
            remaining.extend(args[i:])
            break
        if arg in ("--hide-results", "--original"):
            flags.add(arg)
        elif arg.startswith("--"):
            raise ValueError(GUIDE[name])
        else:
            remaining.append(arg)
    if "--original" in flags and (style in TEXT or style in typesetting.STYLES):
        raise ValueError("For original text, use share plain")
    args = remaining
    if args[:1] == ["--equation"]:
        if not 2 <= len(args) <= 3 or not args[1].strip():
            raise ValueError("Use --equation 'your expression' [output file]")
        rows, args = [{"command": args[1]}], args[2:]
    else:
        commands = manager.get_current_commands()
        if history is not None:
            pins = {row.get("id") for row in history.bookmarks.values() if row.get("id")}
            commands = [
                {**row, "bookmarked": row.get("bookmarked") or row.get("id") in pins}
                for row in commands
            ]
        spec = "last"
        if args and (
            args[0] in ("last", "history", "bookmarks") or re.fullmatch(r"[0-9-]+", args[0])
        ):
            spec, *args = args
        rows = select(commands, spec)
    if len(args) > 1:
        raise ValueError("Quote filenames with spaces. See share --help")
    if "--hide-results" in flags:
        rows = [{"command": row["command"]} for row in rows]
    suffix = TEXT.get(style, "svg")
    if style in typesetting.STYLES:
        suffix = "png" if style == "clear" else "pdf"
    if style in TEXT and not args:
        return text_tape(rows, style)
    path = (
        Path(args[0]).expanduser()
        if args
        else Path(directory).expanduser()
        / f"math-{style}-{datetime.now().astimezone():%Y%m%d-%H%M%S-%f}.{suffix}"
    )
    extension = path.suffix.lower()[1:]
    if style in typesetting.STYLES:
        output = typesetting.render(rows, style, extension)
    elif style in TEXT:
        if extension != suffix:
            raise ValueError(f"Choose a .{suffix} file for {style}")
        output = (text_tape(rows, style).rstrip("\n") + "\n").encode()
    else:
        form = "plain" if "--original" in flags else "pretty"
        output = artwork(rows, style, form, extension)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects existing files and symlinks, even if another
    # process chose the same destination while we were rendering a PDF.
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError as exc:
        raise ValueError(f"{path} already exists. Choose a new file.") from exc
    with os.fdopen(fd, "wb") as target:
        try:
            target.write(output)
            target.flush()
        except OSError:
            if os.path.samestat(os.fstat(fd), path.stat(follow_symlinks=False)):
                path.unlink()
            raise
    return f"Saved {len(rows)} {'calculation' if len(rows) == 1 else 'calculations'} · {path}"


def shell(name, args, notebook=None):
    if (name == "format" and not notebook) or (
        name == "share" and (not args or "--equation" in args)
    ):
        return run(name, args)
    from utils.history import HistoryManager
    from utils.sessions import SessionManager

    manager, history = SessionManager(), HistoryManager(max_entries=1000)
    if name != "sync":
        warning = drive.automatic(manager, history)
        if warning:
            print(literal(warning) + ". Using the last local copy.", file=sys.stderr)
        if notebook and not manager.load_session(notebook):
            raise ValueError(f"No such notebook: {notebook}")
        if not notebook:
            manager.restore_last_session()
    return run(name, args, manager, history)
