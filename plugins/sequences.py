"""Operations on short numeric sequences, independent of named datasets."""

import statistics
from fractions import Fraction

from core.base_operations import MathOperation, NumericOperation
from core.numbers import require_integer, require_number


def _vector(value):
    if isinstance(value, str):
        value = value.strip().removeprefix("[").removesuffix("]").split(",")
        value = [float(item) for item in value]
    if not isinstance(value, (tuple, list)):
        raise ValueError("Expected a list such as [1,2,3]")
    return [require_number(item) for item in value]


def gradient(values):
    if len(values) < 2:
        raise ValueError("A gradient needs at least two values")
    middle = [(b - a) / 2 for a, b in zip(values, values[2:])]
    return [values[1] - values[0], *middle, values[-1] - values[-2]]


class SeriesOperation(NumericOperation):
    name = "series"
    args = ["start", "end", "step"]
    category = "calculus"
    help = "Generate an inclusive arithmetic sequence of up to 10,000 values"

    @classmethod
    def execute(cls, start, end, step):
        if step == 0:
            raise ValueError("Step cannot be zero")
        # Compute the count in decimal units. 0.1 + 0.1 + 0.1 overshoots 0.3.
        first, last, delta = (Fraction(str(n)) for n in (start, end, step))
        count = (last - first) // delta + 1
        if count > 10_000:
            raise ValueError("Series exceeds 10,000 elements")
        if all(type(n) is int for n in (start, end, step)):
            return [start + i * step for i in range(max(0, count))]
        return [float(first + i * delta) for i in range(max(0, count))]


class ConstantSlopeOperation(NumericOperation):
    name = "solve_ode"
    args = ["slope", "y0", "x0", "x_end", "steps"]
    category = "calculus"
    help = "Sample the solution to dy/dx = slope, including the initial value"

    @classmethod
    def execute(cls, slope, y0, x0, x_end, steps):
        steps = require_integer(steps, "Steps")
        if not 1 <= steps <= 1000:
            raise ValueError("Use between 1 and 1000 steps")
        increment = slope * (x_end - x0) / steps
        return [require_number(y0 + increment * i) for i in range(steps + 1)]


class DivergenceOperation(MathOperation):
    name = "divergence"
    args = ["x_values", "y_values"]
    category = "calculus"
    help = "Sum unit-spaced gradients of two vectors, e.g. divergence [1,2,4] [0,1,3]"

    @classmethod
    def execute(cls, x_values, y_values):
        x, y = _vector(x_values), _vector(y_values)
        if len(x) != len(y):
            raise ValueError("Both vectors must have the same length")
        return [a + b for a, b in zip(gradient(x), gradient(y))]


class RollingMeanOperation(NumericOperation):
    name = "rolling_mean"
    args = ["window_size", "*values"]
    category = "data_analysis"
    help = "Calculate the mean of each complete moving window"

    @classmethod
    def execute(cls, window_size, *values):
        n = require_integer(window_size, "Window size")
        if not 1 <= n <= len(values):
            raise ValueError("Window size must be between 1 and the length of the series")
        # Differences of exact sums avoid cancellation and keep this linear.
        total = sum(Fraction(n) for n in values[:n])
        means = [float(total / n)]
        for i in range(n, len(values)):
            total += Fraction(values[i]) - Fraction(values[i - n])
            means.append(float(total / n))
        return means


class TimeSeriesOperation(NumericOperation):
    name = "time_series_analysis"
    args = ["*values"]
    category = "data_analysis"
    help = "Fit a linear trend to values indexed from zero"

    @classmethod
    def execute(cls, *values):
        if len(values) < 2:
            raise ValueError("A trend needs at least two values")
        slope, intercept = statistics.linear_regression(range(len(values)), values)
        sign = "-" if intercept < 0 else "+"
        return f"Trend: y = {slope}x {sign} {abs(intercept)}"


class MergeDataOperation(MathOperation):
    name = "merge_data"
    args = ["*values"]
    category = "data_transform"
    help = "Combine values or vectors in order, e.g. merge_data [1,2] [3,4]"

    @classmethod
    def execute(cls, *values):
        combined = []
        for item in values:
            if isinstance(item, (list, tuple, str)):
                combined.extend(_vector(item))
            else:
                combined.append(require_number(item))
        if not combined:
            raise ValueError("Supply one or more numbers")
        return combined


class DropColumnOperation(NumericOperation):
    name = "drop_column"
    args = ["index", "*values"]
    category = "data_transform"
    help = "Remove a value by its zero-based position in a sequence"

    @classmethod
    def execute(cls, index, *values):
        index = require_integer(index, "Index")
        if not 0 <= index < len(values):
            raise ValueError("Column index out of range")
        return [*values[:index], *values[index + 1 :]]
