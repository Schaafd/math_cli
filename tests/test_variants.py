"""The same command should give the same answer with optional extras installed."""

import math

import pytest

from cli.command_engine import MathCommandEngine
from core.plugin_manager import OPTIONAL_DEPENDENCY_NAMES, PluginManager


@pytest.fixture
def basic(monkeypatch):
    import importlib.util

    original = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name: None if name in OPTIONAL_DEPENDENCY_NAMES else original(name),
    )
    manager = PluginManager()
    manager.discover_plugins()
    return manager


@pytest.mark.parametrize(
    "operation,args,expected",
    [
        ("is_prime", [41], True),
        ("is_prime", [-1], False),
        ("prime_factors", [84], {2: 2, 3: 1, 7: 1}),
        ("prime_factors", [17], {17: 1}),
        ("mode", [8, 3, 9, 3, 9], 3),
        ("mode", [8, 3, 5], 3),
        ("mode", [10**18 + 1, 10**18 + 1, 10**18], 10**18 + 1),
        ("is_even", [2], True),
        ("is_odd", [6], False),
        ("is_perfect_square", [25], True),
        ("gt", [9007199254740993, 9007199254740992], True),
        ("lte", [9007199254740993, 9007199254740992], False),
        ("is_number", [True], False),
        ("area_regular_polygon", [4.0, 2], pytest.approx(4)),
        ("log", [1000, 10], 3),
        ("log", [8, 2], 3),
        ("ln", [math.e], 1),
        ("log10", [100], 2),
        ("gcd", [0, 0], 0),
    ],
)
def test_same_result_with_and_without_scientific_extras(
    operations, basic, operation, args, expected
):
    for manager in (basic, operations):
        result = manager.execute_operation(operation, *args)
        assert result == expected
        if isinstance(expected, bool):
            assert type(result) is bool


@pytest.mark.parametrize(
    "operation,args",
    [
        ("permutations", [3, 4]),
        ("combinations", [3, 4]),
        ("add", [1.5e308, 1.5e308]),
        ("multiply", [1e308, 2]),
        ("mode", ["text"]),
        ("power", [10, 5000]),
        ("and", ["maybe", True]),
        ("gt", [True, 0]),
    ],
)
def test_same_validation_on_both_installs(operations, basic, operation, args):
    for manager in (basic, operations):
        with pytest.raises(ValueError):
            manager.execute_operation(operation, *args)


@pytest.mark.parametrize(
    "expression,expected",
    [
        ("derivative 4 x", "0"),
        ("derivative '3x+2' x", "3"),
        ("integrate 2 0 3", 6),
        ("partial 'x*y' x", "y"),
        ("derivative 'x^3' x", "3*x**2"),
        ("derivative 'sin(x)' x", "cos(x)"),
        ("limit 'sin(x)/x' x 0", "1"),
        ("simplify 'sin(pi/2)'", "1"),
        ("derivative 'speed^2' speed", "2*speed"),
        ("set x pi | multiply 2", math.tau),
        ("3 | add $ans 1", 4),
        ("sqrt(9) | multiply 2", 6),
        ("2| $ans + 5", 7),
        ("10 | divide 100 $", 10),
        ("1e-4 * 10", 0.001),
        ("5 | sqrt | power 2", pytest.approx(5)),
        ("[2,4,6] | mean", 4),
    ],
)
def test_scalar_and_symbolic_syntax(operations, expression, expected):
    calculator = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert calculator.execute(expression).result == expected


@pytest.mark.parametrize(
    "text",
    [
        "derivative 3 4.5 x",
        "derivative 'x!@' x",
        "integrate '1/x' -1 1",
        "taylor 'sin(x)' x 0 2.5",
        "taylor 'x^2' x 0 -1",
        "limit x x nonsense",
        "integrate y 0 1",
        "derivative 'x+1' _private",
        "10 ^ 5000",
    ],
)
def test_bad_symbolic_input_is_rejected(operations, text):
    calculator = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    with pytest.raises(ValueError):
        calculator.execute(text)


@pytest.mark.parametrize(
    "source,extra",
    [
        ("derivative 'x^2' x", "scientific"),
        ("identity 2", "scientific"),
        ("det([[1,2],[3,4]])", "scientific"),
        ("load_data items.csv", "data"),
        ("plot_hist 4 1 2 3", "data"),
        ("correlation 2 1 2 1 2", "scientific"),
    ],
)
def test_missing_optional_command_explains_install_variant(basic, source, extra):
    engine = MathCommandEngine(basic, basic.get_operations_metadata(), record_history=False)
    with pytest.raises(ValueError, match=rf"math-cli\[{extra}\]"):
        engine.execute(source)


def test_missing_extra_help_is_still_useful(basic, monkeypatch, capsys):
    import math_cli

    monkeypatch.setattr(math_cli, "_initialize_plugin_manager", lambda *_: basic)
    assert math_cli.main(["derivative", "--help"]) == 0
    help_text = capsys.readouterr().out
    assert "derivative <expression> <variable>" in help_text and "math-cli[scientific]" in help_text
    assert math_cli.main(["factorial", "4"]) == 0
    assert capsys.readouterr().out == "Result: 24\n"


@pytest.mark.parametrize(
    "formula",
    [
        "(a+b+c+d+e)^1000",
        "(a+b)^100*(x+y)^100",
        "(a+b+c)^(100*100)",
        "(x+y)^10000",
    ],
)
def test_oversized_expansion_rejected_before_materializing_terms(operations, monkeypatch, formula):
    import sympy

    monkeypatch.setattr(sympy, "expand", lambda *a: pytest.fail("Started oversized expansion"))
    with pytest.raises(ValueError, match="too large"):
        operations.execute_operation("expand", formula)


@pytest.mark.parametrize(
    "command,fn",
    [
        ("prime_count", "primepi"),
        ("nth_prime", "prime"),
        ("prime_factors", "factorint"),
        ("next_prime", "nextprime"),
        ("euler_phi", "totient"),
        ("divisors", "divisors"),
    ],
)
def test_large_number_theory_inputs_fail_before_expensive_work(
    operations, monkeypatch, command, fn
):
    import sympy

    monkeypatch.setattr(sympy, fn, lambda *a: pytest.fail("Started oversized computation"))
    with pytest.raises(ValueError, match="too large"):
        operations.execute_operation(command, 10**100 + 1)


@pytest.mark.parametrize("command", ["is_prime", "prime_factors"])
def test_basic_number_theory_does_not_trial_divide_unbounded_inputs(basic, command, monkeypatch):
    from plugins import combinatorics

    monkeypatch.setattr(
        combinatorics.math, "isqrt", lambda *a: pytest.fail("Started oversized search")
    )
    with pytest.raises(ValueError, match="too large|scientific"):
        basic.execute_operation(command, 10**100 + 5)
