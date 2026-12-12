import subprocess
import sys

import pytest

from cli.multiline_input import MultilineDetector, collect_multiline_input
from cli.script_runner import ScriptRunner
from core.variables import get_variable_store
from math_cli import main


def test_classic_ends_at_eof(monkeypatch):
    def end(_prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", end)
    with pytest.raises(EOFError):
        collect_multiline_input()


def test_continuation_ignores_quoted_brackets_and_supports_pipes():
    detector = MultilineDetector()
    assert not detector.needs_continuation('set label "a (new"')[0]
    assert detector.needs_continuation("2 + 3 |")[0]


def run_prompt(text, *options):
    return subprocess.run(
        [sys.executable, "-m", "math_cli_app", "--classic-interactive", *options],
        text=True,
        input=text,
        capture_output=True,
        timeout=5,
    )


def test_classic_and_screen_reader_use_calculator_rules():
    result = run_prompt(
        "x = 7 + 9\nmultiply $x 2\nans/2 | add 2\n!1\ndivide 1 0\nans\nquit\n",
        "--screen-reader",
    )
    assert result.returncode == 0
    assert not result.stderr and "\x1b" not in result.stdout
    assert "Result: 32" in result.stdout
    assert "Result: 18" in result.stdout
    assert "Result: 11" in result.stdout
    assert "zero" in result.stdout and "Unexpected error" not in result.stdout


def test_classic_reloads_the_answer_for_each_session():
    result = run_prompt(
        "session new first\n2+2\nsession new second\n2+5\nsession open first\nans * 10\nquit\n",
        "--no-color",
    )
    assert "Result: 40" in result.stdout
    assert "Unexpected error" not in result.stdout


def test_script_engine_understands_expressions_chains_and_quotes(operations):
    calc = ScriptRunner(operations)
    result = calc.run_script_string('x = 3\n$x^2 | multiply 2\nans + 4\nderivative "x^2 + 4*x" x')
    assert result["success"], result["error"]
    assert result["outputs"] == ["3", "18", "22", "2*x + 4"]
    assert not get_variable_store().has("x")


def test_eval_preserves_semicolons_inside_quotes(capsys):
    assert main(["eval", 'set label "a;b"; get label']) == 0
    assert capsys.readouterr().out.strip() == "Result: a;b"


def test_script_error_is_not_a_successful_result(tmp_path, capsys):
    script = tmp_path / "with spaces.mathcli"
    script.write_text("set private 2\ndivide 1 0")
    assert main(["run", str(script)]) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "line 2" in captured.err and "zero" in captured.err
    assert not get_variable_store().has("private")


def test_script_does_not_clear_outer_scope(operations):
    get_variable_store().set("outer", 100)
    result = ScriptRunner(operations).run_script_string("set tmp 3\nclear_vars\nset local 2")
    assert result["success"]
    assert get_variable_store().get("outer") == 100
    assert not get_variable_store().has("local")


def test_clear_vars_boolean_and_persistent_deletion(operations):
    operations.execute_operation("persist", "cost", 5)
    operations.execute_operation("unset", "cost")
    assert not get_variable_store().has("cost")
    operations.execute_operation("persist", "cost", 6)
    operations.execute_operation("clear_vars", "false")
    assert get_variable_store().get("cost") == 6
    operations.execute_operation("clear_vars", "true")
    assert not get_variable_store().has("cost")


def test_closed_pipe_does_not_spin_or_print_terminal_prompts():
    result = run_prompt("2 + 3 |\nmultiply 4\nans/2\n", "--no-animations")
    assert result.returncode == 0
    assert not result.stderr
    assert result.stdout.splitlines() == ["Result: 20", "Result: 10"]


def test_classic_help_fits_one_screen_without_made_up_examples():
    result = run_prompt("help\nhelp log\nhelp derivative\nquit\n", "--screen-reader")
    assert result.returncode == 0
    assert "log <n> [<base>]" in result.stdout
    assert "derivative <expression> <variable>" in result.stdout
    assert "derivative 10 5" not in result.stdout
    assert len(result.stdout.splitlines()) <= 30
    assert "\x1b" not in result.stdout
    assert not result.stderr


def test_classic_slash_alone_does_not_destroy_the_prompt():
    result = run_prompt("/\n6*7\nquit\n")
    assert result.returncode == 0
    assert "Result: 42" in result.stdout
    assert "list index" not in result.stdout


def test_classic_toolbar_fits_terminal_and_long_multiline_result(monkeypatch):
    from cli.keybindings import get_bottom_toolbar_text
    from prompt_toolkit.utils import get_cwidth

    for width in (32, 65, 112):
        monkeypatch.setenv("COLUMNS", str(width))
        text = get_bottom_toolbar_text("wave" * 60 + "\nchart")
        assert "\n" not in text
        assert get_cwidth(text) <= width
        assert "Ctrl+D" in text


@pytest.mark.parametrize(
    "source,answer",
    [
        ("eval 'add 2 3; ans * 2' | divide 2", 5),
        ("eval '42' | add 1", 43),
        ("eval 'mean 1 2 3' | multiply 4", 8),
    ],
)
def test_eval_keeps_result_type_and_can_continue_a_calculation(main_engine, source, answer):
    assert main_engine.execute(source).result == answer


@pytest.fixture
def main_engine(operations):
    from cli.command_engine import MathCommandEngine

    return MathCommandEngine(operations, operations.get_operations_metadata(), record_history=False)


def test_nested_script_uses_same_plugins_and_verbose_mode_stays_in_result(
    operations, tmp_path, capsys
):
    from core.base_operations import MathOperation

    class Twice(MathOperation):
        name = "user_twice"
        args = ["value"]
        help = "Double a value"

        @classmethod
        def execute(cls, value):
            return value * 2

    operations.register_operation(Twice)
    path = tmp_path / "test.mathcli"
    path.write_text("user_twice 21")
    assert operations.execute_operation("eval", "user_twice 7") == 14
    result = operations.execute_operation("run", str(path), True)
    assert "user_twice 21" in result and "42" in result
    assert not capsys.readouterr().out


def test_recursive_script_stops_with_short_diagnostic_and_recovers(tmp_path, operations):
    source = tmp_path / "loop.mathcli"
    source.write_text(f'run "{source}"')
    with pytest.raises(ValueError) as error:
        operations.execute_operation("run", str(source))
    assert "recursive" in str(error.value).lower()
    assert len(str(error.value)) < 500
    source.write_text("7*6")
    assert "42" in operations.execute_operation("run", str(source))


def test_run_rejects_unknown_verbose_flags(operations, tmp_path):
    script = tmp_path / "single.mathcli"
    script.write_text("6 * 7")
    with pytest.raises(ValueError, match="verbose"):
        operations.execute_operation("run", str(script), "sometimes")


def test_classic_screen_reader_keeps_names_literal_and_avoids_tables():
    result = run_prompt(
        'session new "[red] Test"\n0.1+0.2\nbookmark save 1 Bill split\n'
        "session current\nsessions\nhistory\nhistory 1\nbookmark list\nbookmark get Bill split\n"
        "bookmark delete Bill split\nquit\n",
        "--screen-reader",
    )
    assert result.returncode == 0 and not result.stderr
    assert "Invalid bookmark command" not in result.stdout
    assert "Bill split" in result.stdout
    assert result.stdout.count("[red] Test") >= 3
    assert "0.30000000000000004" not in result.stdout
    assert not set("╭╮┌─┃│╰╯").intersection(result.stdout)


def test_classic_quoted_export_path_resolves_home(tmp_path, monkeypatch):
    import io
    from utils.visual import preferences

    monkeypatch.setattr(preferences, "colors_enabled", False)
    monkeypatch.setattr(preferences, "animations_enabled", False)
    work = tmp_path / "elsewhere"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setattr(sys, "stdin", io.StringIO('5*8\nexport json "~/work log.json"\nquit\n'))
    assert main(["--classic-interactive"]) == 0
    assert (tmp_path / "work log.json").is_file()
    assert not (work / "~").exists()


def test_classic_completion_matches_commands_in_the_prompt(operations):
    from cli.autocompletion import MathOperationCompleter
    from prompt_toolkit.document import Document

    completer = MathOperationCompleter(operations.get_operations_metadata(), classic=True)

    def complete(text):
        return [c.text for c in completer.get_completions(Document(text), None)]

    assert "session" in complete("sess")
    assert "/session" in complete("/sess")
    assert "open" in complete("session op")
    assert "theme" in complete("th")
    assert "/settings" not in complete("/s")
    assert "/focus" not in complete("/")
    assert "sqrt" in complete("help sq")


@pytest.mark.parametrize("contrast, expected", [(False, "ocean"), (True, "high-contrast")])
def test_classic_restores_palette_and_contrast_at_startup(monkeypatch, contrast, expected):
    import io
    from utils.config import get_config
    from utils import themes, visual

    assert get_config().update({"theme": "ocean", "high_contrast": contrast})
    selected = []
    monkeypatch.setattr(themes, "apply_theme_to_visual", lambda name: selected.append(name) or True)
    monkeypatch.setattr(visual.preferences, "colors_enabled", False)
    monkeypatch.setattr(visual.preferences, "animations_enabled", False)
    monkeypatch.setattr(sys, "stdin", io.StringIO("quit\n"))
    assert main(["--classic-interactive"]) == 0
    assert selected == [expected]


def test_classic_theme_does_not_claim_success_when_save_fails(tmp_path):
    config = tmp_path / "math_cli" / "config.json"
    config.parent.mkdir()
    config.write_text("{")
    result = run_prompt("theme set forest\nquit\n", "--screen-reader")
    assert "Theme changed" not in result.stdout
    assert "config.json" in result.stdout
    assert config.read_text() == "{"
