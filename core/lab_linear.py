"""Small real systems, matrix factorizations and geometric vectors."""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass

from core.lab_formula import difference, integer, label, normalize, number, variable
from core.lab_solver import ordered
from utils.lazy_import import LazyModule

np = LazyModule("numpy")


def _list(value):
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, str):
        if len(value) > 65536:
            raise ValueError("Array is too large")
        try:
            value = json.loads(value.replace("−", "-"))
        except (ValueError, RecursionError) as exc:
            raise ValueError("Use square brackets around lists and matrix rows") from exc
    if not isinstance(value, (tuple, list)) or not 1 <= len(value) <= 256:
        raise ValueError("Use a list of 1 to 256 items")
    return value


def vector(value):
    return [number(n) for n in _list(value)]


def matrix(value):
    rows = [vector(row) for row in _list(value)]
    if len({len(row) for row in rows}) != 1:
        raise ValueError("Use rows of equal width")
    return rows


def _affine(f):
    if f.op == "number":
        return {"": number(f.value)}
    if f.op == "name":
        if f.value in ("pi", "e"):
            return {"": math.pi if f.value == "pi" else math.e}
        return {variable(f.value): 1.0}
    if f.op == "neg":
        return {k: -a for k, a in _affine(f.children[0]).items()}
    if len(f.children) == 2:
        a, b = map(_affine, f.children)
        if f.op in {"+", "-"}:
            sign = 1 if f.op == "+" else -1
            return {k: number(a.get(k, 0) + sign * b.get(k, 0)) for k in a.keys() | b.keys()}
        if f.op == "*":
            if set(a) == {""}:
                a, b = b, a
            if set(b) == {""}:
                return {k: number(n * b[""]) for k, n in a.items()}
        if f.op == "/" and set(b) == {""} and b[""]:
            return {k: number(n / b[""]) for k, n in a.items()}
    raise ValueError("Use linear equations, such as 2x+y=5; x-y=1")


def system(source):
    equations = normalize(source).split(";")
    if len(equations) > 16:
        raise ValueError("Use up to 16 equations")
    forms = [_affine(difference(t, required=True)) for t in equations]
    names = sorted({key for f in forms for key in f if key})
    if not 1 <= len(names) <= 16:
        raise ValueError("Use 1 to 16 variables")
    rows = [[f.get(x, 0.0) for x in names] + [-f.get("", 0.0)] for f in forms]
    return rows, names


@dataclass
class Reduction:
    rows: list[list[float]]
    pivots: list[int]
    steps: list[str]

    def basis(self, width):
        vectors = []
        for i in range(width):
            if i in self.pivots:
                continue
            v = [0.0] * width
            v[i] = 1.0
            for row, col in enumerate(self.pivots):
                v[col] = -self.rows[row][i]
            vectors.append(v)
        return vectors

    def solution(self, variables=None):
        if any(row[-1] for row in self.rows[len(self.pivots) :]):
            return "No solution"
        width = len(self.rows[0]) - 1
        x = [0.0] * width
        for r, col in enumerate(self.pivots):
            x[col] = self.rows[r][-1]
        vectors = self.basis(width)
        if not vectors:
            if not variables:
                return x
            return ", ".join(f"{v} = {label(n)}" for v, n in zip(variables, x, strict=True))
        variables = variables or [f"x{i + 1}" for i in range(width)]

        def show(items):
            return "[" + ", ".join(items) + "]"

        return (
            show(variables)
            + " = "
            + show(map(label, x))
            + "".join(f" + t{j + 1} " + show(map(label, v)) for j, v in enumerate(vectors))
        )


def reduce_rows(rows, augmented=False):
    a = [row[:] for row in rows]
    m, n = len(a), len(a[0])
    width = n - int(augmented)
    if width < 1 or max(m, n) > 64:
        raise ValueError(
            "Use up to 64 rows and columns. A system needs a final column of constants."
        )
    tol = 8 * max(m, n) * sys.float_info.epsilon
    scale = [list(map(abs, row)) for row in a]
    pivots, steps = [], []
    for col in range(width):
        k = len(pivots)
        if k == m:
            break
        p = max(range(k, m), key=lambda i: abs(a[i][col]))
        if not a[p][col]:
            continue
        if k != p:
            steps.append(f"R{p + 1} ↔ R{k + 1}")
            a[k], a[p] = a[p], a[k]
            scale[k], scale[p] = scale[p], scale[k]
        pivot = a[k][col]
        if pivot != 1:
            steps.append(f"R{k + 1} ← R{k + 1} ÷ ({label(pivot)})")
        for j in range(col, n):
            a[k][j] = number(a[k][j] / pivot)
            scale[k][j] = number(scale[k][j] / abs(pivot))
        for r in range(m):
            factor = a[r][col]
            if r == k or not factor:
                continue
            sign = "+" if factor < 0 else "−"
            amount = label(abs(factor)) + " " if abs(factor) != 1 else ""
            steps.append(f"R{r + 1} ← R{r + 1} {sign} {amount}R{k + 1}")
            a[r][col] = 0.0
            for j in range(col + 1, n):
                a[r][j] = number(a[r][j] - factor * a[k][j])
                scale[r][j] = number(scale[r][j] + abs(factor) * scale[k][j])
                if abs(a[r][j]) <= scale[r][j] * tol:
                    a[r][j] = 0.0
        pivots.append(col)
    return Reduction(a, pivots, steps)


def _unit(a):
    norm = max(map(abs, a))
    if norm == 0:
        raise ValueError("A zero vector has no direction")
    v = [x / norm for x in a]
    length = math.hypot(*v)
    return [x / length for x in v]


def vectors(name, *args):
    a = vector(args[0])
    if name == "norm":
        return math.hypot(*a)
    if name == "unit_vector":
        return _unit(a)
    b = vector(args[1])
    if len(a) != len(b):
        raise ValueError("Use vectors of equal length")
    if name == "dot":
        return math.fsum(x * y for x, y in zip(a, b, strict=True))
    if name == "cross":
        if len(a) != 3:
            raise ValueError("Use two 3D vectors")
        return np.cross(a, b).tolist()
    u = _unit(b)
    if name == "project":
        length = math.fsum(x * y for x, y in zip(a, u, strict=True))
        return [x * length for x in u]
    v = _unit(a)
    return 2 * math.atan2(math.dist(u, v), math.dist(u, [-x for x in v]))


def linear(name, *args):
    if name == "system":
        rows, names = system(args[0])
        return reduce_rows(rows, True).solution(names)
    if name == "polyfit":
        x, y = vector(args[0]), vector(args[1])
        degree = integer(args[2], 0, 12)
        if len(x) != len(y) or len(set(x)) <= degree:
            raise ValueError("Use paired data with more distinct x values than the degree")
        coeffs, _, rank, _ = np.linalg.lstsq(np.vander(x, degree + 1), y, rcond=None)
        if rank != degree + 1:
            raise ValueError("The fit is ill-conditioned. Rescale x.")
        return coeffs.tolist()
    a = matrix(args[0])
    m, n = len(a), len(a[0])
    if name == "rref":
        return reduce_rows(a).rows
    if name == "null_space":
        return reduce_rows(a).basis(n) or "Zero vector only"
    if name == "linsolve":
        return reduce_rows(a, True).solution()
    if name == "least_squares":
        if n < 2:
            raise ValueError("Include a final column of constants")
        return np.linalg.lstsq(np.asarray(a)[:, :-1], np.asarray(a)[:, -1], rcond=None)[0].tolist()
    if name == "singular_values":
        return np.linalg.svd(a, compute_uv=False).tolist()
    if name == "pseudoinverse":
        return np.linalg.pinv(a, rcond=max(m, n) * sys.float_info.epsilon).tolist()
    if m != n:
        raise ValueError("Use a square matrix")
    if name == "spectrum":
        return [[float(v.real), float(v.imag)] for v in ordered(np.linalg.eigvals(a))]
    if n > 64:
        raise ValueError("Use a square matrix up to 64 by 64")
    return np.linalg.matrix_power(a, integer(args[1], -1024, 1024)).tolist()
