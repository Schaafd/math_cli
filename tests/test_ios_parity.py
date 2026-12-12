"""Portable inputs have no Python-specific objects or numeric literals."""

import json
from pathlib import Path

import pytest

from cli.command_engine import MathCommandEngine


FIXTURES = Path(__file__).parent / "fixtures"
CATALOG = json.loads((FIXTURES / "ios_commands.json").read_text())
WORKFLOWS = json.loads((FIXTURES / "portable_calculations.json").read_text())


def test_full_install_covers_the_phone_command_catalog(operations):
    assert len(CATALOG["commands"]) == 232
    assert set(CATALOG["commands"]) <= operations.operations.keys()


@pytest.mark.parametrize("case", WORKFLOWS["cases"], ids=lambda case: case["name"])
def test_shared_calculation_workflow(operations, case):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    for step in case["steps"]:
        if step.get("error"):
            with pytest.raises((ValueError, ArithmeticError)):
                engine.execute(step["input"])
            continue
        actual = engine.execute(step["input"]).result
        if "value" not in step:
            continue
        expected = step["value"]
        if "complex" in step:
            assert actual == pytest.approx(complex(*expected), abs=1e-10)
        elif type(expected) in (str, bool):
            assert actual == expected and type(actual) is type(expected)
        elif isinstance(expected, list) and expected and isinstance(expected[0], list):
            assert actual.tolist() == expected
        else:
            assert actual == pytest.approx(expected, abs=1e-10, rel=1e-10)


@pytest.mark.parametrize(
    "command",
    [
        "divisors 0",
        "catalan -1",
        "bell_number 1.1",
        "stirling -1 3",
        "partition -2",
        "mobius 0",
        "totient 0",
        "series 0 4 0",
        "series 0 50000 1",
        "rolling_mean 3 1 2",
        "rolling_mean 1.5 4 5",
        "drop_column 5 1 2",
        "time_series_analysis 9",
        "solve_ode 1 2 3 4 0",
        "divergence 1,2 2,3,4",
        "taylor cos 1 0",
    ],
)
def test_invalid_array_and_number_arguments(operations, command):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    with pytest.raises(ValueError) as error:
        engine.execute(command)
    assert "Unknown operation" not in str(error.value)


def test_trend_and_numeric_pipeline(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert engine.execute("series 1 5 1 | mean").result == 3
    assert engine.execute("series 1 5 1 | rolling_mean 3 $").result == [2, 3, 4]
    assert engine.execute("time_series_analysis 4 6 8 10").result == "Trend: y = 2.0x + 4.0"


def test_matching_pressure_units_and_round_trip(operations):
    pascals = operations.execute_operation("psi_to_pascal", 1)
    assert pascals == pytest.approx(6894.757293168, abs=1e-9)
    assert operations.execute_operation("pascal_to_psi", pascals) == pytest.approx(1)


def test_numeric_calculus_and_symbolic_commands_coexist(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert engine.execute("derivative 'x^3' x").result == "3*x**2"
    assert engine.execute("derivative 1 3 4").result == 48
    assert engine.execute("gradient 'x*y' x y").result == ["y", "x"]
    assert engine.execute("integrate_symbolic 6 2").result == "2*x**3"
    assert engine.execute("partial 3 2 4").result == 24
    assert engine.execute("divergence [0,1,4] [0,2,4]").result == [3, 4, 5]
