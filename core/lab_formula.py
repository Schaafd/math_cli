"""Small, immutable math trees. No string evaluation or command dispatch."""

from __future__ import annotations

import math
import operator
import re
from dataclasses import dataclass
from numbers import Real

from cli.expression import Expression

_SIGNS = re.compile(r"(<=|>=|!=|==|[<>=])")
_SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹"
_DIGITS = str.maketrans(_SUPERSCRIPT + "⁺⁻", "0123456789+-")
_POWER = re.compile(f"(?<![{_SUPERSCRIPT}⁺⁻])[⁺⁻]?[{_SUPERSCRIPT}]+")
_CONSTANTS = {"pi": math.pi, "e": math.e, "E": math.e}
_BINARY = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "^": math.pow,
    "%": operator.mod,
    "atan2": math.atan2,
    "log": math.log,
    "min": min,
    "max": max,
}
_UNARY = {
    name: getattr(math, name)
    for name in (
        "sin",
        "cos",
        "asin",
        "acos",
        "atan",
        "sqrt",
        "exp",
        "log",
        "log10",
        "log2",
        "sinh",
        "cosh",
        "tanh",
        "asinh",
        "acosh",
        "atanh",
        "ceil",
        "floor",
        "trunc",
        "cbrt",
    )
}
_UNARY.update(
    abs=abs,
    ln=math.log,
    arcsin=math.asin,
    arccos=math.acos,
    arctan=math.atan,
    tan=lambda x: math.tan(x) if abs(math.cos(x)) >= 1e-14 else math.nan,
    neg=operator.neg,
    round=round,
    sec=lambda x: 1 / math.cos(x),
    csc=lambda x: 1 / math.sin(x),
    cot=lambda x: math.cos(x) / math.sin(x),
)


def number(value) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("Expected a real number")  # noqa: TRY004 - calculator input
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("Expected a finite value")
    return n


def integer(value, lo: int, hi: int) -> int:
    n = number(value)
    if not n.is_integer() or not lo <= n <= hi:
        raise ValueError(f"Expected an integer from {lo} to {hi}")
    return int(n)


def variable(name: str) -> str:
    if (
        not isinstance(name, str)
        or not name.isidentifier()
        or len(name) > 80
        or name in {*_CONSTANTS, "I", "i", "j"}
        or name.lower() == "ans"
    ):
        raise ValueError("Choose a variable such as x, t or z")
    return name


def normalize(source) -> str:
    if not isinstance(source, str):
        source = str(number(source))
    if len(source.encode()) > 1024 or not source.strip() or "\n" in source:
        raise ValueError("Use one formula up to 1,024 bytes")
    text = _POWER.sub(lambda m: "^" + m[0].translate(_DIGITS), source)
    text = re.sub(r"π(?=[^\W\d])", "pi*", text)
    return text.strip().translate(
        str.maketrans({"≤": "<=", "≥": ">=", "≠": "!=", "·": "*", "−": "-", "π": "pi"})
    )


def relation(source):
    fields = _SIGNS.split(normalize(source))
    terms = [read(v) for v in fields[::2]]
    if len(terms) > 5:
        raise ValueError("Use up to four comparisons")
    return terms, ["=" if s == "==" else s for s in fields[1::2]]


def difference(source, *, required=False):
    terms, signs = relation(source)
    if not signs and not required:
        return terms[0]
    if signs != ["="]:
        raise ValueError("Use a single equation")
    return terms[0] - terms[1]


def direct(source: str):
    """Preserve assignments. Dispatch only plain, unquoted worksheet input."""
    if not any(c in source for c in "<>=≤≥≠") or any(c in source for c in "'\"$|[]"):
        return None
    if ";" in source:
        return "system", [source]
    # A superscript is a Unicode word character but represents a power
    # here. Preserve assignments such as x2 = 9 while solving x² = 9.
    assignment = re.match(r"^([^\W\d]\w*)\s*=(?!=)", source)
    if assignment and assignment[1].isidentifier():
        return None
    terms, signs = relation(source)
    names = sorted({name for t in terms for name in t.names()} - {*_CONSTANTS, "i", "j", "I"})
    if signs == ["="] and len(names) > 1:
        return "system", [source]
    return "solve" if signs == ["="] else "inequality", [source, names[0] if names else "x"]


@dataclass(frozen=True, slots=True)
class Node:
    op: str
    children: tuple[Node, ...] = ()
    value: str | float | complex = 0

    def __neg__(self):
        return Node("neg", (self,))

    def __add__(self, other):
        return Node("+", (self, other))

    def __sub__(self, other):
        return Node("-", (self, other))

    def __mul__(self, other):
        return Node("*", (self, other))

    def __truediv__(self, other):
        return Node("/", (self, other))

    def __mod__(self, other):
        return Node("%", (self, other))

    def names(self):
        if self.op == "name":
            yield self.value
        elif len(self.op) == 1 and self.op.isalpha():
            yield self.op
        for child in self.children:
            yield from child.names()

    def compile(self, variables=("x",)):
        """Resolve only pure scalar functions from an explicit allowlist."""
        if self.op == "number":
            n = number(self.value)
            return lambda x, y: n
        if self.op == "name":
            if self.value in variables:
                return (lambda x, y: x) if variables.index(self.value) == 0 else (lambda x, y: y)
            if self.value in _CONSTANTS:
                n = _CONSTANTS[self.value]
                return lambda x, y: n
            raise ValueError(f"Unknown value {self.value}")
        args = [v.compile(variables) for v in self.children]
        if self.op in variables and len(args) == 1:
            return (Node("name", value=self.op) * self.children[0]).compile(variables)
        if self.op in _UNARY and len(args) == 1:
            f = _UNARY[self.op]
            return lambda x, y: f(args[0](x, y))
        if self.op in _BINARY and len(args) == 2:
            f = _BINARY[self.op]
            return lambda x, y: f(args[0](x, y), args[1](x, y))
        raise ValueError(f"Check the function and arguments for {self.op}")


class _Tree(Expression):
    @staticmethod
    def literal(lexeme):
        if lexeme[-1] in "jJ":
            z = complex(lexeme)
            number(z.imag)
            return Node("number", value=z)
        return Node("number", value=number(float(lexeme)))

    @staticmethod
    def power(a, b):
        return Node("^", (a, b))

    @staticmethod
    def factorial(a):
        raise ValueError("Factorials are not supported in this formula")

    @staticmethod
    def check(value, label="Value"):
        if not isinstance(value, Node):
            raise ValueError(f"{label} must be scalar")  # noqa: TRY004 - calculator input
        return value


def read(source) -> Node:
    def call(name, args):
        if name in {"name", "number", "neg"} or len(args) not in (1, 2):
            raise ValueError("Check the function and its arguments")
        return Node(name, tuple(args))

    parser = _Tree(normalize(source), lambda n: Node("name", value=n), call)
    if len(parser.tokens) > 256:
        raise ValueError("Use a shorter formula")
    root = parser.check(parser.evaluate())
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if depth >= 48 or not isinstance(node, Node):
            raise ValueError("Use a scalar expression with fewer nested terms")
        stack.extend((a, depth + 1) for a in node.children)
    return root


def field(source, variables=("x",)):
    fn = (source if isinstance(source, Node) else read(source)).compile(variables)

    def evaluate(x, y=0.0):
        try:
            return number(fn(x, y))
        except (ValueError, ArithmeticError):
            return math.nan

    return evaluate


def point(source) -> float:
    if isinstance(source, Real):
        return number(source)
    return number(field(source, ())(0))


def label(n) -> str:
    if n == 0:
        return "0"
    if float(n).is_integer() and -(2**63) <= n < 2**63:
        return str(int(n))
    return format(n, ".12g")
