"""Merge portable notebook replicas. No evaluation, filesystem or wall clock ordering.

Each installation owns one file per book. Each field has a Lamport counter and
writer ID. Rows are immutable, pins are separate so edits never move a row.
A missing file never means delete. Only an observed removal writes a tombstone.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime
from typing import Any

from core.workspace import validate_workspace
from utils.serialization import from_json_compatible, to_json_compatible, validate_entries

FORMAT = "mathcli-sync-1"
IDENTIFIER = re.compile("[a-f0-9]{32}")
FILE = re.compile(r"mathcli-([a-f0-9]{32})-([a-f0-9]{32})\.json")
LIMIT = 32 * 1024 * 1024
MAX_TICK = 9_007_199_254_740_991


def identifier(value: Any) -> bool:
    return isinstance(value, str) and bool(IDENTIFIER.fullmatch(value))


def encode(value: Any) -> str:
    return json.dumps(
        to_json_compatible(value),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _reject_number(value: str):
    raise ValueError(f"Invalid number {value}")


def decode(text: str) -> Any:
    try:
        raw = json.loads(text, parse_constant=_reject_number)

        # Check tagged arrays before constructing them. Never accept a dtype
        # requesting an arbitrary allocation or an object from an external file.
        def check(obj, depth=0):
            if depth > 32:
                raise ValueError("Nested data exceeds the notebook limit")
            if isinstance(obj, dict):
                if str(obj.get("__math_cli_type__", "")).startswith("numpy."):
                    dtype = obj.get("dtype", "")
                    if not isinstance(dtype, str) or not re.fullmatch(
                        r"bool|(?:u?int)(?:8|16|32|64)|float(?:16|32|64|128)|complex(?:64|128|256)",
                        dtype,
                    ):
                        raise ValueError("Unsupported array type in notebook")
                for child in obj.values():
                    check(child, depth + 1)
            elif isinstance(obj, list):
                for child in obj:
                    check(child, depth + 1)

        check(raw)
        return from_json_compatible(raw)
    except (KeyError, TypeError, RecursionError, OverflowError, IndexError) as exc:
        raise ValueError("Invalid typed notebook value") from exc


def _validate_key(key: str) -> bool:
    kind, _, token = key.partition(":")
    if kind in ("r", "b"):
        return identifier(token)
    if kind in ("v", "f"):
        return token.isidentifier() and len(token.encode()) <= 512
    return key == "title"


def validate(book: dict, book_id: str, writer: str | None = None) -> None:
    if (
        not isinstance(book, dict)
        or book.get("format") != FORMAT
        or not identifier(book_id)
        or book.get("book") != book_id
        or not identifier(book.get("writer"))
        or (writer and book["writer"] != writer)
    ):
        raise ValueError("Unrecognized notebook replica")
    cells = book.get("cells")
    if not isinstance(cells, dict) or "title" not in cells or len(cells) > 220_000:
        raise ValueError("Missing or excessive notebook fields")
    for key, cell in cells.items():
        if (
            not _validate_key(key)
            or not isinstance(cell, dict)
            or type(cell.get("n")) is not int
            or not 0 < cell["n"] <= MAX_TICK
            or not identifier(cell.get("by"))
            or ("text" in cell and not isinstance(cell["text"], str))
        ):
            raise ValueError("Invalid notebook revision")


def merge(*replicas: dict) -> dict:
    """Commutative, associative and idempotent for well-formed replicas."""
    result = {}
    for cells in replicas:
        for key, cell in cells.items():
            old = result.get(key)
            if old is None or (cell["n"], cell["by"]) > (old["n"], old["by"]):
                result[key] = cell
            elif (cell["n"], cell["by"]) == (old["n"], old["by"]) and cell != old:
                raise ValueError("Contradictory revisions. Original notebooks were kept.")
    return result


def _stamp(fields: dict[str, str]) -> dict[str, str]:
    # Different platforms can represent the same value differently. Compare
    # locally projected values, retaining the original typed wire payload.
    return {
        key: hashlib.sha256(text.encode()).hexdigest()
        for key, text in fields.items()
        if not key.startswith("r:")
    }


def fields(data: dict, base: dict) -> dict[str, str]:
    name = data["name"]
    if not name.strip() or len(name) > 512 or any(ord(c) < 32 for c in name):
        raise ValueError("Invalid notebook title")
    if len(data["commands"]) > 100_000:
        raise ValueError("Too many calculations to sync")
    result = {"title": name}
    workspace = data.get("workspace", {})
    values = dict(workspace.get("variables", {}))
    if "answer" in workspace:
        answer = workspace["answer"]
        if answer is None:
            values.pop("ans", None)
        else:
            values["ans"] = answer
    elif "ans" not in values and data["commands"]:
        values["ans"] = data["commands"][-1]["result"]
    for name, value in values.items():
        result["v:" + name] = encode(value)
    for name, definition in workspace.get("functions", {}).items():
        result["f:" + name] = encode(definition)
    for row in data["commands"]:
        uid = row.get("id")
        if not identifier(uid) or "r:" + uid in result:
            uid = row["id"] = uuid.uuid4().hex
        key = "r:" + uid
        payload = base.get(key, {}).get("text")
        if payload is None:
            if len(row["command"].encode()) > 65536:
                raise ValueError("A command exceeds the 64 KB sync limit")
            stamp = datetime.fromisoformat(row.get("timestamp") or data["created_at"])
            payload = encode(
                {
                    "command": row["command"],
                    "result": row["result"],
                    "timestamp": stamp.astimezone().isoformat(timespec="milliseconds"),
                    **({"ios_plot": row["ios_plot"]} if "ios_plot" in row else {}),
                }
            )
        result[key] = payload
        if row.get("bookmarked"):
            result["b:" + uid] = row.get("bookmark_name") or row["command"]
    return result


def edit(previous: dict, seen: dict, current: dict[str, str], writer: str) -> dict:
    cells = previous.copy()
    counter = max((cell["n"] for cell in cells.values()), default=0)
    digests = _stamp(current)
    # Dictionaries preserve insertion order. Allocate increasing row numbers
    # even if several commands arrived with identical or reversed wall times.
    changes = [
        key
        for key in current
        if "text" not in previous.get(key, {})
        or (not key.startswith("r:") and digests[key] != seen.get(key))
    ]
    changes.extend(
        sorted(key for key, cell in previous.items() if key not in current and "text" in cell)
    )
    for key in changes:
        counter += 1
        if counter > MAX_TICK:
            raise ValueError("Notebook clock exceeded the supported range")
        cell = {"n": counter, "by": writer}
        if key in current:
            cell["text"] = current[key]
        cells[key] = cell
    return cells


def packet_text(packet: dict) -> str:
    # Cell bodies are already typed JSON encoded as strings.
    return json.dumps(packet, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def revision(book_id: str, writer: str, cells: dict) -> dict:
    packet = {"format": FORMAT, "book": book_id, "writer": writer, "cells": cells}
    validate(packet, book_id, writer)
    if len(packet_text(packet).encode()) > LIMIT:
        raise ValueError("Sync supports up to 32 MB per notebook")
    return packet


def project(cells: dict) -> dict | None:
    active = {key: cell["text"] for key, cell in cells.items() if "text" in cell}
    if not any(not key.startswith("b:") for key in active):
        return None
    title = active.get("title", "Recovered notebook")
    if not title.strip() or len(title) > 512 or any(ord(c) < 32 for c in title):
        raise ValueError("Invalid notebook title")
    values = {k[2:]: decode(v) for k, v in active.items() if k.startswith("v:")}
    functions = {k[2:]: decode(v) for k, v in active.items() if k.startswith("f:")}
    if len(values) > 4096 or len(functions) > 1024:
        raise ValueError("Notebook memory exceeds the sync limit")
    answer = values.pop("ans", None)
    workspace = {"variables": values, "functions": functions, "answer": answer}
    validate_workspace(workspace)
    keys = sorted(
        (k for k in active if k.startswith("r:")), key=lambda k: (cells[k]["n"], cells[k]["by"], k)
    )
    if len(keys) > 100_000:
        raise ValueError("Too many calculations to sync")
    commands = []
    for key in keys:
        row = decode(active[key])
        validate_entries([row])
        if len(row["command"].encode()) > 65_536 or not row.get("timestamp"):
            raise ValueError("Invalid calculation in notebook")
        stamp = datetime.fromisoformat(row["timestamp"])
        uid = key[2:]
        entry = {
            "id": uid,
            "command": row["command"],
            "result": row["result"],
            "timestamp": stamp.astimezone().replace(tzinfo=None).isoformat(),
        }
        if "ios_plot" in row:
            entry["ios_plot"] = row["ios_plot"]
        if "b:" + uid in active:
            entry.update(bookmarked=True, bookmark_name=active["b:" + uid])
        commands.append(entry)
    return {"name": title, "workspace": workspace, "commands": commands}


def baseline(packet: dict, data: dict) -> dict:
    return {"packet": packet, "seen": _stamp(fields(data, packet["cells"]))}
