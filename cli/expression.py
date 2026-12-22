"""Small numeric expression grammar shared by every Math Zen interface."""

from __future__ import annotations

import math
import operator
import re
from collections.abc import Callable
from decimal import Context, Decimal, localcontext
from typing import Any

from core.numbers import factorial, power, require_number

# Left and right binding powers. Exponentiation associates right and binds more
# tightly than unary signs, so -2^2 == -4 and 2^-2 == 0.25.
_INFIX = {
    "+": (10, 11, operator.add),
    "-": (10, 11, operator.sub),
    "*": (20, 21, operator.mul),
    "/": (20, 21, operator.truediv),
    "%": (20, 21, operator.mod),
    "^": (40, 40, power),
    "**": (40, 40, power),
}
_TOKEN = re.compile(
    r"(?:\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?[jJ]?"
    r"|\$?[^\W\d]\w*|\$|\*\*|\S"
)
_SYMBOLS = str.maketrans({"−": "-", "×": "*", "÷": "/", "π": "pi"})


class Expression:
    """Parse only calculator syntax. Names and calls are supplied by the engine."""

    check = staticmethod(require_number)
    power = staticmethod(power)
    factorial = staticmethod(factorial)

    @staticmethod
    def literal(lexeme: str):
        if lexeme[-1] in "jJ":
            return complex(lexeme)
        if any(c in lexeme for c in ".eE"):
            return float(lexeme)
        return int(lexeme)

    def implicit_product(self, lexeme: str) -> bool:
        # Whitespace still separates command arguments. In a formula, adjacent
        # factors like 2π, 2sin(x) and (2+1)(x+1) bind just like multiplication.
        if not (lexeme in ("(", "√") or lexeme.isidentifier() or lexeme.startswith("$")):
            return False
        previous = self.tokens[self.pos - 1]
        return previous.end() == self.tokens[self.pos].start() and (
            previous[0][0].isdigit() or previous[0][0] in ".!)"
        )

    def __init__(
        self, source: str, lookup: Callable[[str], Any], call: Callable[[str, list], Any]
    ) -> None:
        self.source = re.sub(r"√\s*(?=\()", "sqrt", source).translate(_SYMBOLS)
        self.tokens = list(_TOKEN.finditer(self.source))
        self.pos = 0
        self.lookup = lookup
        self.call = call

    def _peek(self) -> str:
        return self.tokens[self.pos][0] if self.pos < len(self.tokens) else ""

    def _take(self) -> str:
        lexeme = self._peek()
        if not lexeme:
            raise ValueError("Incomplete expression. Enter a number or variable.")
        self.pos += 1
        return lexeme

    def _expect(self, lexeme: str) -> None:
        if self._peek() != lexeme:
            raise ValueError(f"Expected '{lexeme}', found {self._peek() or 'end of input'}")
        self._take()

    def evaluate(self) -> Any:
        # The same grammar and 36-digit literal budget as the native apps.
        # A sum or product of these finite decimals fits the 38-digit context.
        # Round once when returning to the standard numeric workspace.
        if (
            type(self) is Expression
            and "." in self.source
            and len(self.tokens) > 2
            and len(self.source) <= 256
            and "**" not in self.source
            and re.fullmatch(r"[0-9.()+*\s-]+", self.source)
            and sum(c.isdigit() for c in self.source) <= 36
        ):
            with localcontext(Context(prec=38)):
                value = _DecimalExpression(self.source, self.lookup, self.call).evaluate()
                return float(value)
        try:
            value = self._parse(0)
        except RecursionError as exc:
            raise ValueError("Expression is nested too deeply") from exc
        if self._peek():
            raise ValueError(
                f"Unexpected '{self._peek()}' at column {self.tokens[self.pos].start() + 1}"
            )
        return value

    def _parse(self, precedence: int) -> Any:
        lexeme = self._take()
        if lexeme in ("+", "-"):
            operand = self.check(self._parse(30))
            left = -operand if lexeme == "-" else operand
        elif lexeme == "√":
            left = self.call("sqrt", [self._parse(41)])
        elif lexeme == "(":
            left = self._parse(0)
            if self._peek() == ",":
                self._take()
                left = (left, *self._arguments(")"))
            else:
                self._expect(")")
        elif lexeme == "[":
            left = self._arguments("]")
        elif lexeme.isidentifier() and self._peek() == "(":
            self._take()
            left = self.call(lexeme, self._arguments(")"))
        elif lexeme.startswith("$") or lexeme.isidentifier():
            left = self.lookup(lexeme)
        elif lexeme[0].isdigit() or lexeme.startswith("."):
            left = self.check(self.literal(lexeme))
        else:
            raise ValueError(f"Unexpected '{lexeme}'. Expected a number or variable.")

        while True:
            op = self._peek()
            if op == "!":
                self._take()
                left = self.factorial(left)
            elif op in _INFIX and _INFIX[op][0] >= precedence:
                self._take()
                _, binding, operation = _INFIX[op]
                right = self._parse(binding)
                if op in {"^", "**"}:
                    operation = self.power
                left = self.check(operation(self.check(left), self.check(right)), "Result")
            elif precedence <= 20 and self.implicit_product(op):
                left = self.check(self.check(left) * self.check(self._parse(21)), "Result")
            else:
                return left

    def _arguments(self, closing: str) -> list:
        values = []
        while self._peek() != closing:
            values.append(self._parse(0))
            if self._peek() != ",":
                break
            self._take()
        self._expect(closing)
        return values


EXTRA_FUNCTIONS = {
    "cbrt": math.cbrt,
    "ln": math.log,
    "log10": math.log10,
    "pow": power,
}


class _DecimalExpression(Expression):
    """Only +, -, * and parentheses reach this path. No variables or calls."""

    @staticmethod
    def literal(lexeme: str):
        if lexeme == ".":
            raise ValueError("A decimal point needs a digit")
        return Decimal(lexeme)

    @staticmethod
    def check(value, *_):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError("Expected a finite decimal")
        return value
