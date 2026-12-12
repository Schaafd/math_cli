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
