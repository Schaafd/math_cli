"""Numeric alternatives to named table operations, usable directly on a tape."""

from __future__ import annotations

from numbers import Real
import math
import statistics
from typing import Any

from core.numbers import require_number, sorted_percentile
from plugins.sequences import _vector
from utils.data_io import get_data_manager

_AGGREGATES = {"mean": statistics.mean, "min": min, "max": max, "count": len, "sum": sum}


def _missing(value):
    return value is None or str(value).casefold() in {"nan", "none", "null", "na"}


def _sample(values):
    if not values:
        raise ValueError("Supply at least one sample")
    result = []
    for value in values:
        if not isinstance(value, Real):
            raise ValueError(f"Expected a real number, got {value!r}")
        result.append(require_number(value, "Sample"))
    return result


class InlineValues:
    """Mixin for commands that accept either a named table or a list of numbers.

    An existing dataset name takes priority over words like 'mean'. The method
    for tables remains responsible for keyword arguments and column checks.
    """

    @classmethod
    def accepts_values(cls, args):
        if not args:
            return False
        first = args[0]
        if isinstance(first, str):
            if first in get_data_manager().list_datasets():
                return False
            if cls.name == "aggregate_data":
                return first in _AGGREGATES
            if cls.name in {"missing_values", "drop_nulls", "data_info"}:
                return _missing(first)
            return cls.name in {"plot_scatter", "correlation_matrix"} and "," in first
        return isinstance(first, (Real, list, tuple)) or first is None

    @classmethod
    def execute(cls, *args, **kwargs):
        if not kwargs and cls.accepts_values(args):
            if isinstance(args[-1], (list, tuple)) and cls.alternate_args[0][-1].startswith("*"):
                args = (*args[:-1], *args[-1])
            if len(args) < len(cls.alternate_args[0]):
                raise ValueError(f"Expected more values for {cls.name}")
            return cls.from_values(*args)
        return cls.from_dataset(*args, **kwargs)


def describe(*values):
    data = _sample(values)
    ordered = sorted(data)
    q1, median, q3 = (sorted_percentile(ordered, p) for p in (25, 50, 75))
    return (
        f"Count: {len(data)}\nMean: {float(statistics.mean(data))}\nStd Dev: {statistics.pstdev(data)}\n"
        f"Min: {float(min(data))}\n25%: {float(q1)}\n50% (Median): {float(median)}\n"
        f"75%: {float(q3)}\nMax: {float(max(data))}"
    )


def correlate(x, y):
    return statistics.correlation(_sample(_vector(x)), _sample(_vector(y)))


def outliers(*values):
    data = _sample(values)
    if len(data) < 4:
        raise ValueError("At least four samples are required")
    ordered = sorted(data)
    q1, q3 = (sorted_percentile(ordered, p) for p in (25, 75))
    fence = 1.5 * (q3 - q1)
    return [x for x in data if x < q1 - fence or x > q3 + fence]


def summary(*values):
    n = sum(isinstance(v, Real) and not isinstance(v, bool) and not _missing(v) for v in values)
    return f"Total: {len(values)}, Numeric: {n}, Non-numeric: {len(values) - n}"


def unique(*values):
    return sorted(set(_sample(values)))


def sort(ascending, *values):
    if type(ascending) is not bool:
        raise ValueError("Use true or false to set the sort direction")
    return sorted(_sample(values), reverse=not ascending)


def above(threshold, *values):
    threshold = _sample([threshold])[0]
    return [v for v in _sample(values) if v > threshold]


def aggregate(function, *values):
    return require_number(_AGGREGATES[function](_sample(values)), function)


def offset(constant, *values):
    constant = _sample([constant])[0]
    return [require_number(x + constant) for x in _sample(values)]


def normalize(*values):
    data = _sample(values)
    lo, hi = min(data), max(data)
    if lo == hi:
        return [0.5] * len(data)
    # Scale before subtraction when floats at opposite extremes would overflow.
    if isinstance(hi - lo, float) and not math.isfinite(hi - lo):
        return normalize(*(v / 2 for v in data))
    return [(x - lo) / (hi - lo) for x in data]


def missing_count(*values):
    return sum(map(_missing, values))


def drop(*values):
    return [require_number(v) for v in values if not _missing(v)]


def fill(replacement: Real, *values: Any):
    require_number(replacement)
    return [replacement if _missing(v) else require_number(v) for v in values]
