"""Presentation only. Never evaluate a command while formatting or sharing it."""

from __future__ import annotations

import re
import unicodedata

from utils.results import display_result

SUPERSCRIPT = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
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
    "√": r"\sqrt",
    "\\": r"\backslash{}",
    "~": r"\sim ",
    "^": r"\wedge ",
    **{c: "\\" + c for c in "&%$#_{}"},
}
TOKEN = re.compile(
    r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[\w$]+|\*\*|//|<=|>=|!=|.""",
    re.DOTALL,
)
DOCUMENT_COMMANDS = re.compile(r"^(?:save_|load_|export_|import_|run_script\b|script\b)")


def clean(text: str) -> str:
    return "".join(
        c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cs"} else "�" for c in text
    )


def _escape(text: str) -> str:
    return "".join(TEX.get(c, c) for c in text)


def format_equation(expression: str, form: str = "pretty") -> str:
    if form not in ("plain", "pretty", "latex", "markdown"):
        raise ValueError("Choose pretty, plain, latex or markdown")
    expression = clean(expression)
    if form == "plain":
        return expression
    latex = form in ("latex", "markdown")
    if DOCUMENT_COMMANDS.match(expression):
        result = r"\text{" + _escape(expression) + "}" if latex else expression
    else:
        tokens = TOKEN.findall(expression)

        def group(start: int, depth: int = 0) -> tuple[str, int]:
            parts = []
            i = start
            while i < len(tokens):
                item = tokens[i]
                i += 1
                following = tokens[i] if i < len(tokens) else ""
                if item == ")" and depth:
                    return "".join(parts), i
                if item in ("^", "**"):
                    sign = ""
                    if following in ("-", "+") and i + 1 < len(tokens):
                        sign, following = following, tokens[i + 1]
                    if re.fullmatch(r"[0-9]+", following) and tokens[
                        i + bool(sign) + 1 : i + bool(sign) + 2
                    ] not in (["^"], ["**"]):
                        exponent = sign + following
                        parts.append(
                            "^{" + exponent + "}" if latex else exponent.translate(SUPERSCRIPT)
                        )
                        i += 1 + bool(sign)
                        continue
                    if latex and following == "(" and depth < 32:
                        body, i = group(i + 1, depth + 1)
                        parts.append("^{" + body + "}")
                        continue
                    if latex and following and not following.isspace() and following != ")":
                        parts.append("^{" + _escape(sign + following) + "}")
                        i += 1 + bool(sign)
                        continue
                    parts.append("^")
                    continue
                if latex and item in ("sqrt", "√") and following == "(" and depth < 32:
                    body, i = group(i + 1, depth + 1)
                    parts.append(r"\sqrt{" + body + "}")
                    continue
                if item == "(" and depth and depth < 32:
                    body, i = group(i, depth + 1)
                    parts.append("(" + body + ")")
                    continue
                if item.startswith(("'", '"')) and len(item) >= 2:
                    parts.append(r"\text{" + _escape(item) + "}" if latex else item)
                    continue
                symbol = SYMBOLS.get(item, item)
                if not latex:
                    parts.append(symbol)
                elif (
                    item in ("sin", "cos", "tan", "log", "ln", "exp", "min", "max")
                    and following == "("
                ):
                    parts.append("\\" + item)
                elif symbol == "√":
                    parts.append(r"\surd ")
                else:
                    parts.append(_escape(symbol))
            return "".join(parts), i

        result = group(0)[0].strip()
    return "$" + result + "$" if form == "markdown" else result


def text_tape(rows: list[dict], form: str) -> str:
    lines = []
    for row in rows:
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
