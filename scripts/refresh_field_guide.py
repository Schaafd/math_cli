"""Refresh the packaged, offline text from the public Field Guide checkout."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "cli" / "articles.json"


def article(source: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    lines: list[str] = []
    fence = False

    def save() -> None:
        if sections:
            section = sections[next(reversed(sections))]
            section["body"] = "\n".join(lines).strip()
        lines.clear()

    for line in source.read_text("utf-8").splitlines():
        if line.startswith("~~~"):
            fence = not fence
            continue
        if fence:
            lines.append("    " + line.rstrip())
            continue
        if heading := re.fullmatch(r"## (.+) \{#([a-z0-9-]+)\}", line):
            save()
            name, anchor = heading.groups()
            if anchor in sections:
                raise ValueError(f"Repeated section in {source.name}")
            sections[anchor] = {"title": name, "body": ""}
            continue
        if line.startswith("::"):
            continue
        if re.fullmatch(r"\|[- |:]+\|", line):
            continue
        line = re.sub(r"\[([^\]]+)\]\((?:https?://|[a-z]+\.html|#)[^)]*\)", r"\1", line)
        line = line.removeprefix("### ").replace("**", "")
        if line.startswith("| "):
            line = "  " + "  ·  ".join(item.strip() for item in line.strip("|").split("|"))
        if line or (lines and lines[-1]):
            lines.append(line)
    save()
    if fence or not sections or any(not section["body"] for section in sections.values()):
        raise ValueError(f"Check the structure of {source.name}")
    if source.stem == "terminal":
        # The pinned checkout instructions must point at the release itself.
        # Ship a stable link in the installed copy to avoid a circular git pin.
        sections["install"]["body"] = (
            "Run `math --version` to see the installed version. For a fresh installation, "
            "use `math guide terminal --url` to get the versioned instructions."
        )
    return sections


def render(pages: Path) -> str:
    names = json.loads((pages / "source" / "chapters.json").read_text("utf-8"))
    articles = {}
    for name, *_ in names:
        if not re.fullmatch("[a-z]+", name):
            raise ValueError("Expected a chapter name")
        articles[name] = article(pages / "content" / (name + ".md"))
    return json.dumps(articles, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = render(args.pages)
    if args.check:
        if BUNDLE.read_text("utf-8") != text:
            raise SystemExit("Refresh the bundled Field Guide with scripts/refresh_field_guide.py.")
    else:
        BUNDLE.write_text(text, encoding="utf-8")
