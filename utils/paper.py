"""Stand-alone, scalable stationery. The SVG contains only the rows requested."""

from __future__ import annotations

from html import escape
from math import ceil

from prompt_toolkit.utils import get_cwidth

from utils.equations import clean, format_equation
from utils.results import display_result

STYLES = {
    "napkin": "Back of the napkin",
    "receipt": "Corner store receipt",
    "printer": "Green-bar printer",
    "blueprint": "Drafting table",
}
MONO = "Menlo, Consolas, DejaVu Sans Mono, monospace"
PEN = "Noteworthy, Bradley Hand, Chalkboard SE, Georgia, serif"


def _lines(text: str, width: int):
    for source in text.expandtabs(4).split("\n"):
        line = ""
        cells = 0
        for char in source:
            step = get_cwidth(char)
            if cells + step > width and line:
                yield line
                line = ""
                cells = 0
            line += char
            cells += step
        yield line


def _text(
    x,
    y,
    content,
    size,
    *,
    color="currentColor",
    align="start",
    weight=400,
    spacing=0,
    font=MONO,
    fit=0,
):
    # Limit long proportional strings on systems with different fallback fonts.
    width = (
        f' textLength="{fit}" lengthAdjust="spacingAndGlyphs"'
        if fit and get_cwidth(content) * size * 0.68 > fit
        else ""
    )
    return (
        f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{align}" '
        f'font-family="{font}" font-size="{size}" font-weight="{weight}" '
        f'letter-spacing="{spacing}"{width}>{escape(clean(content))}</text>'
    )


def _napkin(h, count):
    return f'''
    <defs>
      <pattern id="weave" width="6" height="6" patternUnits="userSpaceOnUse">
        <path d="M0 2H6M2 0V6" stroke="#906f41" opacity=".055"/>
      </pattern>
    </defs>
    <rect width="800" height="{h}" fill="#faf4e6" rx="12"/>
    <rect width="800" height="{h}" fill="url(#weave)"/>
    <path d="M400 0V{h}M0 {h // 2}h800" fill="none" stroke="#bda677" stroke-width="4" opacity=".13"/>
    <path d="M404 0V{h}M0 {h // 2 + 4}h800" fill="none" stroke="white" stroke-width="4" opacity=".58"/>
    <g fill="none" stroke="#c6af87" opacity=".6">
      <rect x="19" y="19" width="762" height="{h - 38}" rx="9" stroke-dasharray="2 6" stroke-width="4"/>
      <rect x="29" y="29" width="742" height="{h - 58}" rx="7" stroke-dasharray="1 5" stroke-width="2"/>
      <path d="M51 0V{h}M749 0V{h}" opacity=".3"/>
    </g>
    <g fill="none" stroke="#ab6a2f" opacity=".19">
      <circle cx="704" cy="7" r="137" stroke-width="6" stroke-dasharray="103 5 31 3 161 7"/>
      <circle cx="705" cy="9" r="132" stroke-width="2"/>
      <circle cx="589" cy="124" r="7" fill="#b17744"/><circle cx="604" cy="139" r="3" fill="#b17744"/>
    </g>
    <g transform="rotate(-3 92 96)">
      {_text(86, 106, "Back of the napkin", 37, font=PEN, weight=600)}
      <path d="M84 121Q220 109 386 119L259 124" fill="none" stroke="#d66747" stroke-width="3" stroke-linecap="round"/>
    </g>
    <path d="M83 {h - 83} q16 -28 26 0t26 0t26 0t26 0" fill="none" stroke="#db7851" stroke-width="3"/>
    {_text(710, h - 74, "MATH CLI   /   " + count, 15, align="end", spacing=2)}
    '''


def _receipt(h, count, *, answers=True):
    teeth = "l8 -8 8 8 " * 40
    bars = "".join(
        f'<rect x="{150 + i * 5}" y="{h - 109}" width="{1 + (i * 7) % 4}" height="39"/>'
        for i in range(68)
        if i % 7 != 4
    )
    return f'''
    <path d="M0 9{teeth} V{h - 9} {"l-8 8 -8 -8 " * 40} Z" fill="#fffdf5"/>
    {_text(320, 71, "MATH CLI", 42, align="middle", spacing=7, weight=800)}
    {_text(320, 105, "C A L C U L A T I O N   R E C E I P T", 15, align="middle")}
    <path d="M44 129h552M44 {h - 210}h552" stroke="currentColor" stroke-width="2" stroke-dasharray="7 6"/>
    {_text(46, 161, "ITEM", 16, weight=700, spacing=3)}
    {_text(592, 161, "RESULT", 16, weight=700, align="end", spacing=3)}
    {_text(46, h - 152, "ITEMS   " + count, 21, weight=700)}
    <g transform="rotate(-6 500 {h - 150})">
      <rect x="424" y="{h - 182}" width="165" height="50" rx="5" stroke="#ad3926" stroke-width="3" fill="none"/>
      {_text(507, h - 148, "CHECKED" if answers else "DRAFT", 23, align="middle", weight=700, color="#ad3926", spacing=3)}
    </g>
    <g fill="currentColor">{bars}</g>
    {_text(320, h - 37, "THANK YOU FOR DOING THE MATH", 15, align="middle", spacing=2)}
    '''


def _printer(h, count):
    return f'''
    <defs>
      <pattern id="feed" width="48" height="48" patternUnits="userSpaceOnUse">
        <circle cx="24" cy="24" r="10" fill="#415e54"/>
        <circle cx="24" cy="26" r="10" fill="#2a4038"/>
      </pattern>
      <pattern id="stripe" width="800" height="84" patternUnits="userSpaceOnUse">
        <rect width="800" height="42" fill="#dcebdd"/>
      </pattern>
    </defs>
    <rect width="800" height="{h}" fill="#fffef6"/>
    <rect x="50" width="700" height="{h}" fill="url(#stripe)"/>
    <rect width="48" height="{h}" fill="url(#feed)"/>
    <rect width="48" height="{h}" fill="url(#feed)" transform="translate(752 0)"/>
    <path d="M50 0V{h}M750 0V{h}M0 9h800M0 {h - 9}h800" fill="none" stroke="#619071" stroke-width="2" stroke-dasharray="4 4"/>
    {_text(78, 72, "MATH CLI   //   LINE PRINTER", 22, spacing=2, weight=700)}
    {_text(722, 72, "SYS 01", 20, align="end", color="#a04c39")}
    <path d="M76 93H724M76 {h - 85}H724" stroke="currentColor" stroke-dasharray="12 5"/>
    {_text(79, h - 46, "*** END OF LISTING ***", 18, spacing=2)}
    {_text(719, h - 46, count + (" RECORD" if count == "001" else " RECORDS"), 18, align="end")}
    '''


def _blueprint(h, count):
    return f'''
    <defs>
      <pattern id="grid" width="100" height="100" patternUnits="userSpaceOnUse">
        <path d="M0 0H100V100H0Z" stroke="#64c8fc" opacity=".28" fill="none"/>
        <path d="M20 0V100M40 0V100M60 0V100M80 0V100M0 20H100M0 40H100M0 60H100M0 80H100"
          stroke="#64c8fc" opacity=".11" fill="none"/>
      </pattern>
    </defs>
    <rect width="800" height="{h}" fill="#0b3860"/>
    <rect width="800" height="{h}" fill="url(#grid)"/>
    <g stroke="#99e1ff" fill="none" stroke-width="1.5">
      <rect x="35" y="35" width="730" height="{h - 70}"/>
      <path d="M18 35h38M35 18v38M745 35h38M765 18v38M18 {h - 35}h38M35 {h - 56}v38M745 {h - 35}h38M765 {h - 56}v38"/>
      <path d="M35 {h - 110}h730M550 {h - 110}v75M65 124H735"/>
      <circle cx="695" cy="82" r="27"/><path d="M655 82h80M695 45v74M676 101l38 -38"/>
    </g>
    {_text(71, 95, "FIG. 01   /   CALCULATIONS", 24, weight=700, spacing=3)}
    {_text(66, h - 65, "MATH CLI   +   DRAFTING TABLE", 17, spacing=2)}
    {_text(735, h - 64, "QTY  " + count, 20, align="end", weight=700, color="#ffe194")}
    '''


def render(rows: list[dict], style: str, form: str = "pretty", *, offset: int = 0) -> str:
    if not rows or style not in STYLES:
        raise ValueError("Choose at least one calculation and a paper style")
    width, inset, start, footer, color, backdrop = {
        "napkin": (800, 91, 205, 174, "#20447b", _napkin),
        "receipt": (640, 48, 214, 210, "#252927", _receipt),
        "printer": (800, 80, 152, 130, "#1f4334", _printer),
        "blueprint": (800, 72, 190, 168, "#edfaff", _blueprint),
    }[style]
    napkin = style == "napkin"
    font = PEN if napkin else MONO
    col = width - 2 * inset
    label = 0 if napkin else 68
    one = len(rows) == 1
    cmd_size = (39 if one else 32) if napkin else (30 if one else 24)
    count = f"{len(rows):03d}"
    body = []
    y = start
    for i, row in enumerate(rows):
        if y > 60_000:
            raise ValueError("This image is too long. Share a smaller range or choose text.")
        if i:
            if not napkin:
                body.append(
                    f'<path d="M{inset} {y - 35}h{col}" stroke="currentColor" opacity=".3" stroke-dasharray="4 6"/>'
                )
            y += 14
        if not napkin:
            body.append(
                _text(
                    inset,
                    y,
                    f"{offset + i + 1:03d}",
                    17,
                    color="#92defd" if style == "blueprint" else "#68776d",
                )
            )
        command = format_equation(row["command"], form)
        for line in _lines(command, int((col - label) / (cmd_size * (0.78 if napkin else 0.64)))):
            body.append(_text(inset + label, y, line, cmd_size, font=font, fit=col - label))
            y += ceil(cmd_size * 1.35)
        if "result" not in row:
            y += 45
            continue
        answer = clean(display_result(row["result"]))
        if "=" in command and command.rsplit("=", 1)[1].strip() == answer:
            # An assignment like width = 12 already shows its answer.
            y += 45
            continue
        prefix = "→ " if "=" in command else "= "
        # Scale ordinary long answers to a single line before wrapping.
        factor = 0.78 if napkin else 0.64
        answer_size = max(
            23,
            min(
                cmd_size + (12 if one else 5), int(col / (max(1, get_cwidth(answer) + 2) * factor))
            ),
        )
        y += 17
        if one and napkin:
            y += 32
        for line in _lines(prefix + answer, int(col / (answer_size * factor))):
            body.append(
                _text(
                    width - inset,
                    y,
                    line,
                    answer_size,
                    align="end",
                    weight=700,
                    font=font,
                    color="#ffe194" if style == "blueprint" else "currentColor",
                    fit=col,
                )
            )
            y += ceil(answer_size * 1.3)
        if napkin:
            body.append(
                f'<path d="M{width - inset - 165} {y - 25} q90 -9 169 -3" fill="none" stroke="#d66747" stroke-width="3"/>'
            )
        y += 19
    height = y + footer
    if height > 62_000:
        raise ValueError("This image is too long. Share a smaller range or choose text.")
    if style == "printer":
        height = ceil(height / 48) * 48
    stock = (
        _receipt(height, count, answers=any("result" in row for row in rows))
        if style == "receipt"
        else backdrop(height, count)
    )
    rotation = ' transform="rotate(-1 400 215)"' if napkin and height < 2100 else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" color="{color}" xml:space="preserve">'
        f"<title>{STYLES[style]} · {len(rows)}</title>{stock}"
        f"<g{rotation}>{''.join(body)}</g></svg>\n"
    )


def _height(svg: str) -> int:
    # Read the opening tag we emitted, never arbitrary XML or user input.
    return int(svg.split(' height="', 1)[1].split('"', 1)[0])


def _sheets(rows: list[dict], style: str, form: str):
    """Fit whole calculations onto pages without estimating text width twice."""
    offset = 0
    page = []
    previous = ""
    for row in rows:
        candidate = render(page + [row], style, form, offset=offset)
        if page and _height(candidate) > 1320:
            yield previous
            offset += len(page)
            page = []
            candidate = render([row], style, form, offset=offset)
        page.append(row)
        previous = candidate
    if previous:
        yield previous


def artwork(rows: list[dict], style: str, form: str, extension: str) -> bytes:
    """Keep SVG dependency free. Render requested PNG/PDF files locally."""
    if extension == "svg":
        return render(rows, style, form).encode()
    if extension not in {"png", "pdf"}:
        raise ValueError("Choose .svg, .png or .pdf for a paper style")

    import shutil

    # Fixed renderer and arguments. No shell or user-supplied SVG.
    import subprocess  # nosec B404
    import tempfile
    from pathlib import Path

    renderer = shutil.which("rsvg-convert")
    if not renderer or not Path(renderer).is_absolute():
        raise ValueError(
            "For PNG or PDF, install rsvg-convert (brew install librsvg) or save as .svg"
        )
    args = [renderer, "--format", extension]
    with tempfile.TemporaryDirectory(prefix="math-paper-") as scratch:
        payload = None
        if extension == "png":
            svg = render(rows, style, form)
            height = _height(svg)
            if height > 16_000:
                raise ValueError("Choose a shorter range for PNG or use a multi-page PDF")
            args += ["--zoom", "2" if height < 8000 else "1"]
            payload = svg.encode()
        else:
            if len(rows) > 5_000:
                raise ValueError("Share fewer rows or use a text format")
            for number, svg in enumerate(_sheets(rows, style, form)):
                if number >= 300:
                    raise ValueError("Over 300 pages. Choose a shorter range or share as text")
                page = Path(scratch) / f"page-{number}.svg"
                page.write_text(svg, encoding="utf-8")
                args.append(str(page))
        try:
            # Paths are generated inside our private directory.
            output = subprocess.run(  # nosec B603
                args, input=payload, capture_output=True, timeout=45, check=True
            ).stdout
        except (subprocess.SubprocessError, OSError) as exc:
            raise ValueError("Could not render this file. Try .svg or a shorter range.") from exc
        magic = b"%PDF-" if extension == "pdf" else b"\x89PNG\r\n\x1a\n"
        if not output.startswith(magic):
            raise ValueError("The renderer returned an invalid file. Try .svg instead.")
        return output
