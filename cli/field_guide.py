"""Open only known public chapters and operation anchors. Never include a draft in a URL."""

from __future__ import annotations

import json
import os
import re
import sys
import textwrap
import webbrowser
from functools import lru_cache
from importlib.resources import files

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
    "learn": "start#lessons",
    "onboarding": "start#lessons",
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
  math guide --offline graphs   Read a chapter without a browser
  math guide --offline mean     Read a local command example
  math guide --find slope       Search bundled sections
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


@lru_cache(maxsize=1)
def articles() -> dict:
    """The read-only manual is bundled. A query can never specify a file path."""
    try:
        data = json.loads(files("cli").joinpath("articles.json").read_text(encoding="utf-8"))
        if isinstance(data, dict) and set(data) == set(CHAPTERS) - {"commands"}:
            return data
    except (OSError, ValueError, TypeError):
        pass
    raise ValueError("Cannot read the bundled manual. Reinstall Math Zen or use math guide.")


def find_sections(query: str) -> str:
    terms = query.strip().casefold().split()
    if not terms or len(query) > 128:
        raise ValueError("Enter a short topic, for example math guide --find trace.")
    matches = []
    for page, sections in articles().items():
        for anchor, section in sections.items():
            title = section["title"]
            haystack = (title + " " + section["body"]).casefold()
            if all(term in haystack for term in terms):
                rank = sum(term in title.casefold() for term in terms)
                matches.append((-rank, f"{page}#{anchor}", title))
    if not matches:
        return "No matching guide sections. Try math guide --list."
    lines = ["Math Zen Field Guide  ·  Offline search", ""]
    for _, slug, title in sorted(matches)[:15]:
        lines.append(f"  {slug:<28} {title}")
    lines += ["", "Read a match with math guide --offline followed by its section name."]
    return "\n".join(lines)


def offline(topic: str, width: int | None = None) -> str:
    topic = " ".join(topic.strip().casefold().split())
    if topic in ("", "home", "index"):
        return guide(["--list"]) + "\nRead locally with math guide --offline start."
    if topic in TOPICS:
        topic = TOPICS[topic]
    page, _, anchor = topic.partition("#")
    if page == "commands" or page not in CHAPTERS:
        name = anchor if page == "commands" and anchor else topic
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", name):
            raise ValueError("Unknown guide section. Try math guide --list.")
        from cli.command_parser import format_operation_usage
        from cli.examples import example_for

        operations = _commands().get_operations_metadata()
        if topic == "commands":
            return "\n".join(
                ["Command reference  ·  math guide --offline NAME", ""]
                + sorted(key for key in operations if not key.startswith("_"))
            )
        if name in operations:
            info = operations[name]
            sample = example_for(name, info)
            return "\n".join(
                [format_operation_usage(name, info), info["help"]]
                + ([f"  {sample}"] if sample and sample != name else [])
            )
        raise ValueError("Unknown or unavailable command. See math guide --list.")
    rows = articles()[page]
    if anchor and anchor not in rows:
        raise ValueError("Unknown guide section. Try math guide --find followed by a topic.")
    result = [f"Math Zen  ·  {CHAPTERS[page]}"]
    for key, section in rows.items():
        if anchor and key != anchor:
            continue
        result.extend(["", section["title"] + f"   ·   {page}#{key}", ""])
        for line in section["body"].splitlines():
            if width and line and not line.startswith("    "):
                line = textwrap.fill(
                    line, max(width, 16), subsequent_indent="  " if line.startswith("- ") else ""
                )
            result.append(line)
    return "\n".join(result)


def guide(args: list[str], *, plain: bool = False, reader: bool = False) -> str:
    if args == ["--list"]:
        items = [f"  {slug:<12} {name}" for slug, name in CHAPTERS.items()]
        return "\n".join(["Math Zen Field Guide", *items, "", "Try guide graphs or guide mean."])
    if args in (["--help"], ["-h"]):
        return USAGE
    flags = [a for a in args if a.startswith("-")]
    if flags in (["--offline"], ["--find"]):
        import shutil

        topic = " ".join(a for a in args if not a.startswith("-"))
        if flags == ["--find"]:
            return find_sections(topic)
        width = (
            min(88, shutil.get_terminal_size().columns)
            if sys.stdout.isatty() and not plain
            else None
        )
        return offline(topic, width)
    if flags not in ([], ["--url"], ["--open"]) or (plain and flags == ["--open"]):
        raise ValueError(
            "Choose one of --url, --open, --offline, --find or --list. See guide --help."
        )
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
