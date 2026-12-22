"""Presentation only. Never evaluate a command while formatting or sharing it."""

from __future__ import annotations

import re
import unicodedata

from utils.results import display_result

SUPERSCRIPT = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
BASELINE = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")
PASTED = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+""", re.DOTALL)
SYMBOLS = {
    "pi": "π",
    "tau": "τ",
    "sqrt": "√",
    "*": "×",
    "/": "÷",
    "-": "−",
    "**": "^",
    "<=": "≤",
    ">=": "≥",
    "!=": "≠",
}
TEX = {
    "π": r"\pi ",
    "τ": r"\tau ",
    "×": r"\times ",
    "÷": r"\div ",
    "−": "-",
    "≤": r"\le ",
    "≥": r"\ge ",
    "≠": r"\ne ",
    "√": r"\surd ",
    "\\": r"\backslash{}",
    "~": r"\sim ",
    "^": r"\wedge ",
    **{c: "\\" + c for c in "&%$#_{}"},
}
TOKEN = re.compile(
    r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[\w$]+|[ \t]+|\*\*|//|<=|>=|!=|.""",
    re.DOTALL,
)
DOCUMENT_COMMANDS = re.compile(r"^(?:save_|load_|export_|import_|run_script\b|script\b)")


def clean(text: str) -> str:
    return "".join(
        c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cs"} else "�" for c in text
    )


def _escape(text: str) -> str:
    return "".join(TEX.get(c, c) for c in text)


def _literal(text: str) -> str:
    escapes = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return (
        r"\text{" + "".join(escapes.get(c, "\\" + c if c in "&%$#_{}" else c) for c in text) + "}"
    )


def format_equation(expression: str, form: str = "pretty") -> str:
    if form not in ("plain", "pretty", "latex", "markdown"):
        raise ValueError("Choose pretty, plain, latex or markdown")
    expression = clean(expression)
    if form == "plain":
        return expression
    latex = form in ("latex", "markdown")
    if DOCUMENT_COMMANDS.match(expression):
        result = _literal(expression) if latex else expression
    else:
        # Ignore horizontal padding around powers without touching quoted text.
        if latex:
            expression = PASTED.sub(
                lambda m: m[0] if m[0][0] in ("'", '"') else "^(" + m[0].translate(BASELINE) + ")",
                expression,
            )
        raw = TOKEN.findall(expression)
        powers = ("^", "**")
        tokens = []
        for i, part in enumerate(raw):
            if part[0] in " \t" and (
                (i + 1 < len(raw) and raw[i + 1] in powers)
                or (tokens and tokens[-1] in powers)
                or (len(tokens) > 1 and tokens[-2] in powers and tokens[-1] in ("-", "+"))
            ):
                continue
            tokens.append("-" if part == "−" else part)
        functions = ("sin", "cos", "tan", "log", "ln", "exp", "min", "max")

        def atom(i: int, depth: int) -> tuple[str, int]:
            item = tokens[i]
            i += 1
            following = tokens[i] if i < len(tokens) else ""
            if latex and item in ("sqrt", "√") and following == "(" and depth < 32:
                body, i = group(i + 1, depth + 1)
                return r"\sqrt{" + body + "}", i
            if item == "(" and depth and depth < 32:
                body, i = group(i, depth + 1)
                return "(" + body + ")", i
            if item.startswith(("'", '"')) and len(item) >= 2:
                return (_literal(item) if latex else item), i
            if latex and item in functions and following == "(" and depth < 32:
                body, i = group(i + 1, depth + 1)
                return "\\" + item + "(" + body + ")", i
            symbol = SYMBOLS.get(item, item)
            return (_escape(symbol) if latex else symbol), i

        def power(i: int, depth: int) -> tuple[str, int]:
            start = i
            if i >= len(tokens) or tokens[i] in (")", "^", "**") or depth >= 32:
                return (r"\wedge " if latex else "^"), i
            sign = ""
            if tokens[i] in ("-", "+") and i + 1 < len(tokens):
                sign, i = tokens[i], i + 1
            if not latex:
                if re.fullmatch(r"[0-9]+", tokens[i]) and (
                    i + 1 == len(tokens) or tokens[i + 1] not in powers
                ):
                    return (sign + tokens[i]).translate(SUPERSCRIPT), i + 1
                return "^", start
            if tokens[i] == "(" and not sign and depth < 31:
                body, i = group(i + 1, depth + 1)
                if i < len(tokens) and tokens[i] in powers:
                    body = "(" + body + ")"
            else:
                body, i = atom(i, depth + 1)
            if i < len(tokens) and tokens[i] in powers:
                exponent, i = power(i + 1, depth + 1)
                body += exponent
            return "^{" + sign + body + "}", i

        def group(i: int, depth: int = 0) -> tuple[str, int]:
            parts = []
            while i < len(tokens):
                if tokens[i] == ")" and depth:
                    return "".join(parts), i + 1
                if tokens[i] in powers:
                    value, i = power(i + 1, depth)
                else:
                    value, i = atom(i, depth)
                parts.append(value)
            return "".join(parts), i

        result = group(0)[0].strip()
    return "$" + result + "$" if form == "markdown" else result


def _lab_printout(command: str, result: object) -> bool:
    """Recognize the saved 33 × 17 drawing without running the expression."""
    if not isinstance(result, str) or len(result) != 17 * 35 + 16:
        return False
    if not re.match(r"^\s*(surface|implicit|region|slope_field)\s", command):
        return False
    row = r"│[ ·░▒▓█●─│╱╲]{33}│"
    return re.fullmatch(rf"{row}(?:\n{row}){{16}}", result) is not None


def text_tape(rows: list[dict], form: str) -> str:
    lines = []
    for row in rows:
        # A text drawing is a separate representation of the graph. Math
        # mode carries its definition and window, as in Math Lab.
        if "result" not in row or (
            form in ("latex", "markdown") and _lab_printout(row["command"], row["result"])
        ):
            lines.append(format_equation(row["command"], form))
            continue
        command = format_equation(row["command"], "latex" if form == "markdown" else form)
        answer = clean(display_result(row["result"]))
        if form in ("latex", "markdown"):
            answer = _escape(answer)
        if "=" in command and command.rsplit("=", 1)[1].strip() == answer:
            line = command
        elif "=" in command:
            line = (
                command + (r" \Rightarrow " if form in ("latex", "markdown") else "  →  ") + answer
            )
        else:
            line = command + " = " + answer
        lines.append("$" + line + "$" if form == "markdown" else line)
    return ("\n\n" if form == "markdown" else "\n").join(lines)
