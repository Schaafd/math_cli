"""Export utilities for Math Zen.

Provides various export formats for calculations, results, and sessions.
"""

import re

from utils.results import display_result
from core.workspace import restore, snapshot, validate_workspace
from utils.serialization import atomic_text_file, atomic_write_json, load_json
from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path


def _session_sections(data: Dict):
    """Use the same readable tape and names in both document formats."""
    if data.get("name"):
        yield "Session", [str(data["name"])]
    if data.get("variables"):
        yield (
            "Variables",
            [f"${name} = {display_result(value)}" for name, value in data["variables"].items()],
        )
    if data.get("functions"):
        functions = []
        for name, definition in data["functions"].items():
            signature = " ".join([name, *definition.get("parameters", [])])
            functions.append(f"def {signature} = {definition.get('body', '')}")
        yield "User-Defined Functions", functions
    if data.get("history"):
        yield (
            "Calculation History",
            [
                f"{entry['command']} = {display_result(entry['result'])}"
                if isinstance(entry, dict)
                else str(entry)
                for entry in data["history"]
            ],
        )


def _markdown_block(lines: List[str]) -> str:
    text = "\n".join(lines)
    # Keep a user's pasted backticks and literal markdown inside the block.
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


_TEX_ESCAPES = str.maketrans(
    {
        **{char: "\\" + char for char in "&%$#_{}"},
        "\\": r"\textbackslash{}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
)


def _latex_text(value: str) -> str:
    return r"\newline{}".join(line.translate(_TEX_ESCAPES) for line in value.splitlines())


class Exporter:
    """Base class for exporters."""

    def export(self, data: Any, filepath: str) -> None:
        """Export data to file.

        Args:
            data: Data to export
            filepath: Destination file path
        """
        raise NotImplementedError


class MarkdownExporter(Exporter):
    """Export calculations and results as Markdown."""

    def export_calculation(
        self, operation: str, args: List[str], result: Any, filepath: str
    ) -> None:
        """Export a single calculation.

        Args:
            operation: Operation name
            args: Operation arguments
            result: Calculation result
            filepath: Destination file path
        """
        content = self._format_calculation(operation, args, result)

        with open(filepath, "a", encoding="utf-8") as f:
            f.write(content + "\n\n")

    def _format_calculation(self, operation: str, args: List[str], result: Any) -> str:
        """Format a calculation as Markdown."""
        args_str = ", ".join(str(arg) for arg in args)
        return f"**{operation}**({args_str}) = `{result}`"

    def export_session(self, session_data: Dict, filepath: str) -> None:
        """Export entire session as Markdown.

        Args:
            session_data: Session data including history, variables, functions
            filepath: Destination file path
        """
        content = []
        content.append("# Math Zen Session")
        content.append(f"\n*Exported: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n")

        for heading, lines in _session_sections(session_data):
            content.extend([f"## {heading}", "", _markdown_block(lines), ""])

        with atomic_text_file(Path(filepath)) as f:
            f.write("\n".join(content))


class LaTeXExporter(Exporter):
    """Export calculations as LaTeX."""

    def export_calculation(
        self, operation: str, args: List[str], result: Any, filepath: str
    ) -> None:
        """Export a single calculation as LaTeX.

        Args:
            operation: Operation name
            args: Operation arguments
            result: Calculation result
            filepath: Destination file path
        """
        content = self._format_calculation(operation, args, result)

        with open(filepath, "a", encoding="utf-8") as f:
            f.write(content + "\n\n")

    def _format_calculation(self, operation: str, args: List[str], result: Any) -> str:
        """Format a calculation as LaTeX."""
        # Map common operations to LaTeX
        latex_ops = {
            "add": "+",
            "subtract": "-",
            "multiply": r"\times",
            "divide": r"\div",
            "power": "^",
            "sqrt": r"\sqrt",
        }

        if operation in latex_ops and len(args) == 2:
            op_symbol = latex_ops[operation]
            if operation == "power":
                return f"$${args[0]}^{{{args[1]}}} = {result}$$"
            else:
                return f"$${args[0]} {op_symbol} {args[1]} = {result}$$"
        elif operation == "sqrt" and len(args) == 1:
            return f"$$\\sqrt{{{args[0]}}} = {result}$$"
        else:
            # Fallback to text format
            args_str = ", ".join(str(arg) for arg in args)
            return f"$$\\text{{{operation}}}({args_str}) = {result}$$"

    def export_session(self, session_data: Dict, filepath: str) -> None:
        """Export entire session as LaTeX document.

        Args:
            session_data: Session data
            filepath: Destination file path
        """
        content = []
        content.append(r"\documentclass{article}")
        content.append(r"\usepackage{amsmath}")
        content.append(r"\title{Math Zen Session}")
        content.append(f"\\date{{{datetime.now().strftime('%Y-%m-%d')}}}")
        content.append(r"\begin{document}")
        content.append(r"\maketitle")

        for heading, lines in _session_sections(session_data):
            content.append(r"\section{" + heading + "}")
            content.append(r"\begin{enumerate}")
            for line in lines:
                content.append(r"\item \texttt{" + _latex_text(line) + "}")
            content.append(r"\end{enumerate}")

        content.append(r"\end{document}")

        with atomic_text_file(Path(filepath)) as f:
            f.write("\n".join(content))


class JSONExporter(Exporter):
    """Export data as JSON."""

    def export(self, data: Any, filepath: str, pretty: bool = True) -> None:
        """Export data as JSON.

        Args:
            data: Data to export (must be JSON serializable)
            filepath: Destination file path
            pretty: If True, use pretty printing
        """
        atomic_write_json(Path(filepath), data, indent=2 if pretty else None)

    def export_session(self, session_data: Dict, filepath: str) -> None:
        """Export session as JSON.

        Args:
            session_data: Session data
            filepath: Destination file path
        """
        # Add metadata
        export_data = {"exported_at": datetime.now().isoformat(), "version": "1.0", **session_data}
        self.export(export_data, filepath, pretty=True)


class SessionManager:
    """Manages session export and import."""

    def __init__(self):
        """Initialize session manager."""
        self.markdown_exporter = MarkdownExporter()
        self.latex_exporter = LaTeXExporter()
        self.json_exporter = JSONExporter()

    def export_session(self, session_data: Dict, filepath: str, format: str = "json") -> None:
        """Export session to file.

        Args:
            session_data: Session data including variables, functions, history
            filepath: Destination file path
            format: Export format ('json', 'markdown', 'latex')

        Raises:
            ValueError: If format is not supported
        """
        format = format.lower()

        if format == "json":
            self.json_exporter.export_session(session_data, filepath)
        elif format in ("markdown", "md"):
            self.markdown_exporter.export_session(session_data, filepath)
        elif format in ("latex", "tex"):
            self.latex_exporter.export_session(session_data, filepath)
        else:
            raise ValueError(f"Unsupported export format: {format}")

    def import_session(self, filepath: str) -> Dict:
        """Import session from JSON file.

        Args:
            filepath: Source file path

        Returns:
            Session data dictionary

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file is not valid JSON
        """
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Session file not found: {filepath}")

        try:
            data = load_json(path, portable=True)
            validate_workspace(data)
            if not {"variables", "functions", "history"}.intersection(data):
                raise ValueError("Expected variables, functions or calculation history")
            return data
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid session file: {exc}") from exc

    def get_session_data(self, session=None) -> Dict:
        data = snapshot(include_persistent=True)
        if session and session.current_session:
            data["name"] = session.current_session["name"]
            # A portable export is a separate copy, not a sync replica.
            data["history"] = [
                {key: value for key, value in row.items() if key != "id"}
                for row in session.get_current_commands()
            ]
        return data

    def restore_session(self, session_data: Dict, session=None) -> None:
        validate_workspace(session_data)
        if session and "history" in session_data:
            # Import into a separate tape. Never replay commands from a file.
            variables = dict(session_data.get("variables", {}))
            history = session_data["history"]
            if "bookmarks" in session_data and "total_entries" in session_data:
                history = list(reversed(history))
            workspace = {"variables": variables, "functions": session_data.get("functions", {})}
            if "ans" in variables:
                workspace["answer"] = variables.pop("ans")
            session.create_session(
                session_data.get("name") or "Imported", commands=history, workspace=workspace
            )
        else:
            restore(session_data)


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the global session manager instance.

    Returns:
        The global SessionManager instance
    """
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager
