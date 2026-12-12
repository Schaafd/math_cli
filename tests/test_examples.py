"""The examples shown in help and search must run on actual calculator input."""

from pathlib import Path

import pytest

from cli.command_engine import MathCommandEngine
from core.plugin_manager import PluginManager
from math_cli import main


def _builtins():
    plugins = PluginManager()
    plugins.discover_plugins()
    return sorted(n for n in plugins.operations if not n.startswith("_"))


@pytest.mark.parametrize("name", _builtins())
def test_each_builtin_example_runs_in_the_calculator(
    name, operations, tmp_path, monkeypatch, capsys
):
    from cli.examples import example_for

    monkeypatch.chdir(tmp_path)
    metadata = operations.get_operations_metadata()
    calc = MathCommandEngine(operations, metadata, record_history=False)
    source = example_for(name, metadata[name])
    assert source and source.partition(" ")[0] == name
    module = operations.operations[name].__module__
    if module in {
        "plugins.data_analysis_plugin",
        "plugins.data_transform_plugin",
        "plugins.plotting_plugin",
    }:
        Path("measures.csv").write_text(
            "city,day,units,cost\nA,Mon,2,5\nB,Tue,4,8\nA,Tue,6,13\nB,Mon,8,16\n"
        )
        if name != "load_data":
            calc.execute("load_data measures.csv")
    elif module == "plugins.export_plugin" and name.startswith("import_"):
        calc.execute(source.replace("import_", "export_", 1))
    elif name in {"get", "unset", "vars"}:
        calc.execute("radius = 12")
    elif name in {"funcs", "undef"}:
        calc.execute("def double x = multiply $x 2")
    elif name == "run":
        Path("budget.mathcli").write_text("price = 20\nprice * 1.08\n")

    result = calc.execute(source).result
    assert result is not None
    assert not str(result).lower().startswith(("error:", "failed:"))
    assert not capsys.readouterr().out


def test_shell_help_supplies_a_usable_example(capsys):
    assert main(["log", "--help"]) == 0
    output = capsys.readouterr().out
    assert "log 100 10" in output
