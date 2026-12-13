"""Typed JSON serialization and atomic persistence helpers for Math Zen."""

from __future__ import annotations

import json
import math
from contextlib import contextmanager
import os
import sys
import tempfile
from pathlib import Path
from typing import Any


TYPE_KEY = "__math_cli_type__"


def to_json_compatible(value: Any) -> Any:
    """Convert supported Math Zen values into JSON-compatible data."""

    module_name = type(value).__module__.split(".", 1)[0]

    if module_name == "numpy":
        if type(value).__name__ == "ndarray":
            return {
                TYPE_KEY: "numpy.ndarray",
                "dtype": str(getattr(value, "dtype", "")),
                "data": to_json_compatible(value.tolist()),
            }
        if hasattr(value, "item"):
            scalar = value.item()
            # longdouble and clongdouble may return another NumPy scalar
            # from item(). Their decimal strings preserve the extended precision.
            if type(scalar) is type(value):
                scalar = str(value)
            return {
                TYPE_KEY: "numpy.scalar",
                "dtype": str(getattr(value, "dtype", "")),
                "value": to_json_compatible(scalar),
            }

    if isinstance(value, float) and not math.isfinite(value):
        return {TYPE_KEY: "float", "value": str(value)}
    if value is None or isinstance(value, (bool, int, float, str)):
        return value

    if isinstance(value, complex):
        return {
            TYPE_KEY: "complex",
            "real": to_json_compatible(value.real),
            "imag": to_json_compatible(value.imag),
        }

    if isinstance(value, tuple):
        return {
            TYPE_KEY: "tuple",
            "items": [to_json_compatible(item) for item in value],
        }

    if isinstance(value, set):
        return {
            TYPE_KEY: "set",
            "items": [to_json_compatible(item) for item in value],
        }

    if isinstance(value, list):
        return [to_json_compatible(item) for item in value]

    if isinstance(value, dict):
        if all(isinstance(key, str) and key != TYPE_KEY for key in value):
            return {key: to_json_compatible(item) for key, item in value.items()}
        return {
            TYPE_KEY: "mapping",
            "items": [
                [to_json_compatible(key), to_json_compatible(item)] for key, item in value.items()
            ],
        }

    if module_name == "pandas":
        class_name = type(value).__name__
        if class_name == "DataFrame":
            return {
                TYPE_KEY: "pandas.DataFrame",
                "columns": to_json_compatible(list(value.columns)),
                "index": to_json_compatible(list(value.index)),
                "data": to_json_compatible(value.to_numpy().tolist()),
            }
        if class_name == "Series":
            return {
                TYPE_KEY: "pandas.Series",
                "name": to_json_compatible(value.name),
                "index": to_json_compatible(list(value.index)),
                "data": to_json_compatible(value.tolist()),
            }

    return {
        TYPE_KEY: "display",
        "module": type(value).__module__,
        "class": type(value).__qualname__,
        "value": str(value),
    }


def from_json_compatible(value: Any) -> Any:
    """Restore values produced by :func:`to_json_compatible`."""

    if isinstance(value, list):
        return [from_json_compatible(item) for item in value]

    if not isinstance(value, dict):
        return value

    value_type = value.get(TYPE_KEY)
    if value_type is None:
        return {key: from_json_compatible(item) for key, item in value.items()}

    if not isinstance(value_type, str):
        raise ValueError("Invalid value type in saved data")
    if value_type == "float":
        return float(value["value"])
    if value_type == "complex":
        return complex(from_json_compatible(value["real"]), from_json_compatible(value["imag"]))
    if value_type == "tuple":
        return tuple(from_json_compatible(item) for item in value["items"])
    if value_type == "set":
        return set(from_json_compatible(item) for item in value["items"])
    if value_type == "mapping":
        return {
            from_json_compatible(key): from_json_compatible(item) for key, item in value["items"]
        }
    if value_type == "display":
        return value["value"]

    if value_type.startswith("numpy."):
        try:
            import numpy as np
        except ImportError:
            return from_json_compatible(value.get("data", value.get("value")))

        if value_type == "numpy.ndarray":
            return np.asarray(
                from_json_compatible(value["data"]),
                dtype=value.get("dtype") or None,
            )
        scalar_value = from_json_compatible(value["value"])
        dtype_name = value.get("dtype")
        return np.dtype(dtype_name).type(scalar_value) if dtype_name else scalar_value

    if value_type.startswith("pandas."):
        data = from_json_compatible(value["data"])
        index = from_json_compatible(value["index"])
        try:
            import pandas as pd
        except ImportError:
            return data

        if value_type == "pandas.DataFrame":
            columns = from_json_compatible(value["columns"])
            return pd.DataFrame(data, index=index, columns=columns)
        return pd.Series(
            data,
            index=index,
            name=from_json_compatible(value["name"]),
        )

    return {key: from_json_compatible(item) for key, item in value.items() if key != TYPE_KEY}


def load_json(path: Path) -> Any:
    """Load and decode a JSON document from *path*."""

    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            return from_json_compatible(json.load(handle))
    except (TypeError, KeyError, RecursionError, OverflowError) as exc:
        raise ValueError(f"Invalid saved data in {Path(path).name}") from exc


@contextmanager
def state_lock(path: Path):
    """Serialize read-modify-write across terminal processes, even after replace()."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(f".{path.name}.lock").open("a+b") as lock:
        if sys.platform == "win32":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)


def file_revision(path: Path):
    """Check whether another terminal has replaced or edited a file."""
    try:
        info = path.stat()
        return info.st_ino, info.st_size, info.st_mtime_ns
    except FileNotFoundError:
        return None


@contextmanager
def atomic_text_file(path: Path):
    """Replace only after encoding and writing the entire result successfully."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            newline="",
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            yield handle
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def atomic_write_json(path: Path, data: Any, *, indent: int | None = 2) -> None:
    encoded = to_json_compatible(data)
    with atomic_text_file(path) as handle:
        json.dump(encoded, handle, indent=indent, allow_nan=False, ensure_ascii=False)
        handle.write("\n")


def validate_entries(entries: Any) -> None:
    if not isinstance(entries, list) or not all(
        isinstance(entry, dict)
        and isinstance(entry.get("command"), str)
        and "result" in entry
        and isinstance(entry.get("timestamp", ""), str)
        for entry in entries
    ):
        raise ValueError("Invalid calculation history")
