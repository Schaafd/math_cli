"""Statistical operations plugin for Math Zen using SciPy."""
from __future__ import annotations

import math
import statistics
import sys
from fractions import Fraction
from itertools import chain, repeat

from core.base_operations import NumericOperation
from core.numbers import require_integer, sorted_percentile
from utils.lazy_import import LazyModule

REQUIRED_DEPENDENCIES = ("numpy", "scipy")
stats = LazyModule("scipy.stats")


class _CenteredSample:
    """Centered samples in binary units small enough to square safely."""

    def __init__(self, values):
        self.count = len(values)
        self.exponent = math.frexp(max(map(abs, values)))[1]
        scaled = [math.ldexp(x, -self.exponent) for x in values]
        self.mean = math.fsum(scaled) / self.count
        # Subtract the rounded mean from the exact sum. Computing the
        # differences first would erase small terms beside large samples.
        self.residual = math.fsum(chain(scaled, repeat(-self.mean, self.count))) / self.count
        self.deltas = [(x - self.mean) - self.residual for x in scaled]
        self.squares = self.cross(self)

    def cross(self, other):
        return math.fsum(x * y for x, y in zip(self.deltas, other.deltas))

    def require_variation(self):
        if not self.squares:
            raise ValueError("The sample is constant at the available precision")

    def zscore(self, value):
        self.require_variation()
        delta = (math.ldexp(value, -self.exponent) - self.mean) - self.residual
        return delta / math.sqrt(self.squares / (self.count - 1))

    def moment(self, order):
        self.require_variation()
        deviation = math.sqrt(self.squares / self.count)
        return math.fsum((v / deviation) ** order for v in self.deltas) / self.count

    def correlation(self, other):
        self.require_variation()
        other.require_variation()
        product = self.cross(other)
        if self.count == 2:
            return math.copysign(1.0, product)
        return max(-1.0, min(1.0, product / math.sqrt(self.squares * other.squares)))

    def exact_center(self):
        # Compensate the subtraction in y_mean - slope * x_mean once per fit.
        return Fraction(self.mean) + Fraction(self.residual)


def _paired_samples(n, values):
    count = require_integer(n, "Number of pairs")
    if count < 2:
        raise ValueError("Need at least 2 pairs")
    if len(values) != 2 * count:
        raise ValueError(f"Expected {2 * count} values")
    return _CenteredSample(values[:count]), _CenteredSample(values[count:])


class MeanOperation(NumericOperation):
    """Calculate arithmetic mean of numbers."""

    name = "mean"
    args = ["*values"]
    help = "Calculate mean: mean 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate mean.

        Args:
            *values: Numbers to average

        Returns:
            Arithmetic mean
        """
        if len(values) == 0:
            raise ValueError("Need at least one value")
        return statistics.mean(values)


class MedianOperation(NumericOperation):
    """Calculate median of numbers."""

    name = "median"
    args = ["*values"]
    help = "Calculate median: median 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate median.

        Args:
            *values: Numbers

        Returns:
            Median value
        """
        if len(values) == 0:
            raise ValueError("Need at least one value")
        return sorted_percentile(sorted(values), 50)


class ModeOperation(NumericOperation):
    """Calculate mode (most common value) of numbers."""

    name = "mode"
    args = ["*values"]
    help = "Calculate mode: mode 1 2 2 3 3 3"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate mode.

        Args:
            *values: Numbers

        Returns:
            Most common value
        """
        if len(values) == 0:
            raise ValueError("Need at least one value")
        return min(statistics.multimode(values))


class StandardDeviationOperation(NumericOperation):
    """Calculate standard deviation."""

    name = "stdev"
    args = ["*values"]
    help = "Calculate standard deviation: stdev 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate standard deviation.

        Args:
            *values: Numbers

        Returns:
            Standard deviation (sample)
        """
        if len(values) < 2:
            raise ValueError("Need at least two values")
        return statistics.stdev(values)  # Sample std dev


class VarianceOperation(NumericOperation):
    """Calculate variance."""

    name = "variance"
    args = ["*values"]
    help = "Calculate variance: variance 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate variance.

        Args:
            *values: Numbers

        Returns:
            Variance (sample)
        """
        if len(values) < 2:
            raise ValueError("Need at least two values")
        return statistics.variance(values)  # Sample variance


class RangeOperation(NumericOperation):
    """Calculate range (max - min)."""

    name = "range"
    args = ["*values"]
    help = "Calculate range: range 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate range.

        Args:
            *values: Numbers

        Returns:
            max - min
        """
        if len(values) == 0:
            raise ValueError("Need at least one value")
        return max(values) - min(values)


class PercentileOperation(NumericOperation):
    """Calculate percentile."""

    name = "percentile"
    args = ["percentile", "*values"]
    help = "Calculate percentile: percentile 75 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, percentile: float, *values) -> float:
        """Calculate percentile.

        Args:
            percentile: Percentile to calculate (0-100)
            *values: Numbers

        Returns:
            Value at given percentile
        """
        if len(values) == 0:
            raise ValueError("Need at least one value")
        if not 0 <= percentile <= 100:
            raise ValueError("Percentile must be between 0 and 100")
        return float(sorted_percentile(sorted(values), percentile))


class CorrelationOperation(NumericOperation):
    """Calculate Pearson correlation coefficient between two datasets."""

    name = "correlation"
    args = ["n", "*values"]
    help = "Calculate correlation: correlation 3 x1 x2 x3 y1 y2 y3"
    category = "statistics"

    @classmethod
    def execute(cls, n: int, *values) -> float:
        """Calculate correlation.

        Args:
            n: Number of pairs
            *values: x values followed by y values

        Returns:
            Pearson correlation coefficient
        """
        x, y = _paired_samples(n, values)
        return x.correlation(y)


class CovarianceOperation(NumericOperation):
    """Calculate covariance between two datasets."""

    name = "covariance"
    args = ["n", "*values"]
    help = "Calculate covariance: covariance 3 x1 x2 x3 y1 y2 y3"
    category = "statistics"

    @classmethod
    def execute(cls, n: int, *values) -> float:
        """Calculate covariance.

        Args:
            n: Number of pairs
            *values: x values followed by y values

        Returns:
            Covariance
        """
        x, y = _paired_samples(n, values)
        return math.ldexp(x.cross(y) / (x.count - 1), x.exponent + y.exponent)


class ZScoreOperation(NumericOperation):
    """Calculate z-score for a value."""

    name = "zscore"
    args = ["value", "*population"]
    help = "Calculate z-score: zscore 10 5 6 7 8 9 10 11"
    category = "statistics"

    @classmethod
    def execute(cls, value: float, *population) -> float:
        """Calculate z-score.

        Args:
            value: Value to calculate z-score for
            *population: Population values

        Returns:
            Z-score
        """
        if len(population) < 2:
            raise ValueError("Need at least 2 population values")

        return _CenteredSample(population).zscore(value)


class QuartileOperation(NumericOperation):
    """Calculate quartiles (Q1, Q2/median, Q3)."""

    name = "quartiles"
    args = ["*values"]
    help = "Calculate quartiles: quartiles 1 2 3 4 5 6 7 8 9"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> tuple:
        """Calculate quartiles.

        Args:
            *values: Numbers

        Returns:
            Tuple of (Q1, Q2, Q3)
        """
        if len(values) < 4:
            raise ValueError("Need at least 4 values")

        ordered = sorted(values)
        return tuple(float(sorted_percentile(ordered, p)) for p in (25, 50, 75))


class IQROperation(NumericOperation):
    """Calculate interquartile range (IQR)."""

    name = "iqr"
    args = ["*values"]
    help = "Calculate IQR: iqr 1 2 3 4 5 6 7 8 9"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate IQR.

        Args:
            *values: Numbers

        Returns:
            Interquartile range (Q3 - Q1)
        """
        if len(values) < 4:
            raise ValueError("Need at least 4 values")

        q1, _, q3 = QuartileOperation.execute(*values)
        return q3 - q1


class SkewnessOperation(NumericOperation):
    """Calculate skewness of a dataset."""

    name = "skewness"
    args = ["*values"]
    help = "Calculate skewness: skewness 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate skewness.

        Args:
            *values: Numbers

        Returns:
            Skewness value
        """
        if len(values) < 3:
            raise ValueError("Need at least 3 values")

        return _CenteredSample(values).moment(3)


class KurtosisOperation(NumericOperation):
    """Calculate kurtosis of a dataset."""

    name = "kurtosis"
    args = ["*values"]
    help = "Calculate kurtosis: kurtosis 1 2 3 4 5"
    category = "statistics"

    @classmethod
    def execute(cls, *values) -> float:
        """Calculate kurtosis.

        Args:
            *values: Numbers

        Returns:
            Kurtosis value
        """
        if len(values) < 4:
            raise ValueError("Need at least 4 values")

        return _CenteredSample(values).moment(4) - 3.0


def _normal_z(x: float, mean: float, std: float) -> float:
    """Keep nearby differences precise and opposite endpoints finite when possible."""
    if std <= 0:
        raise ValueError("Standard deviation must be positive")
    delta = x - mean
    return delta / std if math.isfinite(delta) else x / std - mean / std


class NormalCDFOperation(NumericOperation):
    """Calculate normal distribution CDF."""

    name = "normal_cdf"
    args = ["x", "mean", "std"]
    help = "Calculate P(X <= x) for normal: normal_cdf 1.5 0 1"
    category = "statistics"

    @classmethod
    def execute(cls, x: float, mean: float, std: float) -> float:
        """Calculate normal CDF.

        Args:
            x: Value
            mean: Mean of distribution
            std: Standard deviation

        Returns:
            P(X <= x)
        """
        z = _normal_z(x, mean, std)
        return 0.5 * math.erfc(-z / math.sqrt(2))


class NormalPDFOperation(NumericOperation):
    """Calculate normal distribution PDF."""

    name = "normal_pdf"
    args = ["x", "mean", "std"]
    help = "Calculate normal PDF at x: normal_pdf 0 0 1"
    category = "statistics"

    @classmethod
    def execute(cls, x: float, mean: float, std: float) -> float:
        """Calculate normal PDF.

        Args:
            x: Value
            mean: Mean of distribution
            std: Standard deviation

        Returns:
            PDF value at x
        """
        z = _normal_z(x, mean, std)
        unit = math.sqrt(2 * math.pi)
        exponent = -0.5 * z * z
        density = math.exp(exponent) / unit
        # A tiny scale can bring a vanishing tail back into range.
        if std < 1 and density < sys.float_info.min:
            return math.exp(exponent - math.log(std) - math.log(unit))
        return density / std


class TTestOperation(NumericOperation):
    """Perform one-sample t-test."""

    name = "ttest"
    args = ["mu", "*values"]
    help = "One-sample t-test: ttest 5 4 5 6 7 8"
    category = "statistics"

    @classmethod
    def execute(cls, mu: float, *values) -> tuple:
        """Perform one-sample t-test.

        Args:
            mu: Hypothesized mean
            *values: Sample values

        Returns:
            Tuple of (t-statistic, p-value)
        """
        if len(values) < 2:
            raise ValueError("Need at least 2 sample values")

        t = -_CenteredSample(values).zscore(mu) * math.sqrt(len(values))
        return t, float(2 * stats.t.sf(abs(t), len(values) - 1))


class LinearRegressionOperation(NumericOperation):
    """Calculate linear regression (y = mx + b)."""

    name = "linear_regression"
    args = ["n", "*values"]
    help = "Linear regression: linear_regression 3 x1 x2 x3 y1 y2 y3"
    category = "statistics"

    @classmethod
    def execute(cls, n: int, *values) -> tuple:
        """Calculate linear regression.

        Args:
            n: Number of points
            *values: x values followed by y values

        Returns:
            Tuple of (slope, intercept, r_value, p_value, std_err)
        """
        x, y = _paired_samples(n, values)
        r = x.correlation(y)
        scaled_slope = x.cross(y) / x.squares
        shift = y.exponent - x.exponent
        slope = math.ldexp(scaled_slope, shift)
        offset = y.exact_center() - Fraction(scaled_slope) * x.exact_center()
        intercept = math.ldexp(float(offset), y.exponent)
        if x.count == 2:
            return slope, intercept, r, 0.0, 0.0

        degrees = x.count - 2
        # Follow scipy.stats.linregress at an exactly perfect fit.
        t = r * math.sqrt(degrees / ((1 - r + 1e-20) * (1 + r + 1e-20)))
        probability = float(2 * stats.t.sf(abs(t), degrees))
        error = math.sqrt((1 - r * r) * y.squares / x.squares / degrees)
        return slope, intercept, r, probability, math.ldexp(error, shift)


# All operations are automatically discovered by the plugin manager
