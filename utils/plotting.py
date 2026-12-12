"""Plots that can be returned, saved and copied as ordinary terminal text."""

from __future__ import annotations

import math
import shutil
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable

from core.numbers import require_number


_area: ContextVar[tuple[int, int] | None] = ContextVar("plot_area", default=None)


@contextmanager
def plot_area(columns: int, rows: int):
    """Constrain plots to the tape while a full-screen command is running."""
    token = _area.set((columns, rows))
    try:
        yield
    finally:
        _area.reset(token)


def chart_dimensions() -> tuple[int, int]:
    if _area.get() is None:
        size = shutil.get_terminal_size()
        columns, rows = size.columns - 2, size.lines - 6
    else:
        columns, rows = _area.get()
    return max(20, min(88, columns)), max(4, min(17, rows))


def chart_result(summary: str, chart: str) -> str:
    """Plugins return one result. Only the active interface writes to stdout."""
    if chart.startswith("Error"):
        raise ValueError(chart.removeprefix("Error: "))
    return f"{summary}\n{chart}"


def _real(value) -> float:
    if isinstance(value, complex):
        raise ValueError("A plot requires real numbers")
    return float(require_number(value))


def _label(value: float) -> str:
    return f"{value:.4g}" if value else "0"


class ASCIIPlotter:
    """Text chart with two horizontal and four vertical samples per cell."""

    def __init__(self, width: int = 60, height: int = 15):
        self.width = max(10, width)
        self.height = max(3, height)
        self.canvas: list[list[str]] = []
        self.x_min = self.y_min = 0.0
        self.x_max = self.y_max = 1.0

    def plot_function(
        self,
        func: Callable[[float], float],
        x_start: float,
        x_end: float,
        samples: int = 200,
        style: str = "line",
    ) -> str:
        start, end = _real(x_start), _real(x_end)
        if start == end:
            raise ValueError("Plot start and end must be different")
        if not math.isfinite(end - start):
            raise ValueError("The requested plot range is too large")
        start, end = sorted((start, end))
        points = []
        samples = max(2, samples, self.width * 2)
        for i in range(samples + 1):
            x = start + (end - start) * (i / samples)
            try:
                y = func(x)
                points.append((x, float(y) if math.isfinite(y) else None))
            except (ValueError, ArithmeticError, TypeError):
                # Exclude invalid points, breaking the curve across gaps.
                points.append((x, None))
        if not any(y is not None for _, y in points):
            return "Error: No valid points to plot in this range"
        return self._draw(points, style)

    def plot_data(self, y_values, x_values=None, style: str = "scatter") -> str:
        if len(y_values) == 0:
            return "Error: No data to plot"
        if x_values is None:
            x_values = range(1, len(y_values) + 1)
        if len(x_values) != len(y_values):
            return "Error: x and y must have the same length"
        return self._draw([(_real(x), _real(y)) for x, y in zip(x_values, y_values)], style)

    @staticmethod
    def _bounds(values):
        lo, hi = min(values), max(values)
        if lo == hi:
            padding = max(1.0, abs(lo) * 0.05)
            lo, hi = lo - padding, hi + padding
        if not math.isfinite(hi - lo):
            raise ValueError("Plot values span too large a range")
        return lo, hi

    def _draw(self, points, style: str) -> str:
        self.x_min, self.x_max = self._bounds([x for x, _ in points])
        values = [y for _, y in points if y is not None]
        if style == "bar":
            values.append(0.0)
        self.y_min, self.y_max = self._bounds(values)
        # Count the actual labels. Scientific notation can use 11 columns.
        if area := _area.get():
            margin = max(len(_label(self.y_min)), len(_label(self.y_max))) + 3
            self.width = min(self.width, max(6, area[0] - margin))

        def px(x):
            return round((x - self.x_min) / (self.x_max - self.x_min) * (2 * self.width - 1))

        def py(y):
            return round((self.y_max - y) / (self.y_max - self.y_min) * (4 * self.height - 1))

        self.canvas = [[" "] * self.width for _ in range(self.height)]
        zero_x = px(0) // 2 if self.x_min <= 0 <= self.x_max else None
        zero_y = py(0) // 4 if self.y_min <= 0 <= self.y_max else None
        if zero_x == 0:
            zero_x = None
        if zero_x is not None:
            for row in self.canvas:
                row[zero_x] = "│"
        if zero_y is not None:
            self.canvas[zero_y] = ["─"] * self.width
            if zero_x is not None:
                self.canvas[zero_y][zero_x] = "┼"

        def dot(x, y):
            # Unicode braille encodes a 2×4 grid. OR preserves earlier samples.
            row, col = y // 4, x // 2
            flag = ((1, 2, 4, 64), (8, 16, 32, 128))[x % 2][y % 4]
            prev = ord(self.canvas[row][col])
            self.canvas[row][col] = chr((prev if 0x2800 <= prev <= 0x28FF else 0x2800) | flag)

        previous = None
        for x, y in points:
            if y is None:
                previous = None
                continue
            cx, cy = px(x), py(y)
            if style == "bar":
                if y:
                    for row in range(min(zero_y, cy // 4), max(zero_y, cy // 4) + 1):
                        self.canvas[row][cx // 2] = "█"
            elif style in {"scatter", "dots"}:
                self.canvas[cy // 4][cx // 2] = "●" if style == "scatter" else "·"
            else:
                dot(cx, cy)
                if previous is not None:
                    ax, ay = previous
                    steps = max(abs(cx - ax), abs(cy - ay))
                    for step in range(1, steps):
                        dot(
                            round(ax + (cx - ax) * step / steps),
                            round(ay + (cy - ay) * step / steps),
                        )
                previous = cx, cy
        return self._render_with_labels()

    def _render_with_labels(self) -> str:
        labels = {0: _label(self.y_max), self.height - 1: _label(self.y_min)}
        if self.y_min < 0 < self.y_max:
            center = round(self.y_max / (self.y_max - self.y_min) * (self.height * 4 - 1)) // 4
            labels.setdefault(center, "0")
        label_width = max(map(len, labels.values())) + 1
        lines = [
            f"{labels.get(i, '').rjust(label_width)} │{''.join(row).rstrip()}"
            for i, row in enumerate(self.canvas)
        ]
        lines.append(" " * (label_width + 1) + "└" + "─" * self.width)
        left, right = _label(self.x_min), _label(self.x_max)
        lines.append(" " * (label_width + 2) + left + right.rjust(max(1, self.width - len(left))))
        return "\n".join(lines)


_FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "log": math.log,
    "ln": math.log,
    "log10": math.log10,
    "sqrt": math.sqrt,
    "abs": abs,
    "square": lambda x: x**2,
    "cube": lambda x: x**3,
    "inv": lambda x: 1 / x,
}


def plot_function_string(
    func_name: str, x_start: float, x_end: float, width=60, height=15, style="line"
) -> str:
    function = _FUNCTIONS.get(func_name)
    if function is None:
        if func_name.isidentifier() and func_name != "x":
            return f"Error: Unknown function '{func_name}'"
        return plot_expression(func_name, x_start, x_end, width, height)
    return ASCIIPlotter(width, height).plot_function(function, x_start, x_end, style=style)


def plot_expression(expression: str, x_start: float, x_end: float, width=60, height=15) -> str:
    """Allow numeric coefficients and elementary functions, with x bound to the axis."""
    from cli.expression import Expression
    from core.variables import get_variable_store

    if len(expression) > 512:
        return "Error evaluating expression: expression too long"

    constants = {
        name: value
        for name, value in get_variable_store().list_all().items()
        if type(value) in (int, float)
    }
    constants.update(pi=math.pi, tau=math.tau, e=math.e)

    def evaluate(x):
        constants["x"] = x
        return Expression(
            expression,
            lambda name: constants[name.removeprefix("$")],
            lambda name, args: _FUNCTIONS[name](*args),
        ).evaluate()

    try:
        output = ASCIIPlotter(width, height).plot_function(evaluate, x_start, x_end)
        if output.startswith("Error: "):
            return "Error evaluating expression: " + output.removeprefix("Error: ")
        return output
    except KeyError as exc:
        return f"Error evaluating expression: unknown name {exc}"
