"""Math Zen's data-only symbolic expression grammar, also bundled on Apple.

Never pass input to a language evaluator or SymPy's text parsers. Build the
expression one token at a time using fixed constructors, with bounded work.
"""

from __future__ import annotations

import math
import re

import sympy as sp

_NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_NAME = re.compile(r"[A-Za-zα-ωΑ-Ω][A-Za-z0-9_α-ωΑ-Ω]*")
_TOKEN = re.compile(r"\s+|" + _NUMBER.pattern + "|" + _NAME.pattern + r"|\*\*|[+*/!^(),-]")
_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
_TRANSFORM = str.maketrans(
    {
        "−": "-",
        "–": "-",
        "÷": "/",
        "×": "*",
        "·": "*",
        "⋅": "*",
        "π": " pi ",
        "√": " sqrt ",
        "∞": " inf ",
        "≤": "<=",
        "≥": ">=",
        "≠": "!=",
        "²": "^2",
    }
)
_CONSTANTS = {
    "e": sp.E,
    "E": sp.E,
    "pi": sp.pi,
    "tau": 2 * sp.pi,
    "i": sp.I,
    "I": sp.I,
    "j": sp.I,
    "sqrt2": sp.sqrt(2),
    "sqrt3": sp.sqrt(3),
    "ln2": sp.log(2),
    "ln10": sp.log(10),
    "golden_ratio": (1 + sp.sqrt(5)) / 2,
    "speed_of_light": sp.Integer(299792458),
    "planck": sp.Rational(662607015, 10**42),
    "avogadro": sp.Integer(602214076 * 10**15),
    "boltzmann": sp.Rational(1380649, 10**29),
}
_UNARY = {
    name: getattr(sp, name)
    for name in (
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "atan",
        "cot",
        "sec",
        "csc",
        "acot",
        "asec",
        "acsc",
        "sinh",
        "cosh",
        "tanh",
        "asinh",
        "acosh",
        "atanh",
        "coth",
        "sech",
        "csch",
        "sqrt",
        "exp",
        "Abs",
        "sign",
        "floor",
        "ceiling",
        "re",
        "im",
        "conjugate",
        "erf",
        "erfc",
        "Si",
        "Ci",
        "sinc",
        "arg",
    )
}
_UNARY.update(
    ln=sp.log,
    abs=sp.Abs,
    arcsin=sp.asin,
    arccos=sp.acos,
    arctan=sp.atan,
    ceil=sp.ceiling,
    conj=sp.conjugate,
    cbrt=lambda x: sp.real_root(x, 3) if x.is_real else sp.cbrt(x),
    log10=lambda x: sp.log(x, 10),
    log2=lambda x: sp.log(x, 2),
    to_radians=lambda x: x * sp.pi / 180,
    to_degrees=lambda x: x * 180 / sp.pi,
)
_ALLOWED = frozenset(_UNARY) | {
    "log",
    "root",
    "atan2",
    "factorial",
    "gamma",
    "binomial",
    "combinations",
    "permutations",
    "gcd",
    "lcm",
    "mod",
    "fibonacci",
    "mean",
    "median",
    "sum",
    "product",
    "min",
    "max",
    "range",
    "variance",
    "std_dev",
    "LambertW",
}
_LIMIT = "Expression too large. Use smaller powers or fewer terms."


class MathError(ValueError):
    """Message that is safe to show verbatim in the calculator."""


def normalize(source: str) -> str:
    """Normalize a formula, not command syntax or strings from other fields."""
    if not isinstance(source, str) or not source.strip():
        raise MathError("Enter an expression.")
    if len(source.encode("utf-8")) > 2048:
        raise MathError("Expression too long. Keep it under 2,048 bytes.")
    source = re.sub(
        r"[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+",
        lambda m: "^(" + m[0].translate(_SUPERSCRIPT) + ")",
        source,
    )
    return source.translate(_TRANSFORM).replace("**", "^").strip()


def variable(name: str) -> str:
    if (
        not _NAME.fullmatch(name)
        or "__" in name
        or len(name) > 24
        or name in _ALLOWED
        or name in {"pi", "π", "∞", "oo", "inf", "nan", "zoo", "True", "False"}
    ):
        raise MathError("Use a variable name such as x, y or t.")
    return name


def small_int(source: str, lo: int, hi: int, label: str) -> int:
    text = str(source).strip()
    if re.fullmatch(r"[0-9]{1,5}", text) and lo <= (n := int(text)) <= hi:
        return n
    raise MathError(f"{label} must be a whole number from {lo} through {hi}.")


def literal(source: str):
    """Keep the original mantissa. Never make a round-trip through binary64."""
    number, _, exponent = source.lower().partition("e")
    if (
        len(exponent.lstrip("+-")) > 4
        or abs(int(exponent or "0")) > 3000
        or len(number.replace(".", "")) > 1024
    ):
        raise MathError("Number too large. Use up to 1,024 digits and exponents within ±3,000.")
    whole, _, frac = number.partition(".")
    digits = int(whole + frac)
    shift = int(exponent or "0") - len(frac)
    return sp.Integer(digits * 10**shift) if shift >= 0 else sp.Rational(digits, 10**-shift)


def bounded(expr):
    if expr in (sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise MathError("The expression is undefined or infinite at this value.")
    if expr.is_Rational and max(int(expr.p).bit_length(), int(expr.q).bit_length()) > 13600:
        raise MathError(_LIMIT)
    return expr


def terms(expr, limit=2048):
    """Bound distribution before calling polynomial and expansion routines."""
    if not expr.args:
        return 1
    if expr.is_Pow and expr.exp.is_Integer:
        size = terms(expr.base, limit)
        degree = abs(int(expr.exp))
        if degree > (128 if expr.base.free_symbols else 10000):
            raise MathError(_LIMIT)
        count = math.comb(size + degree - 1, degree) if size > 1 else 1
    else:
        sizes = [terms(x, limit) for x in expr.args]
        count = sum(sizes) if expr.is_Add else math.prod(sizes) if expr.is_Mul else max(sizes)
    if count > limit:
        raise MathError(_LIMIT)
    return count


def growth_bound(value, variable, width, cap):
    """An upper bound for simple integer arguments, before evaluating their powers.

    Return cap + 1 for a value we cannot bound. Multiplication is saturated
    and no intermediate power exceeds the budget by more than one factor.
    """
    if value == variable:
        return min(width, cap + 1)
    if value.is_Rational:
        return min(cap + 1, (abs(int(value.p)) + int(value.q) - 1) // int(value.q))
    if value in (sp.pi, sp.E, sp.I):
        return 4
    if value.is_Symbol:
        return 1  # A parameter without a concrete substitution stays symbolic.
    if value.is_Add or value.is_Mul:
        result = 0 if value.is_Add else 1
        for arg in value.args:
            bound = growth_bound(arg, variable, width, cap)
            result = result + bound if value.is_Add else result * bound
            if result > cap:
                return cap + 1
        return result
    if value.is_Pow and value.exp.is_Integer and 0 <= value.exp <= 128:
        unit = growth_bound(value.base, variable, width, cap)
        result = 1
        for _ in range(int(value.exp)):
            result *= unit
            if result > cap:
                return cap + 1
        return result
    if value.func == sp.Abs:
        return growth_bound(value.args[0], variable, width, cap)
    return cap + 1


def guard_endpoints(expr, x, *ends, product=False):
    """A later evaluation may supply the number missing at parse time."""
    finite = [v for v in ends if v not in (sp.oo, -sp.oo) and not v.free_symbols]
    if not finite:
        return
    width = max(growth_bound(v, x, 1, 100000) for v in finite)
    repetitions = 1
    if product and len(ends) == 2 and all(v.is_Integer for v in ends):
        repetitions = max(1, int(ends[1] - ends[0]) + 1)
    for node in expr.atoms(sp.factorial, sp.gamma, sp.binomial):
        for arg in node.args:
            if arg.has(x):
                n = growth_bound(arg, x, width, 1000)
                if n > 1000 or n * max(1, n.bit_length()) * repetitions > 65536:
                    raise MathError("Use smaller terms for a factorial, gamma or binomial.")
    for node in expr.atoms(sp.Pow):
        if node.exp.has(x) and node.base not in (-1, sp.I):
            p = growth_bound(node.exp, x, width, 10000)
            size = growth_bound(node.base, x, width, 1 << 13600)
            if (
                p > 10000
                or size.bit_length() * p > 27200
                or size.bit_length() * p * repetitions > 65536
            ):
                raise MathError("Use smaller exponents or fewer factors in this calculation.")


def power(base, exponent):
    if base == 0 and exponent == 0:
        raise MathError("Zero to the power of zero is indeterminate here.")
    if base == 0 and exponent.is_negative:
        raise MathError("Division by zero. Check the denominator.")
    if exponent.is_Rational:
        p, q = abs(int(exponent.p)), int(exponent.q)
        if p > 10000 or q > 10000 or (base.free_symbols and p > 128 * q):
            raise MathError(_LIMIT)
        if base.is_Rational:
            bits = max((abs(int(base.p)) - 1).bit_length(), (int(base.q) - 1).bit_length())
            if bits * p > 13600 * q:
                raise MathError(_LIMIT)
        if base.is_Pow and base.exp.is_Rational and abs(base.exp * exponent) > 10000:
            raise MathError(_LIMIT)
    elif any(abs(n) > 10000 for n in exponent.atoms(sp.Integer)) or (
        exponent.is_number and (exponent.count_ops() > 20 or exponent.has(sp.exp))
    ):
        raise MathError(_LIMIT)
    return bounded(base**exponent)


def _factorial(arg):
    if arg.is_number and (not arg.is_Integer or not (0 <= arg <= 1000)):
        raise MathError("Use an integer from 0 through 1,000 for a factorial.")
    return sp.factorial(arg)


def apply(name, args):
    n = len(args)
    if name in ("sum", "mean", "product", "min", "max", "median", "range", "variance", "std_dev"):
        if name == "product":
            return sp.Mul(*args)
        if name == "sum":
            return sp.Add(*args)
        if name == "mean":
            return sp.Add(*args) / n
        if any(v.is_real is not True or v.free_symbols for v in args):
            raise MathError("Use real numeric values for this statistic.")
        if name in ("min", "max", "range", "median"):
            values = sorted(args)
            return {
                "min": values[0],
                "max": values[-1],
                "range": values[-1] - values[0],
                "median": (values[(n - 1) // 2] + values[n // 2]) / 2,
            }[name]
        if n < 2:
            raise MathError("Use at least two values for a sample statistic.")
        mean = sp.Add(*args) / n
        variance = sum((v - mean) ** 2 for v in args) / (n - 1)
        return variance if name == "variance" else sp.sqrt(variance)
    if name == "fibonacci" and n == 1:
        if not args[0].is_Integer or not 0 <= args[0] <= 10000:
            raise MathError("Use a Fibonacci index from 0 through 10,000.")
        return sp.fibonacci(args[0])
    if name in ("gcd", "lcm", "mod") and n == 2:
        if any(not v.is_Integer for v in args):
            raise MathError("Use two integers.")
        if name == "mod" and args[1] == 0:
            raise MathError("Cannot take a remainder with zero as the divisor.")
        return {"gcd": sp.gcd, "lcm": sp.lcm, "mod": sp.Mod}[name](*args)
    if name in ("combinations", "permutations") and n == 2:
        if any(not v.is_Integer for v in args) or not 0 <= args[1] <= args[0] <= 1000:
            raise MathError("Use nonnegative integers with k ≤ n ≤ 1,000.")
        return sp.binomial(*args) if name == "combinations" else sp.ff(*args)
    if n == 1:
        value = args[0]
        if name == "factorial":
            return _factorial(value)
        if name == "gamma":
            if value.is_number and (not value.is_Rational or abs(value) > 1000):
                raise MathError("Use a smaller argument for gamma.")
            return sp.gamma(value)
        if name == "LambertW":
            return sp.LambertW(value)
        if name in _UNARY:
            if (
                name in {"exp", "sinh", "cosh"}
                and value.is_number
                and (value.has(sp.exp) or (value.is_Rational and abs(value) > 10000))
            ):
                raise MathError(_LIMIT)
            if name in {"floor", "ceil", "ceiling"} and value.has(sp.exp, sp.sinh, sp.cosh):
                raise MathError("Use a simpler value for the integer part.")
            return _UNARY[name](value)
    if name == "log" and n in (1, 2):
        if n == 2 and args[1] in (0, 1):
            raise MathError("A logarithm needs a nonzero base different from one.")
        return sp.log(*args)
    if name == "atan2" and n == 2:
        return sp.atan2(*args)
    if name == "root" and n == 2:
        degree = args[1]
        if not degree.is_Integer or not 1 <= degree <= 1000:
            raise MathError("Use a root index from 1 through 1,000.")
        return sp.root(args[0], int(degree))
    if name == "binomial" and n == 2:
        if any(arg.is_number and (not arg.is_Integer or abs(arg) > 1000) for arg in args):
            raise MathError("Use small integer arguments for a binomial coefficient.")
        return sp.binomial(*args)
    raise MathError("Check the function name and its arguments. Try sin(x), sqrt(x) or log(x, 2).")


class Formula:
    """One symbol table and original domain per calculation."""

    def __init__(self, *, real=False):
        self.real = real
        self.symbols = {}
        self.replacement_source = None
        self.denominators = []
        self.functions = []
        self.tokens = []
        self.cursor = 0
        self.nodes = 0

    def symbol(self, name, **assumptions):
        if name not in self.symbols:
            if len(self.symbols) >= 24:
                raise MathError("Use at most 24 variables.")
            if self.real:
                assumptions.setdefault("real", True)
            self.symbols[name] = sp.Symbol(variable(name), **assumptions)
        return self.symbols[name]

    def substituted_source(self, source, replacements):
        """Replace whole variable tokens once. Leave 1e-3 and longer names intact."""
        # Both the initial expression and every RHS have already been parsed.
        # Count bytes before joining so repeated names cannot amplify a draft.
        parts = []
        size = 0
        for token in _TOKEN.finditer(normalize(source)):
            name = token[0]
            part = "(" + replacements[name] + ")" if name in replacements else name
            size += len(part.encode())
            if size > 2048:
                raise MathError("The substituted formula is too long. Use fewer replacements.")
            parts.append(part)
        self.replacement_source = "".join(parts)
        return self.replacement_source

    def expression(self, source):
        s = normalize(source)
        self.tokens = []
        start = 0
        while start < len(s):
            found = _TOKEN.match(s, start)
            if not found:
                raise MathError("Use calculator syntax, such as 2*x or (a+b)^2.")
            item = found.group()
            start = found.end()
            if not item.isspace():
                if len(self.tokens) >= 300:
                    raise MathError(_LIMIT)
                self.tokens.append(item)
        self.cursor = 0
        result = self._parse(0, 0)
        if self.peek:
            raise MathError("Check the operator or closing parenthesis.")
        if result.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
            raise MathError("The expression is undefined or infinite.")
        terms(result)
        return result

    @property
    def peek(self):
        return self.tokens[self.cursor] if self.cursor < len(self.tokens) else ""

    def _next(self):
        value = self.peek
        if not value:
            raise MathError("Complete the expression.")
        self.cursor += 1
        return value

    def _parse(self, minimum, depth):
        self.nodes += 1
        if depth > 32 or self.nodes > 384:
            raise MathError(_LIMIT)
        tok = self._next()
        if tok in ("+", "-"):
            operand = self._parse(30, depth + 1)
            left = -operand if tok == "-" else operand
        elif tok == "(":
            left = self._parse(0, depth + 1)
            if self._next() != ")":
                raise MathError("Close the parenthesis.")
        elif _NUMBER.fullmatch(tok):
            left = bounded(literal(tok))
        elif _NAME.fullmatch(tok):
            left = self._name(tok, depth)
        else:
            raise MathError("Enter a number, variable or function here.")

        while self.peek:
            operator = self.peek
            implicit = _NAME.fullmatch(operator) is not None or operator == "("
            precedence = (
                20
                if implicit
                else {"+": 10, "-": 10, "*": 20, "/": 20, "^": 40, "!": 50}.get(operator, -1)
            )
            if precedence < minimum:
                break
            if not implicit:
                self._next()
            if operator == "!":
                left = bounded(_factorial(left))
                continue
            right = self._parse(precedence + (operator != "^"), depth + 1)
            if implicit or operator == "*":
                left *= right
            elif operator == "+":
                left += right
            elif operator == "-":
                left -= right
            elif operator == "/":
                if right == 0:
                    raise MathError("Division by zero. Check the denominator.")
                self.restrict(right)
                left /= right
            else:
                if right.is_nonpositive:
                    self.restrict(left)
                if right.is_Rational and right.q > 1:
                    self.functions.append(("sqrt", left))
                left = power(left, right)
            bounded(left)
        return left

    def restrict(self, denominator):
        if denominator.free_symbols and denominator not in self.denominators:
            if len(self.denominators) >= 12:
                raise MathError("Use at most twelve distinct denominators.")
            self.denominators.append(denominator)

    def _name(self, name, depth):
        if name in _ALLOWED:
            if self.peek != "(":
                raise MathError(f"Use {name}(x) inside the expression.")
            self._next()
            args = [self._parse(0, depth + 1)]
            while self.peek == ",":
                if len(args) >= 64:
                    raise MathError("Use up to 64 values in one call.")
                self._next()
                args.append(self._parse(0, depth + 1))
            if self._next() != ")":
                raise MathError("Check the function arguments and closing parenthesis.")
            if name in ("tan", "sec"):
                self.restrict(sp.cos(args[0]))
            if name in ("cot", "csc"):
                self.restrict(sp.sin(args[0]))
            if name in ("log", "log10", "log2", "ln"):
                self.functions.append(("log", args[0]))
                self.restrict(args[0])
                if name == "log" and len(args) == 2:
                    self.functions.append(("log", args[1]))
                    self.restrict(args[1])
                    self.restrict(args[1] - 1)
            if name == "root" and len(args) == 2 and args[1] != 1:
                self.functions.append(("sqrt", args[0]))
            if name in (
                "sqrt",
                "acos",
                "asin",
                "acosh",
                "asec",
                "acsc",
                "atanh",
                "arccos",
                "arcsin",
            ):
                kind = {"arcsin": "asin", "arccos": "acos"}.get(name, name)
                self.functions.append((kind, args[0]))
            if name in ("csch", "coth"):
                self.restrict(sp.sinh(args[0]))
            if name in ("asec", "acsc"):
                self.restrict(args[0])
            if name == "atanh":
                self.restrict(args[0] ** 2 - 1)
            return bounded(apply(name, args))
        if name in self.symbols:
            return self.symbols[name]
        if name in _CONSTANTS:
            return _CONSTANTS[name]
        if self.peek == "(" and len(name) > 1:
            raise MathError("Unknown function. Try sin(x), sqrt(x) or log(x).")
        return self.symbol(name)

    def bound(self, text):
        value = re.sub(r"^([+-])\s+", r"\1", normalize(text))
        if value in ("oo", "inf", "+inf", "+oo"):
            return sp.oo
        if value in ("-oo", "-inf"):
            return -sp.oo
        return self.expression(value)

    def equation(self, text):
        pieces = re.split(r"==?", normalize(text))
        if len(pieces) > 2:
            raise MathError("Use one equals sign per equation.")
        return self.expression(pieces[0]) - (self.expression(pieces[1]) if len(pieces) > 1 else 0)

    def matrix(self, text):
        raw = normalize(text)
        if not (raw.startswith("[[") and raw.endswith("]]")):
            raise MathError("Use bracketed rows, such as [[1,2],[3,4]].")
        rows = []
        for part in re.split(r"\]\s*,\s*\[", raw[2:-2]):
            fields, depth, start = [], 0, 0
            for i, c in enumerate(part):
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                elif c == "," and not depth:
                    fields.append(part[start:i])
                    start = i + 1
            fields.append(part[start:])
            if len(fields) > 8 or len(rows) >= 8 or (rows and len(fields) != len(rows[0])):
                raise MathError("Use a rectangular matrix with up to 8 rows and 8 columns.")
            rows.append([self.expression(item) for item in fields])
        matrix = sp.Matrix(rows)
        if matrix.free_symbols and max(matrix.shape) > 5:
            raise MathError("Use at most 5 rows and 5 columns with symbolic entries.")
        return matrix
