"""Numerical contracts for the advanced tools and teaching modes."""

import math

import numpy as np
import pytest

import math_cli
from cli.command_engine import MathCommandEngine
from cli.interactive_app import FullScreenInteractiveApp
from cli.study import LEVELS, TOPICS, coaching, overview
from cli.tui_config import TUIConfig
from core.variables import get_variable_store


@pytest.fixture
def run(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    return lambda command: engine.execute(command).result


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("x² − 9 = 0", [-3, 3]),
        ("x² = 9", [-3, 3]),
        ("z²=-1", "[-i, i]"),
        ("x⁻²=4", [-0.5, 0.5]),
        ("x⁺²=4", [-2, 2]),
        ("x¹²=0", [0]),
        ("x⁴ + 4 = 0", "[-1 - i, -1 + i, 1 - i, 1 + i]"),
        ("limit '(3x^2-1)/(2x^2+x)' x inf", "3/2"),
        ("limit '1/x' x ∞", "0"),
        ("limit 'x^3' x −∞", "-∞"),
        ("limit 'x^2' x -oo", "∞"),
        ("derivative 'arcsin(x)' x", "1/sqrt(1 - x**2)"),
        ("taylor 'sin(x)/x' x 0 6", "x**4/120 - x**2/6 + 1"),
        ("solve 'x^2-2*x+1=0'", [1]),
        ("solve 'x^2-0.2*x+0.01=0'", [0.1]),
        ("2^x=8", [3]),
        ("10^((x-1)^2+3)=1000", [1]),
        ("solve '2^(x+1)=8'", [2]),
        ("solve 'exp(x^2)=exp(4)'", [-2, 2]),
        ("solve 'x^2=sin(pi/2)'", [-1, 1]),
        ("solve 'log(x,2)=3'", [8]),
        ("solve 'ln(x^2)=ln(2*x)'", [2]),
        ("solve 'ln(x)=ln(x)'", "(0, ∞)"),
        ("solve '2^x=-4'", "No solution"),
        ("inequality '(1/2)^x<=4'", "[-2, ∞)"),
        ("inequality '0<(1/2)^x<1'", "(0, ∞)"),
        ("inequality '3^x<3^(2*x)'", "(0, ∞)"),
        ("inequality 'ln(x²)<0'", "(-1, 0) ∪ (0, 1)"),
        ("inequality '0<=log(x,2)<3'", "[1, 8)"),
        ("inequality 'log(1/x,0.5)>1'", "(2, ∞)"),
        ("inequality 'exp(1/x)>-1'", "(-∞, 0) ∪ (0, ∞)"),
        ("inequality 'x^2-0.2*x+0.01<=0'", "{0.1}"),
        ("inequality '(x-1.000000000001)*(x-1)<0'", "(1, 1.000000000001)"),
        ("inequality '(x-1.0000000002)/(x-1)>=0'", "(-∞, 1) ∪ [1.0000000002, ∞)"),
        ("solve '0.1*x+0.2*x=0.3*x'", "All complex numbers"),
        ("solve '(x-0.1)^2=x^2-0.2*x+0.01'", "All complex numbers"),
        ("solve '(x-1.000000000001)*(x-1)=0'", [1, 1.000000000001]),
        ("solve 'x^4-4*x^3+6*x^2-4*x+1=0'", [1]),
        ("solve '(x^2-4)/(x-2)=0'", [-2]),
        ("solve '(x-30.9)*(x-33.1)*(x-39.5)/(x-39.5)=0'", [30.9, 33.1]),
        ("solve '(x-3)^4/(x-3)=0'", "No solution"),
        ("solve '(x-1.000000000001)/(x-1)=0'", [1.000000000001]),
        ("solve '(x-2)/(x-2)=1'", "All complex numbers except 2"),
        ("solve '1/(1/x)=x'", "All complex numbers except 0"),
        ("solve 'z^2+(1+i)*z+i' z", "[-1, -i]"),
        ("solve 'x^2+1=0'", "[-i, i]"),
        ("solve '2x+4=16'", [6]),
        ("solve 'x(x-1)=2'", [-1, 2]),
        ("solve 'sqrt(x+6)=x'", [3]),
        ("solve 'sqrt(x)=-1'", "No solution"),
        ("solve 'abs(x-2)=3'", [-1, 5]),
        ("solve 'abs(x)=x'", "[0, ∞)"),
        ("-1 < 2x + 3 ≤ 9", "(-2, 3]"),
        ("x^2>0", "(-∞, 0) ∪ (0, ∞)"),
        ("inequality '1/(1/x)>0'", "(0, ∞)"),
        ("inequality 'x != 3'", "(-∞, 3) ∪ (3, ∞)"),
        ("inequality 'x^2-10x+25<=0'", "{5}"),
        ("inequality '(x-1)^2*(x+3)<=0'", "(-∞, -3] ∪ {1}"),
        ("inequality '(x-1)/(x-1)>=0'", "(-∞, 1) ∪ (1, ∞)"),
        ("inequality 'x^2<0'", "∅"),
        ("inequality 'abs(x-2)>=3'", "(-∞, -1] ∪ [5, ∞)"),
        ("inequality 'sqrt(x-2)<4'", "[2, 18)"),
        ("inequality 'abs(x/x)>-1'", "(-∞, 0) ∪ (0, ∞)"),
        ("inequality 'abs(x-1)<=x'", "[0.5, ∞)"),
        ("system '2x+y=5; x-y=1'", "x = 2, y = 1"),
        ("x+y=2;2x+2y=3", "No solution"),
        ("system 'x+2y+z=7;y-z=2'", "[x, y, z] = [3, 2, 0] + t1 [-3, 1, 1]"),
        ("system 'x-x=0'", "[x] = [0] + t1 [1]"),
        ("null_space [[1,0],[0,1]]", "Zero vector only"),
        ("roots_in '1/(x-0.321)' -1 1", "No roots detected"),
        ("hessian 'x^2+3*x*y+y^2' x y", "[[2, 3], [3, 2]]"),
        ("nth_derivative 'x^5' x 3", "60*x**2"),
        ("tangent 'x^2' 2", "4*x - 4"),
    ],
)
def test_exact_results(run, source, expected):
    assert run(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("rref [[1,2,3],[4,5,6]]", [[1, 0, -1], [0, 1, 2]]),
        ("linsolve [[0,1,2],[1,0,3]]", [3, 2]),
        ("linsolve [[1e-20,0,1],[0,1,2]]", [1e20, 2]),
        ("least_squares [[1,0,1],[1,1,2],[1,2,2]]", [7 / 6, 0.5]),
        ("null_space [[1,2,3],[4,5,6]]", [[1, -2, 1]]),
        ("pseudoinverse [[1,2],[2,4]]", [[0.04, 0.08], [0.08, 0.16]]),
        ("singular_values [[3,0],[0,2],[0,0]]", [3, 2]),
        ("spectrum [[0,-1],[1,0]]", [[0, -1], [0, 1]]),
        ("matrix_power [[1,1],[1,0]] 9", [[55, 34], [34, 21]]),
        ("matrix_power [[2,0],[0,3]] -2", [[0.25, 0], [0, 1 / 9]]),
        ("polyfit [0,1,2,3] [1,2,5,10] 2", [1, 0, 1]),
        ("polyroots [1,-3,3,-1]", [[1, 0], [1, 0], [1, 0]]),
        ("nth_roots -1 0 2", [[0, -1], [0, 1]]),
        ("dot [1e20,1,-1e20] [1,1,1]", 1),
        ("cross [1,0,0] [0,1,0]", [0, 0, 1]),
        ("norm [3,4]", 5),
        ("project [3,4] [1,1]", [3.5, 3.5]),
        ("unit_vector [3e300,4e300]", [0.6, 0.8]),
        ("vector_angle [1,0] [0,1]", math.pi / 2),
        ("slope_at 'sin(x^2)' 1", 2 * math.cos(1)),
        ("roots_in 'sin(x)' -pi pi", [-math.pi, 0, math.pi]),
        ("roots_in 'tan(x)' -6 6", [-math.pi, 0, math.pi]),
        ("roots_in '(x-0.321)^2' -1 1", [0.321]),
        ("roots_in 'cos(x)=x' 0 1", [0.7390851332151607]),
        ("extrema 'abs(x)' -1 3", [[0, 0], [3, 3]]),
        ("extrema '1' -1 1", [[-1, 1], [-1, 1]]),
        ("extrema 'x^2' -2 2", [[0, 0], [-2, 4]]),
        ("extrema 'x^3-3*x' -2 2", [[-2, -2], [-1, 2]]),
        ("extrema 'sin(x)' -10 10", [[-5 * math.pi / 2, -1], [-3 * math.pi / 2, 1]]),
        ("directional_limit 'abs(x)/x' x 0 left", -1),
        ("arc_length 'x' 1 0", math.sqrt(2)),
        ("arc_length 'abs(x)' -1 1", 2 * math.sqrt(2)),
        ("arc_length 'sqrt(1-x^2)' -1 1", math.pi),
        ("integrate '1/sqrt(x)' 0 1", 2),
        ("integrate 'log(x)' 0 1", -1),
        ("integrate 'sin(x)/x' -1 1", 1.892166140734366),
        ("dot [1,−3] [1,2]", -5),
        ("linsolve [[2,1,5],[1,−1,1]]", [2, 1]),
        ("summation 'k^2' k 1 100", 338350),
        ("product_over 'k' k 1 6", 720),
        ("function_table 'x^2' -1 1 2", [[-1, 1], [0, 0], [1, 1]]),
        ("recurrence '2*y+1' 0 4", [0, 1, 3, 7, 15]),
        ("integrate 'sin(x)' 0 pi", 2),
        ("integrate 'sin(4*pi*x)^2' 0 1", 0.5),
        ("normal_interval 9 10", 1.1285122074235907e-19),
        ("binomial_pmf 3 10 0.25", 0.25028228759765625),
        ("binomial_cdf 3 10 0.25", 0.7758750915527344),
        ("poisson_cdf 3 4", math.exp(-4) * (1 + 4 + 8 + 64 / 6)),
        ("poisson_pmf 0 0", 1),
        ("inv_normal 0.975", 1.959963984540054),
        ("loan_payment 1200 0 12", 100),
        ("future_value 1200 10 0 12", 1320),
    ],
)
def test_numeric_answers(run, source, expected):
    np.testing.assert_allclose(
        run(source), expected, rtol=1e-9, atol=0 if source.startswith("normal_interval") else 1e-12
    )


@pytest.mark.parametrize(
    "source",
    [
        "solve '0^x=3'",
        "solve 'exp(x)=x'",
        "inequality 'log(x,1)<1'",
        "solve 'x^13=1'",
        "solve 'x^(2^20)'",
        "solve '1/(x-x)'",
        "solve 'x+i' i",
        "solve 'x=2=3'",
        "solve 'sin(x)'",
        "solve 'x$1'",
        "solve 'missing()=3'",
        "inequality 'x<1+i'",
        "inequality 'x'",
        "inequality '1/0>2'",
        "system 'x*y=6;x-y=1'",
        "rref [[1,2],[3]]",
        "linsolve [[1]]",
        "matrix_power [[1,2],[2,4]] -1",
        "polyroots [0,1,2]",
        "nth_roots 1 0 0",
        "cross [1,2] [3,4]",
        "dot [1,2] [1]",
        "unit_vector [0,0]",
        "project [1,0] [0,0]",
        "polyfit [1,1] [0,1] 1",
        "hessian 'x^2' x x",
        "roots_in x 1 1",
        "extrema '1/x' -1 1",
        "nth_derivative x x 13",
        "slope_at 'abs(x)' 0",
        "limit 'abs(x)/x' x 0",
        "limit 'sin(1/x)' x 0",
        "limit 'sin(x)' x inf",
        "directional_limit 'sin(1/x)' x 0 left",
        "taylor '1/x' x 0 6",
        "taylor 'abs(x)' x 0 4",
        "taylor 'sqrt(x^2)' x 0 4",
        "limit 'tan(x)' x pi/2",
        "directional_limit 'tan(x)' x pi/2 right",
        "integrate '1/x' -1 1",
        "integrate '1/x' 0 1",
        "directional_limit '1/x' x 0 right",
        "summation k k 0 10000",
        "product_over '1/k' k 0 3",
        "rk4 'y' 0 1 1 0",
        "function_table x 1 5 256",
        "recurrence 'y' 1 256",
        "region 'x=y' -4 4",
        "surface '1/(x-x)' -1 1",
        "slope_field 'unknown(x)' -3 3",
        "implicit 'x+1' 2 2",
        "binomial_cdf 2 3 1.1",
        "poisson_pmf -1 1",
        "normal_interval 1 -1",
        "inv_normal 1",
        "loan_payment 100 2 0",
        "future_value -1 0 0 10",
    ],
)
def test_rejects_invalid_inputs(run, source):
    with pytest.raises(ValueError):
        run(source)


def test_assignments_and_method_boundaries(run):
    assert run("x=7") == 7
    assert run("x==3") == [3]
    assert run("x^2=4") == [-2, 2]
    assert run("x2 = 17") == 17
    assert run("x²=4") == [-2, 2]
    assert get_variable_store().get("x2") == 17
    assert run("x<0") == "(-∞, 0)"
    assert get_variable_store().get("x") == 7
    assert run("x+1") == 8
    run("def slope = derivative '3*x^2 + x' x")
    assert run("slope") == "6*x + 1"


def test_rk4_convergence_and_direction(run):
    exact = 2 * math.e - 2
    coarse = run("rk4 'x+y' 0 1 1 8")
    fine = run("rk4 'x+y' 0 1 1 16")
    assert len(fine) == 17 and fine[0] == [0, 1] and fine[-1][0] == 1
    assert abs(fine[-1][1] - exact) < abs(coarse[-1][1] - exact) / 10
    assert run("rk4 '1' 1 1 0 4")[-1] == [0, 0]


def test_portable_plots_have_axes_and_strict_boundaries(run):
    region = run("region 'x^2+y^2<=9; y>x' -4 4")
    assert "·" in region and "●" in region and "░" in region
    curve = run("implicit 'x^2+y^2=9' -4 4")
    assert "●" in curve and "░" not in curve
    assert "╱" in run("slope_field 'x-y' -3 3")
    surface = run("surface 'sin(x)*cos(y)' -4 4")
    assert len(surface.splitlines()) == 17
    assert {"·", "█"}.issubset(set(surface))


@pytest.mark.parametrize(
    ("source", "answer"),
    [
        ("3*x=2", "x = 2/3"),
        ("2*x^2+3*x+1=0", "x ∈ {-1, -1/2}"),
        ("x^2-x-1=0", "x = (1 ± √5)/2"),
        ("-2*x^2+16=0", "x = ±2√2"),
        ("x^2+3=0", "x = ±i√3"),
        ("4*x^2+4*x+1=0", "x = -1/2"),
        ("(x^2-1)/(x-1)=0", None),
        ("x^2-1=0", None),
        ("x^3=2", None),
        ("1e9*x^2+7=0", None),
    ],
)
def test_equivalent_roots_in_worked_solutions(source, answer):
    from core.lab_solver import root_form

    assert root_form(source) == answer
    if answer:
        command = f"solve '{source}'"
        assert answer in coaching(command, [], "student", {"solve": {}})
        assert answer in coaching(command, [], "grad", {"solve": {}})
        assert not coaching(command, [], "whiz", {"solve": {}})


def test_browse_all_lab_examples(operations, run):
    # Topic contents match the native forms. The same command can appear
    # in two topics, e.g. finding zeros under both Equations and Graphs.
    metadata = operations.get_operations_metadata()
    commands = {name for group in TOPICS.values() for name in group}
    assert len(commands) == 102
    assert len(TOPICS) == 10
    assert {"complex", "graphs", "equations", "matrices"} <= TOPICS.keys()
    assert "inequality" in TOPICS["equations"]
    assert "spectrum" in TOPICS["complex"]
    assert "hessian" in TOPICS["calculus"]
    for topic, names in TOPICS.items():
        entries = overview(topic)
        assert len(entries) == len(names)
        for name, row in zip(names, entries, strict=True):
            assert row.startswith(name + "  ")
            example = row.replace("  ", " ", 1)
            result = run(example)
            assert result is not None, example
            assert coaching(example, result, "student", metadata), name
            assert not coaching(example, result, "whiz", metadata)
    assert any(value.startswith("region ") for value in overview("inequalities"))
    assert any(value.startswith("hessian ") for value in overview("multivariable"))


def test_lab_topics_and_command_examples_are_distinct(operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("/lab complex")
    assert "complex_power" in app.output.text
    for name, args in [
        ("complex_phase", "3 4"),
        ("inverse", "[[3,1],[2,4]]"),
        ("derivative", "'sin(x^2)' x"),
        ("normal_interval", "-1 1 0 1"),
    ]:
        app._set_input("/lab " + name)
        app.submit_input()
        assert app.input.text == f"{name} {args}"
    assert not app.session_manager.get_current_commands()


def test_levels_change_coaching_only(operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    for command in ("grad student", "Math Whiz", "phd", "student"):
        app.run_command("/level " + command)
        assert app._study_level in LEVELS
        assert TUIConfig().get("study_level") == app._study_level
        app.run_command("system '2x+y=5; x-y=1'")
        assert app.session_manager.get_current_commands()[-1]["result"] == "x = 2, y = 1"
        if app._study_level == "whiz":
            assert "pivot columns" not in app.output.text
            assert not app._intro_lines()
    assert "R1" in app.output.text and "pivot columns" in app.output.text
    command = "roots_in 'cos(x)=x' 0 1"
    examples = [coaching(command, [0.739], key, app.operations_metadata) for key in LEVELS]
    assert len(examples[0]) > len(examples[1]) and examples[-1] == []
    app.run_command("/level invalid")
    assert app._study_level == "student"
    app._set_input("/lab system")
    app.submit_input()
    assert app.input.text == "system '2x+y=5; x-y=1'"
    assert len(app.session_manager.get_current_commands()) == 4
    assert all(set(names).issubset(app.operations_metadata) for names in TOPICS.values())


@pytest.mark.parametrize(
    ("kind", "formula", "x", "y", "answer"),
    [
        ("surface", "sin(x)*cos(y)", "π/2", "0", "z = 1"),
        ("surface", "z=x*y", "1/3", "3", "z = 1"),
        ("surface", "z = x + y", "−3", "1", "z = -2"),
        ("slope_field", "x-y", "-3", "1/2", "dy/dx = -3.5"),
        ("implicit", "x²+y²=9", "0", "3", "Δ = 0"),
        ("implicit", "x²+y²=9", "0", "0", "Δ = -9"),
        ("region", "x²+y²≤9; y>x", "0", "0", "Outside"),
        ("region", "x²+y²≤9; y≥x", "0", "0", "Inside"),
        ("region", "x²+y²≤9; y>x", "0", "3", "Inside"),
        ("region", "x²+y²≤9; y>x", "1", "3", "Outside"),
    ],
)
def test_lab_point_from_shell(kind, formula, x, y, answer, capsys):
    assert math_cli.main(["lab", "point", kind, formula, x, y]) == 0
    captured = capsys.readouterr()
    assert captured.out.strip().endswith(answer)
    assert not captured.err


def test_check_point_does_not_save_a_calculation(operations):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("4+5")
    before = list(app.session_manager.get_current_commands())
    app.run_command("/lab point region 'x²+y²≤9; y>x' 0 0")
    assert "Outside" in app.output.text
    assert "Condition 1 holds" in app.output.text
    assert "Condition 2 fails" in app.output.text
    app.run_command("/level whiz")
    app.run_command("/lab point region 'x²+y²≤9; y>x' 0 3")
    assert "Inside" in app.output.text
    assert "Condition 1" not in app.output.text
    assert before == app.session_manager.get_current_commands()
    app.run_command("ans + 1")
    assert app.session_manager.get_current_commands()[-1]["result"] == 10


@pytest.mark.parametrize(
    "args",
    [
        ["unknown", "x", "0", "0"],
        ["region", "1/x<1; y>0", "0", "1"],
        ["surface", "sqrt(x)", "-1", "0"],
        ["surface", "x", "ans", "0"],
        ["surface", "x", "clear", "1"],
        ["surface", "x", "0" * 257, "0"],
        ["implicit", "x=y", "1"],
        ["region", "x=y", "1", "1"],
        ["region", "x>0", "1", "2", "3"],
    ],
)
def test_lab_point_rejects_invalid_input(args, capsys):
    assert math_cli.main(["lab", "point", *args]) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "Error" in captured.err
