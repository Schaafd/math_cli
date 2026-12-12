"""Rebuild the terminal reference with python -m scripts.command_reference."""

from collections import defaultdict
from pathlib import Path
import sys

from cli.command_parser import format_operation_usage
from cli.examples import example_for
from core.plugin_manager import PluginManager

REFERENCE = Path(__file__).resolve().parents[1] / "docs/Core_Plugins.md"
HEADINGS = {
    "integration": "Import and export",
    "scripting": "Variables, functions and scripts",
    "control_flow": "Comparisons and logic",
    "visualization": "Charts",
    "complex": "Complex numbers",
    "data_transform": "Data transformations",
    "conversion": "Unit conversions",
    "matrix": "Matrices",
}


def install_group(manager, name):
    op = manager.operations[name]
    requirements = getattr(sys.modules[op.__module__], "REQUIRED_DEPENDENCIES", ())
    if not requirements or name in manager.duplicate_operations:
        return "Base"
    if set(requirements) == {"numpy"}:
        return "Scientific or Data"
    return "Data" if "pandas" in requirements else "Scientific"


def render() -> str:
    manager = PluginManager()
    manager.discover_plugins()
    if manager.get_unavailable_plugins():
        raise RuntimeError("Install all extras before rebuilding the reference.")
    groups = defaultdict(list)
    meta = manager.get_operations_metadata()
    for name, info in sorted(meta.items()):
        if name.startswith("_"):
            continue
        category = info["category"]
        heading = HEADINGS.get(category, category.replace("_", " ").capitalize())
        groups[heading].append(name)

    total = sum(map(len, groups.values()))
    lines = [
        "# Command reference",
        "",
        f"The full installation includes {total} operations. Use `math --list-plugins` to see what",
        "is available locally, or `math inverse --help` for one operation. In the workspace,",
        "press `Ctrl+F` to find a command and `Tab` to put its example in the editor.",
        "",
        "The examples are calculator input. Brackets around an argument in a signature",
        "make it optional. An ellipsis accepts more values. Scientific and Data refer to",
        "the `scientific` and `data` extras. The `all` extra includes both.",
        "",
        " | ".join(
            f"[{title}](#{title.lower().replace(',', '').replace(' ', '-')})"
            for title in sorted(groups)
        ),
        "",
        "## Example files and values",
        "",
        "Save the following as `measures.csv` and run `load_data measures.csv` before using",
        "a named table. Results from table operations stay in memory for this process.",
        "",
        "```csv",
        "city,day,units,cost",
        "A,Mon,2,5",
        "B,Tue,4,8",
        "A,Tue,6,13",
        "B,Mon,8,16",
        "```",
        "",
        "Examples that read variables or functions assume `radius = 12` or",
        "`def double x = multiply $x 2`. Export before using the matching import example.",
        "For `run`, save one calculation per line in `budget.mathcli`. File commands write",
        "to the paths shown. Review paths before pressing Enter.",
        "",
    ]
    for heading, names in sorted(groups.items()):
        lines.extend([f"## {heading}", "", "| Usage | Try it | Install |", "| --- | --- | --- |"])
        for name in names:
            info = meta[name]
            example = example_for(name, info)
            if not example:
                raise ValueError(f"Missing example for {name}")
            forms = format_operation_usage(name, info).split(" or ")
            usage = "<br>".join(f"`{form}`" for form in forms)
            lines.append(f"| {usage} | `{example}` | {install_group(manager, name)} |")
        lines.append("")
    lines.extend(
        ["---", "", "Rebuild with `python -m scripts.command_reference` from the checkout.", ""]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    REFERENCE.write_text(render(), encoding="utf-8")
