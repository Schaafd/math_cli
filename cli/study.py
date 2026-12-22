"""Local coaching for the interactive tape. Never changes or saves the result."""

from __future__ import annotations

import shlex

from cli.examples import example_for
from core.symbolic_catalog import FORMS, NEW

LEVELS = {
    "student": ("Student", "Method, worked steps and examples"),
    "grad": ("Grad Student", "A brief method and a check"),
    "phd": ("PhD", "Numerical caveats only"),
    "whiz": ("Math Whiz", "Answers without coaching"),
}
TOPICS = {
    "equations": (
        "solve",
        "inequality",
        "system",
        "roots_in",
        "polyroots",
        "factor",
        "expand",
        "simplify",
    ),
    "calculus": (
        "derivative",
        "integrate",
        "integrate_symbolic",
        "limit",
        "directional_limit",
        "derivative2",
        "nth_derivative",
        "slope_at",
        "tangent",
        "extrema",
        "arc_length",
        "taylor",
        "partial",
        "gradient",
        "hessian",
        "laplacian",
        "rk4",
    ),
    "matrices": (
        "linsolve",
        "rref",
        "least_squares",
        "null_space",
        "spectrum",
        "singular_values",
        "pseudoinverse",
        "matrix_power",
        "inverse",
        "det",
        "transpose",
        "rank",
        "trace",
        "matrix_multiply",
    ),
    "graphs": (
        "surface",
        "implicit",
        "region",
        "slope_field",
        "function_table",
        "roots_in",
        "extrema",
        "rk4",
    ),
    "vectors": ("dot", "cross", "norm", "unit_vector", "project", "vector_angle"),
    "complex": (
        "nth_roots",
        "solve",
        "polyroots",
        "spectrum",
        "complex_power",
        "complex_conjugate",
        "complex_magnitude",
        "complex_phase",
        "polar_to_rect",
    ),
    "sequences": ("summation", "product_over", "recurrence", "function_table", "taylor"),
    "probability": (
        "binomial_pmf",
        "binomial_cdf",
        "poisson_pmf",
        "poisson_cdf",
        "inv_normal",
        "normal_interval",
        "normal_pdf",
        "normal_cdf",
        "polyfit",
    ),
    "finance": ("loan_payment", "future_value"),
}
for _command, _form in FORMS.items():
    if _command in NEW:
        TOPICS[_form.topic] = (*TOPICS.get(_form.topic, ()), _command)

# Keep the original subject searches working without showing extra categories.
_RELATED = {
    "inequalities": ("inequality", "region", "implicit"),
    "multivariable": (
        "gradient",
        "partial",
        "hessian",
        "laplacian",
        "surface",
        "slope_field",
        "rk4",
    ),
}
_LAB_NAMES = frozenset(name for names in TOPICS.values() for name in names)
# The general command reference illustrates alternate calling conventions,
# including flat matrix dimensions. Lab uses the native, editable form.
_FORM_INPUT = {
    "solve": "'x^3-1=0' x",
    "inequality": "'(x-2)/(x+1) ≤ 0' x",
    "derivative": "'sin(x^2)' x",
    "integrate": "'sin(x)' 0 pi",
    "integrate_symbolic": "'x*exp(x^2)' x",
    "derivative2": "'exp(3*x)' x",
    "taylor": "'log(1+x)' x 0 6",
    "partial": "'sin(x*y)' x",
    "gradient": "'x^2*y+sin(y)' x y",
    "inverse": "[[3,1],[2,4]]",
    "det": "[[3,1],[2,4]]",
    "transpose": "[[1,2,3],[4,5,6]]",
    "rank": "[[1,2],[2,4]]",
    "trace": "[[3,1],[2,4]]",
    "matrix_multiply": "[[1,2],[3,4]] [[2,0],[0,3]]",
    "complex_conjugate": "3 4",
    "complex_magnitude": "3 4",
    "complex_phase": "3 4",
    "inv_normal": "0.975 0 1",
    "normal_interval": "-1 1 0 1",
}
_METHOD = {
    "complex_power": "Raise the magnitude to the power and multiply the angle by that power.",
    "complex_phase": "Measure the angle from the positive real axis in radians.",
    "complex_magnitude": "The magnitude is the distance from the origin on the complex plane.",
    "complex_conjugate": "Reflect across the real axis by changing the sign of the imaginary part.",
    "matrix_multiply": "Each entry is a dot product of a row of the first matrix and a column of the second.",
    "inverse": "Multiply by the original matrix to check that the product is the identity.",
    "factor": "Multiply the factors back together to recover the original expression.",
    "simplify": "Keep the original domain even if a factor cancels.",
    "solve": "Move everything to one side. Keep denominator zeros out of the solution set.",
    "inequality": "Test each interval between zeros and poles. Brackets include endpoints. Parentheses exclude them.",
    "polyroots": "Each row is [real, imaginary]. Repeated roots occupy more than one row.",
    "nth_roots": "Divide the angle by the degree, then step around the circle by 2π/n.",
    "integrate_symbolic": "Add an arbitrary constant C for the full family of antiderivatives.",
    "integrate": "Signed area below the x-axis counts as negative.",
    "derivative": "For a composition, differentiate the outside first and multiply by the inner derivative.",
    "tangent": "The line passes through (a, f(a)) and its slope is the derivative at a.",
    "region": "The shade satisfies every comparison. Dots trace a strict boundary.",
    "slope_field": "Each stroke gives the local direction of a solution through that point.",
    "surface": "Darker ink marks larger z values on this height map.",
    "hessian": "Rows and columns follow the variable order. Off-diagonal entries are mixed partials.",
    "polyfit": "Read coefficients from the highest power down to the constant.",
    "least_squares": "The fit minimizes the sum of squared residuals. The last column is the target.",
    "vector_angle": "The angle is in radians. Pipe it to to_degrees to change units.",
    "spectrum": "Each eigenvalue is a [real, imaginary] pair.",
    "null_space": "Each row is a basis vector. Multiplying A by any such column gives zero.",
}
_CAUTION = {
    "linsolve": "Nearly dependent rows or very different scales can affect numerical rank and precision.",
    "system": "Nearly dependent equations can make the solution sensitive to rounding.",
    "inverse": "Nearly dependent rows can amplify rounding errors.",
    "limit": "Numerical samples alone cannot establish a limit.",
    "roots_in": "Finite search. Check a narrower interval for clustered roots.",
    "extrema": "Numerical estimates assume a continuous function on the window.",
    "rk4": "Fixed step RK4. Double the steps and compare the endpoints.",
    "polyfit": "High powers amplify scaling errors. Center x if needed.",
    "arc_length": "Check smoothness at the endpoints.",
    "directional_limit": "A one-sided limit does not establish a two-sided limit.",
    "loan_payment": "Fixed rate with monthly compounding. Fees are excluded.",
}


def level_key(text):
    key = text.lower().replace("-", "").replace(" ", "")
    key = {"gradstudent": "grad", "mathwhiz": "whiz", "graduate": "grad"}.get(key, key)
    if key not in LEVELS:
        raise ValueError("Choose student, grad, phd or whiz")
    return key


def lab_example(name: str, info: dict | None = None) -> str | None:
    """Give the editable Lab form priority over alternate command syntax."""
    if name in _FORM_INPUT:
        return f"{name} {_FORM_INPUT[name]}"
    return example_for(name, info if info is not None else {"args": ["input"]})


def point_readout(args: list[str], level: str = "whiz", *, interactive: bool = False) -> list[str]:
    """Check a point without writing to the tape or replacing ans."""
    from core.lab_formula import label
    from core.lab_plot import inspect_point

    if not args:
        prefix = "/lab" if interactive else "math lab"
        return [
            "Check a point · region, implicit, slope_field or surface",
            f"{prefix} point region 'x²+y²≤9; y>x' 0 3",
            f"{prefix} point surface 'sin(x)*cos(y)' pi/2 0",
        ]
    if len(args) != 4:
        raise ValueError("Use lab point <plot type> '<formula>' <x> <y>")
    kind, source, x, y = args
    a, b, value = inspect_point(kind, source, x, y)
    left, right = label(a), label(b)
    if a != b and left == right:
        left, right = repr(a), repr(b)
    prefix = f"({left}, {right})  "
    if isinstance(value, tuple):
        lines = [prefix + ("Inside" if all(value) else "Outside")]
        if len(value) > 1 and level in {"student", "grad"}:
            lines.extend(
                f"Condition {i} {'holds' if ok else 'fails'}" for i, ok in enumerate(value, start=1)
            )
        return lines
    symbol = {"surface": "z", "implicit": "Δ", "slope_field": "dy/dx"}[kind]
    return [f"{prefix}{symbol} = {label(value)}"]


def overview(topic: str = "", *, interactive: bool = False) -> list[str]:
    prefix = "/lab" if interactive else "math lab"
    if not topic:
        body = [
            f"Math Lab · {len(_LAB_NAMES)} tools",
            f"Use {prefix} followed by a topic or a command.",
        ]
        body.extend(f"{name:16}  {' · '.join(names[:3])}" for name, names in TOPICS.items())
        body.append(f"Check a point · {prefix} point surface 'sin(x)*cos(y)' pi/2 0")
        body.append("In math -i use /level student, grad, phd or whiz.")
        return body
    names = TOPICS.get(topic) or _RELATED.get(topic)
    if names is None:
        raise ValueError("Choose a Math Lab topic or command")
    rows = []
    for name in names:
        example = lab_example(name)
        if example:
            rows.append(name + "  " + example.partition(" ")[2])
    return rows


def coaching(text, result, level, metadata):
    if level == "whiz" or "|" in text:
        return []
    try:
        words = shlex.split(text)
        if not words:
            return []
        name, args = words[0], words[1:]
        if name not in metadata:
            from core.lab_formula import direct

            plain = direct(text)
            if not plain:
                return []
            name, args = plain
        if level == "phd":
            return [_CAUTION[name]] if name in _CAUTION else []
        if name in {"system", "linsolve", "rref"} and args and not args[0].startswith("$"):
            from core.lab_linear import matrix, reduce_rows, system

            rows = system(args[0])[0] if name == "system" else matrix(args[0])
            reduced = reduce_rows(rows, name != "rref")
            pivots = ", ".join(str(i + 1) for i in reduced.pivots) or "none"
            summary = f"Rank {len(reduced.pivots)} · pivot columns {pivots}"
            if level == "grad":
                return [summary]
            steps = reduced.steps[:5]
            if len(reduced.steps) > 5:
                steps.append(f"{len(reduced.steps) - 5} more row operations")
            return [*steps, summary]
        if name not in _LAB_NAMES:
            return []
        help_text = _METHOD.get(name, metadata.get(name, {}).get("help"))
        checks = [_CAUTION[name]] if name in _CAUTION else []
        if name in {"solve", "inequality"} and args:
            if any(fn in args[0] for fn in ("log(", "ln(", "log10(", "log2(")):
                help_text = "Keep logarithm arguments positive. A base below 1 reverses order."
            elif "exp(" in args[0]:
                help_text = (
                    "An exponential is positive. Take logs of positive sides to compare exponents."
                )
        if name == "solve" and len(args) in (1, 2):
            from core.lab_solver import root_form

            try:
                form = root_form(*args)
            except (ArithmeticError, ValueError):
                # Non-polynomial forms use a separate real solver.
                form = None
            if form:
                checks.append(form)
        if name == "solve" and isinstance(result, list):
            checks.append(
                f"Substitute each of the {len(result)} real roots into the original equation."
            )
        if name == "inequality" and isinstance(result, str) and "∪" in result:
            checks.append(
                "The union sign ∪ joins separate pieces. A value may lie in either piece."
            )
        if name == "rk4" and isinstance(result, list) and result:
            help_text = f"After {len(result) - 1} steps the last [x, y] row is {result[-1]}."
        lines = ([help_text] if help_text else []) + checks
        return lines if level == "student" else (checks or lines)[:1]
    except (ArithmeticError, TypeError, ValueError, IndexError):
        # Hints are optional. Never turn an already completed calculation
        # into a failed command if its original input cannot be reconstructed.
        return []
