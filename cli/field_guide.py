"""Open only known public chapters and operation anchors. Never include a draft in a URL."""

from __future__ import annotations

import os
import re
import sys
import webbrowser
from functools import lru_cache

ROOT = "https://schaafd.github.io/math_cli_iOS/"
CHAPTERS = {
    "start": "Your first calculation",
    "lab": "Math Lab and study levels",
    "science": "Scientific keys",
    "graphs": "Graphing and tracing",
    "notebooks": "Notebooks and history",
    "sync": "iCloud Drive",
    "sharing": "LaTeX and sharing",
    "memory": "Variables and recipes",
    "data": "Tables and matrices",
    "shortcuts": "Siri, Spotlight and the Action button",
    "widgets": "Home Screen widgets",
    "terminal": "Terminal calculator",
    "automation": "Pipes, scripts and MCP",
    "commands": "All 384 commands",
    "pro": "Free, trial and Pro",
    "help": "Troubleshooting",
}
TOPICS = {
    "keypad": "start#controls",
    "keyboard": "terminal#keys",
    "scientific": "science#layers",
    "math lab": "lab",
    "algebra": "lab#algebra",
    "symbols": "lab#algebra",
    "digits": "lab#precision",
    "speak": "shortcuts#dictation",
    "calculus": "lab",
    "levels": "lab",
    "graph": "graphs",
    "duo": "graphs#duo",
    "trace graph": "graphs#trace",
    "history": "notebooks#history",
    "bookmarks": "notebooks#history",
    "session": "terminal#sessions",
    "sessions": "terminal#sessions",
    "backup": "notebooks#files",
    "icloud": "sync",
    "drive": "sync#mac",
    "latex": "sharing#latex",
    "share": "sharing#shell",
    "paper": "sharing#paper",
    "recipes": "memory#personal",
    "variables": "memory#values",
    "functions": "memory#functions",
    "csv": "data#sample",
    "matrix guide": "data#matrix",
    "siri": "shortcuts#voice",
    "voice": "shortcuts#action-button",
    "action button": "shortcuts#action-button",
    "widget": "widgets",
    "tape": "terminal#tape",
    "installation": "terminal#install",
    "themes": "terminal#settings",
    "pipes": "automation#pipes",
    "scripts": "automation#scripts",
    "mcp": "automation#mcp",
    "reference": "commands",
    "average": "commands#mean",
    "square root": "commands#sqrt",
    "troubleshooting": "help",
}
USAGE = """Math Zen Field Guide
  math guide                    Open the illustrated manual
  math guide --list             Browse chapters here
  math guide graphs             Open a chapter
  math guide mean               Jump to a command and its example
  math guide latex --url        Print the link without opening it
  math guide terminal --open    Explicitly open a browser

On the tape use /guide [topic] or press Esc then G for the current command.
Pipes, SSH, --plain and screen readers default to a printable URL."""


@lru_cache(maxsize=1)
def _commands():
    # No third-party plugin paths, session names, history or expression text.
    from core.plugin_manager import PluginManager

    manager = PluginManager()
    manager.discover_plugins()
    return manager


def url(topic: str = "") -> str:
    topic = " ".join(topic.casefold().split())
    if not topic or topic in ("home", "index"):
        return ROOT
    if topic in CHAPTERS:
        slug = topic
    elif topic in TOPICS:
        slug = TOPICS[topic]
    elif re.fullmatch(r"[a-z][a-z0-9_]{0,79}", topic) and (
        topic in _commands().operations or _commands().unavailable_operation(topic)
    ):
        slug = "commands#" + topic
    else:
        raise ValueError("Unknown guide topic. Try guide --list or an operation such as mean.")
    page, _, anchor = slug.partition("#")
    return ROOT + page + ".html" + ("#" + anchor if anchor else "")


def guide(args: list[str], *, plain: bool = False, reader: bool = False) -> str:
    if args == ["--list"]:
        items = [f"  {slug:<12} {name}" for slug, name in CHAPTERS.items()]
        return "\n".join(["Math Zen Field Guide", *items, "", "Try guide graphs or guide mean."])
    if args in (["--help"], ["-h"]):
        return USAGE
    flags = [a for a in args if a.startswith("-")]
    if flags not in ([], ["--url"], ["--open"]) or (plain and flags == ["--open"]):
        raise ValueError("Choose one of --url, --open or --list. See guide --help.")
    target = url(" ".join(a for a in args if not a.startswith("-")))
    if plain or flags == ["--url"]:
        return target
    local = (
        not reader
        and sys.stdout.isatty()
        and not (os.getenv("SSH_CONNECTION") or os.getenv("SSH_TTY"))
    )
    if local or flags == ["--open"]:
        try:
            if webbrowser.open_new_tab(target):
                return "Opened Math Zen Field Guide\n" + target
        except (OSError, webbrowser.Error):
            pass
        return "Open the Math Zen Field Guide in a browser\n" + target
    return target
