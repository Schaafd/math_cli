"""A small terminal palette for the shell, without loading the full-screen UI."""

from __future__ import annotations

import os
import sys
from typing import TextIO

# Use terminal palette entries so light and dark terminals choose their own tones.
_STYLES = {
    "brand": "1;36",
    "answer": "1;32",
    "heading": "1;33",
    "label": "1;34",
    "error": "1;31",
    "hint": "2",
}


class Terminal:
    def __init__(self, args: list[str], stream: TextIO | None = None):
        self.stream = stream if stream is not None else sys.stdout
        self.color = (
            self.stream.isatty()
            and not os.environ.get("NO_COLOR")
            and os.environ.get("TERM") != "dumb"
            and not {"--no-color", "--screen-reader", "--plain"}.intersection(args)
            and (
                os.name != "nt"
                or bool(
                    os.environ.get("WT_SESSION")
                    or os.environ.get("ANSICON")
                    or os.environ.get("TERM")
                )
            )
        )
        self.contrast = "--high-contrast" in args

    def paint(self, text: str, role: str) -> str:
        if not self.color or not text:
            return text
        style = "1" if self.contrast else _STYLES[role]
        return f"\x1b[{style}m{text}\x1b[0m"

    def error(self, text: str) -> None:
        prefix, separator, rest = text.partition(":")
        print(self.paint(prefix + separator, "error") + rest, file=self.stream)

    def result(self, text: str) -> None:
        if not self.color:
            print(f"Result: {text}", file=self.stream)
            return
        first, *rest = text.split("\n")
        print(self.paint("  = ", "brand") + self.paint(first, "answer"), file=self.stream)
        for line in rest:
            print(
                self.paint(line, "brand") if any("\u2800" <= c <= "\u28ff" for c in line) else line,
                file=self.stream,
            )

    def help(self, text: str) -> None:
        if not self.color:
            print(text, file=self.stream)
            return
        for line in text.splitlines():
            if line.startswith(("Math CLI", "MATH CLI")):
                line = self.paint(line, "brand")
            elif line.startswith("Usage:"):
                line = self.paint("Usage:", "heading") + line[6:]
            elif line.startswith(("    ", "Total:", "Use math ")):
                line = self.paint(line, "hint")
            elif " → " in line:
                command, _, answer = line.partition(" → ")
                line = command + self.paint(f" → {answer}", "answer")
            elif line.startswith("  "):
                command, space, args = line[2:].partition(" ")
                line = "  " + self.paint(command, "brand") + space + args
            elif line in {
                "Try a calculation",
                "Explore",
                "Options",
                "Working with results",
                "Sessions",
            } or (line.endswith(")") and " (" in line):
                line = self.paint(line, "heading")
            print(line, file=self.stream)
