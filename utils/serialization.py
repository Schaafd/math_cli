"""Typed JSON serialization and atomic persistence helpers for Math Zen."""

from __future__ import annotations

import json
import math
import os
import re
import stat
import sys
import tempfile
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Any

TYPE_KEY = "__math_cli_type__"
PORTABLE_BYTES = 32 * 1024 * 1024
_NUMERIC = re.compile(r"bool|(?:u?int)(?:8|16|32|64)|float(?:16|32|64|128)|complex(?:64|128|256)")


def read_local(path: Path, limit: int = PORTABLE_BYTES) -> bytes:
    """Open a regular file once, then check and limit that same descriptor."""
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Choose the original file instead of a link")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags | getattr(os, "O_BINARY", 0)), "rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Choose a regular local file")
        if info.st_size > limit:
            raise ValueError("File exceeds the import size limit")
        data = file.read(limit + 1)
        if len(data) != info.st_size:
            raise ValueError("File changed during import. Try again.")
        return data


def _unique_object(items):
    obj = {}
    seen = set()
    for key, value in items:
        # Swift strings compare canonically equivalent spellings equally.
        canonical = unicodedata.normalize("NFC", key)
        if canonical in seen:
            raise ValueError("Duplicate JSON field in saved data")
        seen.add(canonical)
        obj[key] = value
    return obj


def _reject_number(value):
    raise ValueError("Expected a finite JSON number")


def _finite_decimal(value):
    result = float(value)
    if not math.isfinite(result):
        _reject_number(value)
    return result


def checked_json(data: str | bytes, *, portable: bool = True) -> Any:
    """Parse JSON as plain data before restoring any arrays or tables."""
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig")
    raw = json.loads(
        data,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_number,
        parse_float=_finite_decimal,
    )
    if portable:
        remaining = 1_000_000

        def check(item, depth):
            nonlocal remaining
            remaining -= 1
            if depth > 32 or remaining < 0:
                raise ValueError("Saved data is too large or deeply nested")
            if isinstance(item, dict):
                for key, child in item.items():
                    key.encode("utf-8")
                    check(child, depth + 1)
            elif isinstance(item, list):
                for child in item:
                    check(child, depth + 1)
            elif isinstance(item, str):
                item.encode("utf-8")

        check(raw, 0)
    return raw


def to_json_compatible(value: Any) -> Any:
    """Convert supported Math Zen values into JSON-compatible data."""

    module_name = type(value).__module__.split(".", 1)[0]

    if module_name == "numpy":
        if not _NUMERIC.fullmatch(str(getattr(value, "dtype", ""))):
            # Text and object arrays are data, not a request to construct an
            # arbitrary NumPy type. Keep plain values available on all devices.
            raw = value.tolist() if hasattr(value, "tolist") else str(value)
            return to_json_compatible(raw) if type(raw) is not type(value) else str(value)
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


def from_json_compatible(value: Any, *, portable: bool = True) -> Any:
    """Restore values produced by :func:`to_json_compatible`."""

    def restore(child):
        return from_json_compatible(child, portable=portable)

    if isinstance(value, list):
        return [restore(item) for item in value]

    if not isinstance(value, dict):
        return value

    value_type = value.get(TYPE_KEY)
    if TYPE_KEY not in value:
        return {key: restore(item) for key, item in value.items()}

    if not isinstance(value_type, str):
        raise ValueError("Invalid value type in saved data")
    if value_type == "float":
        if portable:
            raise ValueError("Use finite values in a shared notebook")
        return float(value["value"])
    if value_type == "complex":
        return complex(restore(value["real"]), restore(value["imag"]))
    if value_type == "tuple":
        return tuple(restore(item) for item in value["items"])
    if value_type == "set":
        return set(restore(item) for item in value["items"])
    if value_type == "mapping":
        result = {}
        for key, item in value["items"]:
            key = restore(key)
            if key in result:
                raise ValueError("Duplicate mapping key in saved data")
            result[key] = restore(item)
        return result
    if value_type == "display":
        return value["value"]

    if value_type.startswith("numpy."):
        # Never let an imported string pick an arbitrary dtype or shape.
        dtype = value.get("dtype")
        if not portable and isinstance(dtype, str) and not _NUMERIC.fullmatch(dtype):
            # Older local histories could store labels or records in arrays.
            # Recover their contents without constructing the supplied dtype.
            return restore(value["data" if value_type == "numpy.ndarray" else "value"])
        if (
            value_type not in {"numpy.ndarray", "numpy.scalar"}
            or not isinstance(dtype, str)
            or not _NUMERIC.fullmatch(dtype)
        ):
            raise ValueError("Unsupported array type in notebook")
        if value_type == "numpy.scalar" and isinstance(value.get("value"), list):
            raise ValueError("Expected a single array value")
        try:
            import numpy as np
        except ImportError:
            return restore(value.get("data", value.get("value")))

        if value_type == "numpy.ndarray":
            return np.asarray(
                restore(value["data"]),
                dtype=value.get("dtype") or None,
            )
        scalar_value = restore(value["value"])
        dtype_name = value.get("dtype")
        return np.dtype(dtype_name).type(scalar_value) if dtype_name else scalar_value

    if value_type.startswith("pandas."):
        # Validate lengths before a library can broadcast a scalar into an
        # unbounded rectangular frame or infer a new, much larger shape.
        rows, labels = value["data"], value["index"]
        if not isinstance(rows, list) or not isinstance(labels, list) or len(rows) != len(labels):
            raise ValueError("Table data and index lengths must match")
        if value_type == "pandas.DataFrame":
            names = value["columns"]
            if not isinstance(names, list) or any(
                not isinstance(row, list) or len(row) != len(names) for row in rows
            ):
                raise ValueError("Every table row needs one cell per column")
        elif value_type != "pandas.Series":
            raise ValueError("Unsupported table type in notebook")
        data = restore(rows)
        index = restore(value["index"])
        try:
            import pandas as pd
        except ImportError:
            return data

        if value_type == "pandas.DataFrame":
            columns = restore(value["columns"])
            return pd.DataFrame(data, index=index, columns=columns)
        return pd.Series(
            data,
            index=index,
            name=restore(value["name"]),
        )

    if portable:
        raise ValueError("Unsupported type in saved data")
    return {key: restore(item) for key, item in value.items() if key != TYPE_KEY}


def load_json(path: Path, *, portable: bool = False) -> Any:
    """Bound external imports. An existing local tape may be larger."""

    try:
        data = read_local(path) if portable else Path(path).read_bytes()
        return from_json_compatible(checked_json(data, portable=portable), portable=portable)
    except (TypeError, KeyError, RecursionError, OverflowError, IndexError) as exc:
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
