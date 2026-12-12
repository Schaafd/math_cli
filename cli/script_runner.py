"""Execute .mathcli files with the same grammar as interactive input."""

from __future__ import annotations

from contextvars import ContextVar
import shlex
from typing import Callable
from pathlib import Path

from cli.command_engine import MathCommandEngine
from core.plugin_manager import PluginManager
from core.variables import get_variable_store


_running_files: ContextVar[tuple[Path, ...]] = ContextVar("running_files", default=())


class ScriptRunner:
    def __init__(
        self, plugin_manager: PluginManager | None = None, *, log: Callable[[str], None] = print
    ):
        self.log = log
        self.last_value = None
        self.plugin_manager = plugin_manager or PluginManager()
        if plugin_manager is None:
            self.plugin_manager.discover_plugins()
        self.engine = MathCommandEngine(
            self.plugin_manager, self.plugin_manager.get_operations_metadata(), record_history=False
        )

    @staticmethod
    def parse_line(line: str) -> tuple[str, list[str]] | None:
        """Return unquoted command arguments for clients that inspect scripts."""
        if not line.strip() or line.lstrip().startswith("#"):
            return None
        op, *args = shlex.split(line)
        return op, args

    def execute_line(self, line: str, line_number: int) -> str | None:
        if not line.strip() or line.lstrip().startswith("#"):
            return None
        try:
            self.last_value = self.engine.execute(line).result
            return str(self.last_value)
        except Exception as exc:
            raise RuntimeError(f"Error on line {line_number}: {line.strip()}\n  {exc}") from exc

    def run_script(self, script_path: str, verbose: bool = False) -> dict:
        active = _running_files.get()
        path = Path(script_path).expanduser()
        if active and not path.is_absolute():
            path = active[-1].parent / path
        path = path.resolve()
        if path in active:
            return self._report([], f"Recursive script call to {path.name}")
        if len(active) >= 16:
            return self._report([], "Too many nested scripts")
        if not path.is_file():
            return self._report([], f"Script file not found: {path}")
        try:
            content = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            return self._report([], f"Failed to read script: {exc}")
        token = _running_files.set((*active, path))
        try:
            return self.run_script_string(content, verbose)
        finally:
            _running_files.reset(token)

    def run_script_string(self, script_content: str, verbose: bool = False) -> dict:
        store = get_variable_store()
        store.push_scope()
        self.engine.last_result = None
        self.last_value = None
        outputs = []
        try:
            for number, line in enumerate(script_content.splitlines(), 1):
                if verbose and line.strip() and not line.lstrip().startswith("#"):
                    self.log(f"[{number}] {line.strip()}")
                result = self.execute_line(line, number)
                if result is not None:
                    outputs.append(result)
                    if verbose:
                        self.log(f"  → {result}")
        except RuntimeError as exc:
            return self._report(outputs, str(exc))
        finally:
            store.pop_scope()
        return self._report(outputs)

    @staticmethod
    def _report(outputs: list[str], error: str | None = None) -> dict:
        return {
            "success": error is None,
            "lines_executed": len(outputs),
            "outputs": outputs,
            "error": error,
        }
