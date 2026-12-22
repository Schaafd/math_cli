"""Local calculus, real roots, sampled sequences and ODEs for the terminal."""

from __future__ import annotations

import math

from core.lab_formula import difference, field, integer, normalize, number, point, read, variable
from utils.lazy_import import LazyModule

sp = LazyModule("sympy")
optimize = LazyModule("scipy.optimize")
integrate = LazyModule("scipy.integrate")


def _expression(source, axes):
    from plugins.calculus_plugin import _parse_expression

    # Keep the standard calculator grammar. Resolve real symbols explicitly
    # for derivatives of absolute value and inverse functions.
    tree = read(source)
    stack = [tree]
    size = 0
    while stack:
        item = stack.pop()
        size += 1
        if (
            item.op == "^"
            and item.children[1].op == "number"
            and abs(item.children[1].value) > 1024
        ):
            raise ValueError("Use smaller powers in a symbolic derivative")
        if size > 96:
            raise ValueError("Use fewer terms in the symbolic expression")
        stack.extend(item.children)
    result = _parse_expression(normalize(source), axes)
    symbols = [sp.Symbol(v, real=True) for v in axes]
    return result.xreplace({sp.Symbol(v): s for v, s in zip(axes, symbols, strict=True)}), symbols


def _diff(expr, axis, n=1):
    for _ in range(n):
        expr = sp.diff(expr, axis)
        if sp.count_ops(expr) > 640:
            raise ValueError("The symbolic result is too large")
    return expr


def _zeroes(fn, lo, hi):
    width = number(hi - lo)
    if width <= 0 or not width / 2048:
        raise ValueError("Use increasing finite bounds")
    xs = [lo + width * (i / 2048) for i in range(2048)] + [hi]
    ys = [fn(x) for x in xs]
    if not any(map(math.isfinite, ys)):
        raise ValueError("No real values in this interval")
    roots = []

    def include(x, scale):
        v = fn(x)
        if not math.isfinite(v) or abs(v) > scale * 1e-9:
            return
        for i, old in enumerate(roots):
            if abs(old - x) <= max(math.ulp(x) * 32, width * 1e-11):
                if abs(v) < abs(fn(old)):
                    roots[i] = x
                return
        if len(roots) >= 256:
            raise ValueError("Too many zeros. Use a smaller window.")
        roots.append(x)

    for i, (x, y) in enumerate(zip(xs, ys, strict=True)):
        if not math.isfinite(y):
            continue
        if y == 0:
            if i and ys[i - 1] == 0 and fn((x + xs[i - 1]) / 2) == 0:
                raise ValueError("The zeros are not isolated")
            include(x, 0)
            continue
        if i in (0, len(xs) - 1):
            neighbor = ys[1 if i == 0 else -2]
            if math.isfinite(neighbor):
                include(x, abs(neighbor) * 1e-3)
        if not i or not math.isfinite(ys[i - 1]):
            continue
        if ys[i - 1] and (y > 0) != (ys[i - 1] > 0):
            try:
                zero = optimize.brentq(fn, xs[i - 1], x, xtol=1e-300, maxiter=100)
            except (ValueError, RuntimeError):
                # Non-finite samples at a pole do not define a root.
                continue
            include(zero, min(abs(ys[i - 1]), abs(y)))
        elif (
            i < len(xs) - 1
            and math.isfinite(ys[i + 1])
            and (ys[i + 1] > 0) == (y > 0)
            and abs(y) < abs(ys[i - 1])
            and abs(y) <= abs(ys[i + 1])
        ):
            a, b = xs[i - 1], xs[i + 1]
            for _ in range(88):
                u, v = a + (b - a) / 3, b - (b - a) / 3
                if u == v:
                    break
                if abs(fn(u)) < abs(fn(v)):
                    b = v
                else:
                    a = u
            include(a / 2 + b / 2, max(abs(ys[i - 1]), abs(ys[i + 1])) * 1e-3)
    return sorted(roots)


def _stationary_points(source, lo, hi):
    # Use the derivative where available. A corner or a function without
    # a symbolic rule can still be found by sampling the original curve.
    try:
        expr, (x,) = _expression(source, ["x"])
        derivative = _diff(expr, x)
        if not derivative.free_symbols:
            return []
        slope = field(str(derivative).replace("Abs(", "abs("))
    except (ArithmeticError, ValueError, TypeError, NotImplementedError):
        return []
    return _zeroes(slope, lo, hi)


def _extrema(source, lo, hi):
    fn = field(source)
    width = number(hi - lo)
    if width <= 0:
        raise ValueError("Use increasing finite bounds")
    h = width / 1024
    points = [lo + i * h for i in range(1024)] + [hi]
    values = [number(fn(x)) for x in points]
    scale = max(map(abs, values))
    candidates = [(lo, values[0]), (hi, values[-1])]
    candidates.extend((x, number(fn(x))) for x in _stationary_points(source, lo, hi))
    result = []
    for direction in (1, -1):
        x, y = min(candidates, key=lambda p: (direction * p[1], p[0]))
        i = min(range(len(values)), key=lambda i: direction * values[i])
        if direction * values[i] < direction * y:
            x, y = points[i], values[i]
            low, high = points[i - 1], points[i + 1]
            for _ in range(96):
                u, v = low + (high - low) / 3, high - (high - low) / 3
                if u == v:
                    break
                if direction * number(fn(u)) < direction * number(fn(v)):
                    high = v
                else:
                    low = u
            u = (low + high) / 2
            if direction * number(fn(u)) < direction * y:
                x, y = u, fn(u)
        if abs(y) > 1e8 * scale:
            raise ValueError("The interval may contain a pole")
        result.append([x, y])
    return result


def _sequence(name, source, *args):
    steps = integer(args[-1], 1, 255)
    if name == "recurrence":
        fn = field(source, ("n", "y"))
        values = [point(args[0])]
        for n in range(steps):
            values.append(number(fn(n, values[-1])))
        return values
    start, end = point(args[0]), point(args[-2])
    h = number((end - start) / steps)
    if not h:
        raise ValueError("Use two different endpoints")
    xs = [start + n * h for n in range(steps)] + [end]
    if name == "function_table":
        fn = field(source)
        return [[x, number(fn(x))] for x in xs]
    fn = field(source, ("x", "y"))
    y = point(args[1])
    rows = [[start, y]]
    for i, x in enumerate(xs[:-1]):
        k1 = fn(x, y)
        k2 = fn(x + h / 2, y + h * k1 / 2)
        k3 = fn(x + h / 2, y + h * k2 / 2)
        k4 = fn(x + h, y + h * k3)
        y = number(y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6)
        rows.append([xs[i + 1], y])
    return rows


def calculus(name, source, *args):
    if name == "roots_in":
        return (
            _zeroes(field(difference(source)), point(args[0]), point(args[1]))
            or "No roots detected"
        )
    if name == "extrema":
        return _extrema(source, point(args[0]), point(args[1]))
    if name in ("recurrence", "rk4", "function_table"):
        return _sequence(name, source, *args)
    if name in ("summation", "product_over"):
        fn = field(source, (variable(args[0]),))
        start = integer(args[1], -(10**9), 10**9)
        end = integer(args[2], start, start + 9999)
        values = (number(fn(k)) for k in range(start, end + 1))
        return math.fsum(values) if name == "summation" else math.prod(values)
    if name == "hessian":
        axes = [variable(v) for v in args]
        if len(set(axes)) != len(axes):
            raise ValueError("Use distinct axes")
        expr, symbols = _expression(source, axes)
        return str([[str(_diff(_diff(expr, x), y)) for y in symbols] for x in symbols]).replace(
            "'", ""
        )
    if name in ("nth_derivative", "directional_limit"):
        expr, (x,) = _expression(source, [variable(args[0])])
        if name == "nth_derivative":
            return str(_diff(expr, x, integer(args[1], 1, 12)))
        side = {"left": "-", "right": "+", "-": "-", "+": "+"}.get(args[2])
        if not side:
            raise ValueError("Choose left or right")
        from plugins.calculus_plugin import _exact_point

        value = sp.limit(expr, x, _exact_point(args[1]), dir=side)
        if (
            value.is_real is not True
            or value.is_finite is not True
            or value.has(sp.AccumBounds, sp.Limit)
        ):
            raise ValueError("No stable finite limit was found")
        return float(value)
    expr, (x,) = _expression(source, ["x"])
    if expr.free_symbols - {x}:
        raise ValueError("Use a function of x")
    start = point(args[0])
    fn = field(source)
    derivative = _diff(expr, x)
    if name == "arc_length":
        # Reflecting a continuous curve across the axis preserves its length.
        slope_expr = _diff(expr.args[0], x) if expr.func == sp.Abs else derivative
        slope = field(str(slope_expr).replace("Abs(", "abs("))

        def length(t):
            number(fn(t))
            return math.hypot(1, number(slope(t)))

        result = integrate.quad(length, *sorted([start, point(args[1])]), full_output=1)
        if len(result) > 3:
            raise ValueError("Arc length did not converge")
        return result[0]
    y = number(fn(start))
    if derivative.has(sp.sign) and any(
        s.args[0].subs(x, start).is_zero for s in derivative.atoms(sp.sign)
    ):
        raise ValueError("No derivative at this point")
    slope = number(float(derivative.subs(x, start)))
    if name == "slope_at":
        return slope
    intercept = number(y - start * slope)
    return (
        str(sp.Rational(str(slope)) * x + sp.Rational(str(intercept)))
        if (slope.is_integer() and intercept.is_integer())
        else str(sp.Float(slope, 15) * x + sp.Float(intercept, 15))
    )
