"""Guided, offline practice. Only reviewed expressions can leave the lesson viewer."""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from importlib.resources import files
from typing import Any

from cli.study import LEVELS, level_key
from utils.terminal import literal

USAGE = """Learn Math Zen
  math learn                  Choose how much help you want
  math learn grad             Start a suggested path
  math learn --list           Find a lesson by name
  math learn graph            Try a lesson directly
  math learn graph --plain    Print a lesson without prompts

Student · Grad Student · PhD · Math Whiz
On the tape enter /learn. At the classic prompt enter learn.
Practice never replaces ans or adds calculations to a notebook.
Only the level and completed lesson names are remembered locally."""

WORDS = ("A", "B", "C")


@lru_cache(maxsize=1)
def course() -> dict[str, Any]:
    """Read package resources only. No plug-ins, user paths or network."""
    try:
        data = json.loads(files("cli").joinpath("lessons.json").read_text(encoding="utf-8"))
        names = [row["id"] for row in data["lessons"]]
        valid = (
            data["version"] == 1
            and len(names) == len(set(names)) > 0
            and all(re.fullmatch("[a-z]+", key) for key in names)
            and set(data["paths"]) == set(LEVELS)
            and not data["paths"]["whiz"]
            and all(path for key, path in data["paths"].items() if key != "whiz")
            and all(
                len(path) == len(set(path)) and set(path) <= set(names)
                for path in data["paths"].values()
            )
            and all(
                len(lesson["examples"]) == len(lesson["choices"]) == 3
                and type(lesson["answer"]) is int
                and lesson["answer"] in range(3)
                and re.fullmatch(r"[a-z]+#[a-z0-9-]+", lesson["chapter"])
                and len(lesson["steps"]) == 2
                and all(
                    0 < len(sample["input"]) <= 128
                    and re.fullmatch(r"[a-z0-9_ '().,+*/^=\[\]-]+", sample["input"])
                    for sample in lesson["examples"]
                )
                for lesson in data["lessons"]
            )
        )
        if valid:
            return data
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        pass
    raise ValueError("Lessons are unavailable. Try math guide start or reinstall Math Zen.")


def lesson_topic(topic: str) -> str:
    topic = topic.strip().lower()
    if not topic or topic == "--list" or any(r["id"] == topic for r in course()["lessons"]):
        return topic
    try:
        return level_key(topic)
    except ValueError:
        raise ValueError("Choose a level or lesson. Run math learn --list for names.") from None


@dataclass
class Practice:
    """A small navigation model shared by the tape, shell and classic interfaces."""

    level: str = "student"
    completed: set[str] = field(default_factory=set)
    screen: str = "welcome"
    track: list[str] = field(default_factory=list)
    position: int = 0
    sample: int = 0
    selected: int | None = None
    expanded: bool = False
    draft: str | None = None
    notice: str = ""

    @property
    def rows(self) -> dict[str, dict]:
        return {row["id"]: row for row in course()["lessons"]}

    @property
    def lesson(self) -> dict:
        return self.rows[self.track[self.position]]

    def start(self, topic: str) -> None:
        if topic == "--list":
            self.screen = "library"
        elif topic in LEVELS:
            self.level = topic
            self.track = course()["paths"][topic]
            if not self.track:
                self.screen = "exit"
                return
            self.show(next((i for i, k in enumerate(self.track) if k not in self.completed), 0))
        elif topic in self.rows:
            self.track = list(self.rows)
            self.show(self.track.index(topic))

    def show(self, position: int) -> None:
        self.position = position
        self.selected = None
        self.expanded = False
        self.sample = 0
        self.screen = "lesson" if position < len(self.track) else "finish"

    def respond(self, command: str, *, edit: bool = False) -> None:
        key = command.strip().lower()
        self.notice = ""
        if key in ("q", "quit", "exit", "skip"):
            self.screen = "exit"
        elif key == "l":
            self.screen = "library"
        elif key == "m":
            self.screen = "welcome"
        elif self.screen == "welcome" and (not key or key in ("1", "2", "3", "4")):
            self.start(list(LEVELS)[int(key) - 1] if key else self.level)
        elif self.screen == "library" and key in {str(i + 1) for i in range(len(self.rows))}:
            self.start(list(self.rows)[int(key) - 1])
        elif key in self.rows or key in LEVELS:
            self.start(key)
        elif self.screen == "lesson" and key in ("1", "2", "3"):
            self.sample = int(key) - 1
        elif self.screen == "lesson" and key in ("a", "b", "c"):
            self.selected = WORDS.index(key.upper())
            if self.selected == self.lesson["answer"]:
                self.completed.add(self.lesson["id"])
        elif self.screen == "lesson" and key in ("", "n"):
            self.show(self.position + 1)
        elif self.screen in {"lesson", "finish"} and key == "p" and self.position:
            self.show(self.position - 1)
        elif self.screen == "lesson" and key == "d":
            self.expanded = not self.expanded
        elif self.screen == "lesson" and key == "e" and edit:
            self.draft = self.lesson["examples"][self.sample]["input"]
            self.screen = "exit"
        elif self.screen == "finish" and key == "r":
            self.show(next((i for i, k in enumerate(self.track) if k not in self.completed), 0))
        elif self.screen == "finish" and not key:
            self.screen = "exit"
        else:
            self.notice = "Use one of the keys below or Q to leave."

    def lines(self, *, edit: bool = False, static: bool = False) -> list[tuple[str, str]]:
        """Separate semantics from colour. Reader output uses the same lesson and feedback."""
        rows: list[tuple[str, str]] = []
        title = LEVELS[self.level][0]
        if self.screen == "welcome":
            rows.append(("title", "How much help would you like?"))
            rows.append(("text", "Every level has the same calculator. Change level at any time."))
            for i, (level, (name, detail)) in enumerate(LEVELS.items(), 1):
                size = len(course()["paths"][level])
                length = f"{size} lessons" if size else "straight to calculator"
                marker = " · current" if level == self.level else ""
                rows.append(("accent", f"{i}  {name}{marker}"))
                rows.append(("text", f"   {detail} · {length}"))
            rows.append(("muted", "Practice stays out of history. Progress stays on this device."))
            keys = "1–4  Choose level   L  All lessons   Q  Skip"
        elif self.screen == "library":
            count = (
                str(len(self.rows))
                if static
                else f"{len(self.completed)} of {len(self.rows)} checked"
            )
            rows.append(("title", f"All lessons   ·   {count}"))
            for i, (name, row) in enumerate(self.rows.items(), 1):
                mark = "✓" if name in self.completed else "·"
                rows.append(("text", f"{i:>2}  {mark}  {name:<10} {row['title']}"))
            keys = "Number  Open   M  Levels   Q  Close"
        elif self.screen == "finish":
            done = sum(k in self.completed for k in self.track)
            rows.append(
                ("title", "Practice complete" if done == len(self.track) else "End of this path")
            )
            rows.append(("accent", f"{done} of {len(self.track)} checked   ·   {title}"))
            rows.append(("text", "Return with /learn on the tape or math learn at the shell."))
            keys = "R  Review   P  Previous   L  All lessons   Q  Close"
        else:
            row = self.lesson
            rows.extend(
                [
                    (
                        "muted",
                        f"{title}  /  {row['subject']}  /  {self.position + 1} of {len(self.track)}",
                    ),
                    ("title", row["title"]),
                ]
            )
            worked = self.level == "student" or self.expanded
            if worked:
                rows.append(("text", row["intro"]))
            examples = row["examples"]
            if not static:
                rows.append(
                    ("muted", "   ".join(f"{i + 1} {s['label']}" for i, s in enumerate(examples)))
                )
            for ex in examples if static else [examples[self.sample]]:
                rows.append(("formula", f"{ex['input']}  →  {ex['value']}"))
                if worked or self.level == "grad":
                    rows.append(("text", ex["note"]))
            if worked:
                rows.extend(("text", f"{i}. {step}") for i, step in enumerate(row["steps"], 1))
            elif self.level == "grad":
                rows.append(("text", row["method"]))
            elif self.level == "phd":
                rows.append(("text", row["caution"]))
            if worked and self.level in ("phd", "whiz"):
                rows.append(("text", row["caution"]))
            if worked or self.level == "grad":
                rows.append(("muted", row["terminal"]))
            rows.append(("title", row["prompt"]))
            rows.append(
                (
                    "accent",
                    "     ".join(
                        f"{word}  {opt['label']}" for word, opt in zip(WORDS, row["choices"])
                    ),
                )
            )
            if self.selected is not None or static:
                selected = row["answer"] if static else self.selected
                correct = selected == row["answer"]
                prefix = "Answer" if static else ("Correct" if correct else "Try again")
                feedback = (
                    row["choices"][selected]["feedback"] if worked or self.level == "grad" else ""
                )
                rows.append(
                    (
                        "correct" if correct else "warning",
                        f"{prefix} · {WORDS[selected]}  {feedback}".rstrip(),
                    )
                )
            if self.expanded or static:
                rows.append(("muted", "Field Guide · math guide --offline " + row["chapter"]))
            keys = "1–3  Example   A–C  Answer   N  Next   "
            keys += ("P  Back   " if self.position else "") + ("E  Edit   " if edit else "")
            keys += "D  Details   G  Guide   L  Lessons   M  Levels   Q  Close"
        if self.notice:
            rows.append(("warning", self.notice))
        if not static:
            rows.append(("accent", keys))
        return rows


def printable(topic: str) -> str:
    lesson = Practice()
    lesson.start(topic)
    if lesson.screen == "exit":
        return "Math Whiz · Answers without hints. Run math -i to calculate."
    rows = [line for _, line in lesson.lines(static=True)]
    if not topic:
        rows.append("math learn order   ·   math learn grad   ·   math learn --list")
    elif topic == "--list":
        rows.append("Run math learn followed by a lesson name, for example math learn graph.")
    elif topic in LEVELS:
        for position in range(1, len(lesson.track)):
            lesson.show(position)
            rows.append("")
            rows.extend(line for _, line in lesson.lines(static=True))
    return "Learn Math Zen\n\n" + "\n".join(rows)


def diagram(topic: str, sample: int) -> str:
    """A visual companion to the three reviewed examples, never a formula evaluator."""
    if topic in {"fractions", "percent"}:
        total = 4 if topic == "fractions" else 20
        filled = sample + 2 if total == 4 else (18, 16, 15)[sample]
        title = f"{filled} of 4 slices" if total == 4 else f"{filled * 5}% left to pay"
        return "▰" * filled + "▱" * (total - filled) + "  " + title
    if topic not in {"angles", "graph", "slope"}:
        return ""

    # A character cell is about twice as high as it is wide.
    grid = [[" " for _ in range(33)] for _ in range(7)]
    if topic == "angles":
        import math

        for col in range(33):
            grid[3][col] = "─"
        for row in range(7):
            grid[row][16] = "│"
        for degree in range(0, 360, 5):
            theta = math.radians(degree)
            grid[round(3 - 3 * math.sin(theta))][round(16 + 6 * math.cos(theta))] = "·"
        angle = math.radians((30, 90, 270)[sample])
        for i in range(1, 6):
            grid[round(3 - i * math.sin(angle) / 2)][round(16 + i * math.cos(angle))] = (
                "╱" if not sample else "┃"
            )
        grid[3][16] = "┼"
        grid[round(3 - 3 * math.sin(angle))][round(16 + 6 * math.cos(angle))] = "●"
    else:
        x = (-2, 0, 3)[sample]
        origin = 3 if topic == "graph" else 5
        for row in range(7):
            grid[row][16] = "│"
        for col in range(33):
            grid[origin][col] = "─"
            u = (col - 16) / 4
            # The curve and its tangent are translated together for x² − 4.
            if topic == "slope":
                line = round(5 - (2 * x * u - x * x) / 2)
                if 0 <= line < 7:
                    grid[line][col] = "┄" if x == 0 else ("╲" if x < 0 else "╱")
            y = round(5 - u * u / 2)
            if 0 <= y < 7:
                grid[y][col] = "•"
        grid[round(5 - x * x / 2)][16 + 4 * x] = "●"
    return "\n".join("".join(line).rstrip() for line in grid)


def _draw(view: Practice, *, edit: bool, reader: bool, colors: bool, warning: str) -> None:
    lines = view.lines(edit=edit)
    if warning:
        lines.insert(-1, ("warning", warning))
    if reader:
        print("\n".join(literal(line) for _, line in lines))
        return
    from rich import box
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text

    tones = {
        "title": "bold",
        "text": "",
        "muted": "italic",
        "formula": "bold bright_cyan",
        "correct": "bold green",
        "accent": "bold cyan",
        "warning": "bold yellow",
    }
    console = Console(highlight=False, color_system="auto" if colors else None)
    if view.screen == "lesson" and console.width >= 44 and console.height >= 28:
        drawing = diagram(view.lesson["id"], view.sample)
        if drawing:
            offset = next(i for i, (role, _) in enumerate(lines) if role == "formula")
            lines.insert(offset, ("accent", drawing))
    body = Text()
    for index, (role, line) in enumerate(lines):
        if index:
            body.append("\n\n" if role in {"title", "formula"} or index == len(lines) - 1 else "\n")
        body.append(literal(line), style=tones[role])
    block = Panel(
        body,
        title=" ∑  Learn Math Zen ",
        title_align="left",
        width=min(console.width, 86),
        box=box.ROUNDED,
        border_style="cyan",
        padding=(0, 1),
    )
    # Keep short screens scrollable. Never clear a shell's scrollback.
    if console.width < 36:
        console.print(body)
    else:
        console.print(block)


def practice(
    topic: str,
    config: Any,
    *,
    edit: bool = False,
    reader: bool = False,
    colors: bool = True,
    ask: Callable[[str], str] = input,
) -> str | None:
    """Persist only an explicit preference or a passed checkpoint, never the draft."""
    level = config.get("study_level", "student")
    if level not in LEVELS:
        level = "student"
    view = Practice(level=level)
    known = set(view.rows)
    view.completed = set(config.get("learning_completed", [])) & known
    prior = (level, set(view.completed))
    view.start(topic)
    warning = ""
    while True:
        if prior != (view.level, view.completed):
            changed = dict(
                config.config, study_level=view.level, learning_completed=sorted(view.completed)
            )
            try:
                config.save(changed)
            except (OSError, ValueError, TypeError):
                warning = "Could not save progress. Practice is still available."
            else:
                config.config = changed
                warning = ""
            prior = (view.level, set(view.completed))
        if view.screen == "exit":
            if warning:
                print(warning)
            if view.level == "whiz":
                print("Math Whiz · Answers without hints")
            return view.draft
        _draw(view, edit=edit, reader=reader, colors=colors, warning=warning)
        try:
            command = ask("Choice › ")
            if view.screen == "lesson" and command.strip().casefold() == "g":
                import shutil

                from cli.field_guide import offline

                try:
                    width = min(88, shutil.get_terminal_size().columns)
                    print(literal(offline(view.lesson["chapter"], width)))
                except ValueError:
                    print("This chapter is unavailable. Run math guide to open the web edition.")
                back = ask("Enter to return to the lesson or Q to close › ")
                if back.strip().casefold() not in {"q", "quit", "exit"}:
                    continue
                command = "q"
        except (KeyboardInterrupt, EOFError):
            print()
            return None
        view.respond(command, edit=edit)


def learn(
    args: list[str],
    *,
    config: Any = None,
    edit: bool = False,
    plain: bool = False,
    reader: bool = False,
    colors: bool = True,
) -> str | None:
    """Pipes and static views do not read or create user settings."""
    topic = lesson_topic(" ".join(args))
    if plain or topic == "--list" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(literal(printable(topic)))
        return None
    if config is None:
        from cli.tui_config import TUIConfig

        config = TUIConfig()
    return practice(
        topic, config, edit=edit, reader=reader, colors=colors and "NO_COLOR" not in os.environ
    )
