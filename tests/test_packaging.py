import os
import shlex
import shutil
import subprocess
import sys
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
    assert pyproject["project"]["version"] == "0.9.0"


@pytest.mark.skipif(os.name != "posix", reason="The source installer uses bash")
@pytest.mark.parametrize("manager", ["uv", "pipx", "python3.15"])
def test_source_install_checks_its_own_command(tmp_path, manager):
    """Keep the installer offline and exercise the actual calculator on a clean PATH."""
    root = Path(__file__).resolve().parents[1]
    source = tmp_path / "Math Zen"
    tools = tmp_path / "tools"
    installed = tmp_path / "new bin"
    for folder in (source, tools, installed):
        folder.mkdir()
    for script in ("install.sh", "update.sh"):
        shutil.copy(root / script, source / script)
        (source / script).chmod(0o700)

    def executable(path, body):
        path.write_text("#!/bin/bash\nset -eu\n" + body + "\n")
        path.chmod(0o700)

    # No real tool manager can run. Simulate installing to a bin directory
    # that is not yet on PATH, with a different calculator earlier on PATH.
    for name in ("bash", "dirname"):
        (tools / name).symlink_to(shutil.which(name))
    executable(
        tools / manager,
        r"""case "$*" in
  "tool dir --bin"|"environment --value PIPX_BIN_DIR"|*sysconfig*) echo "$DEST" ;;
  "environment --value PIPX_LOCAL_VENVS") echo "$HOME/venvs" ;;
  "tool install "*--force*) exit 72 ;;
  "tool install "*|"install "*|"-m pip install "*) echo installed > "$HOME/receipt" ;;
  *importlib.metadata*) [[ "$*" == *"/math-zen" ]] ;;
  *sys.version_info*) exit 0 ;;
  *) exit 70 ;;
esac""",
    )
    for command in ("math", "math-zen"):
        executable(tools / command, 'echo stale > "$HOME/stale"; exit 71')
    real = shlex.join([sys.executable, str(root / "math_cli.py")])
    command = installed / "math-zen"
    executable(command, f'exec {real} "$@"')
    if manager == "pipx":
        managed = tmp_path / "venvs" / "math-cli" / "bin" / "math-zen"
        managed.parent.mkdir(parents=True)
        command.rename(managed)
        command.symlink_to(managed)
    env = {"HOME": str(tmp_path), "PATH": str(tools), "DEST": str(installed)}

    def run_script(name):
        return subprocess.run(
            ["/bin/bash", str(source / name)],
            env=env,
            cwd=tmp_path,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

    run = run_script("install.sh")
    assert (tmp_path / "receipt").exists()
    assert not (tmp_path / "stale").exists()
    assert run.returncode == 0, (run.stdout, run.stderr)
    assert str(command) in run.stdout
    assert "PATH" in run.stdout
    assert "1/2" in run.stdout

    # A successful manager exit alone must not report a working installation.
    executable(command, "echo 5")
    failed = run_script("update.sh")
    assert failed.returncode != 0
    assert "Math Zen updated." not in failed.stdout
    assert "exact" in failed.stderr

    executable(command, "echo 5; exit 1")
    assert run_script("update.sh").returncode != 0

    if manager != "uv":  # uv checks file ownership unless forced.
        (tmp_path / "receipt").unlink()
        (installed / "math").write_text("unrelated calculator")
        refused = run_script("update.sh")
        assert refused.returncode != 0
        assert "already exists" in refused.stderr
        assert not (tmp_path / "receipt").exists()
