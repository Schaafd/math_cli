"""Shared numeric domain checks for operations and expressions."""

import cmath
import math
import sys
from fractions import Fraction
from numbers import Integral, Number, Real
from typing import Sequence


def require_number(value, label="Value"):
    if isinstance(value, bool) or not isinstance(value, Number):
        raise ValueError(f"{label} requires a number, got {value!r}")
    if isinstance(value, int):
        digits = sys.get_int_max_str_digits()
        if digits and value.bit_length() > 3 * digits and abs(value) >= 10**digits:
            raise ValueError(f"{label} exceeds the {digits}-digit integer display limit")
    elif not cmath.isfinite(value):
        raise ValueError(f"{label} requires a finite number")
    return value


def sorted_percentile(values: Sequence[Real], percent: float) -> Real:
    """Linearly interpolate two ordered values without an overflowing sum or range."""
    if not values or not 0 <= percent <= 100:
        raise ValueError("Supply a percentile from 0 to 100 and at least one value")
    position = percent / 100 * (len(values) - 1)
    index = int(position)
    if index == position:
        return values[index]
    # Only the two neighbors need exact arithmetic. For example, neither
    # 1e308 + 1e308 nor 1e308 - (-1e308) fits in a binary float.
    weight = Fraction(position - index)
    return float((1 - weight) * Fraction(values[index]) + weight * Fraction(values[index + 1]))


def require_integer(value, label="Value") -> int:
    """Accept whole-valued results such as sqrt(9), without rounding fractions."""
    if isinstance(value, Integral) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise ValueError(f"{label} requires an integer, got {value!r}")


def factorial(value) -> int:
    n = require_integer(value, "Factorial")
    if n < 0:
        raise ValueError("Factorial not defined for negative numbers")
    if n > 170:
        raise ValueError("Factorial too large (max 170)")
    return math.factorial(n)


def power(base, exponent):
    """Keep integer powers exact without allocating unbounded intermediate integers."""
    require_number(base, "Base")
    require_number(exponent, "Exponent")
    if isinstance(base, int) and isinstance(exponent, int) and abs(base) > 1:
        if (base.bit_length() - 1) * exponent > 1_000_000:
            raise ValueError("Power is too large to calculate in the terminal")
    return require_number(pow(base, exponent), "Result")


def validate_count(n: int, r: int, *, ordered: bool) -> tuple[int, int]:
    n, r = require_integer(n), require_integer(r)
    if n < 0 or r < 0:
        raise ValueError("n and r must be non-negative")
    if r > n:
        raise ValueError("r cannot be greater than n")
    # There are at least 2**min(r, n-r) combinations, or r! permutations.
    if (r if ordered else min(r, n - r)) > 20_000:
        raise ValueError("The requested count is too large to display")
    return n, r
