"""Bounded rational equations over one variable and real sign charts."""

from __future__ import annotations

import cmath
import math
import operator
from dataclasses import dataclass
from fractions import Fraction

from core.lab_formula import Node, difference, label, relation, variable
from utils.lazy_import import LazyModule

np = LazyModule("numpy")
sp = LazyModule("sympy")
_MAX = 12
_LIMIT = "Use a polynomial or rational expression up to degree 12, or try roots_in"
_UNSTABLE = "Cannot resolve these coefficients reliably. Rescale the equation."
_COMPARE = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
    "=": operator.eq,
    "!=": operator.ne,
}


def _coefficient(z):
    n = complex(z)
    if not math.isfinite(abs(n)) or (n == 0 and z != 0):
        raise ValueError(_UNSTABLE)
    return n


def _check(p):
    if p.degree() > _MAX:
        raise ValueError(_LIMIT)
    for value in p.all_coeffs():
        for part in value.as_real_imag():
            if max(int(part.p).bit_length(), int(part.q).bit_length()) > 4096:
                raise ValueError(_UNSTABLE)
        _coefficient(value)
    return p


@dataclass(frozen=True, slots=True)
class _Ratio:
    top: object
    bottom: object
    holes: tuple = ()

    def __post_init__(self):
        _check(self.top)
        _check(self.bottom)
        if self.bottom.is_zero:
            raise ValueError("Division by zero")
        if len(self.holes) > 16:
            raise ValueError(_LIMIT)

    def invert(self):
        return _Ratio(
            self.bottom, self.top, self.holes + ((self.top,) if self.top.degree() > 0 else ())
        )


def _ratio(tree: Node, name: str):
    x = sp.Symbol(variable(name))

    def poly(value):
        return sp.Poly(value, x, domain="QQ_I")

    one = poly(1)

    def constant(z):
        return _Ratio(poly(sp.Rational(str(z.real)) + sp.I * sp.Rational(str(z.imag))), one)

    def parse(f):
        if f.op == "number":
            return constant(f.value)
        if f.op == "name":
            if f.value == name:
                return _Ratio(poly(x), one)
            if f.value in ("i", "j", "I"):
                return constant(1j)
            if f.value in ("pi", "e", "E"):
                return constant(math.pi if f.value == "pi" else math.e)
            raise ValueError(f"Unexpected symbol {f.value}. Solve for {name} or use system.")
        if f.op == "neg":
            a = parse(f.children[0])
            return _Ratio(-a.top, a.bottom, a.holes)
        if f.op == name and len(f.children) == 1:
            return parse(Node("name", value=name) * f.children[0])
        if f.op not in ("+", "-", "*", "/", "^") or len(f.children) != 2:
            if (c := _constant(f)) is not None:
                return constant(c)
            raise ValueError(_LIMIT)
        a, b = map(parse, f.children)
        if f.op == "^":
            if b.top.degree() > 0 or b.bottom.degree() > 0 or b.holes:
                raise ValueError(_LIMIT)
            power = b.top.LC() / b.bottom.LC()
            if not power.is_Integer or abs(power) > _MAX:
                raise ValueError(_LIMIT)
            n = abs(int(power))
            if n * max(a.top.degree(), a.bottom.degree(), 0) > _MAX:
                raise ValueError(_LIMIT)
            if power < 0:
                a = a.invert()
            return _Ratio(a.top**n, a.bottom**n, a.holes)
        if f.op == "/":
            b = b.invert()
        if f.op in ("+", "-"):
            top = a.top * b.bottom + (1 if f.op == "+" else -1) * b.top * a.bottom
        else:
            top = a.top * b.top
        return _Ratio(top, a.bottom * b.bottom, a.holes + b.holes)

    return parse(tree)


def ordered(values):
    return sorted(values, key=lambda z: (float(label(z.real)), z.imag, z.real))


def _near(a, b):
    return abs(a - b) <= max(abs(a), abs(b)) * 1e-14


def _distinct(values):
    roots = []
    for v in ordered(values):
        if not any(_near(v, root) for root in roots):
            roots.append(v)
    return roots


def _eval(coefficients, z):
    v = scale = 0
    for c in coefficients:
        v = v * z + c
        scale = scale * abs(z) + abs(c)
    if not math.isfinite(scale) or not math.isfinite(abs(v)):
        raise ValueError(_UNSTABLE)
    return v, scale


def _roots(p):
    if p.is_zero:
        return []
    roots = []
    # Split exact repeated factors before computing approximate roots.
    for factor, multiplicity in p.sqf_list()[1]:
        c = [_coefficient(a) for a in factor.all_coeffs()]
        if len(c) == 2:
            values = [-c[1] / c[0]]
        elif len(c) == 3:
            scale = math.ldexp(1.0, math.frexp(max(map(abs, c)))[1] - 1)
            a, b, d = [n / scale for n in c]
            # Computing b*b - 4*a*c after rounding each term can collapse
            # distinct real roots into a double root (or a conjugate pair).
            disc = cmath.sqrt(_coefficient(factor.discriminant() / sp.Rational(scale) ** 2))
            q = max((-b + disc, -b - disc), key=abs) / 2
            values = [q / a, d / q]
        else:
            values = np.roots(c).tolist()
        for v in values:
            if not math.isfinite(abs(v)):
                raise ValueError(_UNSTABLE)
            clean = complex(
                0 if abs(v.real) <= 1e-13 * abs(v) else v.real,
                0 if abs(v.imag) <= 1e-13 * abs(v) else v.imag,
            )
            if clean.imag == 0 and abs(clean.real - round(clean.real)) < 10 * math.ulp(clean.real):
                rounded = complex(round(clean.real))
                if factor.eval(int(rounded.real)) == 0:
                    clean = rounded
            residual, scale = _eval(c, clean)
            if abs(residual) <= 2e-14 * scale:
                v = clean
            residual, scale = _eval(c, v)
            if abs(residual) > 2e-10 * scale:
                raise ValueError(_UNSTABLE)
            roots.extend([v] * multiplicity)
    return ordered(roots)


def polyroots(coefficients):
    if not 2 <= len(coefficients) <= _MAX + 1 or coefficients[0] == 0:
        raise ValueError(_LIMIT)
    p = sp.Poly.from_list(
        [sp.Rational(str(n)) for n in coefficients], sp.Symbol("x"), domain="QQ_I"
    )
    return [[r.real, r.imag] for r in _roots(_check(p))]


def _complex_text(z):
    if z.imag == 0:
        return label(z.real)
    magnitude = label(abs(z.imag))
    suffix = ("" if magnitude == "1" else magnitude) + "i"
    if z.real == 0:
        return ("-" if z.imag < 0 else "") + suffix
    return label(z.real) + (" - " if z.imag < 0 else " + ") + suffix


def _constant(t):
    try:
        value = float(t.compile(())(0, 0))
        return value if math.isfinite(value) else None
    except (ValueError, ArithmeticError):
        return None


def _side(t):
    """Recognize an exponential or logarithm of a variable expression."""
    args = t.children
    if t.op == "^" and (base := _constant(args[0])) is not None:
        u, log = args[1], False
    elif t.op == "exp" and len(args) == 1:
        u, base, log = args[0], math.e, False
    elif t.op in ("log", "ln", "log2", "log10") and len(args) == 1:
        u, base, log = args[0], {"log2": 2, "log10": 10}.get(t.op, math.e), True
    elif t.op == "log" and len(args) == 2 and (base := _constant(args[1])) is not None:
        u, log = args[0], True
    else:
        return None
    if _constant(u) is not None:
        return None
    if base <= 0 or base == 1:
        raise ValueError("Choose a positive base other than 1")
    return u, base, log


def _inverse(a, b):
    """Return a sign-equivalent difference plus strict positivity constraints."""
    left, right = _side(a), _side(b)
    if not (left or right):
        return None
    u, base, log = left or right
    if left and right:
        if left[1:] != right[1:]:
            raise ValueError(_LIMIT)
        v = right[0]
        positive = [u, v] if log else []
    else:
        c = _constant(b if left else a)
        if c is None:
            raise ValueError(_LIMIT)
        if not log and c <= 0:
            # The exponential stays positive wherever its exponent exists.
            return Node("number", value=0) * u + Node("number", value=1 if left else -1), []
        target = math.pow(base, c) if log else math.log(c) / math.log(base)
        if not math.isfinite(target) or (log and not target):
            raise ValueError(_UNSTABLE)
        # Keep repeated roots if the exact forward power agrees.
        if not log and math.pow(base, round(target)) == c:
            target = float(round(target))
        v = Node("number", value=target)
        positive = [u] if log else []
    return (v - u if (base < 1) != (left is None) else u - v), positive


def solve(source, name="x"):
    tree = difference(source)
    terms, signs = relation(source)
    if any(t.op in ("abs", "sqrt") or _side(t) for t in terms):
        return inequality(source if signs else str(source) + "=0", name, solving=True)
    expr = _ratio(tree, name)
    if expr.top.is_zero:
        holes = _distinct(z for p in expr.holes for z in _roots(p))
        return "All complex numbers" + (
            " except " + ", ".join(map(_complex_text, holes)) if holes else ""
        )
    # Remove every excluded factor before numerical root finding. A computed
    # zero and a separately computed pole need not agree to the last digits.
    # Solve lists distinct roots, so one copy of each factor suffices here.
    allowed = expr.top
    if expr.holes:
        allowed = allowed.sqf_part()
        for pole in expr.holes:
            allowed = allowed.exquo(allowed.gcd(pole))
    values = _distinct(_roots(allowed))
    if not values:
        return "No solution"
    if all(z.imag == 0 for z in values):
        return [z.real for z in values]
    return "[" + ", ".join(map(_complex_text, values)) + "]"


def root_form(source: str, name: str = "x") -> str | None:
    """Read a small quadratic or linear result as fractions or radicals.

    Derive this form from the original coefficients. Never fit a fraction
    to an approximate root, and skip expressions with excluded values.
    """
    expr = _ratio(difference(source), name)
    if expr.holes or expr.top.degree() not in (1, 2):
        return None
    coefficients = expr.top.all_coeffs()
    if not all(c.is_real for c in coefficients):
        return None
    scale = math.lcm(*(int(c.q) for c in coefficients))
    terms = [int(c * scale) for c in coefficients]
    common = math.gcd(*terms) * (1 if terms[0] > 0 else -1)
    terms = [v // common for v in terms]
    if max(map(abs, terms)) > 10_000:
        return None
    if len(terms) == 2:
        return None if terms[0] == 1 else f"{name} = {Fraction(-terms[1], terms[0])}"

    a, b, c = terms
    disc = b * b - 4 * a * c
    if disc == 0:
        return None if b % (2 * a) == 0 else f"{name} = {Fraction(-b, 2 * a)}"
    factor, radicand, k = 1, abs(disc), 2
    while k * k <= radicand:
        while radicand % (k * k) == 0:
            radicand //= k * k
            factor *= k
        k += 1
    if disc > 0 and radicand == 1:
        low, high = Fraction(-b - factor, 2 * a), Fraction(-b + factor, 2 * a)
        if low.denominator == high.denominator == 1:
            return None
        return f"{name} ∈ {{{low}, {high}}}"

    common = math.gcd(b, factor, 2 * a)
    offset, multiplier, denominator = -b // common, factor // common, 2 * a // common
    if denominator == radicand == 1:
        return None
    term = "" if multiplier == 1 else str(multiplier)
    if disc < 0:
        term += "i"
    if radicand > 1:
        term += f"√{radicand}"
    body = f"{offset} ± {term}" if offset else f"±{term}"
    if denominator > 1:
        body = f"({body})/{denominator}" if offset else f"{body}/{denominator}"
    return f"{name} = {body}"


def inequality(source, name="x", *, solving=False):
    terms, signs = relation(source)
    if not signs:
        raise ValueError("Include a comparison, such as x^2 ≤ 9")
    tests, boundaries, holes = [], [], []

    def part(tree):
        expr = _ratio(tree, name)
        for p in (expr.top, expr.bottom, *expr.holes):
            if any(c.is_real is not True for c in p.all_coeffs()):
                raise ValueError("Comparisons need real values")
        zeros = [z.real for z in _roots(expr.top) if not z.imag]
        boundaries.extend(zeros)
        holes.extend(z.real for p in expr.holes for z in _roots(p) if not z.imag)
        poles = [z.real for z in _roots(expr.bottom) if not z.imag]
        leading = 1 if expr.top.LC() * expr.bottom.LC() > 0 else -1

        def polarity(x, edge):
            if expr.top.is_zero or (edge and any(_near(x, r) for r in zeros)):
                return 0
            # Start at +infinity. Crossing a real zero or pole reverses
            # the sign once per occurrence. This avoids cancellation when
            # two distinct roots enclose a very narrow interval.
            crossings = sum(r > x for r in zeros + poles)
            return -leading if crossings % 2 else leading

        return polarity

    def square(t, checks):
        if t.op == "sqrt" and len(t.children) == 1:
            checks.append(part(t.children[0]))
            return t.children[0]
        if t.op == "abs" and len(t.children) == 1:
            return t.children[0] * t.children[0]
        return None

    for a, b, sign in zip(terms[:-1], terms[1:], signs, strict=True):
        checks, other = [], None
        inverse = _inverse(a, b)
        if inverse:
            delta, positive = inverse
            for u in positive:
                tests.append((operator.gt, part(u), [], None, 0))
            tests.append((_COMPARE[sign], part(delta), [], None, 0))
            continue
        left, right = square(a, checks), square(b, checks)
        if left or right:
            delta = (left or a * a) - (right or b * b)
            if not left:
                other = part(a)
            elif not right:
                other = part(b)
        else:
            delta = a - b
        tests.append((_COMPARE[sign], part(delta), checks, other, 1 if left else -1))
    cuts = _distinct(boundaries + holes)

    def holds(x, edge=False):
        if edge and any(_near(x, h) for h in holes):
            return False
        for compare, delta, checks, other, negative in tests:
            if any(check(x, edge) < 0 for check in checks):
                return False
            value = negative if other and other(x, edge) < 0 else delta(x, edge)
            if not compare(value, 0):
                return False
        return True

    intervals = []

    def include(left, right, closed):
        if intervals and intervals[-1][1] == left and (closed or intervals[-1][3]):
            intervals[-1][1] = right
            intervals[-1][3] = closed
        else:
            intervals.append([left, right, closed, closed])

    for lo, hi in zip([None, *cuts], [*cuts, None], strict=True):
        if lo is None:
            point = hi - max(1, abs(hi)) if hi is not None else 0
        else:
            point = lo / 2 + hi / 2 if hi is not None else lo + max(1, abs(lo))
        if not math.isfinite(point) or point in (lo, hi):
            raise ValueError(_UNSTABLE)
        if holds(point):
            include(lo, hi, False)
        if hi is not None and holds(hi, True):
            include(hi, hi, True)

    if solving:
        if not intervals:
            return "No solution"
        if all(t[0] is not None and t[0] == t[1] for t in intervals):
            return [t[0] for t in intervals]

    precision = 12
    while precision < 17 and len({format(x, f".{precision}g") for x in cuts}) < len(cuts):
        precision += 1

    def mark(x):
        return label(x) if precision == 12 else format(x, f".{precision}g")

    def text(left, right, lc, rc):
        if left == right and left is not None:
            return "{" + mark(left) + "}"
        a = "-∞" if left is None else mark(left)
        b = "∞" if right is None else mark(right)
        return ("[" if lc else "(") + a + ", " + b + ("]" if rc else ")")

    return " ∪ ".join(text(*part) for part in intervals) or "∅"
