"""Math Lab uses the same command contract on the phone, Mac and terminal."""

from __future__ import annotations

import math

from core.base_operations import MathOperation
from core.lab_calculus import calculus
from core.lab_formula import integer, number
from core.lab_linear import linear, vector, vectors
from core.lab_plot import plot
from core.lab_solver import inequality, ordered, polyroots, solve
from utils.lazy_import import LazyModule

REQUIRED_DEPENDENCIES = ("numpy", "scipy", "sympy")
np = LazyModule("numpy")
stats = LazyModule("scipy.stats")


def _solve(name, *args):
    if name == "solve":
        return solve(*args)
    if name == "inequality":
        return inequality(*args)
    if name == "polyroots":
        return polyroots(vector(args[0]))
    re, im, n = number(args[0]), number(args[1]), integer(args[2], 1, 64)
    scale = max(abs(re), abs(im))
    if not scale or n == 1:
        return [[re, im]]
    radius = scale ** (1 / n) * math.hypot(re / scale, im / scale) ** (1 / n)
    phase = math.atan2(im, re)

    def clean(v):
        return 0.0 if abs(v) < 1e-14 else radius * v

    angles = ((phase + 2 * math.pi * j) / n for j in range(n))
    roots = ordered(complex(clean(math.cos(a)), clean(math.sin(a))) for a in angles)
    return [[z.real, z.imag] for z in roots]


def _distributions(name, *args):
    if name in ("loan_payment", "future_value"):
        n = integer(args[-1], 1, 12000)
        rate, start = number(args[-2]) / 1200, number(args[0])
        if rate < 0 or start < 0:
            raise ValueError("Use nonnegative principal and annual percentage")
        growth = n * math.log1p(rate)
        if name == "loan_payment":
            return start * rate / -math.expm1(-growth) if rate else start / n
        deposits = math.expm1(growth) / rate if rate else n
        return start * math.exp(growth) + number(args[1]) * deposits
    if name in ("inv_normal", "normal_interval"):
        i = 1 if name == "inv_normal" else 2
        mu = number(args[i]) if len(args) > i else 0
        sigma = number(args[i + 1]) if len(args) > i + 1 else 1
        if sigma <= 0:
            raise ValueError("Standard deviation must be positive")
        if i == 1:
            p = number(args[0])
            if not 0 < p < 1:
                raise ValueError("Enter a probability strictly between 0 and 1")
            return float(stats.norm.ppf(p, mu, sigma))
        a, b = map(number, args[:2])
        if a > b:
            raise ValueError("Put the lower bound first")
        if a > mu:
            return float(stats.norm.sf(a, mu, sigma) - stats.norm.sf(b, mu, sigma))
        return float(stats.norm.cdf(b, mu, sigma) - stats.norm.cdf(a, mu, sigma))
    k = integer(args[0], 0, 10_000)
    if name.startswith("binomial"):
        n, p = integer(args[1], 0, 10_000), number(args[2])
        if not 0 <= p <= 1:
            raise ValueError("Use a probability between 0 and 1")
        distribution = stats.binom(n, p)
    else:
        rate = number(args[1])
        if rate < 0:
            raise ValueError("The Poisson rate cannot be negative")
        distribution = stats.poisson(rate)
    return float(distribution.pmf(k) if name.endswith("pmf") else distribution.cdf(k))


def _validated(result):
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        return [_validated(v) for v in result]
    return number(result)


def _operation(name, category, arguments, description, handler):
    """Create a normal MathOperation subclass for each row of the catalog."""
    fields = arguments.split()
    minimum = sum(not field.startswith("?") for field in fields)

    def execute(*args):
        if not minimum <= len(args) <= len(fields):
            raise ValueError(f"Use {name} {arguments}")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                return _validated(handler(name, *args))
        except (ArithmeticError, TypeError, RecursionError, np.linalg.LinAlgError) as exc:
            raise ValueError(f"Check the inputs and numerical range for {name}") from exc

    title = "".join(s.title() for s in name.split("_")) + "Operation"
    return type(
        title,
        (MathOperation,),
        {
            "__module__": __name__,
            "name": name,
            "help": description,
            "category": category,
            "args": fields,
            "execute": staticmethod(execute),
        },
    )


# Names, input order and help are exported to the offline Field Guide.
_CATALOG = [
    (
        "surface",
        "calculus",
        "expression from to",
        "Plot z = f(x,y) over a square window. Brighter cells indicate greater height.",
        plot,
    ),
    (
        "implicit",
        "calculus",
        "expression from to",
        "Trace an implicit relation in x and y, such as a circle or a hyperbola.",
        plot,
    ),
    (
        "region",
        "calculus",
        "expression from to",
        "Shade the intersection of up to four inequalities in x and y, separated by semicolons.",
        plot,
    ),
    (
        "slope_field",
        "calculus",
        "expression from to",
        "Draw a direction field for the differential equation dy/dx = f(x,y).",
        plot,
    ),
    (
        "solve",
        "calculus",
        "equation ?variable",
        "Find distinct real and complex solutions of a polynomial or rational equation through degree 12. Defaults to x.",
        _solve,
    ),
    (
        "inequality",
        "calculus",
        "comparison ?variable",
        "Solve real polynomial, rational and chained inequalities. Parentheses exclude an endpoint, brackets include it.",
        _solve,
    ),
    (
        "polyroots",
        "matrix",
        "coefficients",
        "Find all polynomial roots with multiplicity from descending coefficients. Rows are [real, imaginary].",
        _solve,
    ),
    (
        "nth_roots",
        "complex",
        "real imaginary degree",
        "All distinct nth roots of a complex number, as [real, imaginary] rows.",
        _solve,
    ),
    (
        "system",
        "calculus",
        "equations",
        "Solve up to 16 linear equations separated by semicolons. Variables are listed alphabetically.",
        linear,
    ),
    (
        "rref",
        "matrix",
        "matrix",
        "Reduce a rectangular matrix to reduced row echelon form.",
        linear,
    ),
    (
        "linsolve",
        "matrix",
        "augmented",
        "Solve Ax = b. Put the constants b in the final column of the augmented matrix.",
        linear,
    ),
    (
        "least_squares",
        "matrix",
        "augmented",
        "Minimize the residual of Ax = b with the constants in the last column. Returns the minimum-norm fit.",
        linear,
    ),
    (
        "null_space",
        "matrix",
        "matrix",
        "Find a basis for the kernel Ax = 0, one basis vector per row.",
        linear,
    ),
    (
        "pseudoinverse",
        "matrix",
        "matrix",
        "Compute the Moore–Penrose pseudoinverse, including rectangular or singular matrices.",
        linear,
    ),
    (
        "singular_values",
        "matrix",
        "matrix",
        "List the singular values from largest to smallest.",
        linear,
    ),
    (
        "matrix_power",
        "matrix",
        "matrix power",
        "Raise a square matrix to an integer power. Negative powers require an inverse.",
        linear,
    ),
    (
        "spectrum",
        "matrix",
        "matrix",
        "Find real and complex eigenvalues of a real matrix, in [real, imaginary] rows.",
        linear,
    ),
    ("dot", "matrix", "u v", "Scalar dot product of two equal-length vectors.", vectors),
    (
        "cross",
        "matrix",
        "u v",
        "Right-handed cross product of two three-dimensional vectors.",
        vectors,
    ),
    ("norm", "matrix", "vector", "Euclidean length of a vector.", vectors),
    ("unit_vector", "matrix", "vector", "Normalize a nonzero vector to length one.", vectors),
    ("project", "matrix", "u v", "Orthogonal projection of vector u onto vector v.", vectors),
    ("vector_angle", "matrix", "u v", "Angle between two nonzero vectors in radians.", vectors),
    (
        "polyfit",
        "statistics",
        "x y degree",
        "Least-squares polynomial regression. Returns coefficients in descending powers.",
        linear,
    ),
    (
        "nth_derivative",
        "calculus",
        "expression variable order",
        "Differentiate an elementary function up to 12 times.",
        calculus,
    ),
    (
        "hessian",
        "calculus",
        "expression x y ?z",
        "Matrix of all second partial derivatives in the given order of two or three variables.",
        calculus,
    ),
    (
        "slope_at",
        "calculus",
        "expression x",
        "Evaluate the derivative of a function of x at a point.",
        calculus,
    ),
    (
        "tangent",
        "calculus",
        "expression x",
        "Find the tangent line as a graphable expression in x.",
        calculus,
    ),
    (
        "arc_length",
        "calculus",
        "expression from to",
        "Estimate arc length for a smooth function of x over an interval.",
        calculus,
    ),
    (
        "roots_in",
        "calculus",
        "equation from to",
        "Search an interval for isolated real zeros or intersections. Numerical searches can miss narrow or fast oscillations.",
        calculus,
    ),
    (
        "extrema",
        "calculus",
        "expression from to",
        "Estimate the global minimum and maximum of a continuous function on a closed interval, as two [x, y] rows.",
        calculus,
    ),
    (
        "directional_limit",
        "calculus",
        "expression variable point side",
        "Estimate a finite one-sided limit. Choose left or right.",
        calculus,
    ),
    (
        "summation",
        "calculus",
        "expression variable start end",
        "Sum a finite series over inclusive integer bounds, up to 10,000 terms.",
        calculus,
    ),
    (
        "product_over",
        "calculus",
        "expression variable start end",
        "Multiply a sequence over inclusive integer bounds, up to 10,000 terms.",
        calculus,
    ),
    (
        "function_table",
        "calculus",
        "expression from to steps",
        "Tabulate [x, f(x)] in 1 to 255 equal steps. Both endpoints are included.",
        calculus,
    ),
    (
        "recurrence",
        "calculus",
        "expression initial steps",
        "Iterate y using n and y. Start with n = 0 and include the initial value.",
        calculus,
    ),
    (
        "rk4",
        "calculus",
        "expression x0 y0 end steps",
        "Approximate dy/dx = f(x,y) by fourth-order Runge–Kutta in up to 255 steps. Returns [x, y] rows.",
        calculus,
    ),
    (
        "binomial_pmf",
        "statistics",
        "k trials probability",
        "Probability of exactly k successes in independent trials.",
        _distributions,
    ),
    (
        "binomial_cdf",
        "statistics",
        "k trials probability",
        "Probability of at most k successes in independent trials.",
        _distributions,
    ),
    (
        "poisson_pmf",
        "statistics",
        "k rate",
        "Probability of exactly k events at a given mean rate.",
        _distributions,
    ),
    (
        "poisson_cdf",
        "statistics",
        "k rate",
        "Probability of at most k events at a given mean rate.",
        _distributions,
    ),
    (
        "inv_normal",
        "statistics",
        "probability ?mean ?std",
        "Normal quantile for a left-tail probability. Defaults to mean 0 and standard deviation 1.",
        _distributions,
    ),
    (
        "normal_interval",
        "statistics",
        "from to ?mean ?std",
        "Normal probability between two bounds. Defaults to the standard normal distribution.",
        _distributions,
    ),
    (
        "loan_payment",
        "statistics",
        "principal annual_percent months",
        "Level monthly payment for a fixed annual percentage, compounded monthly, excluding fees.",
        _distributions,
    ),
    (
        "future_value",
        "statistics",
        "principal monthly_deposit annual_percent months",
        "Future balance with monthly compounding and end-of-month deposits. Use the annual rate as a percentage.",
        _distributions,
    ),
]
for _row in _CATALOG:
    _cls = _operation(*_row)
    globals()[_cls.__name__] = _cls
del _cls
