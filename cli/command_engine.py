"""Shared execution rules for one-shot, interactive and scripted calculations."""

from __future__ import annotations

import re
import shlex
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from cli.command_parser import _argument_specs, coerce_argument_value, format_operation_usage
from cli.expression import EXTRA_FUNCTIONS, Expression
from core.arguments import QuotedText
from core.user_functions import get_function_registry
from core.variables import get_variable_store
from utils.history import HistoryManager
from utils.sessions import SessionManager, get_session_manager

DEFAULT_QUICK_COMMANDS = ("add", "subtract", "multiply", "divide", "power")
_ASSIGNMENT = re.compile(r"^([^\W\d]\w*)\s*=(?!=)(.*)$", re.DOTALL)
_ALIASES = {"avg": "mean", "average": "mean"}
_UNARY = {"sin", "cos", "tan", "sqrt", "abs", "factorial", "to_radians", "to_degrees"}
_SEQUENCES = {"rolling_mean", "merge_data", "time_series_analysis", "drop_column"}
_COMMAND_CATEGORIES = {
    "scripting",
    "data_analysis",
    "data_transform",
    "integration",
    "internal",
    "visualization",
}
_AGGREGATES = {
    "sum",
    "min",
    "max",
    "mean",
    "median",
    "mode",
    "product",
    "gcd",
    "lcm",
    "range",
    "count",
    "variance",
    "stdev",
    "std_dev",
    "pop_variance",
    "pop_std_dev",
}


@dataclass
class CommandExecution:
    command: str
    result: Any
    kind: str = "result"
    warning: str = ""


def split_unquoted(text: str, delimiter: str) -> list[str]:
    """Split pipeline/script separators, preserving the quoting for shlex."""
    start = 0
    quote = None
    escape = False
    segments = []
    for index, char in enumerate(text):
        if escape:
            escape = False
        elif char == "\\" and quote != "'":
            escape = True
        elif quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == delimiter:
            segments.append(text[start:index].strip())
            start = index + 1
    segments.append(text[start:].strip())
    return segments


class MathCommandEngine:
    """Run a complete calculation and record only its final result."""

    def __init__(
        self,
        plugin_manager: Any,
        operations_metadata: dict[str, dict[str, Any]],
        *,
        history: HistoryManager | None = None,
        session_manager: SessionManager | None = None,
        record_history: bool = True,
    ) -> None:
        self.plugin_manager = plugin_manager
        self.operations_metadata = operations_metadata
        self.record_history = record_history
        self.history = history if history is not None else HistoryManager(persistent=record_history)
        self.session_manager = session_manager
        self.last_result: Any = None
        self.synced_tape_revision = 0
        if record_history:
            self.session_manager = session_manager or get_session_manager()
            warning = self.sync_if_enabled()
            if warning:
                self.session_manager.warning = warning
            if (
                not self.session_manager.current_session
                and not self.session_manager.restore_last_session()
            ):
                self.session_manager.create_session(f"Session {datetime.now():%b %d, %H:%M}")
            self.restore_answer()

    def sync_if_enabled(self) -> str:
        if self.record_history and self.session_manager:
            from utils.drive import automatic

            before = self.session_manager.current_session
            warning = automatic(self.session_manager, self.history)
            after = self.session_manager.current_session
            if before is not after:
                self.restore_answer()
                # A fresh baseline alone should not clear informational lines
                # from the TUI. Refresh its visible tape only for changed rows.
                if (
                    (before or {}).get("id") != (after or {}).get("id")
                    or [r.get("id") for r in (before or {}).get("commands", [])]
                    != [r.get("id") for r in (after or {}).get("commands", [])]
                ):
                    self.synced_tape_revision += 1
            return warning
        return ""

    def restore_answer(self) -> None:
        """Switch the answer together with the active session, without replaying commands."""
        entries = self.session_manager.get_current_commands() if self.session_manager else []
        from core.workspace import restore

        workspace = (
            (self.session_manager.current_session or {}).get("workspace", {})
            if self.session_manager
            else {}
        )
        restore(workspace, replace=True)
        self.last_result = workspace.get("answer", entries[-1]["result"] if entries else None)
        store = get_variable_store()
        if self.last_result is not None:
            store.set("ans", self.last_result)
        elif store.has("ans"):
            store.delete("ans")

    def execute(self, raw_input: str) -> CommandExecution:
        if len(raw_input.encode("utf-8")) > 65_536:
            raise ValueError("Use up to 65,536 bytes in a calculator command")
        command = raw_input.strip()
        if not command:
            raise ValueError("No command entered")
        text = re.sub(r"(?i)^chain(?:\s+|$)", "", command)
        # A pipeline after the equals sign belongs to the function body.
        segments = [text] if text.startswith("def ") else split_unquoted(text, "|")
        if len(segments) > 64:
            raise ValueError("Use at most 64 pipeline steps")
        if not all(segments):
            raise ValueError("Expected a calculation on each side of '|'")

        self.sync_if_enabled()
        previous = self.last_result
        session_id = self.session_manager.current_session_id if self.session_manager else None
        try:
            for index, segment in enumerate(segments):
                result, kind = self._step(segment, previous, piped=index > 0)
                previous = result
                if kind == "variable":
                    name = shlex.split(segment)[1]
                    previous = get_variable_store().get(name)
        except (NameError, TypeError) as exc:
            raise ValueError(str(exc)) from exc

        if self.session_manager and self.session_manager.current_session_id != session_id:
            self.restore_answer()
            return CommandExecution(command, result, "import", self.sync_if_enabled())

        # Administrative confirmations should not replace a useful numeric answer.
        operation = text.split(maxsplit=1)[0]
        if len(segments) == 1:
            if operation in {"export_session", "export_vars", "export_funcs", "vars", "funcs"}:
                return CommandExecution(command, result, "info")
            if operation in {
                "def",
                "undef",
                "unset",
                "import_funcs",
                "import_vars",
                "import_session",
            }:
                store = get_variable_store()
                previous = store.get("ans") if store.has("ans") else None
            elif operation == "clear_vars":
                previous = None

        self.last_result = previous
        if previous is not None:
            get_variable_store().set("ans", previous)
        warnings = []
        if self.record_history and self.session_manager is not None:
            from core.workspace import snapshot

            workspace = snapshot()
            if previous is not result:
                workspace["answer"] = previous
            entry_id = uuid.uuid4().hex
            try:
                self.history.add_entry(command, result, entry_id=entry_id)
            except (OSError, TypeError, ValueError) as exc:
                warnings.append(f"History not saved. {exc}")
            try:
                self.session_manager.add_command(
                    command, result, workspace=workspace, entry_id=entry_id
                )
            except (OSError, TypeError, ValueError) as exc:
                warnings.append(f"Session not saved. {exc}")
            else:
                if warning := self.sync_if_enabled():
                    warnings.append(warning)
        return CommandExecution(
            command, result, "chain" if len(segments) > 1 else kind, " ".join(warnings)
        )

    def _step(self, text: str, previous: Any, *, piped: bool) -> tuple[Any, str]:
        if not piped and any(c in text for c in "<>=≤≥≠"):
            first = text.split(maxsplit=1)[0]
            if first not in self.operations_metadata and not get_function_registry().exists(first):
                from core.lab_formula import direct

                relation = direct(text)
                if relation is not None:
                    return self._invoke(*relation), "command"
        assignment = _ASSIGNMENT.match(text)
        if assignment:
            name, expression = assignment.groups()
            self._validate_name(name)
            expression = expression.strip()
            first = expression.split(maxsplit=1)[0] if expression else ""
            if (
                first in self.operations_metadata
                and self._inline_operation(first)
                and not self.should_treat_as_expression(expression, self.operations_metadata)
            ):
                value, _ = self._step(expression, previous, piped=False)
            else:
                value = self._evaluate(expression, previous)
            get_variable_store().set(name, value)
            return value, "assignment"

        parts = shlex.split(text)
        if not parts:
            raise ValueError("No command entered")
        operation, args = parts[0], parts[1:]
        is_function = get_function_registry().exists(operation)

        if operation == "persist" and len(args) == 1:
            return self.plugin_manager.execute_operation(operation, *args), "variable"

        if operation in ("set", "persist") and len(args) >= 2:
            name, value = args[0], " ".join(args[1:])
            self._validate_name(name.removeprefix("$"))
            literal = text.split(maxsplit=2)[2]
            if literal.startswith(("'", '"')) and len(args) == 2:
                value = QuotedText(args[1])
            elif (
                value.startswith("$")
                or value == "ans"
                or get_variable_store().has(value)
                or self.operations_metadata.get(value, {}).get("category") == "constants"
                or self.should_treat_as_expression(value, self.operations_metadata)
            ):
                value = self._evaluate(value, previous)
            return self.plugin_manager.execute_operation(operation, name, value), "variable"

        if (
            operation in _UNARY
            and args
            and args[0] != "+"
            and not args[0].startswith("(")
            and operation in self.operations_metadata
        ):
            # Unambiguous single-argument commands may take an expression, e.g. sin pi / 2.
            if not piped or any(value in ("ans", "$", "$ans") for value in args):
                return self._invoke(
                    operation, [self._evaluate(" ".join(args), previous)]
                ), "command"
        if not is_function and self.should_treat_as_expression(text, self.operations_metadata):
            return self._evaluate(text, previous), "expression"

        if operation not in self.operations_metadata and not is_function:
            missing = self.plugin_manager.unavailable_operation(operation)
            if missing:
                raise ValueError(missing[1])
            raise ValueError(f"Unknown operation: {operation}")
        if operation == "def":
            header, separator, body = text.partition("=")
            if separator:
                args = [*shlex.split(header)[1:], "=", body.strip()]
            return self.plugin_manager.execute_operation(operation, *args), "command"

        literal = getattr(self.plugin_manager.operations.get(operation), "preserve_literals", False)
        # Expand ans only inside the data-only formula grammar, after
        # splitting commands. Stored text can never introduce a new step.
        placeholder = re.compile(r"(?<![\w$])(?:\$?ans)(?!\w)", re.IGNORECASE)
        inline_answer = literal and any(placeholder.search(a) for a in args)
        if piped and not inline_answer and not any(arg.lower() in ("ans", "$", "$ans") for arg in args):
            args.insert(0, "$")
        if literal:
            if len(args) > 1 and len(self.operations_metadata[operation]["args"]) == 1:
                args = [" ".join(args)]
            if len(args) > 4:
                raise ValueError("Check the number of formula fields")
            values = [self._literal_field(arg, previous) for arg in args]
        elif operation in ("get", "unset", "undef", "eval"):
            values = args
        else:
            category = self.operations_metadata.get(operation, {}).get("category")
            arrays = (
                self.operations_metadata.get(operation, {}).get("alternate_args")
                or category in {"matrix", "statistics", "number_theory"}
                or operation
                in _SEQUENCES
                | {"divergence", "gradient", "laplacian", "plot_line", "plot_bar", "plot_data"}
            )
            values = []
            pending = []
            depth = 0
            for arg in args:
                if arrays and (pending or arg.startswith("[")):
                    pending.append(arg)
                    depth += arg.count("[") - arg.count("]")
                    if depth <= 0:
                        values.append(self._evaluate(" ".join(pending), previous))
                        pending.clear()
                        depth = 0
                elif arg.lower() in ("ans", "$", "$ans"):
                    values.append(self._previous(previous))
                else:
                    values.append(coerce_argument_value(arg))
            if pending:
                raise ValueError("Expected ']' to close the array")
        return self._invoke(operation, values), "command"

    def _literal_field(self, field: str, previous: Any) -> str:
        """Insert one snapshot of each reference after parsing command syntax."""
        from utils.results import SymbolicText

        remaining = 2048 - len(field.encode())

        def resolve(match):
            nonlocal remaining
            token = match[0]
            if token.lower() in {"$", "ans", "$ans"}:
                value = self._previous(previous)
            else:
                value = get_variable_store().get(token)
            saved = (
                value.details.get("operand", str(value))
                if isinstance(value, SymbolicText)
                else str(value)
            )
            part = saved if token == field else f"({saved})"
            remaining += len(token.encode()) - len(part.encode())
            if remaining < 0:
                raise ValueError("Use a shorter formula or a smaller saved value")
            return part

        if remaining < 0:
            raise ValueError("Use a shorter formula or a smaller saved value")
        pattern = r"(?<![\w$])(?:ans(?!\w)|\$[^\W\d]\w*|^\$)"
        return re.sub(pattern, resolve, field, flags=re.IGNORECASE)

    def _inline_operation(self, name: str) -> bool:
        category = self.operations_metadata.get(name, {}).get("category")
        return name in _SEQUENCES or category not in _COMMAND_CATEGORIES

    @staticmethod
    def _validate_name(name: str) -> None:
        if not name.isidentifier() or name.lower() == "ans":
            raise ValueError(f"Invalid or reserved variable name: {name}")

    @staticmethod
    def should_treat_as_expression(text: str, operations_metadata: dict) -> bool:
        stripped = text.strip()
        if not stripped:
            return False
        first, *rest = stripped.split(maxsplit=1)
        if first in operations_metadata:
            if not rest:
                return False
            if not operations_metadata[first].get("args"):
                return rest[0][0] in "+-*/%^!("
            return operations_metadata[first].get("category") != "calculus" and rest[0].startswith(
                "("
            )
        if first.isidentifier() and rest:
            return rest[0][0] in "+-*/%^!(×÷−"
        return (
            stripped[0] in "0123456789.+-($[π√−"
            or any(c in stripped for c in "+-*/%^!(),×÷−")
            or stripped == "ans"
            or get_variable_store().has(stripped)
        )

    @staticmethod
    def _previous(value: Any) -> Any:
        if value is None:
            raise ValueError("No previous result. Run a calculation first.")
        return value

    def _invoke(self, name: str, values: list) -> Any:
        info = self.operations_metadata.get(name)
        if (
            name in {"diagonal", "gradient", "laplacian"}
            and len(values) == 1
            and isinstance(values[0], (tuple, list))
        ):
            values = list(values[0])
        if info is not None:
            specs = _argument_specs(info)
            minimum = sum(spec["required"] for spec in specs)
            variadic = info.get("variadic", False)
            matches = len(values) >= minimum and (variadic or len(values) <= len(specs))
            if not matches:
                for form in info.get("alternate_args", ()):
                    if len(form) == len(values) or (
                        form[-1].startswith("*") and len(values) >= len(form)
                    ):
                        matches = True
                        break
            if not matches:
                raise ValueError(f"Usage: {format_operation_usage(name, info)}")
        if name in {"export_session", "import_session"} and self.session_manager is not None:
            operation = self.plugin_manager.operations.get(name)
            if getattr(operation, "__module__", "") == "plugins.export_plugin":
                return self.plugin_manager.execute_operation(
                    name, *values, session=self.session_manager
                )
        return self.plugin_manager.execute_operation(name, *values)

    def preview(self, source: str) -> Any:
        """Return a quick scalar preview, without executing a command or recording it.

        Never run user functions, plugin overrides, scripts, or I/O during editing.
        Incomplete expressions are normal here and are only reported on Enter.
        """
        source = source.strip()
        if not source or len(source) > 240 or "|" in source or source.startswith("/"):
            return None
        try:
            assignment = _ASSIGNMENT.match(source)
            if assignment:
                self._validate_name(assignment[1])
                source = assignment[2].strip()
                if not source:
                    return None
            operation, *args = source.split()
            if operation in _UNARY and args and args[0] != "+" and not args[0].startswith("("):
                value = self._evaluate(" ".join(args), self.last_result, preview=True)
                result = self._preview_call(operation, [value])
            elif self.should_treat_as_expression(source, self.operations_metadata):
                result = self._evaluate(source, self.last_result, preview=True)
            else:
                values = []
                for arg in args:
                    if arg in ("$", "ans", "$ans"):
                        values.append(self._previous(self.last_result))
                    elif arg.startswith("$"):
                        values.append(get_variable_store().get(arg))
                    else:
                        values.append(coerce_argument_value(arg))
                result = self._preview_call(operation, values)
            if type(result) in (int, float, complex) and len(str(result)) <= 36:
                return result
        except (ValueError, TypeError, ArithmeticError, NameError):
            pass
        return None

    def _preview_call(self, name: str, values: list) -> Any:
        operation = self.plugin_manager.operations.get(name)
        module = getattr(operation, "__module__", "")
        if not (
            module in {"plugins.core_math", "plugins.constants"}
            or module in {"plugins.statistics", "plugins.statistics_plugin"}
            and name in {"mean", "median", "sum", "min", "max"}
            or module in {"plugins.combinatorics", "plugins.number_theory_plugin"}
            and name == "factorial"
        ):
            raise ValueError("No preview for this operation")
        if any(type(value) not in (int, float, complex) for value in values):
            raise ValueError("Only numeric values are previewed")
        from core.numbers import require_number

        return require_number(operation.execute(*values))

    def _evaluate(self, source: str, previous: Any, *, preview: bool = False) -> Any:
        invoke = self._preview_call if preview else self._invoke

        def resolve(token: str) -> Any:
            if token in ("$", "ans", "$ans"):
                return self._previous(previous)
            store = get_variable_store()
            if store.has(token):
                return store.get(token)
            if self.operations_metadata.get(token, {}).get("category") == "constants":
                return invoke(token, [])
            raise ValueError(f"Unknown variable: {token}")

        def lookup(token: str) -> Any:
            value = resolve(token)
            if preview and type(value) not in (int, float, complex):
                raise ValueError("Only numeric values are previewed")
            return value

        def call(name: str, args: list) -> Any:
            if name in EXTRA_FUNCTIONS:
                return EXTRA_FUNCTIONS[name](*args)
            name = _ALIASES.get(name, name)
            if not self._inline_operation(name):
                raise ValueError(f"Use '{name}' as a command outside an expression")
            if name in _AGGREGATES and len(args) == 1 and isinstance(args[0], (list, tuple)):
                args = list(args[0])
            return invoke(name, args)

        return Expression(source, lookup, call).evaluate()
