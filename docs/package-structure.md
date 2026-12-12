# Where to make a change

| Area | Starting points |
| --- | --- |
| Console scripts | [pyproject.toml](../pyproject.toml), [math_cli_app](../math_cli_app/__init__.py), [math_cli.py](../math_cli.py) |
| Shared execution | [Command engine](../cli/command_engine.py), [expression grammar](../cli/expression.py), [numeric checks](../core/numbers.py) |
| Full-screen interface | [Application](../cli/interactive_app.py), [panel models](../cli/workspace_panels.py), [syntax colors](../cli/workspace_style.py), [preferences](../cli/tui_config.py) |
| Classic prompt | [Interactive loop](../cli/interactive_mode.py), [keybindings](../cli/keybindings.py), [completion](../cli/autocompletion.py) |
| Plugins | [Operation protocol](../core/base_operations.py), [plugin manager](../core/plugin_manager.py), [built-ins](../plugins), [worked examples](../cli/examples.py) |
| State | [Workspace](../core/workspace.py), [variables](../core/variables.py), [functions](../core/user_functions.py), [sessions](../utils/sessions.py), [history](../utils/history.py) |
| Files | [Serialization](../utils/serialization.py), [session documents](../utils/exporters.py), [tables](../utils/data_io.py), [scripts](../cli/script_runner.py) |
| Charts | [Basic renderer](../utils/plotting.py), [statistical plots](../utils/advanced_plotting.py) |
| Tests | [CLI tests](../tests), [cross-platform inputs and outputs](../tests/fixtures), [reference generator](../scripts/command_reference.py) |

## Development loop

```sh
uv sync --all-extras --frozen
uv run --all-extras --frozen python -m pytest -q
uv run --all-extras --frozen python -m scripts.command_reference
```

Run the full test suite with the scientific and data extras. It covers the minimal installation by simulating missing optional packages. The [CI workflow](../.github/workflows/ci.yml) also builds the package and checks both console scripts in a clean environment.

For manual interactive tests, isolate both home and configuration directories so experiments stay out of real history.

```sh
test_home="$(mktemp -d)"
HOME="$test_home" XDG_CONFIG_HOME="$test_home/.config" .venv/bin/python math_cli.py -i
```

[Execution flow](command-execution.md) · [Class relationships](class-diagram.md) · [Writing extensions](plugin-system.md) · [iPhone checks](parity.md)
