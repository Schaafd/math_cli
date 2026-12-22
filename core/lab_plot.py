"""Fixed-size text views shared by the console and portable histories."""

import math
import re

from core.lab_formula import difference, field, normalize, point, relation


def _planes(kind, source):
    axes = ("x", "y")
    raw = normalize(source)
    if kind == "surface":
        return [(field(re.sub(r"^z\s*==?\s*", "", raw), axes), False)]
    if kind == "slope_field":
        return [(field(raw, axes), False)]
    if kind == "implicit":
        return [(field(difference(raw), axes), False)]
    planes = []
    for clause in raw.split(";"):
        terms, signs = relation(clause)
        if not signs:
            raise ValueError("Use a comparison in x and y")
        for a, sign, b in zip(terms[:-1], signs, terms[1:], strict=True):
            if len(planes) >= 4 or sign not in ("<", "<=", ">", ">="):
                raise ValueError("Use up to four comparisons separated by semicolons")
            planes.append((field(a - b if sign.startswith("<") else b - a, axes), len(sign) == 1))
    return planes


def inspect_point(
    kind: str, expression: str, x: str, y: str
) -> tuple[float, float, float | tuple[bool, ...]]:
    """Read the formula at the requested point, independently of the drawing grid."""
    if kind not in {"region", "implicit", "slope_field", "surface"}:
        raise ValueError("Choose region, implicit, slope_field or surface")
    if any(len(s.encode()) > 256 for s in (x, y)):
        raise ValueError("Keep each coordinate within 256 bytes")
    a, b = point(x), point(y)
    checks = []
    for fn, strict in _planes(kind, expression):
        value = fn(a, b)
        if not math.isfinite(value):
            raise ValueError("The function is undefined at this point")
        if kind != "region":
            return a, b, value
        checks.append(value < 0 if strict else value <= 0)
    return a, b, tuple(checks)


def _segments(grid, sample):
    for y in range(32):
        for x in range(32):
            points = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
            z = [grid[j][i] for i, j in points]
            if not all(map(math.isfinite, z)) or not min(z) < 0 <= max(z):
                continue
            cuts = []
            for i in range(4):
                j = (i + 1) % 4
                if (z[i] < 0) == (z[j] < 0):
                    continue
                scale = max(abs(z[i]), abs(z[j]))
                a, b = z[i] / scale, z[j] / scale
                t = a / (a - b)
                cut = tuple(p + (q - p) * t for p, q in zip(points[i], points[j], strict=True))
                if abs(sample(*cut)) <= scale * 0.9:
                    cuts.append(cut)
            if len(cuts) not in (2, 4):
                continue
            if len(cuts) == 4 and (sample(x + 0.5, y + 0.5) < 0) != (z[0] < 0):
                cuts[1], cuts[3] = cuts[3], cuts[1]
            for i in range(0, len(cuts), 2):
                u, v = cuts[i], cuts[i + 1]
                yield math.floor((u[0] + v[0]) / 2 + 0.5), math.floor((u[1] + v[1]) / 4 + 0.5)


def plot(name, expression, low, high):
    low, high = point(low), point(high)
    width = high - low
    if not math.isfinite(width) or width / 512 <= max(math.ulp(low), math.ulp(high)):
        raise ValueError("Choose increasing bounds with room for separate samples")
    planes = _planes(name, expression)
    rows = [[" "] * 33 for _ in range(17)]
    segments = []
    grids = []
    for fn, strict in planes:

        def sample(x, y, fun=fn):
            return fun(low + x * (width / 32), low + y * (width / 32))

        grid = [[sample(x, y) for x in range(33)] for y in range(33)]
        grids.append(grid)
        if name in ("implicit", "region"):
            for x, y in _segments(grid, sample):
                segments.append((x, y, "·" if strict else "●"))
    finite = [v for grid in grids for row in grid for v in row if math.isfinite(v)]
    if not finite:
        raise ValueError("No finite samples. Change the window or function.")
    minimum = min(finite)
    span = max(finite) - minimum
    for j in range(0, 33, 2):
        for i in range(33):
            z = grids[0][j][i]
            if name == "surface" and math.isfinite(z):
                t = (z - minimum) / span if span and math.isfinite(span) else 0.5
                rows[j // 2][i] = "·░▒▓█"[min(4, max(0, int(4 * t + 0.5)))]
            elif name == "slope_field" and i % 2 == 0 and math.isfinite(z):
                if abs(z) < 0.414214:
                    glyph = "─"
                elif abs(z) > 2.414214:
                    glyph = "│"
                else:
                    glyph = "╱" if z > 0 else "╲"
                rows[j // 2][i] = glyph
            elif name == "region" and all(
                grid[j][i] < 0 if strict else grid[j][i] <= 0
                for grid, (_, strict) in zip(grids, planes, strict=True)
            ):
                rows[j // 2][i] = "░"
    for x, y, glyph in segments:
        rows[y][x] = glyph
    return "\n".join("│" + "".join(row) + "│" for row in reversed(rows))
