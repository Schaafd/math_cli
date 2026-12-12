"""
Advanced Mathematical Functions Plugin

Provides advanced mathematical operations like ceiling, floor, rounding,
GCD, LCM, modulo, and exponential functions.
"""

import math
from core.base_operations import NumericOperation
from core.numbers import require_integer


class CeilingOperation(NumericOperation):
    name = "ceil"
    category = "algebra"
    args = ["x"]
    help = "Return the ceiling of x (smallest integer >= x)"

    @classmethod
    def execute(cls, x):
        return math.ceil(x)


class FloorOperation(NumericOperation):
    name = "floor"
    category = "algebra"
    args = ["x"]
    help = "Return the floor of x (largest integer <= x)"

    @classmethod
    def execute(cls, x):
        return math.floor(x)


class RoundOperation(NumericOperation):
    name = "round"
    category = "algebra"
    args = ["x", "?digits"]
    help = "Round x to the given number of decimal places"

    @classmethod
    def execute(cls, x, digits=0):
        return round(x, require_integer(digits, "Decimal places"))


class GreatestCommonDivisorOperation(NumericOperation):
    name = "gcd"
    category = "algebra"
    args = ["*numbers"]
    help = "Calculate the greatest common divisor of integers"

    @classmethod
    def execute(cls, *numbers):
        if not numbers:
            raise ValueError("Need at least one number")
        return math.gcd(*(require_integer(n, cls.name) for n in numbers))


class LeastCommonMultipleOperation(NumericOperation):
    name = "lcm"
    category = "algebra"
    args = ["*numbers"]
    help = "Calculate the least common multiple of integers"

    @classmethod
    def execute(cls, *numbers):
        if not numbers:
            raise ValueError("Need at least one number")
        return math.lcm(*(require_integer(n, cls.name) for n in numbers))


class ModuloOperation(NumericOperation):
    name = "mod"
    category = "algebra"
    args = ["a", "b"]
    help = "Calculate a modulo b (remainder of a divided by b)"

    @classmethod
    def execute(cls, a, b):
        if b == 0:
            raise ValueError("Cannot calculate modulo with zero divisor")
        return a % b


class ExponentialOperation(NumericOperation):
    name = "exp"
    category = "algebra"
    args = ["x"]
    help = "Calculate e raised to the power of x"

    @classmethod
    def execute(cls, x):
        return math.exp(x)


class RemainderOperation(NumericOperation):
    name = "remainder"
    category = "algebra"
    args = ["a", "b"]
    help = "Calculate the IEEE remainder of a divided by b"

    @classmethod
    def execute(cls, a, b):
        if b == 0:
            raise ValueError("Cannot calculate remainder with zero divisor")
        return math.remainder(a, b)


class TruncateOperation(NumericOperation):
    name = "trunc"
    category = "algebra"
    args = ["x"]
    help = "Truncate x to an integer (remove fractional part)"

    @classmethod
    def execute(cls, x):
        return math.trunc(x)
