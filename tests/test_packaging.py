from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python < 3.11
    tomllib = None


def test_pyproject_installs_short_math_command_alias():
    if tomllib is None:
        pytest.skip("tomllib is not available")

    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text())

    scripts = pyproject["project"]["scripts"]
    assert scripts["math"] == "math_cli_app:main"
    assert scripts["math-zen"] == "math_cli_app:main"
    assert scripts["math-zen-mcp"] == "cli.mcp_server:main"
    assert scripts["math-cli"] == "math_cli_app:main"
    assert scripts["math-cli-mcp"] == "cli.mcp_server:main"


def test_pyproject_requires_supported_python_and_current_version():
    if tomllib is None:
        pytest.skip("tomllib is not available")

    pyproject_path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text())

    assert pyproject["project"]["requires-python"] == ">=3.11"
    assert pyproject["project"]["version"] == "0.8.0"
