"""Local imports and synced fields share the same data-only checks."""

import json
import os

import pytest

from utils import notebook_sync
from utils.data_io import DataManager
from utils.serialization import checked_json, load_json, read_local


@pytest.mark.parametrize(
    "bad",
    [
        '{"name":"One","name":"Two"}',
        '{"a":2,"\\u0061":3}',
        '{"é":1,"e\\u0301":2}',
        '{"x":1e9999}',
        '{"y":NaN}',
        '{"z":Infinity}',
        '{"v":"\\ud800"}',
        "[" * 33 + "1" + "]" * 33,
    ],
)
def test_files_and_synced_fields_reject_the_same_invalid_data(tmp_path, bad):
    source = tmp_path / "sample.json"
    source.write_text(bad)
    with pytest.raises(ValueError):
        load_json(source, portable=True)
    with pytest.raises(ValueError):
        notebook_sync.decode(bad)


@pytest.mark.parametrize(
    "value",
    [
        {"__math_cli_type__": "numpy.ndarray", "dtype": "object", "data": [0]},
        {"__math_cli_type__": "numpy.ndarray", "dtype": "S12", "data": [0]},
        {"__math_cli_type__": "numpy.scalar", "dtype": "float64", "value": [3]},
        {"__math_cli_type__": "pandas.DataFrame", "data": 5, "columns": ["x"], "index": [0]},
        {
            "__math_cli_type__": "pandas.DataFrame",
            "data": [[1]],
            "columns": ["x", "y"],
            "index": [0],
        },
        {"__math_cli_type__": "pandas.Series", "data": [1], "index": [0, 1], "name": "x"},
    ],
)
def test_invalid_typed_values_fail_before_any_conversion(tmp_path, value):
    path = tmp_path / "saved.json"
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        load_json(path, portable=True)
    with pytest.raises(ValueError):
        notebook_sync.decode(json.dumps(value))


def test_regular_local_source_and_whole_file_bound(tmp_path):
    source = tmp_path / "file.json"
    source.write_bytes(b'\xef\xbb\xbf{"x":2}')
    assert checked_json(read_local(source, 10)) == {"x": 2}
    with pytest.raises(ValueError, match="size"):
        read_local(source, 9)
    alias = tmp_path / "linked.json"
    alias.symlink_to(source)
    with pytest.raises(ValueError, match="link"):
        load_json(alias, portable=True)
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "pipe")
        with pytest.raises(ValueError, match="regular"):
            read_local(tmp_path / "pipe")


@pytest.mark.parametrize("extension", ["json", "csv"])
def test_tables_require_a_local_file_before_calling_the_reader(monkeypatch, extension):
    pd = pytest.importorskip("pandas")
    manager = DataManager()
    monkeypatch.setattr(
        pd, "read_" + extension, lambda *a, **k: pytest.fail("non-file sent to pandas")
    )
    for scheme in ("https://", "file://", "s3://", "//"):
        with pytest.raises(ValueError, match="local"):
            getattr(manager, "load_" + extension)(
                scheme + "example.invalid/demo." + extension, name="demo"
            )
    assert manager.loaded_datasets == {}


def test_csv_is_sheet_friendly_while_json_and_source_keep_original_text(tmp_path):
    import csv

    pd = pytest.importorskip("pandas")
    manager = DataManager()
    rows = ["=SUM(1,2)", "@label", "＝label", " -text", " +text", "ok", "-3.5", "+4e-2"]
    frame = pd.DataFrame({"=heading": rows, "numbers": list(range(-4, 4))})
    manager.save_csv(frame, tmp_path / "cells.csv")
    manager.save_json(frame, tmp_path / "cells.json")
    with (tmp_path / "cells.csv").open(newline="") as f:
        output = list(csv.reader(f))
    assert output[0] == ["'=heading", "numbers"]
    assert [r[0] for r in output[1:]] == ["'" + x for x in rows[:5]] + rows[5:]
    assert output[1][1] == "-4"
    assert json.loads((tmp_path / "cells.json").read_text())[0]["=heading"] == rows[0]
    assert frame.iloc[0, 0] == rows[0]


def test_sparse_table_shape_and_duplicate_headers_checked_before_conversion(tmp_path, monkeypatch):
    pd = pytest.importorskip("pandas")
    monkeypatch.setattr(pd, "read_json", lambda *args, **kw: pytest.fail("unexpected conversion"))
    path = tmp_path / "data.json"
    for text in ('[{"a":0,"a":1}]', json.dumps([{str(i): 1} for i in range(1001)])):
        path.write_text(text)
        with pytest.raises(ValueError):
            DataManager().load_json(path)


def test_read_former_local_text_array_without_constructing_a_supplied_type(tmp_path):
    from utils.serialization import atomic_write_json

    file = tmp_path / "history.json"
    previous = [
        {"result": {"__math_cli_type__": "numpy.ndarray", "dtype": "<U10", "data": ["R", "G"]}}
    ]
    file.write_text(json.dumps(previous))
    assert load_json(file) == [{"result": ["R", "G"]}]
    with pytest.raises(ValueError):
        load_json(file, portable=True)
    np = pytest.importorskip("numpy")
    atomic_write_json(
        file, {"letters": np.array(["R", "G"]), "items": np.array([1, "x"], dtype=object)}
    )
    assert load_json(file, portable=True) == {"letters": ["R", "G"], "items": [1, "x"]}


@pytest.mark.parametrize(
    "value",
    [
        {"__math_cli_type__": "float", "value": "inf"},
        {"__math_cli_type__": "something.unknown", "value": "data"},
        {"__math_cli_type__": "mapping", "items": [[1, 2], [1, 3]]},
    ],
)
def test_reserved_nonportable_tags_do_not_replace_shared_values(value):
    with pytest.raises(ValueError):
        notebook_sync.decode(json.dumps(value))


def test_scripts_and_nested_commands_share_a_limit_and_recover(operations, tmp_path):
    from cli.script_runner import ScriptRunner

    runner = ScriptRunner(operations)
    f = tmp_path / "large.mathcli"
    f.write_text("1\n" + "#" * 65_536)
    assert not runner.run_script(str(f))["success"]
    assert not runner.run_script_string("1;" * 1025)["success"]
    f.write_text("1\n" * 600)
    outer = tmp_path / "parent.mathcli"
    outer.write_text("run large.mathcli\nrun large.mathcli")
    failed = runner.run_script(str(outer))
    assert not failed["success"] and "1,024" in failed["error"]
    success = runner.run_script_string("1+2; ans+4\nsolve_system 'x+y=2;x-y=0' x,y")
    assert success["success"] and success["outputs"] == ["3", "7", "(x, y) ∈ {(1, 1)}"]
    with pytest.raises(ValueError, match="65,536"):
        runner.engine.execute("2+" * 33000)


@pytest.mark.parametrize("plain", [True, False])
def test_controls_are_visible_before_terminal_styling(plain):
    from io import StringIO

    from utils.terminal import Terminal, literal

    class Display(StringIO):
        def isatty(self):
            return True

    stream = Display()
    terminal = Terminal(["--plain"] if plain else [], stream)
    sample = "三 ∫ √π — مرحبا 👩‍🏫\n\t2/3"
    value = sample + "\x1b\x9b\x07\r\b\u202e"
    assert literal(sample) == sample
    assert literal(literal(value)) == literal(value)
    for emit in (terminal.error, terminal.help, terminal.result):
        emit(value)
    output = stream.getvalue()
    assert "三 ∫ √π — مرحبا 👩‍🏫" in output
    assert output.count(r"\x1b\x9b\x07\r\x08\u202e") == 3
    assert all(char not in output for char in "\x9b\x07\r\b\u202e")
    if plain:
        assert "\x1b" not in output


def test_controls_do_not_modify_export_data_or_the_prompt_layout(capsys, monkeypatch):
    from cli.workspace_style import fit_line
    from utils import visual

    raw = "x\x1b\u202e"
    row = {"command": raw, "result": raw, "timestamp": raw}
    original = row.copy()
    monkeypatch.setattr(visual.preferences, "colors_enabled", False)
    visual.print_history_table([row])
    visual.print_result(raw)
    visual.print_error(raw)
    output = capsys.readouterr().out
    assert raw not in output
    assert r"x\x1b\u202e" in output
    assert fit_line(raw, 12).strip() == r"x\x1b\u202e"
    assert row == original


def test_table_preview_treats_cells_and_column_labels_as_literal_text():
    from io import StringIO
    from unittest.mock import patch

    from rich.console import Console

    frame = pytest.importorskip("pandas").DataFrame({"[i]label[/i]": ["[b]cell[/b]\x1b"]})
    stream = StringIO()
    with patch("utils.data_io.console", Console(file=stream, width=100)):
        DataManager().preview(frame)
    assert "[i]label[/i]" in stream.getvalue()
    assert r"[b]cell[/b]\x1b" in stream.getvalue()
