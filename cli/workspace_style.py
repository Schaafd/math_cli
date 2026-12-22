"""Styles for the calculation tape. Keep the underlying text copyable."""

from __future__ import annotations

import math
import re
from functools import lru_cache

from prompt_toolkit.lexers import Lexer
from prompt_toolkit.utils import get_cwidth

from utils.terminal import literal

TIDE = {
    "description": "Deep ink, sea glass answers and amber highlights.",
    "background": "#0b1420",
    "workspace": "#0b1420",
    "gutter": "#0b1420",
    "panel": "#111f30",
    "panel_alt": "#192b40",
    "active_panel": "#101d2c",
    "inactive_panel": "#142336",
    "title_bg": "#0b1420",
    "title_text": "#78e4d1",
    "accent": "#8ecbff",
    "accent_alt": "#78e4c0",
    "warning": "#ffcc80",
    "error": "#ff9696",
    "text": "#e0eaf5",
    "muted": "#a4b7ce",
    "input_panel": "#20364c",
    "input_text": "#f7fbff",
    "input_prompt": "#ffcc80",
    "button": "#142336",
    "button_focus": "#24506a",
    "border": "#497493",
    "nav": "#142336",
    "nav_selected": "#21505b",
}

HIGH_CONTRAST = {
    **dict.fromkeys(TIDE, "#000000"),
    **dict.fromkeys(("text", "muted", "input_text", "title_text"), "#ffffff"),
    **dict.fromkeys(("accent", "input_prompt", "warning"), "#ffff00"),
    "button_focus": "#003b70",
    "nav_selected": "#003b70",
    "accent_alt": "#7effa7",
    "error": "#ff9b9b",
    "border": "#ffffff",
}


def ellipsize(text: str, width: int) -> str:
    """Trim by terminal cells. Combining marks and wide glyphs aren't one cell."""
    if width < 1:
        return ""
    if get_cwidth(text) <= width:
        return text
    used = 0
    for i, char in enumerate(text):
        used += get_cwidth(char)
        if used >= width:
            return text[:i] + "…"
    return text


def fit_line(text: str, width: int) -> str:
    line = ellipsize(literal(text), width)
    return line + " " * (width - get_cwidth(line))


_TOKENS = re.compile(
    r"""(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')"""
    r"|(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?)"
    r"|(?P<name>\$?[a-zA-Z_]\w*|\$)"
    r"|(?P<operator>[-−*/×÷+^%=!|])"
    r"|(?P<text>.)"
)
_BRAILLE = re.compile(r"([\u2800-\u28ff]+)")


class MathLexer(Lexer):
    """Color tokens without changing the text, cursor positions or evaluation."""

    def __init__(self, operations):
        self.operations = operations

    def tokens(self, text):
        parts = []
        for match in _TOKENS.finditer(text):
            lexeme = match[0]
            kind = match.lastgroup
            if kind == "name":
                if lexeme in self.operations or text[match.end() : match.end() + 1] == "(":
                    kind = "function"
                elif lexeme.startswith("$") or lexeme == "ans":
                    kind = "variable"
            parts.append((f"class:math.{kind}", lexeme))
        return parts

    def lex_document(self, document):
        return lambda index: (
            self.tokens(document.lines[index]) if index < len(document.lines) else []
        )


class TapeLexer(MathLexer):
    def __init__(self, operations=()):
        super().__init__(operations)

    def lex_document(self, document):
        lines = document.lines

        def get_line(index):
            if index >= len(lines):
                return []
            text = lines[index]
            if text.startswith("  › "):
                return [("class:tape.command.prompt", text[:4]), *self.tokens(text[4:])]
            if _BRAILLE.search(text):
                return [
                    ("class:tape.curve" if i % 2 else "class:tape.hint", part)
                    for i, part in enumerate(_BRAILLE.split(text))
                    if part
                ]
            if text.startswith("  · "):
                return [("class:tape.hint", text)]
            if text.startswith("│") or text.startswith("  = │"):
                return [("class:tape.curve", text)]
            if text.startswith("  = "):
                return [("class:tape.answer", text)]
            if text.startswith("  ! "):
                return [("class:tape.error", text)]
            if text.startswith("  ─"):
                return [("class:tape.heading", text)]
            if text.startswith("  /"):
                return [("class:tape.hint", text)]
            if "   " in text and text.startswith("  "):
                example, _, label = text.partition("   ")
                if example:
                    return [*self.tokens(example), ("class:tape.hint", f"   {label}")]
            if text.lstrip().startswith("#"):
                return [("class:tape.hint", text)]
            return [("class:output", text)]

        return get_line


@lru_cache(maxsize=1)
def intro_curve() -> tuple[str, ...]:
    """A small working example of the plot command, rendered by the same plotter."""
    from utils.plotting import ASCIIPlotter

    plot = ASCIIPlotter(31, 3)
    plot.plot_function(math.sin, -6, 6)
    return tuple("  " + "".join(row) for row in plot.canvas)


class GuideLexer(MathLexer):
    """Give reference headings, keyboard shortcuts and examples distinct roles."""

    def lex_document(self, document):
        lines = document.lines

        def get_line(index):
            if index >= len(lines):
                return []
            line = lines[index]
            if line.startswith("  ─ "):
                return [("class:tape.heading", line)]
            if line.startswith("  › "):
                return [("class:tape.command.prompt", "  › "), *self.tokens(line[4:])]
            key, gap, description = line[2:].partition("  ")
            if line.startswith("  ") and key and gap:
                return [("class:math.function", f"  {key}"), ("class:side", gap + description)]
            return [("class:operation", line)]

        return get_line
