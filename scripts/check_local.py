"""Run the release checks from a trusted local commit using Python 3.11+ and uv."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ("3.11", "3.12", "3.13", "3.14", "3.15")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(message)


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", "-c", "core.hooksPath=/dev/null", "-C", ROOT, *args], text=True
    ).strip()


def count_passed(report: Path) -> int:
    (suite,) = ET.parse(report).getroot()
    count = int(suite.attrib["tests"])
    require(
        count > 0 and all(int(suite.attrib[key]) == 0 for key in ("errors", "failures", "skipped")),
        "Incomplete test run.",
    )
    return count


def package(repo: Path, work: Path, env: dict[str, str]) -> None:
    """Install the built wheel with base dependencies and run outside the source tree."""
    dist = work / "dist"
    venv = work / "install"
    subprocess.run(["uv", "build", "--out-dir", dist], cwd=repo, env=env, check=True)
    (source,) = dist.glob("*.tar.gz")
    (wheel,) = dist.glob("*.whl")
    with tarfile.open(source) as archive:
        names = {name.partition("/")[2] for name in archive.getnames()}
    expected = {
        "tests/fixtures/swift_samples.json",
        "scripts/check_local.py",
        ".github/workflows/ci.yml",
        "uv.lock",
        "cli/lessons.json",
        "cli/articles.json",
    }
    require(expected <= names, f"Missing source files {sorted(expected - names)}")
    subprocess.run(["uv", "venv", "--python", "3.11", venv], cwd=work, env=env, check=True)
    bindir = venv / "bin"
    subprocess.run(
        ["uv", "pip", "install", "--python", bindir / "python", wheel],
        cwd=work,
        env=env,
        check=True,
    )
    checks = [
        (["math", "--plain", "add", "2", "3"], "5"),
        (["math", "guide", "--offline", "learn"], "Learn Math Zen"),
        (["math", "guide", "--find", "slope"], "graphs#trace"),
        (["math", "learn", "graph", "--plain"], "Read a curve"),
        (["math", "learn", "--list"], "Keep the missing point"),
        (["math-zen", "--version"], "Math Zen "),
        (["math-zen-mcp", "--help"], "--full-access"),
        (["math-cli", "--plain", "7 + 9 * 2"], "25"),
        (["math", "--plain", "sqrt(9)! + 1"], "7"),
        (["math", "--plain", "--exact", "1/3+1/6"], "1/2"),
        (["math", "--plain", "--digits", "30", "pi"], "3.14159265358979323846264338328"),
        (["math", "--plain", "speak", "one third plus one sixth"], "1/2"),
        (["math", "derivative", "--help"], "math-cli[scientific]"),
        (["math", "--list-plugins"], "add"),
    ]
    for (program, *args), expected_value in checks:
        output = subprocess.check_output(
            [bindir / program, *args], text=True, cwd=work, env=env, timeout=90
        ).strip()
        exact = args[:1] == ["--plain"]
        require(
            output == expected_value if exact else expected_value in output,
            f"Unexpected wheel output for {program} {' '.join(args)}",
        )
    print(f"Verified source distribution and {len(checks)} wheel commands.")


def run_checks(version: str, revision: str, work: Path) -> dict[str, int | bool]:
    repo = work / "source"
    home = work / "home"
    home.mkdir(mode=0o700)
    env = {key: os.environ[key] for key in ("PATH", "LANG", "USER", "TMPDIR") if key in os.environ}
    env.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home),
        PYTHONNOUSERSITE="1",
        UV_NO_PROGRESS="1",
        UV_CACHE_DIR=subprocess.check_output(["uv", "cache", "dir"], text=True).strip(),
    )
    interpreter = subprocess.check_output(["uv", "python", "find", version], text=True).strip()
    subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "clone",
            "--quiet",
            "--no-hardlinks",
            "--no-checkout",
            ROOT,
            repo,
        ],
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach", revision],
        cwd=repo,
        env=env,
        check=True,
    )
    subprocess.run(
        ["uv", "sync", "--locked", "--all-extras", "--python", interpreter],
        cwd=repo,
        env=env,
        check=True,
    )
    bindir = repo / ".venv/bin"
    env["PATH"] = str(bindir) + os.pathsep + env["PATH"]

    def python(*args: str | Path) -> None:
        subprocess.run([bindir / "python", *args], cwd=repo, env=env, check=True)

    actual = subprocess.check_output(
        [bindir / "python", "-c", "import sys; print('%s.%s' % sys.version_info[:2])"],
        text=True,
        cwd=repo,
        env=env,
    ).strip()
    require(actual == version, f"Expected {version}, got {actual}.")
    sources = ("math_cli.py", "cli", "core", "plugins", "utils")
    python("-m", "compileall", "-q", *sources)
    python("-m", "ruff", "check", ".", "--select", "E9,F63,F7,F82")
    python(
        "-m",
        "mypy",
        "--ignore-missing-imports",
        "--follow-imports=skip",
        "math_cli.py",
        "math_cli_app",
        "utils/serialization.py",
        "utils/lazy_import.py",
    )
    python("-m", "bandit", "-q", "-r", *sources, "-x", "tests", "-s", "B110,B307")
    report = work / "results.xml"
    python("-m", "pytest", "--junitxml", report)
    count = count_passed(report)
    if version == "3.13":
        python("scripts/check_mcp_catalog.py")
    if version == "3.11":
        package(repo, work, env)
    return {"tests": count, "mcp": version == "3.13", "package": version == "3.11"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", choices=VERSIONS, help="Check just this Python minor release")
    parser.add_argument("--report", type=Path, help="Write a new JSON receipt only after success")
    args = parser.parse_args()
    require(
        sys.version_info >= (3, 11) and __debug__ and os.name == "posix" and os.getuid() != 0,
        "Use Python 3.11+ on macOS or Linux as a regular user, without -O.",
    )
    os.umask(0o077)
    revision = git("rev-parse", "HEAD")
    require(not git("status", "--porcelain"), "Commit or set aside local changes first.")
    results = {}
    for version in (args.python,) if args.python else VERSIONS:
        print(f"Checking {revision} on Python {version}", flush=True)
        with tempfile.TemporaryDirectory(prefix="math-zen-check-") as directory:
            results[version] = run_checks(version, revision, Path(directory).resolve())
    require(
        git("rev-parse", "HEAD") == revision and not git("status", "--porcelain"),
        "The checkout changed during verification.",
    )
    document = json.dumps({"source": revision, "versions": results}, sort_keys=True)
    if args.report:
        with args.report.open("x") as report:
            report.write(document + "\n")
    print(document)


if __name__ == "__main__":
    main()
