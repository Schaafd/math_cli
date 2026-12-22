"""Use the installed Mac companion for the exact same math as the iPhone.

Only the explicitly selected expressions and optional answers cross stdin. The
native renderer has no filename, session, CLI history or command to run.
"""

from __future__ import annotations

import json
import os
import plistlib
import subprocess  # nosec B404
import sys
from pathlib import Path

STYLES = {"ivory": "Ivory paper", "midnight": "Midnight paper", "clear": "Transparent ink"}
_mac = sys.platform == "darwin"
_directories = (Path.home() / "Applications", Path("/Applications"))
_SIGNATURES = {"pdf": b"%PDF-", "png": b"\x89PNG\r\n\x1a\n", "tex": b"\\documentclass"}


def renderer(*, voice: bool = False) -> Path:
    """Find a compatible signed app in an Applications folder, never via PATH."""
    if _mac:
        for parent in _directories:
            app = parent / "Math Zen.app"
            binary = app / "Contents/MacOS/Math Zen"
            try:
                if not binary.is_file() or not os.access(binary, os.X_OK):
                    continue
                if app.is_symlink() or binary.resolve() != parent.resolve() / binary.relative_to(
                    parent
                ):
                    continue
                info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
                if not isinstance(info, dict) or (
                    info.get("CFBundleIdentifier") != "com.codingzen.MathCLI.Quick"
                    or info.get("CFBundleExecutable") != "Math Zen"
                    or info.get("MathZenEquationRenderer") != 1
                    or (voice and info.get("MathZenVoiceEntry") != 1)
                ):
                    continue
                check = subprocess.run(  # nosec B603
                    ["/usr/bin/codesign", "--verify", "--strict", "--deep", str(app)],
                    check=False,
                    capture_output=True,
                    timeout=10,
                )
                if check.returncode == 0:
                    return binary
            except (OSError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError):
                continue
    if voice:
        raise ValueError(
            "Install the latest Math Zen Mac app in Applications for live speech. "
            "To enter a transcript anywhere, use math speak 'two plus three'."
        )
    raise ValueError(
        "Install the latest Math Zen Mac companion in Applications for rendered math. "
        "Use 'math share latex' for plain LaTeX on any platform."
    )


def render(rows: list[dict], style: str, extension: str) -> bytes:
    """Produce a local image, paginated vector PDF or complete TeX document."""
    if style not in STYLES or extension not in _SIGNATURES:
        raise ValueError("Choose ivory, midnight or clear with a .png, .pdf or .tex file")
    if not 1 <= len(rows) <= 500:
        raise ValueError("Choose between 1 and 500 calculations for a rendered document")
    selected = []
    for row in rows:
        item = {"expression": str(row["command"])}
        if "result" in row:
            value = row["result"]
            # NumPy's display string rounds entries and can silently elide the
            # middle rows. Use the saved numbers even when print settings differ.
            if (
                type(value).__module__.split(".", 1)[0] == "numpy"
                and type(value).__name__ == "ndarray"
            ):
                # The renderer allows 8192 bytes per line. Even single-digit
                # elements and their separators could not fit beyond this.
                if value.size > 4096:
                    raise ValueError("This array is too large for a page. Share a smaller matrix.")
                value = value.tolist()
            item["answer"] = str(value)
        selected.append(item)
    payload = json.dumps(
        {"style": style, "format": extension, "rows": selected}, ensure_ascii=False
    ).encode()
    if len(payload) > 1_000_000:
        raise ValueError("Choose fewer calculations or use 'math share latex' for text")
    command = [str(renderer()), "--render-equations"]
    try:
        result = subprocess.run(  # nosec B603
            command, input=payload, check=False, capture_output=True, timeout=45
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("The Math Zen Mac renderer did not finish. Try fewer rows.") from exc
    if result.returncode == 3:
        raise ValueError("These calculations fill multiple pages. Use a PDF or a shorter range.")
    if result.returncode or not result.stdout.startswith(_SIGNATURES[extension]):
        raise ValueError("Math Zen could not typeset this selection. Use fewer rows or share text.")
    return result.stdout
