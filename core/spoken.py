"""English speech to editable math. No evaluation, files or network access.

The mobile and desktop editors use generated copies of the same vocabulary,
ordered rewrites and example set. Only hypotheses from the local recognizer
(or text explicitly passed to this function) enter the grammar.
"""

from __future__ import annotations

import re

SMALL = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = dict(
    zip(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        range(20, 100, 10),
    )
)
SCALES = {"billion": 1_000_000_000, "million": 1_000_000, "thousand": 1_000}

PREPARE = [
    (r"\s+", " "),
    (r"^(?:what is|what['’]s|how much is|calculate|enter)\s+", ""),
    # "Solve" introduces an equation, never a command or a free-form request.
    (r"^solve\s+(?=.*(?:=|\bequals?\b|\bequal to\b))", ""),
    (r"[?.]$", ""),
    (r"\$(?=[0-9])", ""),
    # Normalize the article before mixed-number handling, so "and a
    # third" stays part of the quantity that precedes it.
    (
        r"\ba (half|quarter|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\b",
        "one $1",
    ),
    (r"^(half|quarter) of\b", "one $1 of"),
    (
        r"\b(one|two|three|four|five|six|seven|eight|nine)[‐‑-](half|quarter|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)(s?)\b",
        "$1 $2$3",
    ),
    # Dictation returns both spoken and typeset mixed numbers. Keep the
    # whole and fractional parts together before inserting multiplication.
    (r"\b([0-9]+)\s+([0-9]+)/([0-9]+)\b", "($1+$2/$3)"),
    (r"([0-9])\s*½", "$1 mixed one half"),
    (r"([0-9])\s*¼", "$1 mixed one quarter"),
    (r"([0-9])\s*¾", "$1 mixed three quarters"),
    (r"\band (?:a |an )?(half|quarter)\b", "mixed one $1"),
    (
        (
            r"\band (?=(?:one|two|three|four|five|six|seven|eight|nine|[0-9]+) "
            r"(?:half|halves|quarter|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)s?\b)"
        ),
        "mixed ",
    ),
    ("½", " one half "),
    ("¼", " one quarter "),
    ("¾", " three quarters "),
    (r"\b(?:the )?(?:constant )?(?:pi|pie)\b|π", " pi "),
    (r"\b(?:open|left) (?:brackets?|parenthes(?:is|es)|parens?)\b", " ( "),
    (r"\b(?:close|right|closed) (?:brackets?|parenthes(?:is|es)|parens?)\b", " ) "),
    (r"\bdecimal (?=zero|one|two|three|four|five|six|seven|eight|nine)", "point "),
    (r"\b(?:infinity|infinite)\b|∞", " inf "),
    (r"\b(?:ex|axe)\b", "x"),
    (r"\bwhy\b", "y"),
    (r"\b(?:sine|sign) of\b", "sin of"),
    (r"\bcosine\b", "cos"),
    (r"\btangent\b", "tan"),
    (r"\b(?:the )?square root(?: of)?\b|√", " sqrt "),
    (r"\b(?:the )?cube root(?: of)?\b", " cbrt "),
    (r"\b(?:natural log(?:arithm)?|l n)\b", "ln"),
    (r"\babsolute value(?: of)?\b", "abs"),
    (r"\b(?:euler['’]s number)\b", "e"),
    (r"\b(?:semicolon|semi colon|new equation)\b", " ; "),
    (r"\bcomma\b", " , "),
    (r"\b(?:answer|previous answer)\b", "ans"),
    *[
        (
            rf"\b(?:raised )?to (?:the )?(?:negative|minus) (?:{ordinal}|{n}(?:nd|rd|th))(?: power)?\b",
            f" ^ -{n} ",
        )
        for n, ordinal in enumerate(
            ("second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"),
            start=2,
        )
    ],
    (r"\b(?:raised )?to (?:the )?(?:second|2nd)(?: power)?\b|²", " squared "),
    (r"\b(?:raised )?to (?:the )?(?:third|3rd)(?: power)?\b|³", " cubed "),
    *[
        (rf"\b(?:raised )?to (?:the )?(?:{ordinal}|{n}th)(?: power)?\b", f" ^ {n} ")
        for n, ordinal in enumerate(
            ("fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"), start=4
        )
    ],
    (r"\b(?:raised )?to (?:the )?power(?: of)?\b|\braised to\b", " ^ "),
    (r"\b(?:is )?greater than or equal(?: to)?\b|≥", " >= "),
    (r"\b(?:is )?less than or equal(?: to)?\b|≤", " <= "),
    (r"\b(?:is )?greater than\b", " > "),
    (r"\b(?:is )?less than\b", " < "),
    (r"\b(?:does not equal|is not equal to|not equal to)\b|≠", " != "),
    (r"\b(?:is equal to|equal to|equals?)\b", " = "),
    (r"\b(?:multiplied by|times)\b|×", " * "),
    (r"\b(?:divided by|over)\b|÷", " / "),
    (r"\bplus\b", " + "),
    (r"\b(?:negative|minus)\b|−", " - "),
    (r"\s+", " "),
]
NUMBER = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
ATOM = rf"(?:{NUMBER}|pi|ans|theta|[a-z])"
FUNCTION = r"(?:sin|cos|tan|asin|acos|atan|sqrt|cbrt|ln|log|exp|abs|factorial)"
# Preserve the exponent on the function in sin² x. Match a simple argument
# or an explicit group, without swallowing the next term of a sum.
TRIG_POWER = r"\b(?:the )?(sin|cos|tan)\s*\^([23])(?![0-9])\s*(?:of\s+)?"
TRANSFORM = [
    (r"\s+dollars?$", ""),
    (r"\b([0-9]+) point ([0-9]+)\b", "$1.$2"),
    (r"(^|[-+*/=(] )point ([0-9]+)\b", "$1.$2"),
    (r"\b(?:squared|square)\b", "^2"),
    (r"\bcubed\b", "^3"),
    (r"\b(?:sine)\b", "sin"),
    (r"\b(?:to the)\s+([0-9]+)(?:st|nd|rd|th)?(?: power)?\b", "^$1"),
    (r"(?<=[0-9])\s*x\s*(?=[0-9])", "*"),
    (r"(^|[-+*/^=(,;<>])\s*(half|quarter)\b", "$1 1 $2"),
    (r"(?<![\w.])(" + NUMBER + r")\s+(?:half|halves)\b", "($1/2)"),
    (r"(?<![\w.])(" + NUMBER + r")\s+(?:quarter|fourth)s?\b", "($1/4)"),
    *[
        (r"(?<![\w.])(" + NUMBER + rf")\s+{word}s?\b", f"($1/{n})")
        for n, word in (
            (3, "third"),
            (5, "fifth"),
            (6, "sixth"),
            (7, "seventh"),
            (8, "eighth"),
            (9, "ninth"),
            (10, "tenth"),
        )
    ],
    (r"(?<![\w.])([0-9]+)\s+mixed\s+\(([0-9]+)/([0-9]+)\)", "($1+$2/$3)"),
    (r"(?<=\))\s+of\b", "*"),
    (rf"\b(?:the )?log(?:arithm)? base ({NUMBER}) of ({ATOM})\b", "log($2,$1)"),
    (rf"({NUMBER})\s*(?:percent|%) off\b", "(1-$1/100)*"),
    (rf"({NUMBER})\s*(?:percent|%) (?:of|tip on)\b", "($1/100)*"),
    (rf"({NUMBER})\s*(?:percent\b|%)", "($1/100)"),
    (TRIG_POWER + rf"(-?\s*{NUMBER})\s*(?:degrees?\b|°)", "$1($3*pi/180)^$2"),
    (TRIG_POWER + r"\(([^()]+)\)", "$1($3)^$2"),
    (TRIG_POWER + rf"(-?\s*{ATOM}(?:\s*\^\s*-?\s*[0-9]+)?)\b(?: radians?)?", "$1($3)^$2"),
    (r"\b(?:the )?(" + FUNCTION + r")\s+(?:of\s+)?(?=\()", "$1"),
    (rf"\b(?:the )?(sin|cos|tan)\s+(?:of\s+)?(-?\s*{NUMBER})\s*(?:degrees?\b|°)", "$1($2*pi/180)"),
    (r"\b(?:the )?(" + FUNCTION + r")\s+(?:of\s+)?(-?\s*" + ATOM + r")\b(?: radians?)?", "$1($2)"),
    (r"\bfactorial\b(?!\s*\()", "!"),
    (r"(?<=[0-9)])\s*(?=(?:pi|theta|ans|[a-z])\b|" + FUNCTION + r"\s*\(|\()", "*"),
    (r"(?<=\))\s*(?=[0-9])", "*"),
    (r"\b(pi|tau|theta|ans|[a-z])\s+(?=(?:pi|tau|theta|ans|[a-z])\b)", "$1*"),
    (r"(?<=[0-9])\s+(?=[0-9])", "?"),
    (r"\s+", ""),
]

# Speech is for editable math, never a command or script. Single letters
# are variables. Keep a small vocabulary for named constants and functions.
ALLOWED = rf"^(?!.*\.[0-9]*\.)(?:{FUNCTION}|ans|theta|inf|pi|tau|(?<![a-z])[a-z](?![a-z])|[0-9+*/^=<>!.,;()\-])+$"

EXAMPLES = [
    ("x squared plus two x minus three equals zero", "x^2+2*x-3=0"),
    ("X² plus 2X minus 3 equals zero", "x^2+2*x-3=0"),
    ("open parenthesis x minus two close parenthesis cubed", "(x-2)^3"),
    ("one third plus two fifths", "(1/3)+(2/5)"),
    ("half plus a quarter", "(1/2)+(1/4)"),
    ("half of forty plus a quarter of twenty", "(1/2)*40+(1/4)*20"),
    ("a third of sixty", "(1/3)*60"),
    ("two thirds plus a fifth", "(2/3)+(1/5)"),
    ("negative half times eight", "-(1/2)*8"),
    ("one and a third", "(1+1/3)"),
    ("square root of a half", "sqrt(1/2)"),
    ("sine squared x plus cosine squared x", "sin(x)^2+cos(x)^2"),
    ("sin²x + cos²x", "sin(x)^2+cos(x)^2"),
    ("sin²(x) + cos²(x)", "sin(x)^2+cos(x)^2"),
    ("two sine squared of theta", "2*sin(theta)^2"),
    ("cosine squared of thirty degrees", "cos(30*pi/180)^2"),
    ("tangent cubed of x", "tan(x)^3"),
    ("sine squared of x squared", "sin(x^2)^2"),
    ("cosine squared of open parenthesis x plus y close parenthesis", "cos(x+y)^2"),
    ("sine of x plus cosine of x", "sin(x)+cos(x)"),
    ("square root of open parenthesis x squared plus one close parenthesis", "sqrt(x^2+1)"),
    ("sine of x plus cosine of y", "sin(x)+cos(y)"),
    ("sine of thirty degrees", "sin(30*pi/180)"),
    ("two pi times x", "2*pi*x"),
    ("x less than or equal to negative three", "x<=-3"),
    ("two x plus y equals seven semicolon x minus y equals two", "2*x+y=7;x-y=2"),
    ("five factorial", "5!"),
    ("e to the power of negative x squared", "e^-x^2"),
    ("one hundred and twenty-three point zero five", "123.05"),
    ("minus infinity", "-inf"),
    ("15 x 8", "15*8"),
    ("fifty percent of ninety", "(50/100)*90"),
    ("three quarters of eighty", "(3/4)*80"),
    ("x comma y", "x,y"),
    ("half of fifty", "(1/2)*50"),
    ("3 point 5 times 2", "3.5*2"),
    ("twenty percent", "(20/100)"),
    ("two to the fifth power", "2^5"),
    ("What’s fifteen times eight?", "15*8"),
    ("plus seven", "+7"),
    ("previous answer divided by three", "ans/3"),
    ("1½ times 6", "(1+1/2)*6"),
    ("2 3/4 times 4", "(2+3/4)*4"),
    ("negative three and a half", "-(3+1/2)"),
    ("two and three quarters of forty", "(2+3/4)*40"),
    ("one hundred and one half", "(100+1/2)"),
    ("3 point 1 4 1 5", "3.1415"),
    ("two point 05", "2.05"),
    ("one point oh five times twenty", "1.05*20"),
    ("zero point oh oh five", "0.005"),
    ("point zero five divided by point one two five", "0.05/0.125"),
    ("negative point twenty five", "-0.25"),
    ("x plus point fifteen", "x+0.15"),
    ("one point twenty-five", "1.25"),
    ("solve x squared equals two", "x^2=2"),
    ("solve 2x + 3 = 11", "2*x+3=11"),
    ("solve clear history", None),
    ("one point two point five", None),
    ("1.2.5", None),
    ("one point two and a half", None),
    ("1.2 plus 0.05", "1.2+0.05"),
    ("point", None),
    ("oh five", None),
    ("two to the negative third power", "2^-3"),
    ("log base ten of one hundred", "log(100,10)"),
    ("two pi x", "2*pi*x"),
    ("two pi r squared", "2*pi*r^2"),
    ("one trillion trillion", None),
    ("open private files", None),
    ("clear history", None),
    ("run import_session", None),
    ("two | clear", None),
    ("two three", None),
    ("", None),
]


def _numbers(text):
    words = []
    for part in text.split():
        suffix = part[-1] if part[-1] in ",!" else ""
        word = part[:-1] if suffix else part
        if re.fullmatch(r"[+\-−]?[0-9]{1,3}(,[0-9]{3})+(\.[0-9]+)?", word):
            words.append(word.replace(",", ""))
        elif word:
            pair = re.split("[-‐‑]", word)
            if len(pair) == 2 and pair[0] in TENS and pair[1] in SMALL[1:10]:
                words.extend(pair)
            else:
                words.append(word)
        if suffix:
            words.append(suffix)
    i = 0

    def below_hundred():
        nonlocal i
        if i >= len(words):
            return None
        item = words[i]
        if item in SMALL:
            i += 1
            return SMALL.index(item)
        if item not in TENS:
            return None
        i += 1
        value = TENS[item]
        if i < len(words) and words[i] in SMALL[1:10]:
            value += SMALL.index(words[i])
            i += 1
        return value

    def group():
        nonlocal i
        value = below_hundred()
        if value is None or i == len(words) or not 1 <= value <= 9 or words[i] != "hundred":
            return value
        i += 1
        tail = i
        if i < len(words) and words[i] == "and":
            i += 1
        units = below_hundred()
        if units is None:
            i = tail
        return value * 100 + (units or 0)

    before_decimal = set("+-*/^(=<>!,;") | {"<=", ">=", "!=", "of", "negative"}
    result = []
    while i < len(words):
        if words[i] == "point":
            # Dictation can omit the zero in "point zero five". Reject a
            # second decimal mark or an unconsumed numeric prefix.
            if result and result[-1] not in before_decimal:
                return ""
            n = 0
        elif (
            i + 1 < len(words)
            and words[i + 1] == "point"
            and re.fullmatch(r"[0-9]{1,15}", words[i])
        ):
            n = int(words[i])
            i += 1
        else:
            n = group()
        if n is None:
            result.append(words[i])
            i += 1
            continue
        total, scale = 0, 10**12
        while i < len(words) and words[i] in SCALES:
            if not n or SCALES[words[i]] >= scale:
                return ""
            scale = SCALES[words[i]]
            i += 1
            total += n * scale
            tail = i
            if i < len(words) and words[i] == "and":
                i += 1
            n = group()
            if n is None:
                i = tail
                n = 0
                break
        value = str(total + n)
        if i < len(words) and words[i] == "point":
            value += "."
            i += 1
            while i < len(words):
                if words[i] == "oh":
                    value += "0"
                elif (part := below_hundred()) is not None:
                    value += str(part)
                    continue
                elif re.fullmatch(r"[0-9]+", words[i]):
                    value += words[i]
                else:
                    break
                i += 1
            if value[-1] == ".":
                return ""
        result.append(value)
    return " ".join(result).replace(" ,", ",").replace(" !", "!")


def _apply(text, rules):
    for pattern, replacement in rules:
        text = re.sub(pattern, re.sub(r"\$([1-9])", r"\\g<\1>", replacement), text)
    return text.strip()


def formula(speech: str) -> str | None:
    if not speech.strip() or len(speech.encode()) > 512 or "|" in speech:
        return None
    words = _apply(speech.strip().lower(), PREPARE)
    text = _apply(_numbers(words), TRANSFORM)
    if len(text) <= 512 and re.fullmatch(ALLOWED, text):
        return text
    return None
