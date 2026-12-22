"""Symbolic calculus and the numeric polynomial forms used on the phone."""

from __future__ import annotations

import math
from numbers import Real

from cli.expression import Expression
from core.base_operations import MathOperation
from core.lab_formula import normalize, point as bound
from core.numbers import power, require_integer, require_number
from plugins.sequences import gradient
from utils.lazy_import import LazyModule

REQUIRED_DEPENDENCIES = ("scipy", "sympy")
sp = LazyModule("sympy")
integrate = LazyModule("scipy.integrate")


def _symbol(name):
    if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
        raise ValueError(f"Invalid variable name: {name}")
    return sp.Symbol(name)


class _SymbolicExpression(Expression):
    """Build a SymPy expression using the same calculator grammar as numeric input."""

    @staticmethod
    def literal(lexeme):
        if lexeme[-1] in "jJ":
            raise ValueError("Use I for the imaginary unit")
        return sp.Float(lexeme) if any(c in lexeme for c in ".eE") else sp.Integer(lexeme)

    @staticmethod
    def check(value, label="Value"):
        if not isinstance(value, sp.Expr):
            raise ValueError(f"{label} must be a scalar expression")
        if value.is_Integer and value.p.bit_length() > 15_000:
            raise ValueError("Symbolic integer is too large")
        if value.is_finite is False:
            raise ValueError("Expression is undefined")
        return value

    @staticmethod
    def power(base, exponent):
        if exponent.is_Integer and abs(exponent) > 10000:
            raise ValueError("Symbolic exponent is too large")
        return base**exponent

    @staticmethod
    def factorial(value):
        if value.is_number and (not value.is_Integer or not 0 <= value <= 170):
            raise ValueError("Expected a factorial argument between 0 and 170")
        return sp.factorial(value)

    def implicit_product(self, lexeme):
        return lexeme.isidentifier() or lexeme == "("


def _parse_expression(expression, allowed_symbols=()):
    text = normalize(expression) if isinstance(expression, str) else str(expression).strip()
    if len(text) > 1024:
        raise ValueError("Formula is too long")
    symbols = {name: _symbol(name) for name in allowed_symbols}
    constants = {"pi": sp.pi, "E": sp.E, "e": sp.E, "I": sp.I}
    functions = {
        name: getattr(sp, name)
        for name in (
            "sin",
            "cos",
            "tan",
            "asin",
            "acos",
            "atan",
            "sinh",
            "cosh",
            "tanh",
            "asinh",
            "acosh",
            "atanh",
            "exp",
            "log",
            "sqrt",
            "Abs",
        )
    }
    functions.update(ln=sp.log, abs=sp.Abs, arcsin=sp.asin, arccos=sp.acos, arctan=sp.atan)

    def lookup(name):
        if name in symbols:
            return symbols[name]
        if name in constants:
            return constants[name]
        if name in functions:
            raise ValueError(f"Use {name}(x) inside a formula")
        if len(name) > 1 and all(c in symbols for c in name):
            return math.prod(symbols[c] for c in name)
        return _symbol(name)

    def call(name, args):
        if name in functions:
            return functions[name](*args)
        if name in symbols and len(args) == 1:
            return symbols[name] * args[0]
        raise ValueError(f"Unknown symbolic function: {name}")

    parser = _SymbolicExpression(text, lookup, call)
    try:
        return parser.check(parser.evaluate())
    except (ArithmeticError, TypeError, ValueError, AttributeError) as exc:
        raise ValueError(f"Invalid expression: {exc}") from exc


def _exact_point(source):
    """Preserve constants at a pole such as pi/2 instead of rounding first."""
    value = bound(source)
    if not isinstance(source, str):
        return sp.Rational(str(value))
    try:
        exact = _parse_expression(source)
        if exact.is_real and not exact.free_symbols and not exact.has(sp.Float):
            return exact
    except ValueError:
        # The numeric grammar also supports functions outside the symbolic set.
        pass
    return sp.Rational(str(value))


def _finite_limit(expr, x, at):
    left = sp.limit(expr, x, at, dir="-")
    right = sp.limit(expr, x, at, dir="+")
    if (
        left != right
        or left.is_finite is False
        or left.has(sp.AccumBounds, sp.Limit, sp.nan, sp.zoo)
    ):
        raise ValueError("No common finite limit. Try directional_limit.")
    return left


def _numeric(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def _derivative(expression, variable, point=None, order=1, others=()):
    if _numeric(expression) and _numeric(variable):
        coefficient = expression
        for degree in range(order):
            coefficient *= variable - degree
        if coefficient == 0:
            return 0
        x = 0 if point is None else require_number(point)
        return require_number(coefficient * power(x, variable - order))
    if point is not None:
        raise ValueError("For a numeric derivative use coefficient, exponent, and evaluation point")
    expr = _parse_expression(expression, [variable, *others])
    return str(sp.diff(expr, _symbol(variable), order))


class DerivativeOperation(MathOperation):
    name = "derivative"
    category = "calculus"
    args = ["expression", "variable"]
    alternate_args = (("coefficient", "exponent", "x"),)
    help = "Differentiate a formula or evaluate the derivative of a*x^n at x"

    @classmethod
    def execute(cls, expression, variable, x=None):
        return _derivative(expression, variable, x)


class SecondDerivativeOperation(MathOperation):
    name = "derivative2"
    category = "calculus"
    args = ["expression", "variable"]
    alternate_args = DerivativeOperation.alternate_args
    help = "Find the second derivative symbolically or evaluate it for a*x^n"

    @classmethod
    def execute(cls, expression, variable, x=None):
        return _derivative(expression, variable, x, order=2)


class PartialDerivativeOperation(MathOperation):
    name = "partial"
    category = "calculus"
    args = ["expression", "variable", "?*other_vars"]
    alternate_args = DerivativeOperation.alternate_args
    help = "Differentiate with respect to one variable, e.g. partial 'x*y' x"

    @classmethod
    def execute(cls, expression, variable, *others):
        if _numeric(expression) and _numeric(variable):
            if len(others) > 1:
                raise ValueError("Provide only one evaluation point")
            return _derivative(expression, variable, *others)
        return _derivative(expression, variable, others=others)


class GradientOperation(MathOperation):
    name = "gradient"
    category = "calculus"
    args = ["expression", "*variables"]
    help = "Symbolic gradient or unit-spaced differences, e.g. gradient 0 1 4 9"

    @classmethod
    def execute(cls, expression, *variables):
        values = (expression, *variables)
        if all(map(_numeric, values)):
            return gradient(values)
        if not variables:
            raise ValueError("Need at least one variable")
        expr = _parse_expression(expression, variables)
        return [str(sp.diff(expr, _symbol(var))) for var in variables]


class LaplacianOperation(MathOperation):
    name = "laplacian"
    category = "calculus"
    args = ["expression", "*variables"]
    help = "Sum second partial derivatives, or return second differences of samples"

    @classmethod
    def execute(cls, expression, *variables):
        values = (expression, *variables)
        if all(map(_numeric, values)):
            if len(values) < 3:
                raise ValueError("Need at least three values")
            return [c - 2 * b + a for a, b, c in zip(values, values[1:], values[2:])]
        if not variables:
            raise ValueError("Need at least one variable")
        expr = _parse_expression(expression, variables)
        return str(sum(sp.diff(expr, _symbol(var), 2) for var in variables))


class IntegrateSymbolicOperation(MathOperation):
    name = "integrate_symbolic"
    category = "calculus"
    args = ["expression", "variable"]
    alternate_args = (("coefficient", "exponent"),)
    help = "Return an antiderivative, omitting the arbitrary integration constant"

    @classmethod
    def execute(cls, expression, variable):
        if _numeric(expression) and _numeric(variable):
            x = sp.Symbol("x")
            return str(sp.integrate(expression * x**variable, x))
        expr = _parse_expression(expression, [variable])
        return str(sp.integrate(expr, _symbol(variable)))


class IntegrateDefiniteOperation(MathOperation):
    name = "integrate"
    category = "calculus"
    args = ["function", "lower", "upper"]
    alternate_args = (("coefficient", "exponent", "a", "b"),)
    help = "Integrate a function of x between two bounds, e.g. integrate 'x^2' 0 1"

    @classmethod
    def execute(cls, function, lower, upper, end=None):
        try:
            if end is not None:
                coefficient, exponent, lower, upper = function, lower, upper, end
                if not all(map(_numeric, (coefficient, exponent, lower, upper))):
                    raise ValueError("Expected coefficient, exponent, lower and upper bounds")
                if exponent <= -1 and min(lower, upper) <= 0 <= max(lower, upper):
                    raise ValueError("Integral diverges at zero")
                if exponent == -1:
                    return coefficient * (math.log(abs(upper)) - math.log(abs(lower)))
                n = exponent + 1
                return require_number(coefficient * (power(upper, n) - power(lower, n)) / n)
            x = sp.Symbol("x")
            expr = _parse_expression(function, ["x"])
            if expr.free_symbols - {x}:
                raise ValueError("Use only x in the formula")
            f = sp.lambdify(x, expr, "math")

            def sample(t):
                try:
                    return f(t)
                except ZeroDivisionError:
                    # A point like sin(x)/x at zero has a unique continuous
                    # extension. Never assign a finite value to a pole.
                    return require_number(float(_finite_limit(expr, x, sp.Rational(str(t)))))

            result = integrate.quad(sample, bound(lower), bound(upper), full_output=1)
            if len(result) > 3:
                raise ValueError("Numerical integration did not converge")
            return require_number(float(result[0]))
        except (TypeError, ArithmeticError, ValueError) as exc:
            raise ValueError(f"Error computing integral: {exc}") from exc


class LimitOperation(MathOperation):
    name = "limit"
    category = "calculus"
    args = ["expression", "variable", "point"]
    alternate_args = (("coefficient", "exponent", "point"),)
    help = "Find a limit, e.g. limit 'sin(x)/x' x 0"

    @classmethod
    def execute(cls, expression, variable, point):
        if _numeric(expression) and _numeric(variable):
            return require_number(expression * power(point, variable))
        expr = _parse_expression(expression, [variable])
        target = str(point).strip().lower().replace("−", "-")
        magnitude = target[1:] if target.startswith(("-", "+")) else target
        if magnitude in ("oo", "inf", "infinity", "∞"):
            point = -sp.oo if target.startswith("-") else sp.oo
        else:
            return str(_finite_limit(expr, _symbol(variable), _exact_point(point)))
        answer = sp.limit(expr, _symbol(variable), point)
        if answer.has(sp.AccumBounds, sp.Limit, sp.nan, sp.zoo):
            raise ValueError("No stable limit was found")
        if answer in (-sp.oo, sp.oo):
            return "-∞" if answer == -sp.oo else "∞"
        return str(answer)


class TaylorSeriesOperation(MathOperation):
    name = "taylor"
    category = "calculus"
    args = ["expression", "variable", "point", "order"]
    alternate_args = (("function", "point", "terms"),)
    help = "Symbolic Taylor expansion, or approximate exp, sin or cos with a Maclaurin series"

    @classmethod
    def execute(cls, expression, variable, point, order=None):
        if order is None:
            terms = require_integer(point, "Terms")
            if not 1 <= terms <= 20:
                raise ValueError("Choose 1 to 20 terms")
            x = require_number(variable, "Evaluation point")
            if expression in ("exp", "e"):
                return math.fsum(x**i / math.factorial(i) for i in range(terms))
            if expression not in ("sin", "cos"):
                raise ValueError("Choose exp, sin or cos")
            degrees = (2 * i + int(expression == "sin") for i in range(terms))
            return math.fsum((-1) ** i * x**d / math.factorial(d) for i, d in enumerate(degrees))
        order = require_integer(order, "Taylor order")
        if not 1 <= order <= 170:
            raise ValueError("Choose an order from 1 to 170")
        expr = _parse_expression(expression, [variable])
        x = _symbol(variable)
        center = _exact_point(point)
        series = sp.series(expr, x, center, order).removeO()
        if not series.is_polynomial(x) or series.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
            raise ValueError("A regular Taylor series is unavailable at this point")
        # A right expansion alone can turn a cusp such as |x| into x.
        if expr.has(sp.Abs) or any(not p.exp.is_integer for p in expr.atoms(sp.Pow)):
            left = sp.series(expr, x, center, order, dir="-").removeO()
            if sp.expand(left - series) != 0:
                raise ValueError("The Taylor expansions disagree on opposite sides")
        return str(series)


class SimplifyOperation(MathOperation):
    name = "simplify"
    category = "calculus"
    args = ["expression"]
    help = "Simplify a formula, e.g. simplify 'sin(x)^2 + cos(x)^2'"

    @classmethod
    def execute(cls, expression):
        return str(sp.simplify(_parse_expression(expression)))


def _expansion_size(expr):
    """Conservative term count before SymPy distributes products over sums."""
    if not expr.args:
        return 1
    sizes = [_expansion_size(child) for child in expr.args]
    if expr.is_Add:
        terms = sum(sizes)
    elif expr.is_Mul:
        terms = math.prod(sizes)
    elif expr.is_Pow and expr.exp.is_Integer and sizes[0] > 1:
        # Number of multisets of this degree over the terms in the base.
        degree = abs(int(expr.exp))
        if degree > 2048:
            raise ValueError("Expansion too large. Reduce the exponent.")
        terms = math.comb(sizes[0] + degree - 1, degree)
    else:
        terms = 1
    if terms > 2048:
        raise ValueError("Expansion too large. Reduce the number of terms or the exponent.")
    return terms


class ExpandOperation(MathOperation):
    name = "expand"
    category = "calculus"
    args = ["expression"]
    help = "Expand a polynomial, e.g. expand '(x+1)^3'"

    @classmethod
    def execute(cls, expression):
        expr = _parse_expression(expression)
        _expansion_size(expr)
        return str(sp.expand(expr))


class FactorOperation(MathOperation):
    name = "factor"
    category = "calculus"
    args = ["expression"]
    help = "Factor a polynomial, e.g. factor 'x^2-1'"

    @classmethod
    def execute(cls, expression):
        return str(sp.factor(_parse_expression(expression)))
