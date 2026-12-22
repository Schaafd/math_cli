"""Single-request Math Zen worker. Keep plugins and calculator state out of MCP framing."""

from __future__ import annotations

import json
import os
import shlex
import sys
import tempfile
from pathlib import Path


def _argument(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (list, dict, int, float)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    raise ValueError("Use text, numbers or JSON arrays for operation arguments")


def _operation(params: dict, metadata: dict) -> str:
    name = params["operation"]
    if name not in metadata:
        raise ValueError("Unknown operation. Use search_operations to find its exact name.")
    args = [_argument(arg) for arg in params.get("arguments", [])]
    if name == "def":
        return "def " + " ".join(args)
    # Never interpret an argument as a second pipeline stage. All parsing
    # below is by the calculator. No user input reaches a shell.
    return shlex.join([name, *args])


def _page(params: dict) -> slice:
    first, size = params.get("offset", 0), params.get("limit", 25)
    if first < 0 or not 1 <= size <= 100:
        raise ValueError("Use a non-negative offset and a limit of 1 to 100")
    return slice(first, first + size)


def _notebook(action: str, params: dict) -> dict:
    from cli.notebooks import TEXT, select, shell
    from utils.equations import text_tape
    from utils.paper import STYLES, render
    from utils.sessions import SessionManager

    if action == "sync":
        if params["action"] not in {"status", "now"}:
            raise ValueError("Configure iCloud and sign in from the terminal")
        return {"status": shell("sync", [params["action"]])}
    manager = SessionManager()
    if manager.warning:
        raise ValueError(manager.warning)
    if action == "notebooks":
        books = manager.list_sessions()
        return {
            "total": len(books),
            "notebooks": [
                {k: v for k, v in book.items() if k != "is_active"} for book in books[_page(params)]
            ],
        }
    rows = manager.read_session(params["notebook"])["commands"]
    if action == "share" and params["selection"] == "bookmarks":
        from utils.history import HistoryManager

        pins = {row["id"] for row in HistoryManager().bookmarks.values() if row.get("id")}
        rows = [
            {**row, "bookmarked": row.get("bookmarked") or row.get("id") in pins} for row in rows
        ]
    if action == "history":
        return {"total": len(rows), "entries": rows[::-1][_page(params)]}
    selected = select(rows, params["selection"])
    style = params["style"]
    if params["hide_results"]:
        selected = [{k: v for k, v in entry.items() if k != "result"} for entry in selected]
    if style in STYLES:
        return {"mime_type": "image/svg+xml", "text": render(selected, style)}
    if style in TEXT:
        return {"mime_type": "text/plain", "text": text_tape(selected, style)}
    raise ValueError("Use napkin, receipt, printer, blueprint, plain, pretty, latex or markdown")


def _perform(message: dict) -> dict:
    from cli.command_engine import MathCommandEngine
    from math_cli import _initialize_plugin_manager
    from utils.results import SymbolicText, display_result

    action, params, full = message["action"], message["params"], message["full"]
    if not full and (
        action not in {"catalog", "calculate"} or params.get("notebook") or message["plugins"]
    ):
        raise ValueError("Start with --full-access to use private tools")
    if action in {"notebooks", "history", "share", "sync"}:
        return _notebook(action, params)
    manager = _initialize_plugin_manager(message["plugins"])
    metadata = {k: v for k, v in manager.get_operations_metadata().items() if not k.startswith("_")}
    if action == "catalog":
        return metadata
    notebook = params.get("notebook")
    if notebook is not None:
        from utils.drive import automatic
        from utils.history import HistoryManager
        from utils.sessions import SessionManager

        if not full or not notebook.strip() or len(notebook) > 256:
            raise ValueError("Use a valid notebook name or ID in full access mode")
        sessions, history = SessionManager(), HistoryManager(max_entries=1000)
        warning = automatic(sessions, history)
        if not sessions.load_session(notebook):
            if sessions.warning:
                raise ValueError(sessions.warning)
            sessions.create_session(notebook)
        engine = MathCommandEngine(manager, metadata, session_manager=sessions, history=history)
    else:
        warning = ""
        engine = MathCommandEngine(manager, metadata, record_history=False)
    if not full:
        source = params["expression"]
        value = None if "=" in source else engine.preview(source)
        if value is None:
            raise ValueError("Use basic arithmetic in scratch mode or start with --full-access")
        return {"value": value, "display": display_result(value)}
    if action == "operation":
        commands = [_operation(params, metadata)]
    elif action == "sequence":
        commands = params["commands"]
    else:
        commands = [params["expression"]]
    if not (1 <= len(commands) <= 100) or not all(item.strip() for item in commands):
        raise ValueError("Supply 1 to 100 nonempty calculator commands")
    results = []
    for index, command in enumerate(commands, 1):
        try:
            result = engine.execute(command)
        except Exception as error:
            if len(commands) == 1:
                raise
            raise ValueError(f"Command {index} failed. Earlier commands ran. {error}") from error
        item = {"value": result.result, "display": display_result(result.result)}
        if isinstance(result.result, SymbolicText):
            # Expose the same domain notes and exact / approximate distinction
            # as the calculator. Keep the original operand local to the worker.
            for field in ("tex", "decimal", "approximation", "note"):
                if text := result.result.details.get(field):
                    item[field] = text
        if notice := result.warning or warning:
            item["warning"] = notice
        results.append(item)
    return {"results": results} if action == "sequence" else results[0]


def main() -> None:
    # Isolated Python ignores the calling directory and PYTHONPATH. Import
    # from this installation, never the MCP client's working directory.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    # Reserve the original output pipe for exactly one response. This also
    # catches native libraries and plugins that print directly to descriptor 1.
    with os.fdopen(os.dup(1), "wb") as reply, tempfile.TemporaryDirectory() as scratch:
        os.dup2(2, 1)
        try:
            request = json.load(sys.stdin)
            if not request["full"]:
                for name in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "APPDATA"):
                    os.environ[name] = scratch
                os.chdir(scratch)
            from utils.serialization import to_json_compatible

            result = _perform(request)
            # Catalog tuples are JSON arrays of alternate argument lists.
            # Only calculation data needs the notebook's typed value encoding.
            if request["action"] != "catalog":
                result = to_json_compatible(result)
            body = json.dumps({"result": result}, allow_nan=False).encode()
            if len(body) > 2_000_000:
                raise ValueError(
                    "Response exceeds 2 MB. Choose a smaller range or export to a file."
                )
        except Exception as error:  # noqa: BLE001 - plugins can raise custom errors
            body = json.dumps({"error": str(error)[:1500] or type(error).__name__}).encode()
        reply.write(body)


if __name__ == "__main__":
    main()
