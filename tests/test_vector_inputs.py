"""Small numbers-only workflows share names with the named table tools."""

import pytest

from cli.command_engine import MathCommandEngine


@pytest.fixture
def calc(operations):
    return MathCommandEngine(operations, operations.get_operations_metadata(), record_history=False)


@pytest.mark.parametrize(
    "source,expected",
    [
        ("normalize_data 4 4 4", [0.5, 0.5, 0.5]),
        ("normalize_data [-2, 0, 2]", [0, 0.5, 1]),
        ("series 1 4 1 | add_column 10 $", [11, 12, 13, 14]),
        ("series 1 4 1 | filter_data 2 $", [3, 4]),
        ("sort_data false [2, 1, 3]", [3, 2, 1]),
        ("series 0 4 1 | aggregate_data sum $", 10),
        ("aggregate_data count 4 5 6", 3),
        ("aggregate_data max 4 5 6", 6),
        ("aggregate_data min 4 5 6", 4),
        ("missing_values 1 0 null 2 nan", 2),
        ("drop_nulls 1 0 null 2 nan", [1, 0, 2]),
        ("fill_nulls 3 1 0 null 2 nan", [1, 0, 3, 2, 3]),
        ("correlation_matrix [1, 2, 3] [4, 2, 0]", -1),
        ("sort_data true 4 1 2 | mean", 7 / 3),
    ],
)
def test_inline_arrays(calc, source, expected):
    assert calc.execute(source).result == pytest.approx(expected)


@pytest.mark.parametrize(
    "source",
    [
        "filter_data 2",
        "sort_data true",
        "correlation_matrix [1,2] [1]",
        "add_column 2 invalid 4",
        "detect_outliers 1 2 3",
        "normalize_data 2 banana",
        "aggregate_data mean",
        "aggregate_data sum [3, 4",
        "filter_data 2 1e999",
    ],
)
def test_invalid_array_form_has_a_clean_error(calc, source):
    with pytest.raises(ValueError):
        calc.execute(source)


@pytest.mark.parametrize(
    "source",
    [
        "plot 1 3 2 5",
        "plot_hist 3 1 2 3 4 6",
        "plot_box 1 2 3 4 8",
        "plot_heatmap [[1,0],[0,1]]",
        "plot_scatter 1,2,3 2,4,6",
    ],
)
def test_plot_commands_also_accept_samples(calc, source):
    result = calc.execute(source).result
    assert "Plotted" in result and "\n" in result


def test_plot_data_accepts_named_numeric_columns(calc, tmp_path):
    csv = tmp_path / "sales.csv"
    csv.write_text("units,cost\n2,8\n3,10\n4,15\n")
    calc.execute(f"load_data '{csv}'")
    result = calc.execute("plot_data sales units cost").result
    assert "Plotted" in result and "\n" in result


def test_sample_data_draws_without_replacement(calc):
    sample = calc.execute("sample_data 3 7 8 9 10 11").result
    assert len(sample) == len(set(sample)) == 3
    assert set(sample) <= {7, 8, 9, 10, 11}
    assert sorted(calc.execute("sample_data 3 [4, 5, 6]").result) == [4, 5, 6]


@pytest.mark.parametrize("invalid", ["0", "-1", "4", "1.5", "true"])
def test_sample_size_is_a_positive_integer_with_enough_values(calc, invalid):
    with pytest.raises(ValueError, match="integer|size|Sample"):
        calc.execute(f"sample_data {invalid} 4 5 6")


@pytest.mark.parametrize("suffix", ["csv", "json"])
def test_save_inline_data_round_trips_through_table_loader(calc, tmp_path, suffix):
    from utils.data_io import get_data_manager

    path = tmp_path / f"small set.{suffix}"
    calc.execute(f'save_data "{path}" 0 2 4 6')
    calc.execute(f'load_data "{path}" {suffix} samples')
    assert get_data_manager().get_dataset("samples")["value"].tolist() == [0, 2, 4, 6]
    calc.execute(f'series 5 7 1 | save_data "{path}" $')
    calc.execute(f'load_data "{path}" {suffix} samples')
    assert get_data_manager().get_dataset("samples")["value"].tolist() == [5, 6, 7]


@pytest.mark.parametrize("suffix", ["csv", "json"])
def test_failed_dataset_save_keeps_last_complete_file(tmp_path, monkeypatch, suffix):
    import pandas as pd
    from utils.data_io import get_data_manager
    from pathlib import Path

    def interrupted(self, destination, **kwargs):
        if hasattr(destination, "write"):
            destination.write("partial")
        else:
            Path(destination).write_text("partial")
        raise OSError("Disk full")

    path = tmp_path / f"values.{suffix}"
    path.write_text("complete")
    frame = pd.DataFrame({"value": [1, 3]})
    monkeypatch.setattr(pd.DataFrame, f"to_{suffix}", interrupted)
    with pytest.raises(ValueError, match="Disk full"):
        getattr(get_data_manager(), f"save_{suffix}")(frame, str(path))
    assert path.read_text() == "complete"
