"""Coerce command tokens consistently across commands and plugins."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class QuotedText:
    """Carry a string literal through argument resolution without interpreting its contents."""

    value: str


def coerce_argument_value(value: Any) -> Any:
    """Convert CLI tokens to primitive values while preserving text inputs."""

    if not isinstance(value, str):
        return value

    if value.startswith("$"):
        return value

    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False

    try:
        if "." not in value and "e" not in lowered:
            return int(value)
        return float(value)
    except ValueError:
        return value
