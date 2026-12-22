"""Human-readable results. Calculations, history and --plain keep the original value."""

import math
from typing import Any


def display_result(value: Any) -> str:
    if isinstance(value, float) and math.isfinite(value):
        if value.is_integer() and abs(value) < 1e16:
            return str(int(value))
        # Only hide a single floating-point step when it leaves a short decimal.
        # Do not collapse near-integers, small exponents or meaningful precision.
        short = round(value, 12)
        if not short.is_integer() and abs(value - short) <= math.ulp(value):
            return str(short)
    return str(value)


class SymbolicText(str):
    """A portable text value with optional, local-only display details.

    History, pipes, MCP and sync still get an ordinary result string. Never
    accept attached markup or executable content from imported workspaces.
    """

    def __new__(cls, value: str, details: dict[str, str] | None = None):
        result = super().__new__(cls, value)
        result.details = details or {}
        return result


def math_details(value: Any) -> list[str]:
    if not isinstance(value, SymbolicText):
        return []
    rows = []
    if estimate := value.details.get("approximation"):
        rows.append("≈ " + estimate)
    if note := value.details.get("note"):
        rows.append(note)
    return rows
