"""Dependency-free charts for the shell, prompt and full-screen tape."""

from core.base_operations import MathOperation, NumericOperation
from utils.plotting import ASCIIPlotter, chart_dimensions, chart_result, plot_function_string


class PlotFunctionOperation(MathOperation):
    name = "plot"
    category = "visualization"
    args = ["function", "start", "end"]
    alternate_args = [["*values"]]
    help = "Plot a function or expression, e.g. plot sin 0 6.28 or plot 'x^2 + 1' -2 2"

    @classmethod
    def execute(cls, function, start=None, end=None, *rest):
        if not isinstance(function, str):
            values = [v for v in (function, start, end, *rest) if v is not None]
            if len(values) == 1 and isinstance(function, (list, tuple)):
                values = function
            return _data_plot(values, "line")
        if start is None or end is None or rest:
            raise ValueError("Use plot <function> <start> <end>")
        width, height = chart_dimensions()
        chart = plot_function_string(str(function), start, end, width - 10, height)
        return chart_result(f"Plotted {function}  ·  {start} to {end}", chart)


def _data_plot(values, style):
    NumericOperation.validate(*values)
    width, height = chart_dimensions()
    plotter = ASCIIPlotter(width=width - 10, height=height)
    return chart_result(
        f"Plotted {len(values)} values  ·  {style}", plotter.plot_data(values, style=style)
    )


class PlotDataOperation(MathOperation):
    alternate_args = [["dataset", "x_column", "y_column"]]
    name = "plot_data"
    category = "visualization"
    args = ["*values"]
    help = "Plot data points, e.g. plot_data 10 20 15 30 25"

    @classmethod
    def execute(cls, *values):
        if len(values) == 3 and isinstance(values[0], str):
            from plugins.plotting_plugin import PlotScatterOperation

            return PlotScatterOperation.execute(*values)
        if len(values) == 1 and isinstance(values[0], (list, tuple)):
            values = values[0]
        return _data_plot(values, "scatter")


class PlotBarOperation(NumericOperation):
    name = "plot_bar"
    category = "visualization"
    args = ["*values"]
    help = "Draw a bar chart, e.g. plot_bar 3 8 5 7"

    @classmethod
    def execute(cls, *values):
        return _data_plot(values, "bar")


class PlotLineOperation(NumericOperation):
    name = "plot_line"
    category = "visualization"
    args = ["*values"]
    help = "Draw a line chart, e.g. plot_line 3 8 5 7"

    @classmethod
    def execute(cls, *values):
        return _data_plot(values, "line")
