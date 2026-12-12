"""
Statistical Functions Plugin

Provides statistical operations like mean, median, mode, variance,
standard deviation, and min/max operations.
"""

import math
import statistics
from core.base_operations import NumericOperation


class MeanOperation(NumericOperation):
    name = "mean"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the arithmetic mean (average) of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate mean of empty list")
        return statistics.mean(numbers)


class MedianOperation(NumericOperation):
    name = "median"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the median of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate median of empty list")
        sorted_numbers = sorted(numbers)
        n = len(sorted_numbers)
        if n % 2 == 0:
            return (sorted_numbers[n // 2 - 1] + sorted_numbers[n // 2]) / 2
        else:
            return sorted_numbers[n // 2]


class ModeOperation(NumericOperation):
    name = "mode"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the mode (most frequent value) of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate mode of empty list")
        return min(statistics.multimode(numbers))


class VarianceOperation(NumericOperation):
    name = "variance"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the sample variance of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) < 2:
            raise ValueError("Variance requires at least 2 numbers")
        return statistics.variance(numbers)


class PopulationVarianceOperation(NumericOperation):
    name = "pop_variance"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the population variance of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate population variance of empty list")
        return statistics.pvariance(numbers)


class StandardDeviationOperation(NumericOperation):
    name = "std_dev"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the sample standard deviation of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) < 2:
            raise ValueError("Standard deviation requires at least 2 numbers")
        variance = VarianceOperation.execute(*numbers)
        return math.sqrt(variance)


class PopulationStandardDeviationOperation(NumericOperation):
    name = "pop_std_dev"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the population standard deviation of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate population standard deviation of empty list")
        variance = PopulationVarianceOperation.execute(*numbers)
        return math.sqrt(variance)


class MinimumOperation(NumericOperation):
    name = "min"
    category = "statistics"
    args = ["numbers"]
    help = "Find the minimum value in a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot find minimum of empty list")
        return min(numbers)


class MaximumOperation(NumericOperation):
    name = "max"
    category = "statistics"
    args = ["numbers"]
    help = "Find the maximum value in a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot find maximum of empty list")
        return max(numbers)


class RangeOperation(NumericOperation):
    name = "range"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the range (max - min) of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate range of empty list")
        return max(numbers) - min(numbers)


class SumOperation(NumericOperation):
    name = "sum"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the sum of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate sum of empty list")
        if any(isinstance(x, float) for x in numbers) and not any(
            isinstance(x, complex) for x in numbers
        ):
            return math.fsum(numbers)
        return sum(numbers)


class ProductOperation(NumericOperation):
    name = "product"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the product of a list of numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate product of empty list")
        result = 1
        for num in numbers:
            result *= num
        return result


class GeometricMeanOperation(NumericOperation):
    name = "geometric_mean"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the geometric mean of a list of positive numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate geometric mean of empty list")

        # Check for non-positive numbers
        for num in numbers:
            if num <= 0:
                raise ValueError("Geometric mean requires all positive numbers")

        return statistics.geometric_mean(numbers)


class HarmonicMeanOperation(NumericOperation):
    name = "harmonic_mean"
    category = "statistics"
    args = ["numbers"]
    help = "Calculate the harmonic mean of a list of positive numbers"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        if len(numbers) == 0:
            raise ValueError("Cannot calculate harmonic mean of empty list")

        # Check for zero or negative numbers
        for num in numbers:
            if num <= 0:
                raise ValueError("Harmonic mean requires all positive numbers")

        return statistics.harmonic_mean(numbers)


class CountOperation(NumericOperation):
    name = "count"
    category = "statistics"
    args = ["numbers"]
    help = "Count the number of values provided"
    variadic = True

    @classmethod
    def execute(cls, *numbers):
        return len(numbers)
