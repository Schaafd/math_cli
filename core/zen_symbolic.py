"""Shared offline symbolic operations. Only the fixed entry points below run."""

from __future__ import annotations

import re
import sys
import time
from contextlib import contextmanager
from decimal import ROUND_HALF_EVEN, Context, Decimal

import sympy as sp
from sympy.core.evalf import PrecisionExhausted

from core.symbolic_catalog import FORMS
from core.zen_formula import Formula, MathError, guard_endpoints, normalize, small_int


class _Exhausted(BaseException):
    """Interrupt library routines that recover from ordinary Exceptions."""


@contextmanager
def _work_limit(seconds=4.0):
    # Thread-local. An application profiler, if present, belongs to its owner.
    # Shape and magnitude checks happen separately, before large C operations.
    deadline = time.monotonic() + seconds
    left = 4096

    def tick(frame, event, arg):
        nonlocal left
        if event != "call":
            return
        left -= 1
        if left == 0:
            if time.monotonic() > deadline:
                raise _Exhausted
            left = 4096

    previous = sys.getprofile()
    try:
        if previous is None:
            sys.setprofile(tick)
        yield
    except _Exhausted:
        raise MathError(
            "That expression took too long. Try a smaller expression or fewer terms."
        ) from None
    finally:
        if previous is None:
            sys.setprofile(None)


def _rounded(value, places):
    """Round once in base ten, including exact halfway cases."""
    context = Context(prec=places, rounding=ROUND_HALF_EVEN)
    if value.is_Rational:
        return context.divide(Decimal(int(value.p)), Decimal(int(value.q)))
    last = None
    for extra in (18, 36, 90, 240):
        try:
            working = value.evalf(places + extra, strict=True, maxn=1400)
        except PrecisionExhausted:
            break
        if working.is_real is not True or not (working.is_Float or working.is_Rational):
            raise MathError("This expression has no finite decimal value.")
        rounded = context.create_decimal(str(working))
        if last == rounded:
            return rounded
        last = rounded
    raise MathError("More working precision is needed. Simplify the expression first.")


def _component(value, places):
    if value.is_zero():
        return "0", "0"
    if not value.is_finite():
        raise MathError("This expression has no finite decimal value.")
    exponent = value.adjusted()
    if -4 <= exponent < places:
        text = format(value, f".{places - exponent - 1}f")
        return text, text
    mantissa, _ = format(value, f".{places - 1}e").split("e")
    return f"{mantissa}e{exponent:+}", mantissa + r" \cdot 10^{" + str(exponent) + "}"


def _digits(expr, places):
    if expr.free_symbols:
        raise MathError("Give every variable a value before requesting decimal digits.")
    if expr.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise MathError("A decimal answer requires a finite value.")
    real, imaginary = (expr, sp.S.Zero) if expr.is_real else expr.as_real_imag()
    real = _rounded(real, places)
    imaginary = _rounded(imaginary, places)
    text, tex = _component(real, places)
    if not imaginary.is_zero():
        magnitude, math = _component(imaginary.copy_abs(), places)
        if real.is_zero():
            text = tex = "-" if imaginary.is_signed() else ""
        else:
            join = " - " if imaginary.is_signed() else " + "
            text, tex = text + join, tex + join
        text += magnitude + "*I"
        tex += math + " i"
    return {"answer": text, "tex": tex}


def _format(value):
    """Plain text kept portable for history, clipboard, pipes and exports."""
    if isinstance(value, sp.Piecewise):
        return "; ".join(
            _format(expr)
            + (" otherwise" if condition is sp.S.true else " for " + _format(condition))
            for expr, condition in value.args
        )
    if isinstance(value, sp.MatrixBase):
        return "[" + ", ".join(_format(row) for row in value.tolist()) + "]"
    if isinstance(value, (tuple, list)):
        return "[" + ", ".join(_format(v) for v in value) + "]"
    if value == sp.S.EmptySet:
        return "∅"
    if value == sp.S.Reals:
        return "ℝ"
    if value == sp.S.Complexes:
        return "ℂ"
    if value == sp.S.Integers:
        return "ℤ"
    if value == sp.oo:
        return "∞"
    if value == -sp.oo:
        return "−∞"
    if isinstance(value, sp.FiniteSet):
        return "{" + ", ".join(_format(v) for v in sorted(value, key=sp.default_sort_key)) + "}"
    if isinstance(value, sp.Tuple):
        return "(" + ", ".join(_format(v) for v in value) + ")"
    if isinstance(value, sp.Interval):
        return (
            ("(" if value.left_open else "[")
            + _format(value.start)
            + ", "
            + _format(value.end)
            + (")" if value.right_open else "]")
        )
    if isinstance(value, sp.Union):
        return " ∪ ".join(_format(s) for s in value.args)
    if isinstance(value, sp.Complement):
        return _set_part(value.args[0]) + " ∖ " + _set_part(value.args[1])
    if isinstance(value, sp.Intersection):
        return " ∩ ".join(_set_part(s) for s in value.args)
    if (
        isinstance(value, sp.ImageSet)
        and value.base_set == sp.S.Integers
        and len(value.lamda.variables) == 1
    ):
        k = "k"
        while k in {s.name for s in value.free_symbols}:
            k += "1"
        original = value.lamda.variables[0]
        return (
            "{" + _format(value.lamda.expr.xreplace({original: sp.Symbol(k)})) + " | " + k + " ∈ ℤ}"
        )
    return sp.sstr(value).replace("Abs(", "abs(")


def _set_part(value):
    text = _format(value)
    return f"({text})" if isinstance(value, (sp.Union, sp.Complement)) else text


def _limits(model: Formula, x, domain):
    base = domain
    for expr in model.denominators:
        if expr.has(x):
            domain = sp.Complement(domain, sp.solveset(expr, x, domain=base))
    if model.real:
        operators = {
            "log": lambda v: v > 0,
            "ln": lambda v: v > 0,
            "sqrt": lambda v: v >= 0,
            "asin": lambda v: sp.Abs(v) <= 1,
            "acos": lambda v: sp.Abs(v) <= 1,
            "atanh": lambda v: sp.Abs(v) < 1,
            "acosh": lambda v: v >= 1,
            "asec": lambda v: sp.Abs(v) >= 1,
            "acsc": lambda v: sp.Abs(v) >= 1,
        }
        for fn, expr in model.functions:
            relation = operators[fn](expr)
            if relation is sp.S.false:
                return sp.S.EmptySet
            if relation is not sp.S.true and expr.has(x):
                if expr.has(sp.sin, sp.cos, sp.tan, sp.sec, sp.csc, sp.cot):
                    raise MathError("Use a bounded interval for a periodic domain.")
                constraint = sp.solve_univariate_inequality(relation, x, relational=False)
                domain = domain.intersect(constraint)
    return domain


def _require_numeric_axis(expr, x):
    if expr.free_symbols - {x}:
        raise MathError("Use one unknown, or replace other variables with numbers first.")


def _solves(model, operation, args):
    x = model.symbol(args[1] if len(args) > 1 else "x")
    if operation == "inequality_exact":
        parts = re.split(r"(<=|>=|!=|==|<|>|=)", normalize(args[0]))
        if not 3 <= len(parts) <= 9:
            raise MathError("Use an inequality such as x^2 < 2 or -1 < 2*x <= 5.")
        values = [model.expression(side) for side in parts[::2]]
        domain = _limits(model, x, sp.S.Reals)
        rel = {
            "<": sp.Lt,
            ">": sp.Gt,
            "<=": sp.Le,
            ">=": sp.Ge,
            "=": sp.Eq,
            "==": sp.Eq,
            "!=": sp.Ne,
        }
        for op, a, b in zip(parts[1::2], values, values[1:]):
            _require_numeric_axis(a - b, x)
            if (a - b).has(sp.sin, sp.cos, sp.tan, sp.sec, sp.csc, sp.cot):
                raise MathError(
                    "Use a bounded interval for periodic inequalities. Try Shade a region."
                )
            relation = rel[op](a, b)
            interval = sp.solve_univariate_inequality(relation, x, relational=False)
            domain = domain.intersect(interval)
        return domain
    equation = model.equation(args[0])
    base = sp.S.Reals if model.real else sp.S.Complexes
    domain = _limits(model, x, base)
    if equation == 0 or domain == sp.S.EmptySet:
        return domain
    if not equation.has(x) and equation.free_symbols:
        raise MathError(f"The equation has no {x}. Choose a variable in the equation.")
    result = sp.solveset(equation, x, domain=base)
    return result if domain == base else result.intersect(domain)


def _separate(source, max_count=8):
    parts = [s.strip() for s in source.split(";")]
    if len(parts) > max_count or any(not s for s in parts):
        raise MathError(f"Enter up to {max_count} items separated by semicolons.")
    return parts


def _system(model, args):
    xs = [model.symbol(w.strip()) for w in args[1].split(",")]
    if not 1 <= len(xs) <= 6 or len(set(xs)) != len(xs):
        raise MathError("Enter up to six different unknowns, separated by commas.")
    eqs = [model.equation(e) for e in _separate(args[0])]
    if (
        any(not e.is_polynomial(*xs) for e in eqs)
        or any(d.has(*xs) for d in model.denominators)
        or any(a.has(*xs) for _, a in model.functions)
    ):
        raise MathError(
            "Use polynomial equations for a system. Clear denominators and check excluded roots."
        )
    if all(sp.Poly(e, *xs).total_degree() <= 1 for e in eqs):
        return sp.linsolve(eqs, xs), xs
    if max(len(xs), len(eqs)) > 3 or any(sp.Poly(e, *xs).total_degree() > 4 for e in eqs):
        raise MathError("Use at most three nonlinear equations of degree four or lower.")
    return sp.nonlinsolve(eqs, xs), xs


def _substitutions(model, text):
    mapping = {}
    for pair in _separate(text):
        name, op, replacement = pair.partition("=")
        variable = model.symbol(name.strip()).name
        if not op or variable in mapping:
            raise MathError("Give each name once, as in x=1/3; y=2.")
        model.expression(replacement)
        mapping[variable] = replacement.strip()
    return mapping


def _assumptions(model, text):
    assumptions = {
        "real",
        "positive",
        "negative",
        "integer",
        "nonnegative",
        "nonpositive",
        "nonzero",
    }
    shortcuts = {
        ">0": "positive",
        "<0": "negative",
        ">=0": "nonnegative",
        "<=0": "nonpositive",
        "!=0": "nonzero",
    }
    for pair in _separate(text):
        parts = re.fullmatch(r"([a-zA-Zα-ωΑ-Ω]\w*)\s*(\w+|[<>!]=?\s*0)", normalize(pair))
        if not parts:
            raise MathError("Enter an assumption such as x>0, x real or n integer.")
        name, kind = parts[1], parts[2].replace(" ", "")
        kind = shortcuts.get(kind, kind)
        if kind not in assumptions or name in model.symbols:
            raise MathError("Use one assumption per variable, such as x real; y>0.")
        model.symbol(name, **{kind: True})


def _matrix(op, model, args, notes):
    a = model.matrix(args[0])
    if op != "rref_exact" and not a.is_square:
        raise MathError("Enter a square matrix.")
    if op == "det_exact":
        return sp.factor(a.det())
    if op == "inverse_exact":
        determinant = sp.factor(a.det())
        if determinant == 0:
            raise MathError("A singular matrix has no inverse.")
        if determinant.free_symbols:
            notes.append(f"Requires {_format(determinant)} ≠ 0.")
        return a.inv().applyfunc(sp.factor)
    if op == "rref_exact":
        if a.free_symbols:
            notes.append("Row reduction assumes symbolic pivots are nonzero.")
        return a.rref()[0]
    if op == "eigen_exact":
        if a.rows > 4:
            raise MathError("Use a matrix up to 4 × 4 for exact eigenvalues.")
        values = a.eigenvals()
        return [v for v in sorted(values, key=sp.default_sort_key) for _ in range(values[v])]
    x = model.symbol(args[1])
    if x in a.free_symbols:
        raise MathError("Pick a polynomial variable different from the matrix entries.")
    return a.charpoly(x).as_expr()


def _calculus(op, model, args, notes):
    # A real differentiation/integration axis matters for |x| and sqrt(x²).
    # Other parameters stay unrestricted, as do general algebra expressions.
    x = model.symbol(args[1], real=True)
    if op == "implicit_diff":
        t = model.symbol(args[2], real=True)
        if x == t:
            raise MathError("Choose different dependent and independent variables.")
        eq = model.equation(args[0])
        if not eq.has(x):
            raise MathError(f"The equation must include {x}.")
        return sp.factor(-sp.diff(eq, t) / sp.diff(eq, x))
    expr = model.expression(args[0])
    if op == "diff_exact":
        n = small_int(args[2], 1, 20, "Order") if len(args) > 2 else 1
        if expr.has(sp.Abs, sp.sign, sp.floor, sp.ceiling):
            notes.append(
                "This formula applies on smooth intervals. Check corners and jumps separately."
            )
        return sp.diff(expr, x, n)
    if op == "integrate_symbolic":
        integral = sp.integrate(expr, x)
        # On real intervals a primitive of 1/x is log(abs(x)). Keep
        # the real branch on either side of each pole of a rational input.
        if expr.is_rational_function(x) and not expr.has(sp.I) and not expr.free_symbols - {x}:
            integral = integral.replace(
                lambda item: (
                    item.func == sp.log and item.args[0].has(x) and not item.args[0].has(sp.I)
                ),
                lambda item: sp.log(sp.Abs(item.args[0])),
            )
        return integral
    if op == "limit_exact":
        point = model.bound(args[2])
        if point.has(x):
            raise MathError("The limit point must be fixed.")
        guard_endpoints(expr, x, point)
        if point in (sp.oo, -sp.oo):
            return sp.limit(expr, x, point)
        left = sp.limit(expr, x, point, dir="-")
        right = sp.limit(expr, x, point, dir="+")
        if left != right and sp.simplify(left - right) != 0:
            raise MathError(f"No two-sided limit. Left {_format(left)}, right {_format(right)}.")
        return left
    if op == "series_exact":
        center = model.expression(args[2])
        if center.has(x):
            raise MathError("Choose a fixed center for the series.")
        guard_endpoints(expr, x, center)
        order = small_int(args[3], 1, 30, "Order")
        # SymPy defaults to a right-hand expansion. Keep removable holes such
        # as sin(x)/x, but do not call a one-sided expansion a power series.
        right = sp.series(expr, x, center, order, dir="+")
        left = sp.series(expr, x, center, order, dir="-")
        if left != right and sp.simplify(left.removeO() - right.removeO()) != 0:
            raise MathError("No single expansion fits both sides. Try a different center.")
        return right
    lo, hi = model.bound(args[2]), model.bound(args[3])
    if lo.has(x) or hi.has(x):
        raise MathError("Use endpoints independent of the variable.")
    guard_endpoints(expr, x, lo, hi, product=op == "product_exact")
    if op in {"sum_exact", "product_exact"}:
        for end in (lo, hi):
            if end.is_Integer and abs(end) > 100000:
                raise MathError("Use smaller endpoints or a symbolic bound.")
            if end not in (sp.oo, -sp.oo) and end.is_integer is False:
                raise MathError("Use integer or symbolic bounds for this sequence.")
        if lo == sp.oo or hi == -sp.oo or (hi - lo).is_negative:
            raise MathError("Start at or below the final index.")
        if not lo.free_symbols and not hi.free_symbols:
            indices = sp.Interval(lo, hi).intersect(sp.S.Integers)
            for denominator in model.denominators:
                if denominator.free_symbols == {x}:
                    invalid = sp.solveset(denominator, x, domain=sp.S.Integers).intersect(indices)
                    if invalid.is_empty is not True:
                        raise MathError("Check the bounds. A term may divide by zero.")
        if (
            expr.has(sp.factorial, sp.gamma, sp.binomial)
            or any(node.exp.has(x) for node in expr.atoms(sp.Pow))
        ) and any(n.is_Integer and abs(n) > 1000 for n in (lo, hi)):
            raise MathError("Use smaller endpoints or a symbolic bound for fast-growing terms.")
        if lo.is_Integer and hi.is_Integer and abs(hi - lo) > 10000:
            raise MathError("Use a symbolic upper bound for more than 10,000 terms.")
        if op == "product_exact" and lo.is_Integer and hi.is_Integer and abs(hi - lo) > 1000:
            raise MathError("Use a symbolic upper bound for more than 1,000 factors.")
        return (sp.summation if op == "sum_exact" else sp.product)(expr, (x, lo, hi))
    return sp.integrate(expr, (x, lo, hi))


def _transform(op, model, args):
    if op == "assume":
        _assumptions(model, args[1])
    if op in ("collect", "complete_square", "apart", "polydiv", "poly_gcd"):
        x = model.symbol(args[-1])
    expr = model.expression(args[0])
    if op == "precision":
        places = small_int(args[1], 1, 250, "Precision") if len(args) > 1 else 50
        return _digits(expr, places)
    if op == "substitute":
        mapping = _substitutions(model, args[1])
        # Rebuild through the guarded constructors. Substituting directly on
        # the simplified tree loses cancelled denominators and skips the
        # power and factorial checks when a symbol becomes a number.
        source = model.substituted_source(args[0], mapping)
        model.denominators.clear()
        model.functions.clear()
        try:
            return sp.simplify(model.expression(source))
        except MathError as exc:
            if "Division by zero" in str(exc):
                raise MathError("That substitution makes an original denominator zero.") from None
            raise
    if op == "collect":
        return sp.collect(sp.expand(expr), x)
    if op == "apart":
        return sp.apart(expr, x)
    if op == "complete_square":
        if not expr.is_polynomial(x):
            raise MathError("Use a quadratic expression.")
        poly = sp.Poly(expr, x)
        if poly.degree() != 2:
            raise MathError("Use an expression of degree two in the chosen variable.")
        a, b, c = poly.all_coeffs()
        return a * (x + b / (2 * a)) ** 2 + sp.factor(c - b**2 / (4 * a))
    if op in ("polydiv", "poly_gcd"):
        other = model.expression(args[1])
        if not (expr.is_polynomial(x) and other.is_polynomial(x)):
            raise MathError("Enter two polynomials in the chosen variable.")
        if op == "poly_gcd":
            return sp.gcd(expr, other, x)
        if other == 0:
            raise MathError("The divisor must be nonzero.")
        return sp.div(expr, other, x)
    if op == "factor_complex":
        return sp.factor(expr, extension=sp.I)
    if op == "expand_trig":
        for atom in expr.atoms(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc):
            if abs(atom.args[0].as_coeff_Mul()[0]) > 30 or len(sp.Add.make_args(atom.args[0])) > 6:
                raise MathError("Use a smaller multiple or fewer angle terms.")
        return sp.expand_trig(expr)
    if op in ("exact", "simplify", "assume"):
        return sp.simplify(expr)
    return {
        "expand": sp.expand,
        "factor": sp.factor,
        "cancel": sp.cancel,
        "together": sp.together,
        "trigsimp": sp.trigsimp,
        "complex_expand": sp.expand_complex,
        "rationalize": lambda val: sp.radsimp(val, symbolic=False),
    }[op](expr)


def _paired_roots_tex(roots):
    """Use ± only for two verified roots differing by one opposite term.

    Keep both roots in the plain answer. This short form lets the native
    calculator and its printed page show the quadratic formula at full size.
    """
    if not isinstance(roots, sp.FiniteSet) or len(roots) != 2:
        return None
    if not all(r.is_Add and len(r.args) == 2 and r.count_ops() <= 24 for r in roots):
        return None
    (first, p), (second, q) = [sp.fraction(sp.together(root)) for root in roots]
    if p != q or p == 1 or not first.is_Add or not second.is_Add:
        return None
    common = set(first.args).intersection(second.args)
    if len(common) != 1 or len(first.args) != 2 or len(second.args) != 2:
        return None
    base = common.pop()
    term = first - base
    if second - base != -term or term == 0:
        return None
    if term.could_extract_minus_sign():
        term = -term
    if term.is_Add:
        return None
    numerator = sp.latex(base) + r" \pm " + sp.latex(term, order="none")
    return r"\left\{\frac{" + numerator + "}{" + sp.latex(p) + r"}\right\}"


def _finish(op, result, notes, axes):
    if op == "precision":
        return result
    if result is None:
        raise MathError("No closed form found. Try a numerical calculation.")
    parts = list(result) if isinstance(result, (tuple, list, sp.MatrixBase)) else [result]
    if any(
        v.has(
            sp.ConditionSet,
            sp.Integral,
            sp.Derivative,
            sp.Sum,
            sp.Product,
            sp.Limit,
            sp.AccumBounds,
        )
        for v in parts
    ):
        raise MathError("No closed form found. Try a numerical calculation or simplify first.")
    if any(v.has(sp.nan, sp.zoo) for v in parts):
        raise MathError(
            "The expression is undefined. Check for zero denominators or a divergent integral."
        )
    if any(v in (sp.oo, -sp.oo) for v in parts) and op not in {"limit_exact"}:
        raise MathError("The result diverges. Check the bounds or singularities.")
    if any(
        max(abs(int(n.p)).bit_length(), int(n.q).bit_length()) > 13600
        for part in parts
        for n in part.atoms(sp.Rational)
    ):
        raise MathError("The result is too large. Use fewer terms or smaller powers.")
    if sum(1 for part in parts for _ in sp.preorder_traversal(part)) > 6000:
        raise MathError("The result is too large to display. Try a smaller expression.")
    if op == "polydiv":
        q, r = result
        text = f"Quotient = {_format(q)}, remainder = {_format(r)}"
        tex = "Q = " + sp.latex(q) + r",\quad R = " + sp.latex(r)
    elif op == "solve_system":
        lhs = "(" + ", ".join(map(str, axes)) + ")"
        text = f"{lhs} ∈ {_format(result)}"
        tex = sp.latex(sp.Tuple(*axes)) + r" \in " + sp.latex(result)
    else:
        text = _format(result)
        paired = _paired_roots_tex(result) if op in {"solve_exact", "solve_real"} else None
        tex = paired or sp.latex(result)
    if len(text.encode()) > 16384 or len(tex.encode()) > 32768:
        raise MathError("The result is too long to display. Try a smaller expression.")
    answer = {"answer": text, "tex": tex}
    if notes:
        answer["note"] = " ".join(notes)
    if (
        isinstance(result, sp.Expr)
        and not result.free_symbols
        and result.is_number
        and result.is_finite
        and not result.is_Integer
    ):
        try:
            approximation = _digits(result, 24)["answer"]
            if result.is_Rational and Decimal(approximation).as_integer_ratio() == (
                result.p,
                result.q,
            ):
                # Trim padding on proven equal decimal equivalents only.
                # Explicit precision requests retain every significant digit.
                mantissa, e, exponent = approximation.partition("e")
                if "." in mantissa:
                    mantissa = mantissa.rstrip("0").rstrip(".")
                answer["decimal"] = mantissa + e + exponent
            elif approximation != text:
                answer["approximation"] = approximation
        except (ValueError, ArithmeticError, NotImplementedError):
            pass
    return answer


def _calculate(op: str, args: list[str]) -> dict[str, str]:
    if op == "integrate_symbolic":
        if len(args) != 2:
            raise MathError("Enter an expression and its variable.")
        if all(
            re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", a)
            for a in args
        ):
            args = [f"({args[0]})*x^({args[1]})", "x"]
    else:
        form = FORMS[op]
        if not len(form.fields) - form.optional <= len(args) <= len(form.fields):
            raise MathError("Use " + op + " " + " ".join(form.fields) + ".")
    model = Formula(real=op in {"solve_real", "inequality_exact", "complex_expand"})
    notes, axes = [], []
    if op in {"solve_exact", "solve_real", "inequality_exact"}:
        result = _solves(model, op, args)
        if op != "inequality_exact" and len(model.symbols) > 1:
            notes.append("Parameters are generic. Check values that cancel a leading coefficient.")
    elif op == "solve_system":
        result, axes = _system(model, args)
        if len(model.symbols) > len(axes):
            notes.append("These solutions assume generic parameter values.")
    elif op == "integrate_symbolic" or FORMS[op].topic in {"calculus", "sequences"}:
        result = _calculus(op, model, args, notes)
        if op == "integrate_symbolic":
            notes.append("Add an arbitrary constant for the family of antiderivatives.")
    elif FORMS[op].topic == "matrices":
        result = _matrix(op, model, args, notes)
    else:
        result = _transform(op, model, args)
        if op == "complex_expand":
            notes.append("Variables are real. Use i for the imaginary unit.")
        if op == "assume":
            notes.append(
                f"Assumptions for this step only: {args[1]}. "
                "The next symbolic step uses the original expression."
            )
    if model.denominators:
        notes.append(
            "Original domain requires "
            + ", ".join(_format(d) + " ≠ 0" for d in model.denominators)
            + "."
        )
    output = _finish(op, result, notes, axes)
    # A shorter equivalent expression may silently extend its domain. For
    # example, (x²-1)/(x-1) becomes x+1 but still has a hole at x=1. Carry
    # the checked, unsimplified operand into the next live symbolic operation.
    # Never replace an operation that changes the value (e.g. a derivative).
    if op in {
        "exact",
        "simplify",
        "substitute",
        "expand",
        "factor",
        "factor_complex",
        "collect",
        "complete_square",
        "cancel",
        "together",
        "apart",
        "rationalize",
        "trigsimp",
        "expand_trig",
    } and (model.denominators or any(arg.free_symbols for _, arg in model.functions)):
        output["operand"] = model.replacement_source or args[0]
    if op == "assume":
        output["operand"] = args[0]
    return output


def calculate(op: str, args: list[str]) -> dict[str, str]:
    """One command. No Python source, configuration, paths or callbacks."""
    if not isinstance(op, str) or op not in FORMS and op != "integrate_symbolic":
        raise MathError("Choose a symbolic operation from Math Lab.")
    if not isinstance(args, (list, tuple)) or not all(isinstance(a, str) for a in args):
        raise MathError("Use text fields for this formula.")
    if len(args) > 4 or sum(len(a.encode()) for a in args) > 4096:
        raise MathError("Expression too large. Shorten the input.")
    try:
        with _work_limit():
            return _calculate(op, [a.strip() for a in args])
    except MathError:
        raise
    except (
        NotImplementedError,
        RecursionError,
        MemoryError,
        ArithmeticError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        sp.PolynomialError,
    ) as exc:
        raise MathError(
            "Could not resolve that expression. Check its domain or try a simpler form."
        ) from exc
