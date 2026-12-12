"""File and inline scripts share the current calculator's plugins."""

from typing import Any

from cli.command_engine import split_unquoted
from cli.script_runner import ScriptRunner
from core.base_operations import MathOperation
from utils.results import display_result


class RunScriptOperation(MathOperation):
    name = "run"
    args = ["script_path", "?verbose"]
    help = "Run a .mathcli file. Pass true to see each step."
    category = "scripting"

    @classmethod
    def execute(cls, script_path: str, verbose=False, *, manager=None) -> str:
        flag = str(verbose).lower()
        if flag not in {"true", "false", "yes", "no", "1", "0"}:
            raise ValueError("Use true or false for verbose")
        trace: list[str] = []
        runner = ScriptRunner(manager, log=trace.append)
        result = runner.run_script(script_path, verbose=flag in {"true", "yes", "1"})
        count = result["lines_executed"]
        if not result["success"]:
            raise ValueError(f"Script failed after {count} commands:\n{result['error']}")
        noun = "command" if count == 1 else "commands"
        summary = f"Script completed · {count} {noun}"
        if count and not trace:
            trace.append(f"  = {display_result(runner.last_value)}")
        return "\n".join([summary, *trace])


class EvalOperation(MathOperation):
    name = "eval"
    args = ["script_content"]
    help = "Evaluate a sequence, e.g. eval 'set x 10; add $x 5'"
    category = "scripting"

    @classmethod
    def execute(cls, script_content: str, *, manager=None) -> Any:
        source = "\n".join(split_unquoted(str(script_content), ";"))
        runner = ScriptRunner(manager)
        result = runner.run_script_string(source)
        if not result["success"]:
            raise ValueError(f"Script failed:\n{result['error']}")
        return runner.last_value if result["outputs"] else "Script completed (no output)"
