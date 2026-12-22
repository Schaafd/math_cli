"""Local, user-initiated voice entry. No audio reaches the terminal."""

from __future__ import annotations

import json
import subprocess  # nosec B404

from core.spoken import formula

USAGE = """Speak to Calculate

  math speak                         Open the Mac microphone panel
  math speak 'one third plus two fifths'
  math speak --insert 'x squared plus two x equals three'
  math -i                            Esc V inserts at the cursor, /speak starts a draft

Review the formula before using it. The command never runs scripts, changes
variables or writes history. --insert prints only the formula. Use a quoted
transcript with any terminal. Live listening requires the Math Zen Mac app
with on-device US English recognition and microphone access."""


def listen() -> str:
    from utils.typesetting import renderer

    try:
        binary = renderer(voice=True)
        # A new panel must be visible. The user presses Start and approves
        # only the formula returned to this process. No shell, files or URL.
        process = subprocess.run(  # nosec B603
            [str(binary), "--speak-input"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=150,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise ValueError("Voice panel timed out. Your calculation was left alone.") from None
    except OSError:
        raise ValueError("Could not open Math Zen. Try typing a transcript.") from None
    if process.returncode == 2:
        raise ValueError("Voice input cancelled.")
    try:
        if process.returncode or len(process.stdout) > 4096:
            raise ValueError
        reply = json.loads(process.stdout)
        draft = reply["formula"]
        # Accept only a canonical mathematical expression, never commands.
        if (
            isinstance(draft, str)
            and draft
            and len(draft.encode()) <= 512
            and formula(draft) == draft
        ):
            return draft
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    raise ValueError("No usable formula came back from Math Zen. Type a phrase or try again.")


def draft(args: list[str]) -> str:
    if not args:
        return listen()
    text = formula(" ".join(args))
    if not text:
        raise ValueError("Try a formula like 'x squared plus two x' or 'fifteen times eight'.")
    return text


def preview(args: list[str], *, plain: bool = False) -> str:
    insertion = args[:1] == ["--insert"]
    text = draft(args[1:] if insertion else args)
    if insertion or any(c in text for c in ",;<>="):
        return text

    # Do not feed a transcript to a command interpreter. Exact handles
    # arithmetic and symbolic input through its data-only grammar.
    from core.zen_symbolic import calculate

    result = calculate("exact", [text])
    if plain:
        return result["answer"]
    rows = [text, "= " + result["answer"]]
    if decimal := result.get("decimal"):
        rows.append("= " + decimal)
    elif estimate := result.get("approximation"):
        rows.append("≈ " + estimate)
    if note := result.get("note"):
        rows.append(note)
    return "\n".join(rows)
