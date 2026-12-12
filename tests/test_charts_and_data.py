"""Charts are calculator results and must fit the current terminal."""

import math
import os

import pytest

from cli.command_engine import MathCommandEngine
from math_cli import main
from utils.data_io import get_data_manager
from utils.plotting import ASCIIPlotter, plot_expression


@pytest.mark.parametrize("expression", ["1/x", "log(x)", "sin(x) + 0.3 * cos(2*x)", "x^2"])
def test_valid_plot_ranges_need_not_include_zero(expression):
    plot = plot_expression(expression, 1, 4, width=32, height=9)
    assert "Error" not in plot
    assert "│" in plot


@pytest.mark.parametrize(
    "cmd",
    [
        "plot sin 0 6.28",
        "plot_data 1 3 5",
        "plot_bar 10 20",
        "plot_line 9",
        'plot "sin(x)+cos(x)" 1 5',
    ],
)
def test_chart_uses_single_output_channel(operations, cmd, capsys):
    engine = MathCommandEngine(operations, operations.get_operations_metadata())
    result = engine.execute(cmd).result
    assert "│" in result and len(result.splitlines()) > 5
    assert engine.history.get_entry(0)["result"] == result
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "args",
    [
        ["plot", "unknown", "0", "2"],
        ["plot", "sqrt", "-3", "-1"],
        ["plot", "sin", "1", "1"],
        ["plot_data", "foo", "99"],
        ["plot", "log(x)", "-5", "-1"],
    ],
)
def test_failed_chart_is_not_reported_as_success(args, capsys):
    assert main(args) == 2
    result = capsys.readouterr()
    assert not result.out
    assert "Error" in result.err and "Plotted" not in result.err


def test_chart_fits_the_tape(operations, monkeypatch):
    from cli.interactive_app import FullScreenInteractiveApp

    monkeypatch.setattr("shutil.get_terminal_size", lambda *a: os.terminal_size((80, 24)))
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("plot sin 0 6.28")
    assert "│" in app.output.text
    assert all(len(line) <= 44 for line in app.output.text.splitlines())
    assert len(app.output.text.splitlines()) <= 16


def test_bar_chart_always_includes_the_baseline():
    plot = ASCIIPlotter(width=32, height=9)
    plot.plot_data([100, 101, 102], style="bar")
    assert plot.y_min <= 0
    plot.plot_data([-100, -99, -98], style="bar")
    assert plot.y_max >= 0


def test_discontinuous_functions_do_not_draw_a_line_through_zero():
    plot = ASCIIPlotter(width=31, height=9)
    output = plot.plot_function(lambda x: 1 / x, -1, 1)
    assert "│" in output
    assert plot.canvas[4][15] in (" ", "┼", "│", "─")


@pytest.fixture
def data():
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame(
        {
            "x": [1.0, 3.0, 5.0],
            "y": [6, 6, 6],
            "code": ["2", "4", "6"],
            "g": ["a", "b", "a"],
            "empty": [math.nan] * 3,
        }
    )
    get_data_manager().loaded_datasets["tiny"] = frame
    return frame


@pytest.mark.parametrize(
    "command",
    [
        "plot_hist tiny x 2.5",
        "plot_hist tiny x 0",
        "plot_hist tiny empty",
        "plot_scatter tiny y x",
        "plot_scatter tiny x y",
        "plot_box tiny empty",
        "detect_outliers tiny empty",
        "detect_outliers tiny x -1",
        "bin_data tiny x 2.5",
        "sample_data tiny 2.75",
        "sort_data tiny x typo",
    ],
)
def test_data_commands_reject_invalid_parameters(operations, data, command):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    with pytest.raises(ValueError):
        engine.execute(command)


def test_constant_box_plot_works(operations, data):
    assert "Box Plot" in operations.execute_operation("plot_box", "tiny", "y")


def test_filter_respects_string_dtype(operations, data):
    operations.execute_operation("filter_data", "tiny", "code", "==", "2", "two")
    assert len(get_data_manager().get_dataset("two")) == 1


def test_groupby_numeric_mean_ignores_text_columns(operations, data):
    result = operations.execute_operation("groupby", "tiny", "g")
    assert result.loc["a", "x"] == 3
    assert "code" not in result.columns


def test_load_without_name_is_available_by_file_stem(operations, tmp_path, capsys):
    pytest.importorskip("pandas")
    csv = tmp_path / "measurements.CSV"
    csv.write_text("temp,value\n1,2\n2,3\n")
    summary = operations.execute_operation("load_data", str(csv))
    assert "measurements" in summary
    assert operations.execute_operation("data_info", "measurements")["rows"] == 2
    operations.execute_operation("save_data", "measurements", str(tmp_path / "out.json"))
    assert not capsys.readouterr().out


def test_fill_reports_number_actually_filled(operations, data):
    result = operations.execute_operation("fill_nulls", "tiny", "mean", "filled")
    assert "Filled 0" in result
    assert get_data_manager().get_dataset("filled")["empty"].isna().all()


def test_plot_uses_local_coefficients_but_reserves_the_x_axis(operations):
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    engine.execute("gain = 2")
    engine.execute("x = 20")
    reference = engine.execute('plot "2*sin(x)" -6 6').result.splitlines()[1:]
    for formula in ("gain*sin(x)", "$gain*sin(x)"):
        result = engine.execute(f'plot "{formula}" -6 6').result
        assert result.splitlines()[1:] == reference
    assert engine.execute("x").result == 20
