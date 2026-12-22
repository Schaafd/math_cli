"""Local coaching for the interactive tape. Never changes or saves the result."""

from __future__ import annotations

import shlex

from cli.examples import example_for

LEVELS = {
    "student": ("Student", "Method, worked steps and examples"),
    "grad": ("Grad Student", "A brief method and a check"),
    "phd": ("PhD", "Numerical caveats only"),
    "whiz": ("Math Whiz", "Answers without coaching"),
}
TOPICS = {
    "equations": ("solve", "system", "polyroots", "nth_roots", "roots_in"),
    "inequalities": ("inequality", "region", "implicit"),
    "calculus": (
        "derivative",
        "nth_derivative",
        "integrate",
        "integrate_symbolic",
        "limit",
        "directional_limit",
        "slope_at",
        "tangent",
        "arc_length",
        "extrema",
        "taylor",
    ),
    "multivariable": (
        "gradient",
        "partial",
        "hessian",
        "laplacian",
        "surface",
        "slope_field",
        "rk4",
    ),
    "matrices": (
        "rref",
        "linsolve",
        "least_squares",
        "null_space",
        "spectrum",
        "singular_values",
        "pseudoinverse",
        "matrix_power",
    ),
    "vectors": ("dot", "cross", "norm", "unit_vector", "project", "vector_angle"),
    "sequences": ("summation", "product_over", "function_table", "recurrence"),
    "probability": (
        "binomial_pmf",
        "binomial_cdf",
        "poisson_pmf",
        "poisson_cdf",
        "inv_normal",
        "normal_interval",
        "polyfit",
    ),
    "finance": ("loan_payment", "future_value"),
}
_METHOD = {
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


def overview(topic="", *, interactive=False):
    prefix = "/lab" if interactive else "math lab"
    if not topic:
        body = ["Math Lab", f"Use {prefix} followed by a topic or a command."]
        body.extend(f"{name:16}  {' · '.join(names[:3])}" for name, names in TOPICS.items())
        body.append("In math -i use /level student, grad, phd or whiz.")
        return body
    if topic not in TOPICS:
        raise ValueError("Choose a Math Lab topic or command")
    return [
        name + "  " + example_for(name, {"args": ["input"]}).partition(" ")[2]
        for name in TOPICS[topic]
    ]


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
        if name not in {v for commands in TOPICS.values() for v in commands}:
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
