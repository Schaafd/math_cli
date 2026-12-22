"""User-facing output of the actual console entry point."""

import pytest

from math_cli import main


@pytest.mark.parametrize(
    "args,expected",
    [
        (["-3 + 2"], "-1"),
        (["integral_exact", "exp(-x^2)", "x", "-inf", "inf"], "sqrt(pi)"),
        (["--exact", "-i"], "-I"),
        (["exact", "-i*x"], "-I*x"),
        (["-2", "^", "2"], "-4"),
        (["-.25"], "-0.25"),
        (["add", "-1e-3", "2"], "1.999"),
        (["--", "-5 * 2"], "-10"),
        (["-pi"], "-3.14159"),
        (["add 2 3"], "5"),
        ([".5"], "0.5"),
        (["1e3"], "1000"),
        (["log", "1"], "0"),
        (["round", "4.9"], "5"),
        (["sqrt(9)!"], "6"),
        (["10 | $*2 | add 5"], "25"),
        (["derivative", "x**2 + 2*x", "x"], "2*x + 2"),
        (["set", "label", "rise | fall"], "rise | fall"),
        (["matrix", "2", "2", "1", "2", "3", "4", "|", "trace"], "5"),
        (["eval", "set x 10; add $x 2"], "12"),
    ],
)
def test_shell_evaluation(args, expected, capsys):
    assert main(args) == 0
    result = capsys.readouterr()
    assert result.out.startswith("Result: ")
    assert expected in result.out
    assert not result.err


@pytest.mark.parametrize(
    "args,hint",
    [
        (["ad"], "add"),
        (["ad", "1", "-2"], "add"),
        (["--typo"], "--help"),
        (["add", "1"], "add <a> <b>"),
        (["mean"], "<values>"),
        (["sin()"], "angle"),
        (["5 +"], "expression"),
        (["x + 1"], "x"),
        (["ans"], "previous"),
        (["factorial", "2.5"], "integer"),
        (["--inter"], "--help"),
        (["--plugin-dir"], "argument"),
        (["get", "missing"], "missing"),
        (["--plugin-dir", "/no/such/dir", "add", "1", "2"], "directory"),
        (["_call_user_function"], "Unknown"),
        (["--tui", "--classic-interactive"], "allowed"),
    ],
)
def test_shell_usage_errors_stay_short(args, hint, capsys):
    assert main(args) == 2
    result = capsys.readouterr()
    assert not result.out
    assert hint in result.err
    assert "Traceback" not in result.err
    assert len(result.err) < 450


def test_short_help_with_examples_and_discoverable_modes(capsys):
    assert main([]) == 0
    help_text = capsys.readouterr().out
    assert len(help_text.splitlines()) <= 24
    for word in ("--list-plugins", "add", "--interactive", "--classic-interactive", "|", "--plain"):
        assert word in help_text


@pytest.mark.parametrize("args", [["log", "--help"], ["--help", "log"], ["help", "log"]])
def test_operation_help_is_focused(args, capsys):
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "log <n> [<base>]" in output
    assert "natural" in output
    assert "multiply" not in output and len(output.splitlines()) <= 10


def test_find_operations(capsys):
    assert main(["--list-plugins", "meters_to"]) == 0
    output = capsys.readouterr().out
    assert "meters_to_feet" in output and "subtract" not in output
    assert "<?" not in output and "<*" not in output


def test_plain_for_shell_pipelines(capsys):
    assert main(["--plain", "2 ^ 80"]) == 0
    assert capsys.readouterr().out == "1208925819614629174706176\n"
    assert main(["--plain", "1/0"]) == 2
    output = capsys.readouterr()
    assert not output.out
    assert "zero" in output.err


def test_search_by_category_shows_arithmetic_tools(capsys):
    assert main(["--list-plugins", "arithmetic"]) == 0
    result = capsys.readouterr()
    assert "add <a> <b>" in result.out
    assert "multiply <a> <b>" in result.out
    assert "meters_to_feet" not in result.out


def test_show_simple_decimals_without_binary_noise(capsys):
    assert main(["0.1+0.2"]) == 0
    assert capsys.readouterr().out == "Result: 0.3\n"
    assert main(["--plain", "0.1+0.2"]) == 0
    assert capsys.readouterr().out == "0.3\n"
    assert main(["1.0000000000000002"]) == 0
    assert capsys.readouterr().out == "Result: 1.0000000000000002\n"
    assert main(["1e-24"]) == 0
    assert capsys.readouterr().out == "Result: 1e-24\n"


@pytest.mark.parametrize(
    "args",
    [
        ["--help"],
        ["--list-plugins", "trig"],
        ["log", "--help"],
        ["2+3"],
        ["divide", "1", "0"],
        ["srt", "2"],
    ],
)
def test_shell_styles_are_scoped_to_terminals(monkeypatch, capsys, args):
    import sys

    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    for stream in (sys.stdout, sys.stderr):
        monkeypatch.setattr(stream, "isatty", lambda: True)
    main(args)
    colored = capsys.readouterr()
    assert "\x1b[" in colored.out + colored.err
    for flag in ("--no-color", "--plain", "--screen-reader"):
        main([flag, *args])
        plain = capsys.readouterr()
        assert "\x1b" not in plain.out + plain.err
    monkeypatch.setenv("NO_COLOR", "1")
    main(args)
    plain = capsys.readouterr()
    assert "\x1b" not in plain.out + plain.err


@pytest.mark.parametrize("width", [36, 48, 62, 80])
def test_quick_start_is_readable_in_small_terminals(width, monkeypatch):
    from utils.helpers import format_quick_start

    monkeypatch.setenv("COLUMNS", str(width))
    help_text = format_quick_start("math-cli")
    assert max(map(len, help_text.splitlines())) <= width
    assert "sqrt(16)" in help_text


def test_one_result_in_search_is_singular(capsys):
    main(["--list-plugins", "meters_to_feet"])
    assert "1 operation across 1 category" in capsys.readouterr().out


def test_theme_option_is_transient_and_requires_full_screen(capsys):
    assert main(["--theme", "tide", "2+3"]) == 2
    assert "interactive" in capsys.readouterr().err


def test_find_matches_the_workspace(capsys):
    assert main(["--list-plugins", "sin"]) == 0
    output = capsys.readouterr().out
    assert "sin <angle>" in output and "asin <x>" in output
    assert "missing_values" not in output
    assert "area_triangle_heron" not in output
    assert main(["--list-plugins", "matrix mult"]) == 0
    assert "matrix_multiply" in capsys.readouterr().out


def test_version_needs_no_plugins_and_agrees_with_package(monkeypatch, capsys):
    import tomllib
    from pathlib import Path
    import math_cli

    metadata = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())
    monkeypatch.setattr(
        math_cli, "_initialize_plugin_manager", lambda *_: pytest.fail("loaded plugins")
    )
    assert main(["--version"]) == 0
    assert capsys.readouterr().out == f"Math Zen {metadata['project']['version']}\n"


def test_new_command_name_has_its_own_examples(monkeypatch, capsys):
    import sys

    monkeypatch.setattr(sys, "argv", ["math-zen"])
    assert main(["--help"]) == 0
    text = capsys.readouterr().out
    assert "Math Zen" in text and "Usage: math-zen " in text
