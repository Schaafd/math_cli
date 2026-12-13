"""Local, on-demand MCP adapter for the Math CLI catalog."""

from __future__ import annotations

import json
import re
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any

from cli.command_parser import (
    format_operation_usage,
)
from cli.command_parser import (
    search_operations as search_operations_by_name,
)
from cli.examples import example_for
from utils.equations import format_equation as typeset

GUIDE = """math mcp [config] [--full-access] [--all-tools]
Start an MCP server over standard input and output. No network listener.
Use config to print a client entry. The default is a private arithmetic scratchpad.
--full-access allows all installed commands, notebook access, file operations
and existing sync connections. Use only with a client you trust.
--all-tools also registers each operation separately. Requires --full-access.
Use --plugin-dir PATH at launch only for plugins you trust.
Install the optional SDK with pip install 'math-cli[mcp]' or use the all extra."""


def main() -> int:
    from math_cli import main as math_main

    return math_main(["mcp", *sys.argv[1:]])


def run(args: list[str], plugins: list[str]) -> int:
    if not set(args) <= {"config", "--full-access", "--all-tools"} or len(args) != len(set(args)):
        raise ValueError(GUIDE)
    full, individual = "--full-access" in args, "--all-tools" in args
    if not full and (plugins or individual):
        raise ValueError("Use --full-access with --plugin-dir or --all-tools")
    paths = [str(Path(item).expanduser().resolve(strict=True)) for item in plugins]
    if "config" in args:
        # Use the interpreter that owns this installation. GUI clients often
        # start without the interactive shell's PATH or virtual environment.
        command = ["-I", "-m", "math_cli_app", "mcp"]
        command.extend(arg for arg in args if arg != "config")
        for path in paths:
            command.extend(["--plugin-dir", path])
        entry = {"command": sys.executable, "args": command}
        print(json.dumps({"mcpServers": {"math-cli": entry}}, indent=2))
        return 0
    try:
        server = make_server(full, individual, paths)
    except ImportError as error:
        raise RuntimeError("Install math-cli[mcp] or math-cli[all] to use MCP") from error
    server.run(transport="stdio")
    return 0


def _worker(action: str, params: dict, full: bool, plugins: list[str]) -> dict[str, Any]:
    data = json.dumps(
        {"action": action, "params": params, "full": full, "plugins": plugins}, allow_nan=False
    ).encode()
    if len(data) > 128_000:
        raise ValueError("Limit a calculator request to 128 KB")
    # Only a fixed bundled entry point is run. Treat each request as data on
    # stdin. No shell, environment switches, executable or flags from a client.
    args = [sys.executable, "-I", str(Path(__file__).with_name("mcp_worker.py"))]
    try:
        process = subprocess.run(  # nosec B603
            args,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=45,
        )
        if process.returncode:
            raise ValueError(
                "Math CLI worker stopped. Check local dependencies or plugin settings."
            )
        response = json.loads(process.stdout)
    except subprocess.TimeoutExpired as error:
        raise ValueError(
            "Command exceeded 45 seconds. Check any saved work before retrying."
        ) from error
    if "error" in response:
        raise ValueError(response["error"])
    return response["result"]


def make_server(full: bool, individual: bool, plugins: list[str]):
    import anyio
    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations

    mode = (
        "Full local access. Commands can read and change local data. Confirm file and notebook "
        "changes with the user. Only use a notebook when the user wants the work saved."
        if full
        else "Scratch mode. Use short scalar expressions. Other commands require --full-access."
    )
    server = MCPServer(
        "Math CLI",
        title="Math CLI",
        log_level="WARNING",
        instructions="Use search_operations then describe_operation for syntax. " + mode,
    )
    read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True)

    # Serialize calls touching the same notebook but keep the transport
    # available for discovery, ping and shutdown during longer calculations.
    gate = anyio.Lock()

    async def invoke(method: str, **params) -> dict[str, Any]:
        try:
            async with gate:
                return await anyio.to_thread.run_sync(_worker, method, params, full, plugins)
        except (ValueError, OSError) as error:
            raise ToolError(str(error)) from error

    catalog = _worker("catalog", {}, full, plugins)

    @server.tool(annotations=read)
    def search_operations(query: str = "", offset: int = 0, limit: int = 25) -> dict[str, Any]:
        """Search installed operations by name, topic or description. Page in groups of up to 100."""
        if offset < 0 or not 1 <= limit <= 100 or len(query) > 256:
            raise ToolError("Use a short query, nonnegative offset and a limit of 1 to 100")
        matches = search_operations_by_name(catalog, query)
        return {
            "mode": "full" if full else "scratch",
            "total": len(matches),
            "operations": [
                {"name": name, "category": catalog[name]["category"], "help": catalog[name]["help"]}
                for name in matches[offset : offset + limit]
            ],
        }

    @server.tool(annotations=read)
    def describe_operation(operation: str) -> dict[str, Any]:
        """Return calculator syntax, argument descriptions and an example for one exact name."""
        if operation not in catalog:
            raise ToolError("Unknown operation. Use search_operations first.")
        item = catalog[operation]
        return {
            "name": operation,
            "category": item["category"],
            "help": item["help"],
            "usage": format_operation_usage(operation, item),
            "arguments": item.get("arg_specs", []),
            "example": example_for(operation, item),
        }

    @server.tool(annotations=read)
    def format_equation(expression: str, style: str = "pretty") -> dict[str, Any]:
        """Format plain calculator input as pretty, plain, latex or markdown without evaluating it."""
        if style not in {"plain", "pretty", "latex", "markdown"} or len(expression) > 8192:
            raise ToolError("Use up to 8192 characters and plain, pretty, latex or markdown")
        return {"text": typeset(expression, style)}

    if not full:

        @server.tool(annotations=read)
        async def calculate(expression: str) -> dict[str, Any]:
            """Evaluate a short numeric expression or basic operation in a blank scratchpad."""
            return await invoke("calculate", expression=expression)

        return server

    @server.tool(name="calculate", annotations=write)
    async def calculate_full(expression: str, notebook: str | None = None) -> dict[str, Any]:
        """Run a Math CLI expression, command or pipeline. A named notebook saves it and restores ans."""
        return await invoke("calculate", expression=expression, notebook=notebook)

    @server.tool(annotations=write)
    async def calculate_sequence(
        commands: list[str], notebook: str | None = None
    ) -> dict[str, Any]:
        """Run up to 100 commands sharing variables, data and ans. Stops on error, without rollback."""
        return await invoke("sequence", commands=commands, notebook=notebook)

    @server.tool(annotations=write)
    async def run_operation(
        operation: str, arguments: list[Any] | None = None, notebook: str | None = None
    ) -> dict[str, Any]:
        """Run any installed math operation by exact name with positional values in CLI order."""
        return await invoke(
            "operation", operation=operation, arguments=arguments or [], notebook=notebook
        )

    @server.tool(annotations=read)
    async def list_notebooks(offset: int = 0, limit: int = 25) -> dict[str, Any]:
        """List local notebook names and IDs, most recently edited first."""
        return await invoke("notebooks", offset=offset, limit=limit)

    @server.tool(annotations=read)
    async def read_history(notebook: str, offset: int = 0, limit: int = 25) -> dict[str, Any]:
        """Read up to 100 saved calculations, newest first. Nothing is executed or selected."""
        return await invoke("history", notebook=notebook, offset=offset, limit=limit)

    @server.tool(annotations=read)
    async def share_calculations(
        notebook: str, style: str = "receipt", selection: str = "last", hide_results: bool = False
    ) -> dict[str, Any]:
        """Return SVG (receipt, printer, napkin, blueprint) or text (plain, pretty, latex, markdown).
        Select last, history, bookmarks or a range like 1-5. Does not send or publish anything.
        """
        return await invoke(
            "share", notebook=notebook, style=style, selection=selection, hide_results=hide_results
        )

    @server.tool(annotations=write)
    async def sync_notebooks(action: str = "status") -> dict[str, Any]:
        """Check sync status or use now for an existing two-way connection, including deletions."""
        return await invoke("sync", action=action)

    def register(name: str) -> None:
        item = catalog[name]

        @server.tool(
            name=f"math_{name}",
            description=f"{format_operation_usage(name, item)}. {item['help']}",
            annotations=write,
        )
        async def operation(
            arguments: list[Any] | None = None, notebook: str | None = None
        ) -> dict[str, Any]:
            return await run_operation(name, arguments, notebook)

    if individual:
        for name in sorted(catalog):
            if re.fullmatch(r"[A-Za-z0-9_.-]{1,123}", name):
                register(name)
    return server
