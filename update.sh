#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bin_dir=""

# pipx --force and pip --user can replace an unrelated executable. Only
# allow an existing command when this manager already owns it.
check_commands() {
  local manager="$1" name file
  for name in math math-zen math-cli math-zen-mcp math-cli-mcp; do
    file="$bin_dir/$name"
    [[ -e "$file" || -L "$file" ]] || continue
    if [[ "$manager" == pipx ]]; then
      [[ "$file" -ef "$2/$name" ]] && continue
    elif [[ ! -L "$file" ]] && "$2" -P -c '
import importlib.metadata as metadata
import os
import sys

try:
    files = metadata.files("math-cli") or []
except metadata.PackageNotFoundError:
    files = []
sys.exit(not any(os.path.abspath(f.locate()) == sys.argv[1] for f in files))
' "$file"; then
      continue
    fi
    echo "Error: $file already exists. Use a separate virtual environment to keep both tools." >&2
    return 1
  done
}

install_editable() {
  if command -v uv >/dev/null 2>&1; then
    bin_dir="$(uv tool dir --bin)"
    uv tool install --reinstall-package math-cli --editable "$ROOT_DIR[all]"
  elif command -v pipx >/dev/null 2>&1; then
    bin_dir="$(pipx environment --value PIPX_BIN_DIR)"
    local venv_dir
    venv_dir="$(pipx environment --value PIPX_LOCAL_VENVS)"
    check_commands pipx "$venv_dir/math-cli/bin"
    pipx install --force --editable "$ROOT_DIR[all]"
  else
    local python_cmd
    python_cmd=""
    for candidate in python3.15 python3.14 python3.13 python3.12 python3.11 python3; do
      if command -v "$candidate" >/dev/null 2>&1 \
          && "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))'; then
        python_cmd="$candidate"
        break
      fi
    done

    if [[ -z "$python_cmd" ]]; then
      echo "Error: Math Zen requires Python 3.11 or newer." >&2
      return 1
    fi

    bin_dir="$("$python_cmd" -c 'import sysconfig
print(sysconfig.get_path("scripts", scheme=sysconfig.get_preferred_scheme("user")))')"
    check_commands pip "$python_cmd"
    "$python_cmd" -m pip install --user --upgrade --editable "$ROOT_DIR[all]"
  fi
}

verify_install() {
  # A first install may not be on PATH yet. An unrelated command named
  # "math" might be. Check the entry point from this installation only.
  local math_cmd="$bin_dir/math-zen"
  if [[ -z "$bin_dir" || ! -x "$math_cmd" ]]; then
    echo "Error: the installer did not create $math_cmd." >&2
    return 1
  fi

  # Verify real answers. A suggestion list changes when new commands ship.
  local result
  if ! result="$("$math_cmd" --plain add 2 3)" || [[ "$result" != 5 ]]; then
    echo "Error: math-zen add 2 3 did not return 5." >&2
    return 1
  fi
  if ! result="$("$math_cmd" --plain --exact '1/3 + 1/6')" || [[ "$result" != 1/2 ]]; then
    echo "Error: the exact calculation 1/3 + 1/6 did not return 1/2." >&2
    return 1
  fi

  echo "Math Zen updated."
  echo "Command: $math_cmd"
  echo "Verified 2 + 3 = 5 and 1/3 + 1/6 = 1/2."
  if [[ "$(command -v math-zen || true)" != "$math_cmd" ]]; then
    echo "Put $bin_dir first on PATH to use this version of math-zen."
  fi
}

install_editable
verify_install
