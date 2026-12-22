"""Execute .mathcli files with the same grammar as interactive input."""

from __future__ import annotations

import shlex
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

from cli.command_engine import MathCommandEngine, split_unquoted
from core.plugin_manager import PluginManager
from core.variables import get_variable_store
from utils.serialization import read_local
from utils.terminal import literal


@dataclass
class _ScriptBudget:
    # A nested run or eval shares the outer allowance.
    steps: int = 1024
    output_bytes: int = 2_000_000
    depth: int = 0


_budget: ContextVar[_ScriptBudget | None] = ContextVar("script_budget", default=None)
_running_files: ContextVar[tuple[Path, ...]] = ContextVar("running_files", default=())


class ScriptRunner:
    def __init__(
        self, plugin_manager: PluginManager | None = None, *, log: Callable[[str], None] = print
    ):
        self.log = (lambda line: print(literal(line))) if log is print else log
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
        if path.is_symlink():
            return self._report([], "Choose the original script instead of a link")
        path = path.resolve()
        if path in active:
            return self._report([], f"Recursive script call to {path.name}")
        if len(active) >= 16:
            return self._report([], "Too many nested scripts")
        if not path.is_file():
            return self._report([], f"Script file not found: {path}")
        try:
            content = read_local(path, 65_536).decode("utf-8-sig")
        except (OSError, ValueError) as exc:
            return self._report([], f"Failed to read script: {exc}")
        token = _running_files.set((*active, path))
        try:
            return self.run_script_string(content, verbose)
        finally:
            _running_files.reset(token)

    def run_script_string(self, script_content: str, verbose: bool = False) -> dict:
        if len(script_content.encode("utf-8")) > 65_536:
            return self._report([], "Script too long. Use up to 65,536 bytes.")
        budget = _budget.get() or _ScriptBudget()
        if budget.depth >= 12:
            return self._report([], "Too many nested scripts")
        entries = [
            (number, statement)
            for number, line in enumerate(script_content.splitlines(), 1)
            if line.strip() and not line.lstrip().startswith("#")
            for statement in split_unquoted(line, ";")
            if statement
        ]
        budget.steps -= sum(len(split_unquoted(line, "|")) for _, line in entries)
        if budget.steps < 0:
            return self._report([], "Use at most 1,024 steps across nested scripts.")
        store = get_variable_store()
        store.push_scope()
        token = _budget.set(budget)
        budget.depth += 1
        self.engine.last_result = None
        self.last_value = None
        outputs = []
        try:
            for number, line in entries:
                if verbose:
                    self.log(f"[{number}] {line}")
                result = self.execute_line(line, number)
                if result is not None:
                    budget.output_bytes -= len(result.encode("utf-8"))
                    if budget.output_bytes < 0:
                        return self._report(outputs, "Script output exceeds 2 MB.")
                    outputs.append(result)
                    if verbose:
                        self.log(f"  → {result}")
        except RuntimeError as exc:
            return self._report(outputs, str(exc))
        finally:
            budget.depth -= 1
            _budget.reset(token)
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
