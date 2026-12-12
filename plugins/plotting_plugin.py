"""Text charts for named datasets."""

from __future__ import annotations

from core.base_operations import MathOperation
from plugins import inline_values
from core.numbers import require_integer
from utils.advanced_plotting import StatisticalPlotter
from utils.data_io import get_data_manager
from utils.lazy_import import LazyModule
from utils.plotting import chart_dimensions, chart_result

REQUIRED_DEPENDENCIES = ("numpy", "pandas")
pd = LazyModule("pandas")


def _column(dataset, column):
    df = get_data_manager().get_dataset(dataset)
    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found. Available: {list(df.columns)}")
    series = df[column]
    if not pd.api.types.is_numeric_dtype(series):
        raise ValueError(f"Column '{column}' must be numeric")
    return series.to_numpy(dtype=float, na_value=float("nan"))


class PlotHistogramOperation(inline_values.InlineValues, MathOperation):
    name = "plot_hist"
    args = ["dataset", "column", "?bins"]
    help = "Show a histogram, e.g. plot_hist data height 10"
    category = "visualization"

    alternate_args = [["bins", "*values"]]

    @staticmethod
    def from_values(bins, *values):
        bins = require_integer(bins, "bins")
        if not 1 <= bins <= 1000:
            raise ValueError("Choose between 1 and 1000 bins")
        chart = StatisticalPlotter(*chart_dimensions()).histogram(
            inline_values._sample(values), bins=bins
        )
        return chart_result(f"Plotted histogram · {bins} bins", chart)

    @classmethod
    def from_dataset(cls, dataset: str, column: str, bins=10) -> str:
        try:
            bins = require_integer(bins)
        except ValueError as exc:
            raise ValueError("bins must be an integer") from exc
        if not 1 <= bins <= 1000:
            raise ValueError("Choose between 1 and 1000 bins")
        chart = StatisticalPlotter(*chart_dimensions()).histogram(
            _column(dataset, column), bins=bins
        )
        return chart_result(f"Plotted histogram of {dataset}.{column}", chart)


class PlotBoxplotOperation(inline_values.InlineValues, MathOperation):
    name = "plot_box"
    args = ["dataset", "column", "?label"]
    help = "Show a box plot, e.g. plot_box data height"
    category = "visualization"

    alternate_args = [["*values"]]

    @staticmethod
    def from_values(*values):
        chart = StatisticalPlotter(*chart_dimensions()).boxplot(inline_values._sample(values))
        return chart_result("Plotted box plot", chart)

    @classmethod
    def from_dataset(cls, dataset: str, column: str, label=None) -> str:
        chart = StatisticalPlotter(*chart_dimensions()).boxplot(
            _column(dataset, column), label or column
        )
        return chart_result(f"Plotted box plot of {dataset}.{column}", chart)


class PlotScatterOperation(inline_values.InlineValues, MathOperation):
    name = "plot_scatter"
    args = ["dataset", "x_column", "y_column"]
    help = "Plot points and a fitted line, e.g. plot_scatter data height weight"
    category = "visualization"

    alternate_args = [["x_values", "y_values"]]

    @staticmethod
    def from_values(x, y):
        chart = StatisticalPlotter(*chart_dimensions()).scatter_with_regression(
            inline_values._vector(x), inline_values._vector(y)
        )
        return chart_result("Plotted points with regression", chart)

    @classmethod
    def from_dataset(cls, dataset: str, x_column: str, y_column: str) -> str:
        chart = StatisticalPlotter(*chart_dimensions()).scatter_with_regression(
            _column(dataset, x_column), _column(dataset, y_column)
        )
        return chart_result(f"Plotted {x_column} vs {y_column} with regression", chart)


class PlotHeatmapOperation(inline_values.InlineValues, MathOperation):
    name = "plot_heatmap"
    args = ["dataset"]
    help = "Show correlations between numerical columns, e.g. plot_heatmap data"
    category = "visualization"

    alternate_args = [["matrix"]]

    @staticmethod
    def from_values(matrix):
        if not isinstance(matrix, (list, tuple)) or not matrix:
            raise ValueError("Supply a rectangular array")
        data = pd.DataFrame([inline_values._sample(row) for row in matrix])
        if data.isna().any().any():
            raise ValueError("Every row must have the same size")
        chart = StatisticalPlotter(*chart_dimensions()).heatmap(data)
        return chart_result("Plotted heatmap", chart)

    @classmethod
    def from_dataset(cls, dataset: str) -> str:
        data = get_data_manager().get_dataset(dataset).select_dtypes(include="number")
        if data.empty:
            raise ValueError(f"Dataset '{dataset}' has no numeric columns for correlation")
        chart = StatisticalPlotter(*chart_dimensions()).heatmap(data.corr())
        return chart_result(f"Plotted correlation heatmap for {dataset}", chart)
