"""The same command protocol ships with the two Apple apps."""

import json
import shlex
import sys

import pytest

from cli.command_engine import MathCommandEngine
from core.symbolic_catalog import FORMS
from core.zen_formula import MathError
from core.zen_symbolic import calculate
from utils.results import math_details


def answer(op, *args):
    return calculate(op, args)["answer"]


@pytest.mark.parametrize("op", FORMS)
def test_every_lab_example_round_trips_without_number_coercion(op, operations):
    fields = FORMS[op].sample
    report = calculate(op, list(fields))
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    result = engine.execute(shlex.join([op, *fields])).result
    assert result == report["answer"]
    assert json.loads(json.dumps({"value": result})) == {"value": report["answer"]}
    assert report["tex"] and result.details["tex"] == report["tex"]


@pytest.mark.parametrize(
    "op,args,expected",
    [
        ("exact", ["0.1+0.2-0.3"], "0"),
        ("exact", ["9007199254740993-9007199254740992"], "1"),
        ("exact", ["1e-200+1-1"], "1/1" + "0" * 200),
        ("exact", ["√(8)÷2"], "sqrt(2)"),
        ("exact", ["2⁻³ + 2²"], "33/8"),
        ("exact", ["exp(i*π)+1"], "0"),
        ("exact", ["-2^2 + 2^3^2"], "508"),
        ("precision", ["(1+1e-80)-1", "40"], "1." + "0" * 39 + "e-80"),
        ("precision", ["pi", "1"], "3"),
        ("precision", ["1/3"], "0." + "3" * 50),
        ("precision", ["sqrt(2)", "30"], "1.41421356237309504880168872421"),
        ("precision", ["sin(pi)", "250"], "0"),
        ("solve_real", ["sqrt(x)=x-2"], "{4}"),
        ("solve_real", ["sqrt(x-1)^2=x-1"], "[1, ∞)"),
        ("solve_real", ["(x²-1)/(x-1)=2"], "∅"),
        ("solve_exact", ["(x²-1)/(x-1)=0"], "{-1}"),
        ("solve_system", ["x+y=5;x*y=6", "x,y"], "(x, y) ∈ {(2, 3), (3, 2)}"),
        ("solve_system", ["x+y=5;x+y=7", "x,y"], "(x, y) ∈ ∅"),
        ("solve_system", ["x+2*y=7", "x,y"], "(x, y) ∈ {(7 - 2*y, y)}"),
        ("inequality_exact", ["-1<2*x≤5"], "(-1/2, 5/2]"),
        ("inequality_exact", ["x/x>0"], "(−∞, 0) ∪ (0, ∞)"),
        ("assume", ["sqrt(x^2)", "x<0"], "-x"),
        ("assume", ["sqrt(x^2)", "x real"], "abs(x)"),
        ("substitute", ["x-y", "x=y; y=x"], "-x + y"),
        ("substitute", ["x^2", "x=1/3"], "1/9"),
        ("integrate_symbolic", ["6", "2"], "2*x**3"),
        ("integrate_symbolic", ["exp(-x^2)", "x"], "sqrt(pi)*erf(x)/2"),
        ("integral_exact", ["exp(-x^2)", "x", "−∞", "∞"], "sqrt(pi)"),
        ("integral_exact", ["1/sqrt(x)", "x", "0", "1"], "2"),
        ("diff_exact", ["sin(x^2)", "x"], "2*x*cos(x**2)"),
        ("implicit_diff", ["x^2+y^2=25", "y", "x"], "-x/y"),
        ("sum_exact", ["1/k^2", "k", "1", "inf"], "pi**2/6"),
        ("limit_exact", ["sin(x)/x", "x", "0"], "1"),
        ("det_exact", ["[[a,b],[c,d]]"], "a*d - b*c"),
        ("inverse_exact", ["[[2,0],[0,3]]"], "[[1/2, 0], [0, 1/3]]"),
        ("rref_exact", ["[[1,2,3],[3,4,5]]"], "[[1, 0, -1], [0, 1, 2]]"),
        ("charpoly", ["[[1,1],[1,0]]", "t"], "t**2 - t - 1"),
    ],
)
def test_exact_values(op, args, expected):
    assert answer(op, *args) == expected


def test_fifty_and_two_hundred_fifty_digits_match_published_pi_expansion():
    digits = (
        "3.141592653589793238462643383279502884197169399375105820974944592307816406286"
        "208998628034825342117067982148086513282306647093844609550582231725359408128"
        "481117450284102701938521105559644622948954930381964428810975665933446128475"
        "648233786783165271201909"
    )
    assert answer("precision", "pi", "250") == digits
    assert answer("precision", "pi") == digits[:51]


def test_domain_notes_and_real_families():
    reply = calculate("cancel", ["(x^2-1)/(x-1)"])
    assert reply["answer"] == "x + 1"
    assert "x - 1 ≠ 0" in reply["note"]
    assert "k ∈ ℤ" in answer("solve_real", "sin(x)=1/2")
    assert "I" in answer("solve_exact", "x^2+1=0")
    assert "generic" in calculate("solve_exact", ["a*x=b"])["note"]
    assert "≠ 0" in calculate("inverse_exact", ["[[x,0],[0,1]]"])["note"]


@pytest.mark.parametrize(
    "op,args",
    [
        ("solve_system", ["x=x", "x,x"]),
        ("solve_real", ["x=1=2"]),
        ("inequality_exact", ["cos(x)>0"]),
        ("limit_exact", ["1/x", "x", "0"]),
        ("integral_exact", ["1/x", "x", "-1", "1"]),
        ("integral_exact", ["1/(x-1)^2", "x", "0", "2"]),
        ("substitute", ["x/x", "x=0"]),
        ("substitute", ["n!", "n=200000"]),
        ("substitute", ["2^n", "n=200000"]),
        ("assume", ["x", "x imaginary"]),
        ("assume", ["x", "x>0; x<0"]),
        ("inverse_exact", ["[[1,1],[1,1]]"]),
        ("det_exact", ["[[1,2],[1]]"]),
        ("precision", ["x", "10"]),
        ("precision", ["1", "251"]),
        ("precision", ["1", "-1"]),
        ("precision", ["1", "0"]),
        ("product_exact", ["k", "k", "1", "1000000"]),
        ("exact", ["__import__('os')"]),
        ("exact", ["open(foo)"]),
        ("exact", ["x.__class__"]),
        ("exact", ["lambda x: x"]),
        ("exact", ["0^0"]),
        ("exact", ["1/0"]),
        ("exact", ["sin"]),
        ("exact", ["1e99999"]),
        ("exact", ["1001!"]),
        ("exact", ["9^9^9"]),
        ("exact", ["2" * 2049]),
        ("exact", ["(" * 50 + "1" + ")" * 50]),
        ("expand", ["(a+b+c+d+e+f)^120"]),
        ("solve_exact", ["x^10000=1"]),
        ("factor", ["x^(2^20)"]),
        ("expand_trig", ["sin(100000*x)"]),
        ("__import__", ["math"]),
        ("exact", [123]),
    ],
)
def test_invalid_or_unbounded_requests_are_recoverable(op, args):
    hook = sys.getprofile()
    with pytest.raises(MathError):
        calculate(op, args)
    assert sys.getprofile() is hook
    assert answer("exact", "1+2") == "3"


def test_exact_values_are_reusable(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert engine.execute("exact 0.123456789012345678901").result == (
        "123456789012345678901/1000000000000000000000"
    )
    assert engine.execute("exact 'ans*10^21'").result == "123456789012345678901"
    assert engine.execute("exact 1/3 | exact ans*3").result == "1"
    assert engine.execute("exact 1/3 | precision 64").result == "0." + "3" * 64
    assert engine.execute("exact 1 / 6 + 1 / 3").result == "1/2"
    assert math_details(engine.last_result) == ["≈ 0.500000000000000000000000"]
    result = engine.execute("cancel '(x^2-1)/(x-1)'").result
    assert "≠" in math_details(result)[0]
    with pytest.raises(ValueError):
        engine.execute("exact 2/0")
    assert engine.last_result == result


def test_shell_switches(capsys):
    import runpy
    from pathlib import Path

    main = runpy.run_path(str(Path(__file__).resolve().parents[1] / "math_cli.py"))["main"]

    assert main(["--plain", "--exact", "1/3", "+", "1/6"]) == 0
    assert capsys.readouterr().out == "1/2\n"
    assert main(["--plain", "--digits", "20", "pi"]) == 0
    assert capsys.readouterr().out == "3.1415926535897932385\n"


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("sin(to_radians(30))", "1/2"),
        ("to_degrees(asin(1/2))", "30"),
        ("log10(1000)", "3"),
        ("cbrt(-8)", "-2"),
        ("combinations(10,3)", "120"),
        ("permutations(10,3)", "720"),
        ("mean(1,2,3,4)", "5/2"),
        ("variance(1,2,3,4)", "5/3"),
        ("fibonacci(50)", "12586269025"),
        ("std_dev(1,2,3,4)", "sqrt(15)/3"),
        ("mod(5,2)", "1"),
        ("gcd(12,21)", "3"),
        ("lcm(12,21)", "84"),
        ("sqrt2*sqrt3", "sqrt(6)"),
        ("ln2+ln10", "log(20)"),
        ("golden_ratio^2-golden_ratio", "1"),
    ],
)
def test_scientific_keys_also_work_in_exact_mode(expression, expected):
    assert answer("exact", expression) == expected


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("0.1+0.2", 0.3),
        ("0.1+0.2-0.3", 0.0),
        ("(1000000000.2+0.1)-1000000000.3", 0),
        ("(49.95*4-199.80)", 0),
        ("1.35+2.5*4.2", 11.85),
        ("(.1+0.2)*5-1.5", 0),
        ("0.8×(1.1−0.9)", 0.16),
        ("12.34*(9.99+0.01)-123.4", 0),
        ("9007199254740993-9007199254740992", 1),
        ("1.1**2", 1.1**2),
        ("-0.5^2", -0.25),
    ],
)
def test_standard_keypad_rounds_once(operations, formula, expected):
    engine = MathCommandEngine(operations, operations.get_operations_metadata(), record_history=False)
    assert engine.execute(formula).result == expected
    assert engine.preview(formula) == expected
