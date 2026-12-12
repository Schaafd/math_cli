"""The same input has the same meaning in every calculator entry point."""

import math

import pytest

from cli.command_engine import MathCommandEngine
from core.variables import get_variable_store


@pytest.fixture
def calc(operations):
    return MathCommandEngine(operations, operations.get_operations_metadata(), record_history=False)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1e3", 1000),
        (".75", 0.75),
        ("1.", 1),
        ("1.2e-3 * 10", 0.012),
        ("2 ^ 3 ^ 2", 512),
        ("-2^2", -4),
        ("2^-3", 0.125),
        ("2**3!", 64),
        ("sqrt(9)!", 6),
        ("(2 + (1+1))!", 24),
        ("(3!)!", 720),
        ("(2 + 1)! + 4!", 30),
        ("sqrt(16) + sin(0)", 4),
        ("sin (pi/2)", 1),
        ("sin pi / 2", 1),
        ("sqrt 7 + 2", 3),
        ("√(16) + 3 × 4 ÷ 2 − 5", 5),
        ("π * 2", math.tau),
        ("sum(1,2,3)", 6),
        ("sum([1,2,3])", 6),
        ("max(4)", 4),
        ("min(4,8,15)", 4),
        ("cbrt(-27)", -3),
        ("log10(100)", 2),
        ("ln(e)", 1),
        ("avg(1,2,3)", 2),
        ("average(1,2,3)", 2),
        ("pow(2,3)", 8),
        ("power 3 4", 81),
        ("abs(complex(3,4))", 5),
        ("2 * golden_ratio", 3.23606797749979),
        ("pi / 2", math.pi / 2),
        ("log 100 10", 2),
        ("log 1", 0),
        ("round 4.9", 5),
        ("3 + 2 | $*4 | ans-1", 19),
        ("add 4 2 | divide 48 $", 8),
        ("add 4 2 | subtract ans 3 | multiply 4", 12),
        ("complex 3 4 | abs", 5),
        ("matrix 2 2 1 2 3 4 | det", -2),
        ("identity 3 | transpose | trace", 3),
    ],
)
def test_compute(calc, text, expected):
    assert calc.execute(text).result == pytest.approx(expected)


@pytest.mark.parametrize(
    "text",
    [
        "1 +",
        "sqrt(",
        "()!",
        "2.7!",
        "171!",
        "5!3",
        "(1+2",
        "foo(1)",
        "a+1",
        "1e999",
        "1e308 * 1e308",
        "1 # discarded",
        "add",
        "sqrt",
        "sin()",
        "x =",
        "1 ans",
        "ans",
        "$",
        "ans+2",
        "add $ 2",
        "mean",
        "1 |",
        "| 1",
        "2 || add 3",
        "add 2 3 | | multiply 2",
        "chain",
        "add $missing 2",
        "ans = 2",
        "set ans 2",
        "2 + 'foo'",
        "1 .real",
        "1//2",
        "sqrt + 2",
        "square=sin",
    ],
)
def test_invalid_input_reports_value_error_without_mutating_answer(calc, text):
    with pytest.raises(ValueError):
        calc.execute(text)
    assert calc.last_result is None


def test_chain_keeps_its_previous_result_private_on_failure(calc):
    calc.execute("7")
    with pytest.raises((ValueError, ArithmeticError)):
        calc.execute("2 | add 4 | divide 0")
    assert calc.execute("ans + $").result == 14


def test_dollar_references_do_not_need_whitespace(calc):
    calc.execute("radius = 3")
    assert calc.execute("pow($,2) + $radius").result == 12
    assert calc.execute("$/2").result == 6
    assert calc.execute("$!").result == 720


def test_assignment_and_variable_commands(calc):
    calc.execute("set x 7 + 9")
    assert calc.execute("ans*2").result == 32
    assert calc.execute("get $x").result == 16
    calc.execute("set $x 42")
    assert calc.execute("x + 8").result == 50
    calc.execute("unset $x")
    assert not get_variable_store().has("x")


def test_quotes_protect_pipes_and_operators(calc):
    calc.execute('set label "rise | fall"')
    assert calc.execute("get label").result == "rise | fall"
    assert calc.execute('derivative "x**2 + 4*x" x').result == "2*x + 4"


def test_functions_use_parameters_even_when_a_global_has_the_same_name(calc):
    calc.execute("x = 30")
    calc.execute("def double x = multiply $x 2")
    assert calc.execute("double 21").result == 42
    assert calc.execute("double(2) + 1").result == 5
    assert calc.execute("x").result == 30
    calc.execute("undef double")
    with pytest.raises(ValueError):
        calc.execute("double 4")


def test_nested_function_with_expression_body(calc):
    calc.execute("def square x = $x^2")
    calc.execute("def fourth n = square(square(n))")
    assert calc.execute("fourth 3").result == 81


@pytest.mark.parametrize(
    "definition",
    [
        "def add x = multiply $x 2",
        "def bad x x = add $x $x",
        "def bad 2 = pi",
    ],
)
def test_reject_unusable_function_definitions(calc, definition):
    with pytest.raises(ValueError):
        calc.execute(definition)


def test_recursion_does_not_leak_function_scope(calc):
    calc.execute("n = 3")
    calc.execute("def loop n = loop $n")
    with pytest.raises(ValueError, match="ecurs"):
        calc.execute("loop 2")
    assert calc.execute("n").result == 3


def test_function_reads_current_global_value(calc):
    calc.execute("offset=1")
    calc.execute("def bump x = add $x $offset")
    calc.execute("offset=5")
    assert calc.execute("bump 3").result == 8


def test_math_expression_does_not_run_state_changing_commands(calc):
    calc.execute("x = 42")
    with pytest.raises(ValueError):
        calc.execute("clear_vars()")
    assert calc.execute("x").result == 42


def test_constant_and_function_cannot_be_confused(calc):
    with pytest.raises(ValueError):
        calc.execute("2 + vars")
    assert calc.execute("pi()").result == pytest.approx(math.pi)
    with pytest.raises(ValueError):
        calc.execute("2^1000001")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("sqrt (9) + 3", 6),
        ("sqrt (16) ^ 2", 16),
        ("sin (pi / 2) + 1", 2),
        ("log (100, 10) + 2", 4),
        ("√9 + 1", 4),
        ("√ 16 * 2", 8),
        ("√(25)!", 120),
        ("1 + sqrt (9)", 4),
        ("a = sqrt 49", 7),
        ("total = add 19 23", 42),
        ("mean [1, 2, 3]", 2),
        ("mean [2, 1 + 2, 4]", 3),
        ("rolling_mean(2, [1,3,5])", [2, 4]),
        ("series 0 4 1 | gradient", [1, 1, 1, 1, 1]),
        ("gradient [0, 1, 4]", [1, 2, 3]),
        ("laplacian [0, 1, 4]", [2]),
        ("sum(rolling_mean(2, [1,3,5]))", 6),
        ("drop_column(1, [10, 20, 30])", [10, 30]),
        ("merge_data [1, 2] [3, 4]", [1, 2, 3, 4]),
        ("divergence [0, 1, 4] [0, 2, 4]", [3, 4, 5]),
    ],
)
def test_spaced_calls_and_list_workflows(calc, text, expected):
    assert calc.execute(text).result == pytest.approx(expected)


def test_assignments_can_use_commands_and_store_matrices(calc):
    calc.execute("A = matrix 2 2 1 2 3 4")
    assert calc.execute("det $A").result == pytest.approx(-2)
    calc.execute("v = series 1 4 1")
    assert calc.execute("mean $v").result == 2.5


def test_user_function_may_include_quoted_formula_or_pipeline(calc):
    calc.execute("def slope = derivative '3*x^2 + x' x")
    assert calc.execute("slope").result == "6*x + 1"
    calc.execute("def scale x = add $x 1 | multiply 2")
    assert calc.execute("scale 3").result == 8


def test_assignment_right_hand_side_cannot_invoke_state_changing_command(calc):
    with pytest.raises(ValueError):
        calc.execute("amount = persist tax 100")
    assert not get_variable_store().has("tax")


@pytest.mark.parametrize("source", ["a = add 2 3", "sin (pi/2) + 1", "sqrt (9) + 3", "√ 16 * 2"])
def test_preview_matches_execution(calc, source):
    preview = calc.preview(source)
    assert preview is not None
    assert calc.execute(source).result == preview


@pytest.mark.parametrize(
    "source,expected",
    [
        ("2π", math.tau),
        ("3pi/4", 3 * math.pi / 4),
        ("4(5 + 1)", 24),
        ("(2 + 3)(9 - 7)", 10),
        ("2sin(pi/2)", 2),
        ("3√16", 12),
        ("2radius^2", 18),
        ("3!pi", 6 * math.pi),
        ("2(2^3)^2", 128),
        ("1.5e-2pi", 0.015 * math.pi),
    ],
)
def test_adjacent_factors_in_expressions_and_preview(calc, source, expected):
    calc.execute("radius = 3")
    assert calc.preview(source) == pytest.approx(expected)
    assert calc.execute(source).result == pytest.approx(expected)


@pytest.mark.parametrize(
    "source", ["1 ans", "3 4", "1..4", "3_4_5_2_", "2([1, 2])", "3(4,5)", "2e+", "2e-"]
)
def test_adjacent_factors_require_numeric_values_and_valid_syntax(calc, source):
    calc.execute("5")
    assert calc.preview(source) is None
    with pytest.raises(ValueError):
        calc.execute(source)


@pytest.mark.parametrize("label", ["0021", "false", "yes", "$cost", "2.1e3"])
def test_quoted_label_keeps_its_text_through_persist(calc, label):
    calc.execute("cost = 42")
    calc.execute(f'set label "{label}"')
    assert get_variable_store().get("label") == label
    calc.execute("persist label")
    assert get_variable_store().get("label") == label
    calc.execute(f'persist direct "{label}"')
    assert get_variable_store().get("direct") == label


def test_invalid_clear_setting_does_not_clear_any_values(calc):
    calc.execute("radius = 8")
    with pytest.raises(ValueError):
        calc.execute("clear_vars possibly")
    assert calc.execute("radius + ans").result == 16


def test_unset_answer_clears_both_answer_spellings(calc):
    calc.execute("42")
    calc.execute("unset ans")
    assert calc.last_result is None
    assert not get_variable_store().has("ans")
    with pytest.raises(ValueError):
        calc.execute("$ + 1")
