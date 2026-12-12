import math
from core.base_operations import NumericOperation
from core.numbers import factorial, power


class AddOperation(NumericOperation):
    name = "add"
    category = "arithmetic"
    args = ["a", "b"]
    help = "Add two numbers"

    @classmethod
    def execute(cls, a, b):
        return a + b


class SubtractOperation(NumericOperation):
    name = "subtract"
    category = "arithmetic"
    args = ["a", "b"]
    help = "Subtract b from a"

    @classmethod
    def execute(cls, a, b):
        return a - b


class MultiplyOperation(NumericOperation):
    name = "multiply"
    category = "arithmetic"
    args = ["a", "b"]
    help = "Multiply two numbers"

    @classmethod
    def execute(cls, a, b):
        return a * b


class DivideOperation(NumericOperation):
    name = "divide"
    category = "arithmetic"
    args = ["a", "b"]
    help = "Divide a by b"

    @classmethod
    def execute(cls, a, b):
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b


class PowerOperation(NumericOperation):
    name = "power"
    category = "arithmetic"
    args = ["base", "exponent"]
    help = "Raise base to the power of exponent"

    @classmethod
    def execute(cls, base, exponent):
        return power(base, exponent)


class SquareRootOperation(NumericOperation):
    name = "sqrt"
    category = "arithmetic"
    args = ["n"]
    help = "Calculate the square root of n"

    @classmethod
    def execute(cls, n):
        if n < 0:
            raise ValueError("Cannot calculate square root of a negative number")
        return math.sqrt(n)


class FactorialOperation(NumericOperation):
    name = "factorial"
    category = "arithmetic"
    args = ["n"]
    help = "Calculate the factorial of n"

    @classmethod
    def execute(cls, n):
        return factorial(n)


class LogarithmOperation(NumericOperation):
    name = "log"
    category = "arithmetic"
    args = ["n", "?base"]
    help = "Logarithm of n, natural log if the base is omitted"

    @classmethod
    def execute(cls, n, base=math.e):
        if n <= 0:
            raise ValueError("Cannot calculate logarithm of a non-positive number")
        if base <= 0 or base == 1:
            raise ValueError("Invalid logarithm base")
        if base == 10:
            return math.log10(n)
        if base == 2:
            return math.log2(n)
        return math.log(n) if base == math.e else math.log(n, base)


class NaturalLogOperation(NumericOperation):
    name = "ln"
    category = "arithmetic"
    args = ["n"]
    help = "Natural logarithm (base e)"

    @classmethod
    def execute(cls, n):
        return LogarithmOperation.execute(n)


class CommonLogOperation(NumericOperation):
    name = "log10"
    category = "arithmetic"
    args = ["n"]
    help = "Common logarithm (base 10)"

    @classmethod
    def execute(cls, n):
        return LogarithmOperation.execute(n, 10)


class SineOperation(NumericOperation):
    name = "sin"
    category = "trigonometry"
    args = ["angle"]
    help = "Calculate the sine of an angle in radians"

    @classmethod
    def execute(cls, angle):
        return math.sin(angle)


class CosineOperation(NumericOperation):
    name = "cos"
    category = "trigonometry"
    args = ["angle"]
    help = "Calculate the cosine of an angle in radians"

    @classmethod
    def execute(cls, angle):
        return math.cos(angle)


class TangentOperation(NumericOperation):
    name = "tan"
    category = "trigonometry"
    args = ["angle"]
    help = "Calculate the tangent of an angle in radians"

    @classmethod
    def execute(cls, angle):
        return math.tan(angle)


class DegreesToRadiansOperation(NumericOperation):
    name = "to_radians"
    category = "trigonometry"
    args = ["degrees"]
    help = "Convert degrees to radians"

    @classmethod
    def execute(cls, degrees):
        return math.radians(degrees)


class RadiansToDegreesOperation(NumericOperation):
    name = "to_degrees"
    category = "trigonometry"
    args = ["radians"]
    help = "Convert radians to degrees"

    @classmethod
    def execute(cls, radians):
        return math.degrees(radians)


class AbsoluteOperation(NumericOperation):
    name = "abs"
    category = "arithmetic"
    args = ["n"]
    help = "Calculate the absolute value of n"

    @classmethod
    def execute(cls, n):
        return abs(n)
