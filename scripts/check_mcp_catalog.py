"""Exercise every built-in example over real MCP stdio using only temporary files."""

import asyncio
import shlex
import sys
import tempfile
from pathlib import Path

import mcp

from cli.command_parser import format_operation_usage
from cli.examples import example_for
from core.plugin_manager import PluginManager


async def check(root: Path) -> None:
    plugins = PluginManager()
    plugins.discover_plugins()
    catalog = {
        name: info
        for name, info in plugins.get_operations_metadata().items()
        if not name.startswith("_")
    }
    (root / "measures.csv").write_text(
        "city,day,units,cost\nA,Mon,2,5\nB,Tue,4,8\nA,Tue,6,13\nB,Mon,8,16\n"
    )
    (root / "budget.mathcli").write_text("price = 20\nprice * 1.08\n")
    env = {key: str(root) for key in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "APPDATA")}
    server = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-I", "-m", "math_cli_app", "mcp", "--full-access", "--all-tools"],
        cwd=root,
        env=env,
    )
    failed = []
    async with mcp.Client(server, read_timeout_seconds=60) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        for name, info in sorted(catalog.items()):
            tool = "math_" + name
            assert tool in tools, name
            usage = format_operation_usage(name, info)
            if not (tools[tool].description or "").startswith(usage + ". "):
                raise AssertionError(f"Incorrect MCP signature for {name}")
            description = await client.call_tool("describe_operation", {"operation": name})
            if description.is_error or (description.structured_content or {}).get("usage") != usage:
                raise AssertionError(f"Incorrect MCP help for {name}")
            command = example_for(name, info)
            assert command and command.partition(" ")[0] == name
            module = plugins.operations[name].__module__
            before = []
            if module in {
                "plugins.data_analysis_plugin",
                "plugins.data_transform_plugin",
                "plugins.plotting_plugin",
            }:
                if name != "load_data":
                    before = ["load_data measures.csv"]
            elif module == "plugins.export_plugin" and name.startswith("import_"):
                before = [command.replace("import_", "export_", 1)]
            elif name in {"get", "unset", "vars"}:
                before = ["radius = 12"]
            elif name in {"funcs", "undef"}:
                before = ["def double x = multiply $x 2"]
            if before:
                answer = await client.call_tool(
                    "calculate_sequence", {"commands": before + [command]}
                )
            else:
                answer = await client.call_tool(tool, {"arguments": shlex.split(command)[1:]})
            if answer.is_error or not answer.structured_content:
                failed.append((name, str(answer.content)[:240]))
            else:
                record = answer.structured_content
                if before:
                    record = record["results"][-1]
                if record["value"] is None or record["display"].lower().startswith(
                    ("error:", "failed:")
                ):
                    failed.append((name, record["display"][:240]))
        print(
            f"Verified {len(catalog) - len(failed)}/{len(catalog)} examples across {len(tools)} MCP tools"
        )
    if failed:
        for operation, issue in failed:
            print(operation, issue)
        raise SystemExit(1)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="math-mcp-") as home:
        asyncio.run(check(Path(home)))
