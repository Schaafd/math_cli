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
    assert math_details(engine.last_result) == ["= 0.5"]
    assert math_details(engine.execute("exact -1/8").result) == ["= -0.125"]
    assert math_details(engine.execute("exact 1/3").result) == ["≈ 0." + "3" * 24]
    assert math_details(engine.execute("exact '1/10^50'").result) == ["= 1e-50"]
    assert math_details(engine.execute("exact '1/3+1/10^50'").result)[0].startswith("≈ ")
    assert engine.execute("precision 1/2 6").result == "0.500000"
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
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert engine.execute(formula).result == expected
    assert engine.preview(formula) == expected


@pytest.mark.parametrize(
    "question,expected",
    [
        ("log(x,x)=1", "(0, 1) ∪ (1, ∞)"),
        ("log(x,2)=3", "{8}"),
        ("log(-2)+x=log(-2)", "∅"),
        ("(x^(1/2))^2=x", "[0, ∞)"),
        ("(x^0)=1", "(−∞, 0) ∪ (0, ∞)"),
        ("arcsin(x)=arcsin(x)", "[-1, 1]"),
        ("acosh(x)=acosh(x)", "[1, ∞)"),
        ("x^(-1/2)=x^(-1/2)", "(0, ∞)"),
    ],
)
def test_simplification_cannot_expand_the_original_real_domain(question, expected):
    assert answer("solve_real", question) == expected


def test_original_domain_of_a_log_and_its_base_survives_complex_simplification():
    assert answer("solve_exact", "log(x)=log(x)") == "ℂ ∖ {0}"
    assert "x - 1 ≠ 0" in calculate("simplify", ["log(x,x)"])["note"]


@pytest.mark.parametrize(
    "op,fields",
    [
        ("sum_exact", ["k/k", "k", "-1", "2"]),
        ("product_exact", ["(k^2-1)/(k-1)", "k", "1", "5"]),
        ("sum_exact", ["k", "k", "3", "1"]),
        ("product_exact", ["k", "k", "3", "1"]),
        ("sum_exact", ["k", "k", "inf", "inf"]),
        ("sum_exact", ["k", "k", "i", "3"]),
        ("exact", ["2" * 1025]),
    ],
)
def test_undefined_states_have_a_clear_recovery_path(op, fields):
    with pytest.raises(MathError):
        answer(op, *fields)


@pytest.mark.parametrize(
    "op,fields,expected",
    [
        ("sum_exact", ["k/k", "k", "1", "4"], "4"),
        ("sum_exact", ["1/(k+1)", "k", "0", "2"], "11/6"),
        ("sum_exact", ["2^k", "k", "1", "10"], "2046"),
        ("sum_exact", ["k!", "k", "1", "5"], "153"),
        ("product_exact", ["k", "k", "1", "10"], "3628800"),
        ("product_exact", ["k", "k", "1", "n"], "factorial(n)"),
        ("limit_exact", ["(x^2-1)/(x-1)", "x", "1"], "2"),
    ],
)
def test_inclusive_bounds_and_valid_limits(op, fields, expected):
    assert answer(op, *fields) == expected


@pytest.mark.parametrize(
    "op,fields",
    [
        ("sum_exact", ["(k^3)!", "k", "1", "11"]),
        ("product_exact", ["2^(k^2)", "k", "1", "64"]),
        ("sum_exact", ["2^(k^3)", "k", "10", "25"]),
        ("sum_exact", ["gamma(50*k+1)", "k", "1", "21"]),
        ("limit_exact", ["2^x", "x", "20000"]),
        ("series_exact", ["factorial(x)", "x", "1500", "3"]),
        ("exact", ["cosh(20000)"]),
        ("exact", ["2^(x+20000)"]),
    ],
)
def test_cost_guards_run_before_substituting_fast_growing_bounds(op, fields):
    with pytest.raises(MathError, match="smaller|too large"):
        answer(op, *fields)


@pytest.mark.parametrize(
    "literal,places,expected",
    [
        ("1.49e9", 1, "1e+9"),
        ("1.49999999999999999999", 1, "1"),
        ("0.125", 2, "0.12"),
        ("0.135", 2, "0.14"),
        ("-2.5", 1, "-2"),
        ("1/3+i/4", 3, "0.333 + 0.250*I"),
        ("-i/8", 2, "-0.12*I"),
        ("10^60 + 2/5", 1, "1e+60"),
        ("1.997050500001e21", 7, "1.997051e+21"),
        ("999999/1000000", 3, "1.00"),
        ("0", 100, "0"),
    ],
)
def test_decimal_rounding_is_once_and_half_even(literal, places, expected):
    report = calculate("precision", [literal, str(places)])
    assert report["answer"] == expected
    if "e+" in expected:
        assert "10^{" in report["tex"]


def test_exact_and_significant_figures_against_independent_fraction_and_decimal():
    from decimal import Decimal, localcontext
    from fractions import Fraction
    from random import Random

    random = Random(1027432)
    for i in range(80):
        a, b, c, d = [random.randint(1, 10**25) for _ in range(4)]
        first, second = Fraction(a, b), Fraction(c, d)
        value = (first + second, first - second, first * second, first / second)[i % 4]
        formula = f"({a}/{b}){'+-*/'[i % 4]}({c}/{d})"
        assert Fraction(answer("exact", formula)) == value
        with localcontext() as context:
            context.prec = random.choice([1, 2, 7, 12, 30, 50, 100, 250])
            expected = Decimal(value.numerator) / Decimal(value.denominator)
            assert Decimal(answer("precision", formula, str(context.prec))) == expected


def test_memory_references_insert_once_inside_a_formula(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    assert engine.execute("ratio = exact 1/3").result == "1/3"
    assert engine.execute("exact '$ratio^2 + 2*ans'").result == "7/9"
    assert engine.execute("exact 1/7 | exact '$ratio * ans'").result == "1/21"
    assert engine.execute("exact $ratio + 1").result == "4/3"
    assert engine.execute("exact 'answer + 3'").result == "answer + 3"
    assert engine.execute("exact 1/3 | precision 3").result == "0.333"
    engine.last_result = "6" * 300
    with pytest.raises(ValueError, match="smaller"):
        engine.execute("exact " + "+".join(["ans"] * 40))
    assert engine.last_result == "6" * 300


@pytest.mark.parametrize("formula", ["abs(x)", "sqrt(x^2)", "sign(x)", "abs(x^3)", "sqrt(x)"])
def test_series_must_hold_on_both_sides_of_the_center(formula):
    with pytest.raises(MathError, match="both sides"):
        answer("series_exact", formula, "x", "0", "5")


def test_real_axis_calculus_and_series_away_from_corners():
    assert answer("series_exact", "abs(x)", "x", "2", "4") == "x"
    assert answer("series_exact", "abs(x)", "x", "-2", "4") == "-x"
    assert "O(" in answer("series_exact", "exp(x)", "x", "1", "4")
    assert "O(" in answer("series_exact", "sin(x)/x", "x", "0", "8")
    derivative = calculate("diff_exact", ["abs(x)", "x"])
    assert derivative["answer"] == "sign(x)"
    assert "corners" in derivative["note"]
    assert answer("integral_exact", "abs(x)", "x", "-2", "2") == "4"
    assert answer("integral_exact", "sqrt(x^2)", "x", "-2", "2") == "4"
    assert "otherwise" in answer("integrate_symbolic", "abs(x)", "x")


def test_every_symbolic_tool_has_a_separate_optional_method(operations):
    from cli.study import coaching, lab_example
    from core.symbolic_catalog import METHODS

    metadata = operations.get_operations_metadata()
    assert METHODS.keys() == FORMS.keys()
    for name, lesson in METHODS.items():
        assert lesson and lesson != metadata[name]["help"]
        command = lab_example(name)
        for level in ("student", "grad"):
            assert lesson in coaching(command, "example", level, metadata), (name, level)
        assert not coaching(command, "example", "whiz", metadata)


def test_only_paired_roots_share_the_sign_in_typeset_output():
    report = calculate("solve_exact", ["a*x^2+b*x+c=0", "x"])
    assert report["answer"].count("sqrt") == 2
    assert report["tex"] == r"\left\{\frac{- b \pm \sqrt{b^{2} - 4 a c}}{2 a}\right\}"
    for question in ["(x-1)*(x-2)=0", "x^2=0", "x^2+x=0", "x^3-x=0"]:
        assert r"\pm" not in calculate("solve_exact", [question])["tex"]


def test_cancelled_domain_survives_live_chains_and_saved_operands(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )

    def run(cmd):
        return engine.execute(cmd).result

    assert run("h = simplify '(x^2-1)/(x-1)'") == "x + 1"
    with pytest.raises(ValueError, match="denominator"):
        run("substitute ans 'x=1'")
    assert run("solve_real 'ans=2' x") == "∅"
    with pytest.raises(ValueError, match="denominator"):
        run("substitute $h 'x=1'")
    assert run("substitute $h 'x=2'") == "3"
    assert run("simplify '(x^2-1)/(x-1)' | factor | solve_real 'ans=2' x") == "∅"
    assert run("simplify 'sqrt(x)^2' | solve_real 'ans=-2' x") == "∅"
    with pytest.raises(ValueError, match="denominator"):
        run("cancel 'x/x' | substitute 'x=0'")
    assert run("h = exact 'x+1'") == "x + 1"
    assert run("substitute $h 'x=1'") == "2"


def test_replacements_keep_the_revised_domain_and_assumptions_are_scoped(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )

    def run(cmd):
        return engine.execute(cmd).result

    assert run("substitute '(x^2-1)/(x-1)' 'x=y+3'") == "y + 4"
    assert any("y" in part and "x" not in part for part in math_details(engine.last_result))
    with pytest.raises(ValueError, match="denominator"):
        run("substitute ans 'y=-2'")
    assert run("substitute ans 'y=1'") == "5"
    assert not math_details(engine.last_result)
    assert run("substitute '1.2e-3*x+x/y' 'x=y; y=x' | substitute 'x=2; y=3'") == "3759/2500"
    assert run("simplify 'x/x' | substitute 'x=y'") == "1"
    with pytest.raises(ValueError, match="denominator"):
        run("substitute ans 'y=0'")
    assert run("assume 'sqrt(x^2)' 'x>0'") == "x"
    assert any("x>0" in part for part in math_details(engine.last_result))
    assert run("substitute ans 'x=-4'") == "4"
